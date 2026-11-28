"""FastAPI REST routes for resuMe."""
from __future__ import annotations

import json
import statistics
from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, File, HTTPException, UploadFile, Response
from pydantic import BaseModel

from ..config import get_settings, update_setting, OUTPUT_DIR
from .. import db
from ..models import profile as profile_model, job as job_model
from ..services.resume import importer
from ..services.latex import engine as latex_engine
from ..services.latex.filenames import cv_filename, content_disposition
from ..services.ai import gateway, prompts, vision
from ..services.ai.gateway import AIError

router = APIRouter(prefix="/api")

class SettingsPayload(BaseModel):
    ai_provider: str | None = None
    provider_for_key: str | None = None
    ai_model: str | None = None
    ai_api_key: str | None = None
    ai_base_url: str | None = None
    ai_temperature: float | None = None
    default_template: str | None = None
    default_lang: str | None = None
    compiler_preference: str | None = None
    resume_font: str | None = None
    probe: bool | None = None

class ProfilePayload(BaseModel):
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    profile: dict

class PolishBulletPayload(BaseModel):
    bullet: str
    role_context: str | None = ""


@router.get("/health")
def health_check():
    s = get_settings()
    comp_type, comp_path = latex_engine.find_compiler()
    active_cand = profile_model.get_active()
    return {
        "status": "ok",
        "ai_provider": s.ai_provider,
        "ai_model": s.ai_model,
        "has_api_key": bool(s.ai_api_key),
        "compiler_type": comp_type,
        "compiler_path": comp_path,
        "has_active_candidate": active_cand is not None,
        "candidate_name": active_cand["name"] if active_cand else None,
    }

def _resolve_key_for(s) -> str:
    """Chave salva para o provedor ativo. Sem fallback global.

    Uma chave global e uma armadilha: trocar de provedor mandaria a chave
    antiga para um endpoint diferente. Preferimos exigir a chave do provedor.
    """
    row = db.query_one("SELECT value FROM settings WHERE key=?",
                       (f"api_key:{s.ai_provider}",))
    return row["value"] if row else ""


@router.get("/settings")
def get_settings_endpoint():
    s = get_settings()
    comp_type, comp_path = latex_engine.find_compiler()
    # Mask API key for security
    masked_key = ""
    if s.ai_api_key:
        masked_key = s.ai_api_key[:4] + "..." + s.ai_api_key[-4:] if len(s.ai_api_key) > 8 else "***"
    return {
        "ai_provider": s.ai_provider,
        "ai_model": s.ai_model,
        "ai_api_key_masked": masked_key,
        "has_key": bool(s.ai_api_key),
        "ai_base_url": s.ai_base_url,
        "default_template": s.default_template,
        "default_lang": s.default_lang,
        "compiler_preference": s.compiler_preference,
        "resume_font": s.resume_font,
        "detected_compiler": comp_type,
        "compiler_path": comp_path,
        # quais provedores ja tem chave salva (nomes so, nunca valores)
        "key_providers": [row["key"].split(":", 1)[1]
                          for row in db.query("SELECT key FROM settings WHERE key LIKE 'api_key:%'")],
    }

@router.post("/settings")
def save_settings_endpoint(payload: SettingsPayload):
    if payload.ai_provider is not None: update_setting("ai_provider", payload.ai_provider)
    if payload.ai_model is not None: update_setting("ai_model", payload.ai_model)
    if payload.ai_api_key is not None:
        target = payload.provider_for_key or payload.ai_provider
        if target:
            update_setting(f"api_key:{target}", payload.ai_api_key)
        # Legado: a chave global nunca e lida nem reescrita.
        db.execute("DELETE FROM settings WHERE key='ai_api_key'")
    if payload.ai_base_url is not None: update_setting("ai_base_url", payload.ai_base_url)
    if payload.default_template is not None: update_setting("default_template", payload.default_template)
    if payload.default_lang is not None: update_setting("default_lang", payload.default_lang)
    if payload.compiler_preference is not None: update_setting("compiler_preference", payload.compiler_preference)
    if payload.resume_font is not None: update_setting("resume_font", payload.resume_font)
    return {"status": "saved"}

