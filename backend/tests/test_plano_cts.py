"""Casos de teste do plano de testes aplicado ao resuMe.

Alvo: commit eb6896e (24/11/2026). Os IDs CT-01 a CT-13 correspondem as
linhas da planilha Casos_Teste.xlsx e a matriz de rastreabilidade do relatorio.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

import pytest
from fastapi.testclient import TestClient

from app import db
from app.api import routes
from app.config import Settings
from app.main import app
from app.models import job as job_model
from app.models import profile as profile_model
from app.services.ai import gateway, vision
from app.services.latex import engine, filenames, validation

ROOT = Path(__file__).resolve().parents[2]
JOB_TEXTO = (
    "Senior Software Engineer\nAcme Tecnologia\nSao Paulo - Hybrid\n\n"
    "Responsibilities:\n- Design and maintain backend services in Python.\n"
    "Requirements:\n- Five years of experience.\n- Knowledge of Linux, Docker and Kafka.\n"
    "Benefits: flexible hours and health plan.\n"
)


@pytest.fixture(autouse=True)
def _banco_isolado():
    db.init_db()


def _settings(**sobrescreve):
    dados = dict(ai_provider="gemini", ai_api_key="", ai_model="gemini-2.0-flash")
    dados.update(sobrescreve)
    return Settings(**dados)


def _sem_chave(monkeypatch):
    monkeypatch.setattr(routes, "get_settings", lambda: _settings())


def _perfil(cliente, nome="Mateus Santos"):
    resp = cliente.post("/api/profile", json={
        "name": nome,
        "email": "mateus@example.com",
        "profile": {
            "personal": {"name": nome, "email": "mateus@example.com"},
            "summary": "Analista de seguranca com experiencia em Linux e redes.",
            "experience": [],
            "education": [],
            "skills": ["Linux", "Redes"],
        },
    })
    assert resp.status_code == 200


def _la_stub(monkeypatch):
    monkeypatch.setattr(
        routes.latex_engine, "generate",
        lambda *a, **k: {"tex": "x", "pdf_path": "none.pdf", "lang": "pt"},
    )


def test_ct01_onboarding_salva_e_le_perfil():
    cliente = TestClient(app)
    _perfil(cliente)
    dados = cliente.get("/api/profile").json()
    assert dados["has_profile"] is True
    assert dados["candidate"]["name"] == "Mateus Santos"


def test_ct02_limite_79_e_80_caracteres(monkeypatch):
    _sem_chave(monkeypatch)
    cliente = TestClient(app)
    _perfil(cliente)
    _la_stub(monkeypatch)

    curto = cliente.post("/api/adapt-text", json={"job_text": "a" * 79})
    assert curto.status_code == 400
    limiar = cliente.post("/api/adapt-text", json={"job_text": "a" * 80})
    assert limiar.status_code == 200


def test_ct03_extracao_heuristica_sem_chave():
    vaga = vision.heuristic_extract(
        "Analista de Seguranca\nAcme Tecnologia\nRequisitos:\n- Linux\n- Redes",
        "Vaga | Gupy", "http://x",
    )
    assert vaga["title"]
    assert vaga["company"]
    assert isinstance(vaga["requirements"], list)
    assert vaga["_fallback"] is True


def test_ct04_ia_fora_usa_fallback_heuristico(monkeypatch):
    _sem_chave(monkeypatch)
    cliente = TestClient(app)
    _perfil(cliente)
    _la_stub(monkeypatch)
    monkeypatch.setattr(
        gateway, "get_provider",
        lambda s: (_ for _ in ()).throw(gateway.AIError("provedor indisponivel")),
    )
    resp = cliente.post("/api/adapt-text", json={"job_text": JOB_TEXTO})
    assert resp.status_code == 200
    adaptacao = resp.json()["adaptation"]
    assert adaptacao["engine"] == "heuristic"
    assert adaptacao["honest_gaps"]


def test_ct05_honest_gaps_limitado_a_dez(monkeypatch):
    _sem_chave(monkeypatch)
    cliente = TestClient(app)
    _perfil(cliente)
    _la_stub(monkeypatch)
    monkeypatch.setattr(
        gateway, "get_provider",
        lambda s: (_ for _ in ()).throw(gateway.AIError("sem chave")),
    )
    estado = {
        "adapted_json": {
            "honest_gaps": [f"lacuna {i}" for i in range(12)],
            "applied_keywords": [],
            "skills": [],
        },
        "tailored": profile_model.EMPTY_PROFILE,
        "wanted": [],
        "missing": [],
        "refined": False,
        "match_score": 42,
    }
    monkeypatch.setattr(routes, "_heuristic_adapt", lambda *a, **k: estado)
    resp = cliente.post("/api/adapt-text", json={"job_text": JOB_TEXTO})
    assert resp.status_code == 200
    assert len(resp.json()["adaptation"]["honest_gaps"]) == 10


def test_ct06_gate_rejeita_pdf_com_header_invalido(tmp_path):
    pdf = tmp_path / "quebrado.pdf"
    pdf.write_bytes(b"NOTPDF" + b"x" * 3000)
    with pytest.raises(validation.ValidationError, match="valid PDF"):
        validation.validate_pdf(pdf, "tex", "Mateus")


@pytest.mark.xfail(
    strict=True,
    reason="RF-07 exige 'da' minusculo; a implementacao gera 'Da'",
)
def test_ct07_nome_canonico_conforme_rf07():
    obtido = filenames.cv_filename("Mateus Santos", "Seguranca da Informacao", "Acme")
    assert obtido == "CVMateus-Seguranca-da-Informacao.pdf"


def test_ct08_historico_limitado_a_50_adaptacoes():
    for i in range(51):
        job_id = db.new_id("job")
        db.execute(
            "INSERT INTO jobs (id, title, created_at) VALUES (?, ?, ?)",
            (job_id, f"vaga {i}", f"2026-11-01T{i:02d}:00:00"),
        )
        db.execute(
            "INSERT INTO adapted_resumes "
            "(id, job_id, candidate_id, tailored_json, created_at) "
            "VALUES (?, ?, ?, ?, ?)",
            (db.new_id("res"), job_id, db.new_id("cand"), "{}",
             f"2026-11-01T{i:02d}:00:00"),
        )
    assert len(job_model.list_history()) == 50


def test_ct09_chaves_ficam_separadas_por_provedor():
    cliente = TestClient(app)
    cliente.post("/api/settings", json={
        "ai_provider": "gemini", "ai_api_key": "gk-123", "provider_for_key": "gemini",
    })
    cliente.post("/api/settings", json={
        "ai_provider": "openai", "ai_api_key": "sk-456", "provider_for_key": "openai",
    })
    assert routes._resolve_key_for(_settings(ai_provider="gemini")) == "gk-123"
    assert routes._resolve_key_for(_settings(ai_provider="groq")) == ""
    titulares = set(cliente.get("/api/settings").json()["key_providers"])
    assert {"gemini", "openai"} <= titulares
    db.execute("DELETE FROM settings WHERE key LIKE 'api_key:%'")


def test_ct10_selecao_manual_bloqueia_texto_curto():
    origem = (ROOT / "extension" / "content.js").read_text(encoding="utf-8")
    assert "body.length < 80" in origem
    assert "texto selecionado" in origem


def test_ct11_artefatos_e2e_existem():
    assert (ROOT / "ui" / "e2e" / "sidepanel.spec.ts").exists()
    assert (ROOT / "ui" / "e2e" / "studio.spec.ts").exists()
    assert next((ROOT / "ui").glob("playwright.config.*")).exists()


def test_ct12_captura_tenta_duas_vezes_com_800ms():
    origem = (ROOT / "extension" / "content.js").read_text(encoding="utf-8")
    inicio = origem.index("async function postAdapt")
    fim = origem.index("async function finish")
    bloco = origem[inicio:fim]
    assert bloco.count("setTimeout(r, 800)") == 2


@pytest.mark.xfail(
    strict=True,
    reason="RNF-04 diz repetir so falha transitoria; codigo repete qualquer erro",
)
def test_ct13_erro_nao_transitorio_nao_deve_repetir(monkeypatch, tmp_path):
    chamadas = {"compilacoes": 0, "esperas": []}

    class Resultado:
        returncode = 1
        stdout = "! LaTeX Error: undefined control sequence"
        stderr = ""

    monkeypatch.setattr(engine, "find_compiler", lambda: ("pdflatex", "fake"))
    monkeypatch.setattr(engine, "hidden_process_kwargs", lambda: {})
    monkeypatch.setattr(
        engine.subprocess, "run",
        lambda *a, **k: (chamadas.__setitem__(
            "compilacoes", chamadas["compilacoes"] + 1), Resultado())[1],
    )
    monkeypatch.setattr(
        engine.time, "sleep",
        lambda s: chamadas["esperas"].append(s),
    )
    with pytest.raises(engine.LatexError):
        engine.compile_pdf(
            "\\documentclass{article}\\begin{document}x\\end{document}",
            tmp_path, "Mateus",
        )
    assert chamadas["compilacoes"] == 1
