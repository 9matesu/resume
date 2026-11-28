import { useEffect, useRef, useState } from 'react';
import {
  Camera,
  Loader2,
  Download,
  Maximize2,
} from 'lucide-react';
import {
  fetchHealth,
  fetchMasterProfile,
  adaptGrilled,
  saveResumeEdit,
  type GrillQuestion,
} from './services/api';
import type { AppHealth, CandidateProfile, AdaptedResult } from './services/api';
import {
  startCaptureSelection,
  cancelCaptureSelection,
  onCaptureResult,
  saveStudioPayload,
  ensureBackend,
  isExtension,
  detachStudio,
} from './chrome';
import { cvFilename } from './cvFilename';
import { OnboardingWizard } from './components/onboarding/OnboardingWizard';
import { ApplicationHistory } from './components/history/ApplicationHistory';
import { SettingsPanel } from './components/settings/SettingsPanel';
import { ActionButton, Stage, Skeleton } from './components/ActionButton';
import { ToastStack, useToasts } from './components/Toast';

type View = 'capture' | 'history' | 'settings';

/** Mensagens do Chrome quando o native host não está registrado. */
const HOST_MISSING = /native messaging host|host de mensageria|not (be )?found|não (foi )?(encontrad|registrad)|not registered/i;
const isHostMissing = (error: string | null) => !!error && HOST_MISSING.test(error);

const NAV: Array<{ id: View; label: string }> = [
  { id: 'capture', label: 'Captura' },
  { id: 'history', label: 'Arquivo' },
  { id: 'settings', label: 'Ajustes' },
];