@router.post("/settings/test")
def test_ai_connection(payload: SettingsPayload):
    s = get_settings()
    if payload.ai_provider:
        s.ai_provider = payload.ai_provider
        s.ai_api_key = _resolve_key_for(s)
    if payload.ai_model: s.ai_model = payload.ai_model
    if payload.ai_api_key: s.ai_api_key = payload.ai_api_key
    if payload.ai_base_url: s.ai_base_url = payload.ai_base_url
    try:
        prov = gateway.get_provider(s)
        # NB: strict OpenAI-compatible providers reject response_format=json_object
        # with 400 unless the word "JSON" appears in the prompt.
        resp = prov.chat("You are a helpful assistant. Always reply with strict JSON.",
                         "Reply with this exact JSON object: {\"test\": \"ok\"}", expect_json=True)
        return {"status": "success", "response": resp}
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))

@router.get("/providers")
def list_providers():
    """Provider catalog (single source of truth for the UI). No secrets."""
    return {"providers": gateway.PROVIDER_CATALOG}

@router.post("/models")
def list_models(payload: SettingsPayload):
    """List model IDs available on a provider using the given credentials.

    Fields not provided fall back to the stored settings (e.g. the saved API
    key). Nothing is persisted here. Returns exactly what the provider API
    lists; never fabricates. Empty list + 200 when the provider has no
    listing endpoint; 400 with a clear message otherwise.
    """
    s = get_settings()
    if payload.ai_provider:
        s.ai_provider = payload.ai_provider
        s.ai_api_key = _resolve_key_for(s)
    if payload.ai_api_key:
        s.ai_api_key = payload.ai_api_key
    if payload.ai_base_url:
        s.ai_base_url = payload.ai_base_url
    if payload.ai_model:
        s.ai_model = payload.ai_model
    try:
        prov = gateway.get_provider(s)
        models = prov.models()
        working = ""
        if payload.probe and models:
            # Probe dinâmico: testa cada candidato com um chat mínimo até
            # achar um que realmente responda (modelos bloqueados/TTS
            # falham aqui). Custa alguns tokens; roda só no clique explícito.
            orig_max = s.ai_max_tokens
            s.ai_max_tokens = 8
            try:
                for cand in models[:5]:
                    s.ai_model = cand
                    try:
                        prov.chat("Responda apenas: ok", "teste", expect_json=False)
                        working = cand
                        break
                    except Exception:
                        continue
            finally:
                s.ai_max_tokens = orig_max
                s.ai_model = working or ""
        return {"models": models, "count": len(models), "working": working}
    except AIError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@router.get("/profile")
def get_master_profile():
    cand = profile_model.get_active()
    if not cand:
        return {"has_profile": False, "profile": profile_model.EMPTY_PROFILE}
    return {
        "has_profile": True,
        "candidate": {
            "id": cand["id"],
            "name": cand["name"],
            "email": cand["email"],
            "source_file": cand.get("source_file"),
        },
        "profile": cand["profile"],
    }

@router.delete("/profile")
def delete_master_profile():
    had_active = profile_model.deactivate_active()
    return {
        "status": "deactivated" if had_active else "no_active_profile",
        "had_active": had_active,
    }

@router.post("/profile")
def save_master_profile_endpoint(payload: ProfilePayload):
    updated = profile_model.save_master_profile(
        profile=payload.profile,
        name=payload.name,
        email=payload.email,
        phone=payload.phone
    )
    return {"status": "saved", "candidate": updated}

@router.post("/parse-resume")
async def parse_resume_file(file: UploadFile = File(...)):
    raw = await file.read()
    if len(raw) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="Esse arquivo é muito grande. Use um currículo de até 10 MB.")
    try:
        text = importer.extract_text(file.filename, raw)
        parsed = importer.parse_resume_text(text)
        return {"status": "success", "profile": parsed, "raw_preview": text[:500]}
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Não consegui ler esse currículo: {e}")

