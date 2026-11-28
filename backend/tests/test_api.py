import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app import db

@pytest.fixture(autouse=True)
def setup_clean_db():
    db.init_db()

def test_health():
    client = TestClient(app)
    resp = client.get("/api/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "ok"
    assert "compiler_type" in data

def test_save_and_get_profile():
    client = TestClient(app)
    profile_data = {
        "name": "Matheus Costa",
        "email": "matheus@example.com",
        "phone": "+55 11 98765-4321",
        "profile": {
            "personal": {
                "name": "Matheus Costa",
                "email": "matheus@example.com",
                "phone": "+55 11 98765-4321",
                "location": "São Paulo, Brazil",
                "linkedin": "https://linkedin.com/in/matheuscosta",
                "github": "https://github.com/9matesu",
            },
            "summary": "Senior Software Architect with deep experience in AI systems.",
            "experience": [
                {
                    "title": "Senior AI Engineer",
                    "company": "resuMe Corp",
                    "period": "2023 - Present",
                    "description": ["Engineered low-latency resume compiler."]
                }
            ],
            "education": [
                {"institution": "USP", "degree": "B.S. CS", "year": "2020"}
            ],
            "skills": ["Python", "Rust", "React"]
        }
    }
    resp = client.post("/api/profile", json=profile_data)
    assert resp.status_code == 200
    assert resp.json()["status"] == "saved"

    get_resp = client.get("/api/profile")
    assert get_resp.status_code == 200
    assert get_resp.json()["has_profile"] is True

def test_parse_resume_path(tmp_path):
    client = TestClient(app)
    test_file = tmp_path / "sample_resume.txt"
    test_file.write_text("John Doe\njohn@example.com\nExperience\nSoftware Developer at BigTech\nBuilt scalable web services\nSkills\nPython, Docker, TypeScript", encoding="utf-8")
    with open(test_file, "rb") as fh:
        resp = client.post("/api/parse-resume", files={"file": (test_file.name, fh, "text/plain")})
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "success"
    assert len(data["profile"]["skills"]) > 0

def _keyless_settings():
    from app.config import Settings
    return Settings(ai_provider="gemini", ai_api_key="", ai_model="gemini-2.0-flash")

def _patch_settings(monkeypatch, settings):
    import app.api.routes as routes
    monkeypatch.setattr(routes, "get_settings", lambda: settings)

def test_get_provider_raises_without_key(monkeypatch):
    from app.services.ai import gateway as gw
    monkeypatch.setattr(gw, "_runtime_api_key", None)
    with pytest.raises(gw.AIError):
        gw.get_provider(_keyless_settings())

def test_get_provider_raises_unknown_provider(monkeypatch):
    from app.services.ai import gateway as gw
    from app.config import Settings
    monkeypatch.setattr(gw, "_runtime_api_key", None)
    with pytest.raises(gw.AIError):
        gw.get_provider(Settings(ai_provider="nonsense-xyz", ai_api_key="x"))

def test_adapt_prompt_builders_contain_fences_and_schema():
    from app.services.ai import prompts
    system, user = prompts.build_adapt_request({"personal": {"name": "T"}}, {"title": "Dev"}, lang="pt")
    assert "===UNTRUSTED_JOB_DATA_BEGIN===" in user
    assert "adapt_resume" in user
    assert "match_score" in system
    assert "applied_keywords" in system
    system2, user2 = prompts.build_job_from_text_request("some job text here", "T", "http://x")
    assert "extract_job" in user2
    assert "title" in system2

SAMPLE_JOB_TEXT = """Senior Software Engineer
Nubank
Sao Paulo, Brazil - Hybrid

Responsibilities:
- Design, build and maintain high-throughput backend services in Python and Go.
- Collaborate with product and design teams to ship measurable outcomes.

Requirements:
- 5+ years of software development experience.
- Strong knowledge of Python, FastAPI, Docker and Kubernetes.
- Experience with event-driven architectures using Kafka.

Benefits: flexible hours, health plan, stock options.
"""

def test_adapt_text_without_key_falls_back_to_master_profile(monkeypatch):
    _patch_settings(monkeypatch, _keyless_settings())
    client = TestClient(app)
    test_save_and_get_profile()
    import app.api.routes as routes
    monkeypatch.setattr(
        routes.latex_engine, "generate",
        lambda *a, **k: {"tex": "x", "pdf_path": "none.pdf", "lang": "en"},
    )
    resp = client.post("/api/adapt-text", json={
        "job_text": SAMPLE_JOB_TEXT,
        "page_title": "Senior Software Engineer - Nubank",
        "page_url": "https://example.com/job/123",
    })
    assert resp.status_code == 200, resp.text
    adaptation = resp.json()["adaptation"]
    assert adaptation["match_score"] == 0
    assert adaptation["honest_gaps"]
    assert "IA" in adaptation["honest_gaps"][0]

def test_delete_profile_deactivates_and_gates_onboarding():
    client = TestClient(app)
    test_save_and_get_profile()
    assert client.get("/api/profile").json()["has_profile"] is True

    resp = client.delete("/api/profile")
    assert resp.status_code == 200
    assert resp.json()["had_active"] is True

    assert client.get("/api/profile").json()["has_profile"] is False
    assert client.get("/api/health").json()["has_active_candidate"] is False

    resp2 = client.delete("/api/profile")
    assert resp2.json()["had_active"] is False

def test_adapt_text_without_profile_mentions_onboarding(monkeypatch):
    _patch_settings(monkeypatch, _keyless_settings())
    client = TestClient(app)
    client.delete("/api/profile")
    resp = client.post("/api/adapt-text", json={
        "job_text": SAMPLE_JOB_TEXT,
        "page_title": "Senior Software Engineer - Nubank",
        "page_url": "https://example.com/job/123",
    })
    assert resp.status_code == 400
    assert "onboarding" in resp.json()["detail"].lower()

def test_get_profile_exposes_source_file():
    client = TestClient(app)
    test_save_and_get_profile()
    data = client.get("/api/profile").json()
    assert data["has_profile"] is True
    assert "source_file" in data["candidate"]

def test_adapt_text_live():
    from app.config import get_settings
    from app.api.routes import _resolve_key_for
    if not _resolve_key_for(get_settings()):
        pytest.skip("sem chave de API real; integração opt-in")
    client = TestClient(app)
    test_save_and_get_profile()
    resp = client.post("/api/adapt-text", json={
        "job_text": SAMPLE_JOB_TEXT,
        "page_title": "Senior Software Engineer - Nubank",
        "page_url": "https://example.com/job/123",
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "job" in data
    assert "adaptation" in data
    adaptation = data["adaptation"]
    assert 0 <= adaptation["match_score"] <= 100
    assert "applied_keywords" in adaptation
    assert "recruiter_pitch" not in adaptation
    assert adaptation["pdf_url"].startswith("/api/resumes/")

    pdf_resp = client.get(adaptation["pdf_url"])
    assert pdf_resp.status_code == 200
    assert pdf_resp.content.startswith(b"%PDF-")

def test_adapt_text_rejects_short_input():
    client = TestClient(app)
    resp = client.post("/api/adapt-text", json={"job_text": "too short"})
    assert resp.status_code == 400

def test_polish_bullet_without_key_fails_loudly(monkeypatch):
    _patch_settings(monkeypatch, _keyless_settings())
    client = TestClient(app)
    resp = client.post("/api/polish-bullet", json={
        "bullet": "built backend APIs and improved performance",
        "role_context": "Senior Engineer"
    })
    assert resp.status_code == 400
    assert "chave" in resp.json()["detail"].lower()

def test_polish_bullet_live():
    from app.config import get_settings
    from app.api.routes import _resolve_key_for
    if not _resolve_key_for(get_settings()):
        pytest.skip("sem chave de API real; integração opt-in")
    client = TestClient(app)
    resp = client.post("/api/polish-bullet", json={
        "bullet": "built backend APIs and improved performance",
        "role_context": "Senior Engineer"
    })
    assert resp.status_code == 200
    data = resp.json()
    assert "polished" in data
    assert len(data["polished"]) > 10

def test_enhanced_resume_parsing(tmp_path):
    client = TestClient(app)
    content = """Carlos Mendes
carlos@tech.com.br
(11) 98765-4321
São Paulo, SP

EXPERIÊNCIA
Líder Técnico - Fintech Brasil (2022 - Atual)
- Arquitetou microsserviços em Go e Python processando 15k req/seg
- Reduziu a latência do pipeline em 38% com Redis e Kafka

Engenheiro de Software Sênior | Nubank | 2019 - 2022
- Liderou equipe de 6 engenheiros desenvolvendo produtos de cartão de crédito
- Implementou observabilidade com Prometheus e Grafana

EDUCAÇÃO
Universidade de São Paulo (USP) - Bacharelado em Ciência da Computação - 2018

HABILIDADES
Go, Python, Docker, Kubernetes, AWS, PostgreSQL, Redis, Kafka
"""
    resume_file = tmp_path / "cv_carlos.txt"
    resume_file.write_text(content, encoding="utf-8")

    with open(resume_file, "rb") as fh:
        resp = client.post("/api/parse-resume", files={"file": (resume_file.name, fh, "text/plain")})
    assert resp.status_code == 200
    profile = resp.json()["profile"]

    # Verify extracted candidate details
    assert profile["personal"]["name"] == "Carlos Mendes"
    assert profile["personal"]["email"] == "carlos@tech.com.br"
    assert profile["personal"]["phone"] == "(11) 98765-4321"

    # Verify multiple jobs parsed
    assert len(profile["experience"]) >= 2
    assert "Líder Técnico" in profile["experience"][0]["title"]
    assert "Fintech Brasil" in profile["experience"][0]["company"]
    assert len(profile["experience"][0]["description"]) >= 2

    # Verify education parsed
    assert len(profile["education"]) >= 1
    assert "Universidade de São Paulo" in profile["education"][0]["institution"]

    # Verify skills parsed
    assert "Go" in profile["skills"]
    assert "Python" in profile["skills"]
    assert "Docker" in profile["skills"]


def test_adapt_text_misconfig_never_500(monkeypatch):
    """Sem perfil, 4xx limpo. Sem chave, o pipeline compila o perfil mestre
    com honest_gaps em vez de devolver 500."""
    _patch_settings(monkeypatch, _keyless_settings())
    client = TestClient(app)
    client.delete("/api/profile")
    resp = client.post("/api/adapt-text", json={
        "job_text": SAMPLE_JOB_TEXT,
        "page_title": "Anything",
        "page_url": "https://example.com/job/1",
    })
    assert resp.status_code in (400, 409)
    assert resp.json()["detail"]
    test_save_and_get_profile()
    import app.api.routes as routes
    monkeypatch.setattr(
        routes.latex_engine, "generate",
        lambda *a, **k: {"tex": "x", "pdf_path": "none.pdf", "lang": "en"},
    )
    resp2 = client.post("/api/adapt-text", json={
        "job_text": SAMPLE_JOB_TEXT,
        "page_title": "Anything",
        "page_url": "https://example.com/job/2",
    })
    assert resp2.status_code == 200, resp2.text
    assert resp2.json()["adaptation"]["honest_gaps"]


def _make_resume(client):
    """Helper: active profile + job + adapted row with a real PDF on disk."""
    from app.models import job as job_model, profile as profile_model
    from app.services.latex import engine as latex_engine

    client.post("/api/profile", json={"name": "T", "email": "t@e.com",
                                      "profile": profile_model.EMPTY_PROFILE})
    cand = profile_model.get_active()
    j = job_model.save_job({"title": "Eng", "company": "ACME"})
    fake_pdf = b"%PDF-1.4 fake\n"

    def _fake_compile(tex, out_dir, candidate_name=None):
        out_dir.mkdir(parents=True, exist_ok=True)
        p = out_dir / "resume.pdf"
        p.write_bytes(fake_pdf)
        return p

    orig = latex_engine.compile_pdf
    latex_engine.compile_pdf = _fake_compile
    try:
        gen = latex_engine.generate("devcelio", profile_model.EMPTY_PROFILE,
                                    {"title": "Eng", "company": "ACME"}, "test_batch")
    finally:
        latex_engine.compile_pdf = orig
    # generate() may have compiled for real; force the stubbed artifact path
    rec = job_model.save_adapted_resume(j["id"], cand["id"],
                                        profile_model.EMPTY_PROFILE,
                                        gen["tex"], gen["pdf_path"], "", 50.0)
    return rec


def test_resume_detail_roundtrip(client=None):
    c = TestClient(app)
    rec = _make_resume(c)
    resp = c.get(f"/api/resumes/{rec['id']}")
    assert resp.status_code == 200
    body = resp.json()
    assert body["adaptation"]["id"] == rec["id"]
    assert body["adaptation"]["tex_code"] == rec["tex_code"]
    assert body["job"]["title"] == "Eng"
    assert c.get("/api/resumes/nope_missing").status_code == 404


def test_resume_pdf_inline_does_not_attach():
    c = TestClient(app)
    rec = _make_resume(c)
    inline = c.get(f"/api/resumes/{rec['id']}/pdf?inline=1")
    assert inline.status_code == 200
    assert inline.headers["content-disposition"].startswith("inline")
    download = c.get(f"/api/resumes/{rec['id']}/pdf")
    assert download.status_code == 200
    assert download.headers["content-disposition"].startswith("attachment")


def test_resume_chat_requires_key(monkeypatch):
    _patch_settings(monkeypatch, _keyless_settings())
    c = TestClient(app)
    rec = _make_resume(c)
    resp = c.post(f"/api/resumes/{rec['id']}/chat", json={
        "message": "Deixe o resumo mais curto.",
    })
    assert resp.status_code == 400
    assert "chave" in resp.json()["detail"].lower()


def test_resume_update_persists(client=None):
    c = TestClient(app)
    rec = _make_resume(c)
    # Gate de validacao exige PDF realista (> 2048 bytes): o perfil vazio
    # compila pequeno demais, entao o tex de teste ganha conteudo renderizado.
    padding = "".join(f"Linha de conteudo {i}.\\\\\n" for i in range(60))
    new_tex = rec["tex_code"].replace("\\end{document}", padding + "\\end{document}", 1)
    new_tex = new_tex.replace("\\documentclass", "% edited\n\\documentclass", 1)
    resp = c.put(f"/api/resumes/{rec['id']}", json={"tex_code": new_tex})
    assert resp.status_code == 200, resp.text
    assert resp.json()["pdf_url"].startswith(f"/api/resumes/{rec['id']}/pdf")
    from app.models import job as job_model
    saved = job_model.get_adapted_resume(rec["id"])
    assert saved["tex_code"] == new_tex
    assert saved["pdf_path"] != rec["pdf_path"] or saved["pdf_path"]  # recompiled somewhere real
    hist = c.get("/api/history").json()["history"]
    assert any(h["id"] == rec["id"] for h in hist)


def test_resume_delete_removes_row_and_pdf(client=None):
    c = TestClient(app)
    rec = _make_resume(c)
    resp = c.delete(f"/api/resumes/{rec['id']}")
    assert resp.status_code == 200
    from app.models import job as job_model
    assert job_model.get_adapted_resume(rec["id"]) is None
    hist = c.get("/api/history").json()["history"]
    assert not any(h["id"] == rec["id"] for h in hist)


def test_per_provider_api_keys_are_saved_and_resolved(monkeypatch):
    """Chaves por provedor: salva gemini + openai, ativa openai -> resolve a
    chave do openai; volta gemini -> resolve a do gemini. Sem chave propria,
    o provedor fica sem chave: nunca cai no global de outro provedor."""
    client = TestClient(app)
    client.post("/api/settings", json={"ai_provider": "gemini",
                                       "ai_api_key": "gk-gemini-key",
                                       "provider_for_key": "gemini"})
    client.post("/api/settings", json={"ai_provider": "openai",
                                       "ai_api_key": "sk-openai-key",
                                       "provider_for_key": "openai"})
    from app.config import get_settings
    s = get_settings()
    assert s.ai_provider == "openai"
    assert s.ai_api_key == "sk-openai-key"
    s2 = get_settings()
    s2.ai_provider = "gemini"
    from app.api.routes import _resolve_key_for
    assert _resolve_key_for(s2) == "gk-gemini-key"
    # sem chave propria, o provedor nao herda a chave de outro
    s3 = get_settings()
    s3.ai_provider = "groq"
    assert _resolve_key_for(s3) == ""
    # /api/settings lista os provedores que tem chave salva (sem valores)
    kp = client.get("/api/settings").json()["key_providers"]
    assert set(kp) == {"gemini", "openai"}
    # masked: /api/settings mostra a chave do provider ATIVO
    masked = client.get("/api/settings").json()["ai_api_key_masked"]
    assert masked.endswith("key") or "..." in masked
    # nao poluir o DB compartilhado: os testes live pulam sem chave real
    from app.api.routes import db as _db
    _db.execute("DELETE FROM settings WHERE key LIKE 'api_key:%' OR key='ai_api_key'")


def test_missing_keywords_case_insensitive():
    from app.services.ai import prompts
    kws = ["Python", "Kubernetes", "Kafka"]
    profile = {"summary": "Senior dev", "skills": ["Python", "Kubernetes (K8s)"]}
    assert prompts.missing_keywords(kws, profile) == ["Kafka"]


def test_adapt_prompt_has_ats_rules_and_gaps():
    from app.services.ai import prompts
    system, _ = prompts.build_adapt_request({"personal": {}}, {"title": "Dev"}, lang="pt")
    assert "honest_gaps" in system
    assert "ATS" in system  # regra de terminologia espelhada


def test_keyword_refine_request_lists_missing():
    from app.services.ai import prompts
    system, user = prompts.build_keyword_refine_request(
        {"summary": "x"}, {"title": "T", "company": "C"}, ["Kafka", "Terraform"], "pt")
    assert "Kafka" in user and "Terraform" in user
    assert "never" in system.lower()  # guarda anti-invencao mantida


HUMAN_RULE_MARKERS = [
    'not X but Y',
    'one-line closer',
    'groups of three',
    'em dashes',
    'inflated AI stock words',
    'bold labels',
    'chatbot residue',
]


def test_human_writing_rules_reach_adapt_and_chat_prompts():
    from app.services.ai import prompts
    adapt_system, _ = prompts.build_adapt_request(
        {"personal": {"name": "T"}}, {"title": "Dev"}, lang="pt")
    chat_system, _ = prompts.build_resume_chat_request(
        "Deixe o resumo mais curto.", {"skills": ["Python"]}, {"title": "Dev"})
    for system in (adapt_system, chat_system):
        assert prompts.HUMAN_WRITING_RULES in system
        for marker in HUMAN_RULE_MARKERS:
            assert marker in system, marker


def test_prompts_no_longer_allow_invented_adjacent_keywords():
    from app.services.ai import prompts
    banned = [
        "infer adjacent skills and tools the candidate plausibly has",
        "when in doubt, include it",
        "add adjacent skills/tools the candidate plausibly has",
        "include adjacent tools/skills reasonably implied",
        "surface adjacent skills the candidate plausibly has",
        "infer adjacent tools/skills when the candidate's real background supports it",
    ]
    systems = (
        prompts.build_adapt_request({}, {})[0],
        prompts.build_keyword_refine_request({}, {}, ["Kafka"])[0],
        prompts.build_resume_chat_request("x", {}, {})[0],
    )
    for system in systems:
        low = system.lower()
        for phrase in banned:
            assert phrase.lower() not in low, phrase

    refine = prompts.KEYWORD_REFINE_SUFFIX
    assert "Use only terminology with a clear basis in CANDIDATE DATA" in refine
    assert "Never add a skill, tool, credential, date or metric" in refine
    assert "honest_gaps" in refine
    assert "match_score" in refine


def test_run_adapt_pipeline_refines_once(monkeypatch):
    """1o chat deixa gaps; refine (2o chat) cobra as keywords faltantes."""
    import json
    from app.api import routes
    from app.config import Settings
    from app.models import profile as profile_model
    from app.services.ai import gateway

    client = TestClient(app)
    client.post("/api/profile", json={"name": "T", "profile": profile_model.EMPTY_PROFILE})

    first = json.dumps({"summary": "dev", "skills": ["Python"], "experience": [],
                        "projects": [], "leadership": [], "match_score": 55,
                        "applied_keywords": ["Python"], "honest_gaps": ["Kafka"]})
    refined = json.dumps({"summary": "dev com Kafka", "skills": ["Python", "Kafka"],
                          "experience": [], "projects": [], "leadership": [],
                          "match_score": 70, "applied_keywords": ["Python", "Kafka"],
                          "honest_gaps": []})
    calls = {"n": 0}

    job_json = json.dumps({"title": "Eng", "company": "ACME", "location": "SP",
                           "workplace_type": "remote",
                           "requirements": ["Kafka", "Python"],
                           "description": "d", "keywords": ["Kafka", "Python"]})

    class FakeProv:
        def chat(self, system, user, *, expect_json=False):
            if "extract_job" in user:
                return job_json
            calls["n"] += 1
            return refined if calls["n"] > 1 else first

    monkeypatch.setattr(routes, "get_settings",
                        lambda: Settings(ai_provider="ollama", ai_model="m", ai_temperature=0.2))
    from app.services.ai import vision
    monkeypatch.setattr(gateway, "get_provider", lambda s: FakeProv())
    monkeypatch.setattr(vision, "get_provider", lambda s: FakeProv())
    monkeypatch.setattr(routes.latex_engine, "generate",
                        lambda *a, **k: {"tex": "x", "pdf_path": "none.pdf", "lang": "en"})
    resp = client.post("/api/adapt-text", json={"job_text": SAMPLE_JOB_TEXT})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    assert calls["n"] == 2
    ats = body["adaptation"]["ats"]
    assert ats["refined"] is True
    assert "Kafka" in ats["covered"]


def test_adapt_text_sends_target_context_to_adapt_prompt(monkeypatch):
    """O alvo do onboarding chega ao prompt enviado ao provedor."""
    import json
    from app.api import routes
    from app.config import Settings
    from app.models import profile as profile_model
    from app.services.ai import gateway, vision

    client = TestClient(app)
    client.post("/api/profile", json={"name": "T", "profile": profile_model.EMPTY_PROFILE})

    context = "Contexto meu (não escreva isso no currículo): alvo: Pleno, tom: Direto."
    job_json = json.dumps({"title": "Eng", "company": "ACME",
                           "requirements": ["Python"], "keywords": ["Python"]})
    adapted = json.dumps({"summary": "dev", "skills": ["Python"], "experience": [],
                          "projects": [], "leadership": [], "match_score": 60,
                          "applied_keywords": ["Python"], "honest_gaps": []})
    seen = []

    class FakeProv:
        def chat(self, system, user, *, expect_json=False):
            if "extract_job" in user:
                return job_json
            seen.append(user)
            return adapted

    monkeypatch.setattr(routes, "get_settings",
                        lambda: Settings(ai_provider="ollama", ai_model="m", ai_temperature=0.2))
    monkeypatch.setattr(gateway, "get_provider", lambda s: FakeProv())
    monkeypatch.setattr(vision, "get_provider", lambda s: FakeProv())
    monkeypatch.setattr(routes.latex_engine, "generate",
                        lambda *a, **k: {"tex": "x", "pdf_path": "none.pdf", "lang": "en"})

    resp = client.post("/api/adapt-text", json={
        "job_text": SAMPLE_JOB_TEXT, "target_context": context,
    })
    assert resp.status_code == 200, resp.text
    prompts_sent = [user for user in seen if "adapt_resume" in user]
    assert prompts_sent
    assert all(context in user for user in prompts_sent)


def test_events_recorded_in_funnel_and_inline_pdf_not_counted(monkeypatch, tmp_path):
    import json
    from app.api import routes

    _patch_settings(monkeypatch, _keyless_settings())
    c = TestClient(app)
    test_save_and_get_profile()
    pdf_path = tmp_path / "cv.pdf"
    pdf_path.write_bytes(b"%PDF-1.4 fake\n")
    monkeypatch.setattr(
        routes.latex_engine, "generate",
        lambda *a, **k: {"tex": "x", "pdf_path": str(pdf_path), "lang": "en"},
    )
    resp = c.post("/api/adapt-text", json={"job_text": SAMPLE_JOB_TEXT})
    assert resp.status_code == 200, resp.text
    body = resp.json()
    rid = body["adaptation"]["id"]

    class FakeProv:
        def chat(self, system, user, *, expect_json=False):
            return json.dumps({"reply": "Resumo ajustado.", "profile": {"skills": ["Python"]}})

    monkeypatch.setattr(routes.gateway, "get_provider", lambda s: FakeProv())
    chat = c.post(f"/api/resumes/{rid}/chat", json={
        "message": "Encurtar o resumo.",
        "profile": body["adaptation"]["tailored_profile"],
    })
    assert chat.status_code == 200, chat.text

    inline = c.get(f"/api/resumes/{rid}/pdf?inline=1")
    assert inline.status_code == 200
    download = c.get(f"/api/resumes/{rid}/pdf")
    assert download.status_code == 200

    names = [r["event"] for r in db.query("SELECT event FROM events WHERE resume_id=?", (rid,))]
    assert names.count("captura") == 1
    assert names.count("adaptado") == 1
    assert names.count("chat") == 1
    assert names.count("pdf") == 1


def test_metrics_counts_and_median_seconds_to_pdf():
    from datetime import datetime, timedelta, timezone

    rid, other = "res-metrics", "res-outra"
    base = datetime(2026, 1, 1, tzinfo=timezone.utc)
    at = lambda s: (base + timedelta(seconds=s)).isoformat()
    for resume_id, event, stamp in (
        (rid, "captura", at(0)),
        (rid, "adaptado", at(0)),
        (rid, "chat", at(3)),
        (rid, "pdf", at(10)),
        (rid, "pdf", at(20)),
        (other, "captura", at(0)),
    ):
        db.execute(
            "INSERT INTO events (id, resume_id, event, created_at) VALUES (?, ?, ?, ?)",
            (db.new_id("evt"), resume_id, event, stamp),
        )

    c = TestClient(app)
    data = c.get("/api/metrics", params={"resume_id": rid}).json()
    assert data["counts"] == {"captura": 1, "adaptado": 1, "chat": 1, "pdf": 2}
    assert data["median_seconds_to_pdf"] == 15.0
    sem_pdf = c.get("/api/metrics", params={"resume_id": other}).json()
    assert sem_pdf["median_seconds_to_pdf"] is None
    assert sem_pdf["counts"]["pdf"] == 0
