import React, { useState, useRef, useEffect } from 'react';
import {
  Loader2,
  ArrowRight,
  ArrowLeft,
} from 'lucide-react';
import {
  parseResumeFile,
  saveMasterProfile,
  saveSettings,
  testAiConnection,
  fetchProviders,
  type ProviderInfo,
} from '../../services/api';
import type { CandidateProfile, AppHealth } from '../../services/api';
import { saveTargetContext } from '../../chrome';
import {
  DEFAULT_TARGET,
  SENIORITY_LABEL,
  TONE_LABEL,
  readTarget,
  writeDefaultTarget,
  targetPrompt,
  type Seniority,
  type TargetProfile,
  type Tone,
} from '../workspace/layout';
import { AiProviderFields } from '../settings/AiProviderFields';
import {
  PersonalSection,
  SummarySection,
  ExperienceSection,
  LeadershipSection,
  EducationSection,
  SkillsSection,
  ProjectsSection,
  LanguagesSection,
} from './ProfileSections';
import { SectionLabel } from './SectionLabel';

interface OnboardingWizardProps {
  onComplete: () => void;
  health: AppHealth;
}

const STEPS = [
  { n: 1, label: '1. Seu currículo' },
  { n: 2, label: '2. Seu perfil' },
  { n: 3, label: '3. IA e PDF' },
];

// O alvo do onboarding é o fallback usado por readTarget(id) quando o currículo
// ainda não tem alvo próprio. writeTarget('default') escreve exatamente essa chave.
const DEFAULT_TARGET_ID = 'default';