def _merge_tailored(master_profile: dict, adapted_json: dict) -> dict:
    """Mescla o JSON adaptado pela IA sobre o perfil mestre.

    Campos ausentes no adaptado herdam do mestre; nada é inventado aqui.
    """
    return {
        **master_profile,
        "summary": adapted_json.get("summary") or master_profile.get("summary", ""),
        "skills": adapted_json.get("skills") or master_profile.get("skills", []),
        "experience": adapted_json.get("experience") or master_profile.get("experience", []),
        "projects": adapted_json.get("projects") or master_profile.get("projects", []),
        "leadership": adapted_json.get("leadership") or master_profile.get("leadership", []),
    }


def _clamp_score(raw) -> float:
    try:
        return max(0.0, min(100.0, float(raw or 0.0)))
    except (TypeError, ValueError):
        return 0.0


def _ats_snapshot(profile: dict, job: dict) -> dict:
    """Cobertura ATS recalculada do zero contra as keywords salvas da vaga.

    Serve para o editor mostrar o número certo depois de cada edição, em vez de
    repetir a foto da captura. Sem keywords na vaga, devolve zero honesto.
    """
    wanted = list(dict.fromkeys(
        [str(k) for k in (job.get("keywords") or [])]
        + [str(x) for x in (job.get("requirements") or [])]
    ))[:30]
    if not wanted:
        return {"coverage": 0.0, "wanted": 0, "covered": [], "missing": [],
                "refined": False}
    missing = prompts.missing_keywords(wanted, profile or {})
    covered = [k for k in wanted if k not in missing]
    return {
        "coverage": round(100.0 * len(covered) / len(wanted), 1),
        "wanted": len(wanted),
        "covered": covered[:30],
        "missing": missing[:15],
        "refined": True,
    }


def _refine_keywords(prov, master_profile: dict, job_data: dict,
                     adapted_json: dict, lang: str) -> dict:
    """Passe 2 (um só): caça keywords ATS que ficaram de fora, sem inventar.

    Retorna o estado final da adaptação. Nunca falha: se o refine quebrar,
    a primeira adaptação segue utilizável.
    """
    tailored = _merge_tailored(master_profile, adapted_json)
    wanted = list(dict.fromkeys([str(k) for k in (job_data.get("keywords") or [])]
                                + [str(x) for x in (job_data.get("requirements") or [])]))[:30]
    missing = prompts.missing_keywords(wanted, tailored)
    state = {
        "adapted_json": adapted_json, "tailored": tailored,
        "wanted": wanted, "missing": missing, "refined": False,
        "match_score": _clamp_score(adapted_json.get("match_score")),
    }
    if not missing:
        return state
    try:
        sys2, user2 = prompts.build_keyword_refine_request(
            master_profile, job_data, missing, lang=lang)
        refined = gateway.AIProvider._extract_json(prov.chat(sys2, user2, expect_json=True))
        missing_after = set(prompts.missing_keywords(
            wanted, _merge_tailored(master_profile, refined)))
        if len(missing_after) < len(set(missing)):
            state.update(adapted_json=refined,
                         tailored=_merge_tailored(master_profile, refined),
                         missing=sorted(missing_after), refined=True,
                         match_score=max(state["match_score"],
                                         _clamp_score(refined.get("match_score"))))
    except Exception:
        pass
    return state


def _apply_confirmed(master_profile: dict, confirmed: list[str]) -> tuple[dict, str]:
    """Entrada do 'grilling': o usuário confirmou competências. Elas viram
    skills do perfil e uma instrução extra para a IA. Nada é inventado: só
    entra o que o usuário disse que sabe."""
    if not confirmed:
        return master_profile, ""
    prof = json.loads(json.dumps(master_profile))
    skills = [str(s) for s in (prof.get("skills") or [])]
    have = " ".join(skills).lower()
    added: list[str] = []
    for raw in confirmed:
        k = str(raw).strip()
        if not k or k.lower() in have:
            continue
        skills.append(k)
        have += " " + k.lower()
        added.append(k)
    prof["skills"] = skills
    instr = ""
    if added:
        instr = ("O candidato confirmou que possui as seguintes competências: "
                 + ", ".join(added)
                 + ". Incorpore-as ao resumo, às habilidades e às descrições "
                   "de experiência onde fizer sentido, usando a terminologia da vaga.")
    return prof, instr