export function SidePanelApp() {
  const [health, setHealth] = useState<AppHealth | null>(null);
  const [masterProfile, setMasterProfile] = useState<CandidateProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [view, setView] = useState<View>('capture');
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<AdaptedResult | null>(null);
  const [starting, setStarting] = useState(false);
  const [backendError, setBackendError] = useState<string | null>(null);
  const autoEnsured = useRef(false);
  const downloadRef = useRef<HTMLAnchorElement>(null);
  const [stage, setStage] = useState<string | null>(null);
  const [showAiSetup, setShowAiSetup] = useState(false);
  const { items: toasts, push: toast, dismiss } = useToasts();

  // Grilling: perguntas sim/não depois da captura. Cada "sim" vira competência
  // confirmada e readapta o currículo.
  const [grill, setGrill] = useState<{
    id: string;
    questions: GrillQuestion[];
    answers: Record<string, boolean>;
  } | null>(null);
  const [grilling, setGrilling] = useState(false);
  const grilledFor = useRef<string | null>(null);

  const localGrill = (r: AdaptedResult): GrillQuestion[] => {
    const missing = (r.adaptation.ats?.missing || []).filter(Boolean) as string[];
    const pool = missing.length
      ? missing
      : ((r.job.keywords || r.job.requirements || []).filter(Boolean) as string[]);
    const seen: Record<string, boolean> = {};
    const out: GrillQuestion[] = [];
    for (const raw of pool) {
      const kw = String(raw).trim();
      if (!kw || seen[kw.toLowerCase()]) continue;
      seen[kw.toLowerCase()] = true;
      const short = kw.length > 42 ? kw.slice(0, 42).trim() + '…' : kw;
      out.push({
        id: 'q' + out.length,
        keyword: kw,
        text: 'Você tem experiência com ' + short + '?',
      });
      if (out.length >= 3) break;
    }
    return out;
  };

  const maybeGrill = (r: AdaptedResult) => {
    if (grilledFor.current === r.adaptation.id) return;
    const questions = localGrill(r);
    if (!questions.length) return;
    grilledFor.current = r.adaptation.id;
    setGrill({ id: r.adaptation.id, questions, answers: {} });
  };

  const submitGrill = async () => {
    if (!result || !grill) return;
    const confirmed = grill.questions
      .filter((q) => grill.answers[q.id])
      .map((q) => q.keyword)
      .filter(Boolean);
    if (!confirmed.length) {
      setGrill(null);
      toast('Nenhuma competência confirmada.', 'info');
      return;
    }
    setGrilling(true);
    try {
      let next: AdaptedResult;
      try {
        next = await adaptGrilled(result.job, confirmed);
      } catch {
        // Motor antigo: aplica as skills confirmadas no perfil e recompila.
        const p = JSON.parse(JSON.stringify(result.adaptation.tailored_profile)) as CandidateProfile;
        const have = (p.skills || []).map((s) => String(s).toLowerCase());
        for (const k of confirmed) {
          if (!have.includes(k.toLowerCase())) p.skills = [...(p.skills || []), k];
        }
        const res = await saveResumeEdit(result.adaptation.id, { profile: p });
        next = {
          ...result,
          adaptation: {
            ...result.adaptation,
            tailored_profile: p,
            tex_code: res.tex,
            pdf_url: res.pdf_url,
          },
        };
      }
      grilledFor.current = next.adaptation.id;
      setGrill(null);
      setResult(next);
      toast('Currículo readaptado.', 'ok');
    } catch (err: unknown) {
      const message = err instanceof Error ? err.message : 'Não consegui readaptar.';
      toast(message, 'error');
    } finally {
      setGrilling(false);
    }
  };

  const applyHealth = async (h: AppHealth) => {
    setBackendError(null);
    setHealth(h);
    if (h.has_active_candidate) {
      const p = await fetchMasterProfile();
      setMasterProfile(p.profile);
    } else {
      setMasterProfile(null);
    }
  };

  const pollHealth = async (ms: number): Promise<boolean> => {
    const deadline = Date.now() + ms;
    while (Date.now() < deadline) {
      try {
        await applyHealth(await fetchHealth());
        return true;
      } catch {
        await new Promise((r) => setTimeout(r, 500));
      }
    }
    return false;
  };

  const startBackend = async () => {
    setStarting(true);
    const res = await ensureBackend();
    const ok = await pollHealth(12000);
    if (ok) {
      setBackendError(null);
    } else {
      const message = res.error || 'O motor não respondeu.';
      setBackendError(message);
      console.warn('Backend não respondeu:', message);
    }
    setStarting(false);
    return ok;
  };

  const init = async (): Promise<boolean> => {
    try {
      await applyHealth(await fetchHealth());
      return true;
    } catch {
      setHealth(null);
      return false;
    } finally {
      setLoading(false);
    }
  };

  const consumePendingCapture = async () => {
    if (!isExtension) return;
    try {
      const stored = await chrome.storage.local.get('resume_capture_result');
      const pending = stored?.resume_capture_result as
        | { ok?: boolean; result?: unknown; error?: string; cancelled?: boolean }
        | undefined;
      if (!pending) return;
      await chrome.storage.local.remove('resume_capture_result');
      setBusy(false);
      setStage(null);
      if (pending.ok) {
        const data = pending.result as AdaptedResult;
        setResult(data);
        toast('Currículo pronto.', 'ok');
        void maybeGrill(data);
      } else if (!pending.cancelled) {
        toast(String(pending.error || 'Falha na captura'), 'error');
      }
    } catch {
      // Se o storage estiver indisponível, o fluxo ao vivo continua funcionando.
    }
  };

  useEffect(() => {
    if (health?.has_api_key) setShowAiSetup(false);
  }, [health?.has_api_key]);

  useEffect(() => {
    init().then((ok) => {
      if (!ok && isExtension && !autoEnsured.current) {
        autoEnsured.current = true;
        void startBackend();
      }
      void consumePendingCapture();
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    const t = setInterval(() => {
      if (!busy && !starting) init();
    }, 5000);
    return () => clearInterval(t);
  }, [busy, starting]);

  const clearPendingCapture = () => {
    if (!isExtension) return;
    try {
      void chrome.storage.local.remove('resume_capture_result');
    } catch {}
  };

  useEffect(
    () =>
      onCaptureResult(
        (r) => {
          clearPendingCapture();
          const data = r as AdaptedResult;
          setResult(data);
          setBusy(false);
          setStage(null);
          toast('Currículo pronto.', 'ok');
          void maybeGrill(data);
        },
        (m) => {
          clearPendingCapture();
          toast(m, 'error');
          setBusy(false);
          setStage(null);
        },
        () => {
          clearPendingCapture();
          setBusy(false);
          setStage(null);
        }
      ),
    []
  );

  // Esc no sidepanel cancela a captura ativa na aba
  useEffect(() => {
    if (!busy) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        e.preventDefault();
        void cancelCaptureSelection();
        setBusy(false);
        setStage(null);
      }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [busy]);

  const handleDomCapture = async (force = false) => {
    if (!force && health && !health.has_api_key) {
      setBusy(false);
      setStage(null);
      setShowAiSetup(true);
      setView('capture');
      return;
    }
    setShowAiSetup(false);
    setBusy(true);
    setResult(null);
    setStage('select');
    try {
      await startCaptureSelection();
      setStage('select');
    } catch (e: any) {
      toast(e.message || 'A captura não iniciou.', 'error');
      setBusy(false);
      setStage(null);
    }
  };

  const STAGE_TEXT: Record<string, { label: string; detail: string }> = {
    read: { label: 'Lendo a vaga', detail: 'Já volto' },
    adapt: { label: 'Ajustando seu currículo', detail: `Com ${health?.ai_model || health?.ai_provider || 'a sua IA'}` },
    select: { label: 'Clique no painel da vaga', detail: 'Esc cancela' },
  };

  const openStudio = async () => {
    if (!result) return;
    await saveStudioPayload(result);
    detachStudio();
    toast('Workspace aberto.', 'ok');
  };

  const handleDownload = () => {
    downloadRef.current?.click();
  };

  if (loading) {
    return (
      <div className="h-full flex items-center justify-center gap-3 text-xs uppercase tracking-wider">
        <Loader2 className="w-5 h-5 animate-spin" />
        Iniciando…
      </div>
    );
  }

  if (!health) {
    if (starting) {
      return (
        <div className="h-full flex flex-col items-center justify-center gap-3 text-xs uppercase tracking-wider">
          <Loader2 className="w-6 h-6 animate-spin" />
          Iniciando…
        </div>
      );
    }
    return (
      <div className="h-full flex flex-col items-center justify-center p-6 text-center gap-4">
        <p className="text-sm font-bold">resuMe não está respondendo.</p>
        <p className="text-xs text-muted-strong leading-relaxed" data-testid="backend-next-step">
          {isHostMissing(backendError) ? (
            <>
              O resuMe não encontrou o host neste navegador. No PowerShell, rode{" "}
              <span className="rounded border border-line bg-wash px-1 py-0.5 break-all">
                powershell -ExecutionPolicy Bypass -File .\native-host\install-host.ps1
              </span>{" "}
              e reinicie o navegador.
            </>
          ) : (
            <>Não consegui iniciar o motor do resuMe. Use o botão abaixo para tentar de novo.</>
          )}
        </p>
        {backendError && (
          <p className="text-2xs text-danger break-words" data-testid="backend-error">
            {backendError}
          </p>
        )}
        <ActionButton
          label="Tentar novamente"
          variant="solid"
          testId="retry-backend"
          onClick={() => (isExtension ? void startBackend() : void init())}
        />
      </div>
    );
  }

  if (!health.has_active_candidate || !masterProfile) {
    return (
      <div className="h-full flex flex-col bg-white">
        <OnboardingWizard health={health} onComplete={init} />
      </div>
    );
  }

  return (
    <div className="h-full flex flex-col bg-white text-black select-none">
      {/* Nav */}
      <nav className="hairline-b grid grid-cols-3 text-11 uppercase font-bold shrink-0 divide-x divide-black">
        {NAV.map((n) => (
          <button
            key={n.id}
            onClick={() => setView(n.id)}
            className={`py-2.5 cursor-pointer transition-colors ${
              view === n.id ? 'bg-black text-white' : 'bg-white hover:bg-wash'
            }`}
          >
            {n.label}
          </button>
        ))}
      </nav>

      {/* Body */}
      <main className="flex-1 overflow-y-auto p-5">
        {view === 'capture' && (
          <div className="flex min-h-full flex-col">
            {showAiSetup ? (
              <div className="flex flex-1 items-center justify-center p-5">
                <div className="w-full max-w-sm rounded-xl border border-line bg-white p-5 shadow-mac">
                  <h2 className="font-editorial text-2xl leading-tight">Configure a IA</h2>
                  <p className="mt-1 text-2xs leading-relaxed text-muted">
                    Escolha um provedor e uma chave. Sem isso, o resuMe compila o perfil como está.
                  </p>
                  <ol className="mt-3 list-decimal space-y-1 pl-5 text-2xs text-muted-strong">
                    <li>Abra Ajustes.</li>
                    <li>Escolha o provedor e o modelo.</li>
                    <li>Cole a chave de API e teste.</li>
                    <li>Volte para Capturar.</li>
                  </ol>
                  <div className="mt-4 flex flex-col gap-2">
                    <button
                      type="button"
                      onClick={() => {
                        setShowAiSetup(false);
                        setView('settings');
                      }}
                      className="brutal-btn-yellow w-full py-2 text-xs"
                    >
                      Abrir ajustes
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        setShowAiSetup(false);
                        void handleDomCapture(true);
                      }}
                      className="brutal-btn w-full py-2 text-2xs"
                    >
                      Capturar sem IA
                    </button>
                  </div>
                </div>
              </div>
            ) : !result ? (
              <div className="flex flex-1 flex-col items-center justify-center gap-5 py-10 text-center">
                <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-brand text-black shadow-mac">
                  <Camera className="h-6 w-6" />
                </div>
                <div className="space-y-1">
                  <h2 className="font-editorial text-3xl leading-none">Capturar vaga</h2>
                  <p className="max-w-xs text-2xs leading-relaxed text-muted">
                    Leio a vaga na página e devolvo o currículo ajustado.
                    Você baixa o PDF.
                  </p>
                </div>
                <button
                  type="button"
                  onClick={() => void handleDomCapture()}
                  disabled={busy}
                  data-testid="auto-capture"
                  className="w-full max-w-xs bg-brand border border-line-strong rounded-xl p-4 flex items-center justify-center gap-2 active:translate-x-0.5 active:translate-y-0.5 transition-transform cursor-pointer disabled:opacity-60"
                >
                  {busy ? <Loader2 className="spin h-5 w-5" /> : <Camera className="h-5 w-5" />}
                  <span className="font-editorial text-xl leading-none">Capturar vaga</span>
                </button>
                <p className="text-2xs text-subtle">Alt+Shift+A também captura a aba ativa.</p>
              </div>
            ) : null}

            {stage && !result && !showAiSetup && STAGE_TEXT[stage] && (
              <Stage label={STAGE_TEXT[stage].label} detail={STAGE_TEXT[stage].detail} />
            )}

            {busy && !result && !stage && !showAiSetup && <Skeleton rows={2} />}

            {result && !showAiSetup && (
              <div className="space-y-3">
                {grill && grill.id === result.adaptation.id && (
                  <div className="brutal-card p-4 space-y-2">
                    <div className="flex items-center justify-between gap-2">
                      <h3 className="font-editorial text-base leading-tight">Você sabe?</h3>
                      <button
                        type="button"
                        onClick={() => setGrill(null)}
                        className="text-2xs text-muted underline underline-offset-4 hover:text-black"
                      >
                        pular
                      </button>
                    </div>
                    <p className="text-2xs text-muted">Marque o que você já fez.</p>
                    <div className="space-y-1.5">
                      {grill.questions.map((q) => {
                        const answer = grill.answers[q.id];
                        return (
                          <div
                            key={q.id}
                            className="flex items-center justify-between gap-2 rounded-lg border border-line px-3 py-1.5"
                          >
                            <span className="text-2xs leading-snug text-ink">{q.text}</span>
                            <div className="flex shrink-0 gap-1">
                              <button
                                type="button"
                                onClick={() =>
                                  setGrill((g) =>
                                    g ? { ...g, answers: { ...g.answers, [q.id]: true } } : g,
                                  )
                                }
                                className={`rounded border px-2 py-0.5 text-2xs ${
                                  answer === true
                                    ? 'border-black bg-black text-white'
                                    : 'border-line bg-white text-muted hover:text-black'
                                }`}
                              >
                                sim
                              </button>
                              <button
                                type="button"
                                onClick={() =>
                                  setGrill((g) =>
                                    g ? { ...g, answers: { ...g.answers, [q.id]: false } } : g,
                                  )
                                }
                                className={`rounded border px-2 py-0.5 text-2xs ${
                                  answer === false
                                    ? 'border-black bg-black text-white'
                                    : 'border-line bg-white text-muted hover:text-black'
                                }`}
                              >
                                não
                              </button>
                            </div>
                          </div>
                        );
                      })}
                    </div>
                    <button
                      type="button"
                      onClick={() => void submitGrill()}
                      disabled={grilling}
                      className="brutal-btn-yellow w-full py-1.5 text-2xs disabled:opacity-60"
                    >
                      {grilling ? 'readaptando…' : 'readaptar'}
                    </button>
                  </div>
                )}

                <div className="capture-in brutal-card p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <h2 className="font-editorial text-lg normal-case leading-tight">{result.job.title}</h2>
                    <p className="text-11 text-muted-strong mt-0.5">
                      {result.job.company}
                      {result.job.location ? ` · ${result.job.location}` : ''}
                    </p>
                  </div>
                  {result.adaptation.match_score != null && result.adaptation.match_score > 0 && (
                    <span className="brutal-tag brutal-tag-yellow shrink-0">
                      {result.adaptation.match_score.toFixed(0)}%
                    </span>
                  )}
                </div>

                {result.adaptation.ats && (
                  <p className="text-2xs text-muted">
                    ATS {result.adaptation.ats.coverage.toFixed(0)}%
                    {result.adaptation.ats.missing.length > 0 &&
                      ` · faltou: ${result.adaptation.ats.missing.slice(0, 4).join(', ')}`}
                  </p>
                )}

                {result.adaptation.engine === 'heuristic' && (
                  <p className="text-2xs leading-relaxed text-danger">
                    Sem IA nesta captura. Configure a IA em Ajustes.
                  </p>
                )}

                <div className="grid grid-cols-2 gap-2">
                  <button
                    data-testid="download-pdf"
                    onClick={handleDownload}
                    className="brutal-btn-yellow flex items-center justify-center gap-1.5 px-2 py-2 text-11"
                  >
                    <Download className="w-3.5 h-3.5" />
                    Baixar PDF
                  </button>
                  <ActionButton
                    label="Abrir workspace"
                    icon={<Maximize2 className="w-3.5 h-3.5" />}
                    variant="solid"
                    onClick={openStudio}
                  />
                </div>
                <a
                  ref={downloadRef}
                  className="sr-only"
                  data-testid="download-anchor"
                  href={result.adaptation.pdf_url}
                  download={result.adaptation.pdf_filename || cvFilename(health.candidate_name || '', result.job.title, result.job.company)}
                >
                  {result.adaptation.pdf_filename || 'curriculo.pdf'}
                </a>
                </div>
              </div>
            )}
          </div>
        )}

        {view === 'history' && <ApplicationHistory />}
        {view === 'settings' && <SettingsPanel />}
      </main>

      {/* Footer */}
      <footer className="hairline-t px-4 py-1.5 text-2xs text-muted flex items-center justify-end shrink-0">
        <span>{health.candidate_name}</span>
      </footer>

      <ToastStack items={toasts} onDismiss={dismiss} />
    </div>
  );
}

export default SidePanelApp;