export const OnboardingWizard: React.FC<OnboardingWizardProps> = ({ onComplete, health }) => {
  const [step, setStep] = useState<1 | 2 | 3>(1);
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const fileInputRef = useRef<HTMLInputElement>(null);

  const [profile, setProfile] = useState<CandidateProfile>({
    personal: {
      name: '',
      email: '',
      phone: '',
      location: '',
      linkedin: '',
      github: '',
      portfolio: '',
    },
    summary: '',
    experience: [],
    leadership: [],
    education: [],
    skills: [],
  });
  const [newSkill, setNewSkill] = useState('');
  const [target, setTarget] = useState<TargetProfile>(
    () => readTarget(DEFAULT_TARGET_ID) ?? DEFAULT_TARGET,
  );

  const [aiProvider, setAiProvider] = useState(health.ai_provider || 'gemini');
  const [aiApiKey, setAiApiKey] = useState('');
  const [aiModel, setAiModel] = useState(health.ai_model || '');
  const [aiBaseUrl, setAiBaseUrl] = useState('');
  const [catalog, setCatalog] = useState<ProviderInfo[]>([]);
  const [testingAi, setTestingAi] = useState(false);
  const [aiTestResult, setAiTestResult] = useState<{ ok: boolean; message: string } | null>(null);

  useEffect(() => {
    fetchProviders().then(setCatalog).catch(() => {});
  }, []);

  const processFile = async (file: File) => {
    setUploading(true);
    setUploadError('');
    try {
      const res = await parseResumeFile(file);
      setProfile((prev) => ({
        ...prev,
        ...res.profile,
        personal: { ...prev.personal, ...res.profile.personal },
      }));
      setStep(2);
    } catch (err: any) {
      setUploadError(err.message || 'Não consegui ler esse currículo.');
    } finally {
      setUploading(false);
    }
  };

  const handleFileDrop = async (e: React.DragEvent<HTMLDivElement>) => {
    e.preventDefault();
    e.stopPropagation();
    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      await processFile(files[0]);
    }
  };

  const handleFileInputChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    if (e.target.files && e.target.files.length > 0) {
      await processFile(e.target.files[0]);
    }
  };

  const handleTestAi = async () => {
    const entry = catalog.find((p) => p.id === aiProvider);
    const needsKey = entry ? entry.needs_key : aiProvider !== 'ollama';
    if (!aiApiKey && needsKey && !health.has_api_key) {
      setAiTestResult({ ok: false, message: 'Insira uma chave de API primeiro' });
      return;
    }
    setTestingAi(true);
    setAiTestResult(null);
    try {
      const ent = catalog.find((p) => p.id === aiProvider);
      await testAiConnection({
        ai_provider: aiProvider,
        ai_api_key: aiApiKey,
        ai_model: aiModel,
        ai_base_url: aiBaseUrl || ent?.default_base_url || '',
      });
      setAiTestResult({ ok: true, message: aiModel ? 'Conectou com ' + aiModel + '.' : 'Conectou.' });
    } catch (err: any) {
      setAiTestResult({ ok: false, message: err.message || 'A IA não respondeu.' });
    } finally {
      setTestingAi(false);
    }
  };

  const handleFinish = async () => {
    try {
      await saveMasterProfile(profile);
      const ent = catalog.find((p) => p.id === aiProvider);
      await saveSettings({
        ai_provider: aiProvider,
        ai_model: aiModel,
        ai_base_url: aiBaseUrl || ent?.default_base_url || '',
        ...(aiApiKey ? { ai_api_key: aiApiKey, provider_for_key: aiProvider } : {}),
      });
      // Uma origem só: o mesmo objeto `target` alimenta o fallback do Estúdio
      // e o contexto que o content script manda na primeira adaptação.
      writeDefaultTarget(target);
      await saveTargetContext(targetPrompt(target));
      onComplete();
    } catch (err: any) {
      setUploadError('Não salvei o perfil: ' + err.message);
    }
  };

  return (
    <div className="flex-1 flex flex-col w-full select-none">
      {/* Stepper */}
      <section className="w-full hairline-b bg-white">
        <div className="w-full grid grid-cols-1 md:grid-cols-3 text-xs md:text-sm divide-y md:divide-y-0 md:divide-x divide-black">
          {STEPS.map((s) => {
            const active = step === s.n;
            const done = step > s.n;
            return (
              <div
                key={s.n}
                className={`p-3 md:px-6 md:py-3 flex items-center gap-2 font-bold ${
                  active ? 'bg-wash text-black' : done ? 'bg-white text-black' : 'bg-white text-subtle'
                }`}
              >
                <span
                  className={`inline-block w-4 h-4 rounded-full text-2xs text-center leading-4 font-mono shrink-0 ${
                    active || done ? 'bg-black text-white' : 'border border-line-strong text-subtle'
                  }`}
                >
                  {done ? '✓' : s.n}
                </span>
                <span>{s.label}</span>
              </div>
            );
          })}
        </div>
      </section>

      {/* Step 1: Upload Resume */}
      {step === 1 && (
        <main className="flex-grow overflow-y-auto flex items-center justify-center p-4 md:p-8">
          <div className="w-full max-w-xl">
            <div className="mb-4 font-mono text-11 text-ink leading-relaxed">
              Importe seu currículo uma única vez. O resuMe usa ele como{' '}
              <strong className="text-black underline underline-offset-2">base</strong>{' '}
              para montar currículos sob medida para cada vaga.
            </div>
            <div
              role="button"
              tabIndex={0}
              aria-label="Selecionar currículo"
              onDragOver={(e) => { e.preventDefault(); e.stopPropagation(); }}
              onDragEnter={(e) => { e.preventDefault(); e.stopPropagation(); }}
              onDrop={handleFileDrop}
              onClick={() => fileInputRef.current?.click()}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  fileInputRef.current?.click();
                }
              }}
              className="w-full bg-brutal-yellow border border-line-strong p-8 sm:p-12 text-center shadow-brutal-lg cursor-pointer"
            >
              <h1 className="font-editorial text-4xl sm:text-5xl text-black font-normal leading-105 tracking-tight mb-4">
                {uploading ? 'Lendo o currículo…' : 'Arraste seu currículo para cá'}
              </h1>
              <p className="font-mono text-xs sm:text-sm text-ink mb-6 max-w-lg mx-auto font-medium">
                Compatível com{' '}
                {['PDF', 'DOCX', 'TXT', 'Markdown', 'LaTeX (.tex)'].map((f, i) => (
                  <React.Fragment key={f}>
                    {i > 0 && (i === 4 ? ' ou ' : ', ')}
                    <span className="underline font-bold">{f}</span>
                  </React.Fragment>
                ))}
              </p>
              <div className="flex flex-col sm:flex-row items-center justify-center gap-3 mb-6">
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".pdf,.docx,.txt,.md,.tex"
                  className="hidden"
                  onChange={handleFileInputChange}
                />
                <span className="brutal-btn inline-block py-2.5 px-6 text-xs sm:text-sm tracking-wider">
                  {uploading ? <Loader2 className="w-4 h-4 animate-spin inline" /> : 'Escolher arquivo'}
                </span>
              </div>
              {uploadError && (
                <div className="mb-6 bg-white border border-line-strong p-3 text-xs font-mono text-left flex items-center gap-2">
                  <span className="brutal-tag brutal-tag-black shrink-0">Erro</span>
                  <span>{uploadError}</span>
                </div>
              )}
              <div className="pt-4 border-t border-black/40 flex flex-wrap items-center justify-end gap-2 text-xs font-mono">
                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); setStep(2); }}
                  className="text-ink hover:underline font-bold hover:bg-black hover:text-white px-1 py-0.5 transition-colors cursor-pointer"
                >
                  Preencher à mão
                </button>
              </div>
            </div>
          </div>
        </main>
      )}

      {/* Step 2: Master Profile Review */}
      {step === 2 && (
        <main className="flex-grow overflow-y-auto px-4 py-6">
          <div className="max-w-2xl mx-auto space-y-8">
            <PersonalSection profile={profile} onChange={setProfile} />
            <SummarySection profile={profile} onChange={setProfile} />
            <ExperienceSection profile={profile} onChange={setProfile} />
            <LeadershipSection profile={profile} onChange={setProfile} />
            <EducationSection profile={profile} onChange={setProfile} />
            <SkillsSection
              profile={profile}
              onChange={setProfile}
              newSkill={newSkill}
              onNewSkillChange={setNewSkill}
            />
            <ProjectsSection profile={profile} onChange={setProfile} />
            <LanguagesSection profile={profile} onChange={setProfile} />

            <section>
              <SectionLabel index="ALVO" title="Seu alvo" />
              <p className="text-xs text-muted-strong font-mono -mt-1 mb-3">
                Três respostas para o chat falar a sua língua. Isso não vai para o currículo.
              </p>

              <div>
                <div className="mb-1 text-2xs font-bold uppercase tracking-wider">Momento</div>
                <div className="flex flex-wrap gap-1">
                  {(Object.keys(SENIORITY_LABEL) as Seniority[]).map((key) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setTarget({ ...target, seniority: key })}
                      aria-pressed={target.seniority === key}
                      className={`rounded-full border px-2.5 py-1 text-[10.5px] font-semibold transition-colors ${
                        target.seniority === key
                          ? 'border-black bg-black text-white'
                          : 'border-line bg-white text-muted-strong hover:text-ink'
                      }`}
                    >
                      {SENIORITY_LABEL[key]}
                    </button>
                  ))}
                </div>
              </div>

              <div className="mt-3">
                <div className="mb-1 text-2xs font-bold uppercase tracking-wider">Tom</div>
                <div className="flex flex-wrap gap-1">
                  {(Object.keys(TONE_LABEL) as Tone[]).map((key) => (
                    <button
                      key={key}
                      type="button"
                      onClick={() => setTarget({ ...target, tone: key })}
                      aria-pressed={target.tone === key}
                      className={`rounded-full border px-2.5 py-1 text-[10.5px] font-semibold transition-colors ${
                        target.tone === key
                          ? 'border-black bg-black text-white'
                          : 'border-line bg-white text-muted-strong hover:text-ink'
                      }`}
                    >
                      {TONE_LABEL[key]}
                    </button>
                  ))}
                </div>
              </div>

              <label className="mt-3 block">
                <span className="mb-1 block text-2xs font-bold uppercase tracking-wider">Área que você busca</span>
                <input
                  type="text"
                  value={target.area}
                  onChange={(e) => setTarget({ ...target, area: e.target.value })}
                  placeholder="Ex.: segurança da informação"
                  className="brutal-input"
                />
              </label>
            </section>

            <div className="flex items-center justify-between pt-5 hairline-t">
              <button onClick={() => setStep(1)} className="brutal-btn flex items-center gap-1.5 px-4 py-2 text-xs">
                <ArrowLeft className="w-4 h-4" />
                Voltar
              </button>
              <button onClick={() => setStep(3)} className="brutal-btn-yellow flex items-center gap-1.5 px-6 py-2.5 text-xs tracking-wider">
                Avançar para IA
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </main>
      )}

      {/* Step 3: AI & Compiler Setup */}
      {step === 3 && (
        <main className="flex-grow overflow-y-auto px-4 py-6">
          <div className="max-w-xl mx-auto space-y-6">
            <section>
              <SectionLabel index="10" title="Provedor de IA" />
              <p className="text-xs text-muted-strong font-mono -mt-1 mb-3">
                Escolha o modelo que vai ler as vagas e ajustar os currículos.
              </p>

              <div className="space-y-4">
                <AiProviderFields
                  catalog={catalog}
                  provider={aiProvider}
                  model={aiModel}
                  apiKey={aiApiKey}
                  baseUrl={aiBaseUrl}
                  onProviderChange={setAiProvider}
                  onModelChange={setAiModel}
                  onApiKeyChange={setAiApiKey}
                  onBaseUrlChange={setAiBaseUrl}
                  keyHint={
                    <span className="text-muted normal-case tracking-normal">
                      (guardada só no seu computador)
                    </span>
                  }
                />

                <button
                  type="button"
                  onClick={handleTestAi}
                  disabled={testingAi}
                  className="brutal-btn w-full py-2 text-xs flex items-center justify-center gap-2"
                >
                  {testingAi && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
                  <span>{testingAi ? 'Testando...' : 'Testar IA'}</span>
                </button>

                {aiTestResult && (
                  <div className={`p-3 text-xs flex items-center gap-2 border border-line-strong ${aiTestResult.ok ? 'bg-brutal-yellow' : 'bg-white'}`}>
                    <span className="brutal-tag brutal-tag-black shrink-0">{aiTestResult.ok ? 'OK' : 'Falha'}</span>
                    <span>{aiTestResult.message}</span>
                  </div>
                )}
              </div>
            </section>

            <div className="hairline-b py-3 flex items-center justify-between text-xs font-mono">
              <span className="text-muted">Gerador de PDF:</span>
              <strong>{health.compiler_type || 'Tectonic'} (local)</strong>
            </div>

            <div className="flex items-center justify-between pt-4">
              <button onClick={() => setStep(2)} className="brutal-btn flex items-center gap-1.5 px-4 py-2 text-xs">
                <ArrowLeft className="w-4 h-4" />
                Voltar
              </button>
              <button onClick={handleFinish} className="brutal-btn-yellow flex items-center gap-1.5 px-6 py-2.5 text-xs tracking-wider">
                Concluir
                <ArrowRight className="w-4 h-4" />
              </button>
            </div>
          </div>
        </main>
      )}
    </div>
  );
};