def _heuristic_adapt(master_profile: dict, job_data: dict) -> dict:
    """Adaptação determinística sem IA: reordena skills uteis e escreve um
    resumo alinhado à vaga. Nunca inventa empregadores, datas ou métricas."""
    wanted = list(dict.fromkeys([str(k) for k in (job_data.get("keywords") or [])]
                                + [str(x) for x in (job_data.get("requirements") or [])]))[:30]
    haystack = prompts._all_text(master_profile).lower()
    have = [k for k in wanted if k.lower() in haystack]
    skills = list(dict.fromkeys(have + [str(s) for s in (master_profile.get("skills") or [])]))
    tailored = {**master_profile, "skills": skills}
    title = (job_data.get("title") or "").strip()
    company = (job_data.get("company") or "").strip()
    base_summary = (master_profile.get("summary") or "").strip()
    if title:
        lead = f"Perfil alinhado à vaga de {title}"
        if company:
            lead += f" na {company}"
        tailored["summary"] = (lead + ". " + base_summary).strip()
    missing = prompts.missing_keywords(wanted, tailored)
    gap = ("A IA não respondeu nesta captura; o currículo foi adaptado só com "
           "heurística. Configure a IA em Ajustes para adaptar de verdade.")
    return {
        "adapted_json": {**tailored, "match_score": 0, "applied_keywords": have,
                          "honest_gaps": [gap]},
        "tailored": tailored,
        "wanted": wanted,
        "missing": missing,
        "refined": False,
        "match_score": 0,
        "engine": "heuristic",
    }


def _run_adapt_pipeline(job_data: dict, captured_chars: int | None = None,
                        confirmed_keywords: list[str] | None = None,
                        target_context: str = "") -> dict:
    """Shared pipeline: adapt master profile against job, compile LaTeX, save history."""
    cand = profile_model.get_active()
    if not cand:
        raise HTTPException(status_code=400, detail="Perfil mestre não encontrado. Complete o onboarding primeiro.")
    master_profile = cand["profile"]
    master_profile, custom_instruction = _apply_confirmed(
        master_profile, confirmed_keywords or [])
    instructions = "\n".join(
        part for part in (custom_instruction, (target_context or "").strip()) if part
    )
    s = get_settings()
    lang = latex_engine.detect_language(job_data)
    adapted_json = None
    prov = None
    engine = "heuristic"

    try:
        prov = gateway.get_provider(s)
        system_prompt, user_prompt = prompts.build_adapt_request(
            master_profile, job_data, lang=lang,
            custom_instruction=instructions,
        )
        adapted_raw = prov.chat(system_prompt, user_prompt, expect_json=True)
        adapted_json = gateway.AIProvider._extract_json(adapted_raw)
        engine = "ai"
    except HTTPException:
        raise
    except AIError:
        # Sem chave ou provedor fora: ainda adapta heuristicamente.
        adapted_json = None
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A adaptação quebrou: {e}")

    if adapted_json is not None:
        st = _refine_keywords(prov, master_profile, job_data, adapted_json, lang)
        engine = "ai"
    else:
        st = _heuristic_adapt(master_profile, job_data)
        engine = "heuristic"

    adapted_json, tailored_profile = st["adapted_json"], st["tailored"]

    # Garante que as competências confirmadas no grilling estejam no perfil final.
    if confirmed_keywords:
        skills = [str(x) for x in (tailored_profile.get("skills") or [])]
        have = " ".join(skills).lower()
        for raw in confirmed_keywords:
            k = str(raw).strip()
            if k and k.lower() not in have:
                skills.append(k)
                have += " " + k.lower()
        tailored_profile = {**tailored_profile, "skills": skills}
        adapted_json = {**adapted_json, "skills": skills}

    wanted, missing, ats_refined = st["wanted"], st["missing"], st["refined"]
    match_score = st["match_score"]
    applied_keywords = [str(k) for k in (adapted_json.get("applied_keywords") or [])][:20]
    honest_gaps = [str(g) for g in (adapted_json.get("honest_gaps") or [])][:10]
    covered = [k for k in wanted if k not in missing] if wanted else applied_keywords
    coverage = round(100.0 * len(covered) / len(wanted), 1) if wanted else match_score

    job_rec = job_model.save_job({**job_data, "match_score": match_score})
    batch_label = db.new_id("ext")
    try:
        gen_result = latex_engine.generate(
            s.default_template, tailored_profile, job_data, batch_label,
            candidate_name=(cand.get("name") or ""),
            font=s.resume_font)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"O LaTeX não compilou: {e}")

    res_rec = job_model.save_adapted_resume(
        job_id=job_rec["id"],
        candidate_id=cand["id"],
        tailored_json=tailored_profile,
        tex_code=gen_result["tex"],
        pdf_path=gen_result["pdf_path"],
        recruiter_pitch="",
        match_score=match_score,
    )

    return {
        "job": {**job_data, "id": job_rec["id"]},
        "captured_chars": captured_chars,
        "adaptation": {
            "id": res_rec["id"],
            "engine": engine,
            "match_score": match_score,
            "applied_keywords": applied_keywords,
            "tailored_profile": tailored_profile,
            "tex_code": gen_result["tex"],
            "pdf_url": f"/api/resumes/{res_rec['id']}/pdf",
            "pdf_filename": Path(gen_result["pdf_path"]).name,
            "ats": {
                "coverage": coverage,
                "wanted": len(wanted),
                "covered": covered[:30],
                "missing": missing[:15],
                "refined": ats_refined,
            },
            "honest_gaps": honest_gaps,
        },
    }


class TextAdaptPayload(BaseModel):
    job_text: str
    page_title: str | None = ""
    page_url: str | None = ""
    structured: dict | None = None
    mode: str | None = "manual"
    target_context: str = ""


@router.post("/adapt-text")
def adapt_from_text(payload: TextAdaptPayload):
    """DOM-based capture path: raw job panel text from the browser extension."""
    if not payload.job_text or len(payload.job_text.strip()) < 80:
        raise HTTPException(status_code=400, detail="Texto curto demais para extrair a vaga.")
    if not profile_model.get_active():
        raise HTTPException(status_code=400, detail="Perfil mestre não encontrado. Complete o onboarding primeiro.")
    s = get_settings()
    try:
        job_data = vision.extract_job_from_text(
            payload.job_text, s,
            page_title=payload.page_title or "",
            page_url=payload.page_url or "",
            structured=payload.structured or {},
        )
    except HTTPException:
        raise
    except AIError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Não consegui extrair a vaga: {e}")
    result = _run_adapt_pipeline(
        job_data, captured_chars=len(payload.job_text),
        target_context=payload.target_context,
    )
    resume_id = result["adaptation"]["id"]
    stamp = db.utcnow()
    db.record_event(resume_id, "captura", stamp)
    db.record_event(resume_id, "adaptado", stamp)
    return result


class GrillPayload(BaseModel):
    job: dict
    missing: list[str] = []
    limit: int = 6


def _grill_text(kw: str) -> str:
    kw = str(kw).strip()
    if len(kw) <= 46:
        return f"Você tem experiência com {kw}?"
    return f"Você atende a este requisito: “{kw[:70].strip()}”?"


@router.post("/grill")
def grill_endpoint(payload: GrillPayload):
    """Perguntas sim/não do 'grilling': o usuário confirma o que pode entrar
    no currículo. Vêm das keywords/requisitos que o perfil ainda não cobre."""
    pool: list[str] = []
    for k in (payload.missing or []):
        k = str(k).strip()
        if k and k not in pool:
            pool.append(k)
    if not pool:
        for k in list(payload.job.get("keywords") or []) + list(payload.job.get("requirements") or []):
            k = str(k).strip()
            if k and k not in pool:
                pool.append(k)
    limit = max(1, min(10, int(payload.limit or 6)))
    questions = [
        {"id": f"q{i + 1}", "keyword": kw, "text": _grill_text(kw)}
        for i, kw in enumerate(pool[:limit])
    ]
    return {"questions": questions}


class GrilledPayload(BaseModel):
    job: dict
    confirmed: list[str] = []


@router.post("/adapt-grilled")
def adapt_grilled_endpoint(payload: GrilledPayload):
    """Readapta a vaga depois do grilling. Só entra o que o usuário confirmou."""
    if not profile_model.get_active():
        raise HTTPException(status_code=400, detail="Perfil mestre não encontrado. Complete o onboarding primeiro.")
    result = _run_adapt_pipeline(payload.job, confirmed_keywords=payload.confirmed)
    resume_id = result["adaptation"]["id"]
    stamp = db.utcnow()
    db.record_event(resume_id, "captura", stamp)
    db.record_event(resume_id, "adaptado", stamp)
    return result


@router.post("/polish-bullet")
def polish_bullet_endpoint(payload: PolishBulletPayload):
    s = get_settings()
    try:
        prov = gateway.get_provider(s)
    except AIError as e:
        raise HTTPException(status_code=400, detail=str(e))
    prompt = prompts.POLISH_BULLET_PROMPT.format(
        original_bullet=payload.bullet,
        context=payload.role_context or "Enhance clarity and measurable impact."
    )
    raw = prov.chat("You are a resume writing expert.", prompt, expect_json=True)
    res = gateway.AIProvider._extract_json(raw)
    return {"polished": res.get("polished", payload.bullet)}

class ResumeChatPayload(BaseModel):
    message: str
    profile: dict | None = None

@router.post("/resumes/{resume_id}/chat")
def resume_chat_endpoint(resume_id: str, payload: ResumeChatPayload):
    """Chat de edição: a IA muda só o que o usuário pediu, sem inventar fatos."""
    message = (payload.message or "").strip()
    if not message:
        raise HTTPException(status_code=400, detail="Escreva o que quer mudar.")
    rec = job_model.get_adapted_resume(resume_id)
    if not rec:
        raise HTTPException(status_code=404, detail="Esse currículo não existe mais.")
    job = job_model.get_job(rec["job_id"]) or {}
    s = get_settings()
    try:
        prov = gateway.get_provider(s)
    except AIError as e:
        raise HTTPException(status_code=400, detail=str(e))
    profile = payload.profile or rec["tailored_profile"]
    system, user = prompts.build_resume_chat_request(message, profile, job)
    try:
        raw = prov.chat(system, user, expect_json=True)
        data = gateway.AIProvider._extract_json(raw)
    except AIError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"A edição quebrou: {e}")
    reply = str(data.get("reply") or "Atualizei o currículo.").strip()
    new_profile = data.get("profile") if isinstance(data.get("profile"), dict) else profile
    db.record_event(resume_id, "chat")
    return {"reply": reply, "profile": new_profile}

@router.get("/history")
def get_history_endpoint():
    items = job_model.list_history(50)
    for it in items:
        try:
            it["pdf_filename"] = Path(it.get("pdf_path") or "").name or ""
        except Exception:
            it["pdf_filename"] = ""
    return {"history": items}

@router.get("/resumes/{res_id}")
def get_resume_detail(res_id: str):
    """Registro completo no shape que o Estúdio consome (reabrir do histórico)."""
    res = job_model.get_adapted_resume(res_id)
    if not res:
        raise HTTPException(status_code=404, detail="Esse registro não existe mais.")
    job_rec = job_model.get_job(res["job_id"]) or {"title": "", "company": ""}
    return {
        "job": {
            "id": job_rec.get("id"),
            "title": job_rec.get("title", ""),
            "company": job_rec.get("company", ""),
            "location": job_rec.get("location", ""),
            "url": job_rec.get("url", ""),
            "keywords": job_rec.get("keywords") or [],
            "requirements": job_rec.get("requirements") or [],
        },
        "adaptation": {
            "id": res["id"],
            "match_score": res["match_score"],
            "applied_keywords": [],
            "tailored_profile": res["tailored_profile"],
            "tex_code": res["tex_code"],
            "pdf_url": f"/api/resumes/{res['id']}/pdf",
            "pdf_filename": Path(res["pdf_path"]).name if res.get("pdf_path") else "",
            "ats": _ats_snapshot(res["tailored_profile"], job_rec),
        },
    }

class ResumeUpdatePayload(BaseModel):
    tex_code: str | None = None
    profile: dict | None = None

@router.put("/resumes/{res_id}")
def update_resume(res_id: str, payload: ResumeUpdatePayload):
    """Unica escrita do Estudio: persiste no MESMO registro e recompila o
    PDF dele no mesmo lote (sem preview orphan). tex_code vence sobre profile."""
    res = job_model.get_adapted_resume(res_id)
    if not res:
        raise HTTPException(status_code=404, detail="Esse registro não existe mais.")
    s = get_settings()
    tex = res["tex_code"]
    if payload.tex_code is not None:
        tex = payload.tex_code
    elif payload.profile is not None:
        job_rec = job_model.get_job(res["job_id"]) or {"title": "Application", "company": "Company"}
        tex = latex_engine.render_tex(
            s.default_template, payload.profile, job_rec,
            lang=s.default_lang, font=s.resume_font,
        )
    out_dir = (Path(res["pdf_path"]).parent if res["pdf_path"]
               else OUTPUT_DIR / "resumes" / res_id)
    prof = payload.profile if payload.profile is not None else (res.get("tailored_profile") or {})
    try:
        pdf_path = latex_engine.compile_pdf(
            tex, out_dir, candidate_name=(prof.get("personal") or {}).get("name", ""))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"O LaTeX não compilou: {e}")
    cols: dict = {"tex_code": tex, "pdf_path": str(pdf_path)}
    if payload.profile is not None:
        cols["tailored_json"] = payload.profile
    job_model.update_adapted_resume(res_id, **cols)
    job_rec = job_model.get_job(res["job_id"]) or {}
    return {
        "status": "saved",
        "tex": tex,
        "pdf_url": f"/api/resumes/{res_id}/pdf",
        "ats": _ats_snapshot(prof, job_rec),
    }

@router.delete("/resumes/{res_id}")
def delete_resume_endpoint(res_id: str):
    if not job_model.delete_adapted_resume(res_id):
        raise HTTPException(status_code=404, detail="Esse registro não existe mais.")
    return {"status": "deleted"}

@router.get("/resumes/{res_id}/pdf")
def get_resume_pdf(res_id: str, inline: bool = False):
    res = job_model.get_adapted_resume(res_id)
    if not res or not res.get("pdf_path"):
        raise HTTPException(status_code=404, detail="Esse registro não tem PDF salvo.")
    p = Path(res["pdf_path"])
    if not p.exists():
        raise HTTPException(status_code=404, detail="O PDF não está mais no disco. Recompile do Estúdio.")
    pdf_bytes = p.read_bytes()
    # Canonical download name; files already on disk keep their stored name.
    dl_name = p.name if p.name.lower().endswith(".pdf") else "CV.pdf"
    if dl_name.lower() in ("resume.pdf", "curriculo.pdf"):
        try:
            job_rec = job_model.get_job(res["job_id"]) or {}
            tailored = res.get("tailored_profile") or {}
            cand_name = (tailored.get("personal") or {}).get("name", "")
            dl_name = cv_filename(cand_name, job_rec.get("title", ""),
                                  job_rec.get("company", ""))
        except Exception:
            dl_name = "CV.pdf"
    disposition = content_disposition(dl_name)
    if inline:
        disposition = disposition.replace("attachment", "inline", 1)
    else:
        # inline=1 é a prévia; só o download conta como passo do funil.
        db.record_event(res_id, "pdf")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": disposition}
    )


def _event_time(raw: str) -> datetime | None:
    try:
        ts = datetime.fromisoformat(str(raw))
    except ValueError:
        return None
    return ts if ts.tzinfo else ts.replace(tzinfo=timezone.utc)


@router.get("/metrics")
def get_metrics(resume_id: str):
    """Funil local daquele currículo. Nada sai do computador."""
    rows = db.query("SELECT event, created_at FROM events WHERE resume_id=?", (resume_id,))
    counts = {name: 0 for name in ("captura", "adaptado", "chat", "pdf")}
    for row in rows:
        if row["event"] in counts:
            counts[row["event"]] += 1

    captures = [ts for ts in (_event_time(r["created_at"]) for r in rows
                              if r["event"] == "captura") if ts is not None]
    pdfs = [ts for ts in (_event_time(r["created_at"]) for r in rows
                          if r["event"] == "pdf") if ts is not None]
    deltas = []
    if captures:
        first = min(captures)
        deltas = [(ts - first).total_seconds() for ts in pdfs if ts >= first]
    median = round(statistics.median(deltas), 1) if deltas else None
    return {"resume_id": resume_id, "counts": counts, "median_seconds_to_pdf": median}
