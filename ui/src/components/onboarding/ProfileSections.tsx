import { Plus, Trash2 } from 'lucide-react';
import type { CandidateProfile } from '../../services/api';
import { SectionLabel } from './SectionLabel';

export interface ProfileSectionProps {
  profile: CandidateProfile;
  onChange: (profile: CandidateProfile) => void;
}

/** 01 — Informações pessoais & contato. */
export function PersonalSection({ profile, onChange }: ProfileSectionProps) {
  return (
    <section>
      <SectionLabel index="01" title="Informações pessoais & contato" />
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div>
          <label htmlFor="field-1" className="text-2xs font-bold uppercase tracking-wider block mb-1">Nome Completo</label>
          <input id="field-1"
            type="text"
            value={profile.personal.name}
            onChange={(e) => onChange({ ...profile, personal: { ...profile.personal, name: e.target.value } })}
            placeholder="Ex: Matheus Costa"
            className="brutal-input"
          />
        </div>
        <div>
          <label htmlFor="field-2" className="text-2xs font-bold uppercase tracking-wider block mb-1">E-mail</label>
          <input id="field-2"
            type="email"
            value={profile.personal.email}
            onChange={(e) => onChange({ ...profile, personal: { ...profile.personal, email: e.target.value } })}
            placeholder="seu.email@exemplo.com"
            className="brutal-input"
          />
        </div>
        <div>
          <label htmlFor="field-3" className="text-2xs font-bold uppercase tracking-wider block mb-1">Telefone / WhatsApp</label>
          <input id="field-3"
            type="text"
            value={profile.personal.phone}
            onChange={(e) => onChange({ ...profile, personal: { ...profile.personal, phone: e.target.value } })}
            placeholder="+55 (11) 98765-4321"
            className="brutal-input"
          />
        </div>
        <div>
          <label htmlFor="field-4" className="text-2xs font-bold uppercase tracking-wider block mb-1">Localização</label>
          <input id="field-4"
            type="text"
            value={profile.personal.location}
            onChange={(e) => onChange({ ...profile, personal: { ...profile.personal, location: e.target.value } })}
            placeholder="São Paulo, SP - Brasil"
            className="brutal-input"
          />
        </div>
        <div>
          <label htmlFor="field-5" className="text-2xs font-bold uppercase tracking-wider block mb-1">Perfil do LinkedIn</label>
          <input id="field-5"
            type="text"
            value={profile.personal.linkedin}
            onChange={(e) => onChange({ ...profile, personal: { ...profile.personal, linkedin: e.target.value } })}
            placeholder="https://linkedin.com/in/usuario"
            className="brutal-input"
          />
        </div>
        <div>
          <label htmlFor="field-6" className="text-2xs font-bold uppercase tracking-wider block mb-1">GitHub ou Portfolio</label>
          <input id="field-6"
            type="text"
            value={profile.personal.github}
            onChange={(e) => onChange({ ...profile, personal: { ...profile.personal, github: e.target.value } })}
            placeholder="https://github.com/usuario"
            className="brutal-input"
          />
        </div>
      </div>
    </section>
  );
}

/** 02 — Resumo profissional. */
export function SummarySection({ profile, onChange }: ProfileSectionProps) {
  return (
    <section>
      <SectionLabel index="02" title="Resumo profissional" />
      <textarea
        rows={3}
        value={profile.summary}
        onChange={(e) => onChange({ ...profile, summary: e.target.value })}
        placeholder="Descreva sua trajetória de base, anos de experiência, especialidades tecnicas e principais realizações..."
        className="brutal-input"
      />
    </section>
  );
}

/** 03 — Experiência profissional. */
export function ExperienceSection({ profile, onChange }: ProfileSectionProps) {
  const add = () => onChange({
    ...profile,
    experience: [
      ...profile.experience,
      { title: '', company: '', period: '', description: [''] },
    ],
  });

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <SectionLabel index="03" title={`Experiência profissional (${profile.experience.length})`} />
        <button type="button" onClick={add} className="brutal-btn flex items-center gap-1.5 px-3 py-1.5 text-2xs">
          <Plus className="w-3.5 h-3.5" />
          Adicionar Cargo
        </button>
      </div>

      <div className="space-y-4">
        {profile.experience.map((exp, idx) => (
          <div key={idx} className="brutal-card p-4 relative">
            <button
              type="button"
              onClick={() => onChange({ ...profile, experience: profile.experience.filter((_, i) => i !== idx) })}
              className="absolute top-4 right-4 text-muted hover:bg-black hover:text-white transition-colors cursor-pointer p-1"
              title="Remover cargo"
            >
              <Trash2 className="w-4 h-4" />
            </button>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3 pr-8">
              <div>
                <label htmlFor="field-7" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Cargo / Título</label>
                <input id="field-7"
                  type="text"
                  value={exp.title}
                  onChange={(e) => {
                    const updated = [...profile.experience];
                    updated[idx].title = e.target.value;
                    onChange({ ...profile, experience: updated });
                  }}
                  placeholder="Ex: Engenheiro de Software Sênior"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-8" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Empresa</label>
                <input id="field-8"
                  type="text"
                  value={exp.company}
                  onChange={(e) => {
                    const updated = [...profile.experience];
                    updated[idx].company = e.target.value;
                    onChange({ ...profile, experience: updated });
                  }}
                  placeholder="Ex: Nubank"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-9" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Período / Datas</label>
                <input id="field-9"
                  type="text"
                  value={exp.period || ''}
                  onChange={(e) => {
                    const updated = [...profile.experience];
                    updated[idx].period = e.target.value;
                    onChange({ ...profile, experience: updated });
                  }}
                  placeholder="Ex: 2022 - Atual"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-10" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Local</label>
                <input id="field-10"
                  type="text"
                  value={exp.location || ''}
                  onChange={(e) => {
                    const updated = [...profile.experience];
                    updated[idx].location = e.target.value;
                    onChange({ ...profile, experience: updated });
                  }}
                  placeholder="Ex: São Paulo, SP / Remoto"
                  className="brutal-input"
                />
              </div>
            </div>

            <div className="space-y-1.5 mt-2">
              <div className="text-2xs font-bold uppercase text-muted-strong">
                Conquistas e Responsabilidades (Bullets):
              </div>
              {exp.description.map((bullet, bIdx) => (
                <div key={bIdx} className="flex items-center gap-2">
                  <span className="font-bold">•</span>
                  <input
                    type="text"
                    value={bullet}
                    onChange={(e) => {
                      const updated = [...profile.experience];
                      updated[idx].description[bIdx] = e.target.value;
                      onChange({ ...profile, experience: updated });
                    }}
                    className="brutal-input flex-1"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      const updated = [...profile.experience];
                      updated[idx].description = updated[idx].description.filter((_, i) => i !== bIdx);
                      onChange({ ...profile, experience: updated });
                    }}
                    className="text-muted hover:bg-black hover:text-white cursor-pointer p-1.5 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
              <button
                type="button"
                onClick={() => {
                  const updated = [...profile.experience];
                  updated[idx].description.push('Nova realização com impacto mensuravel...');
                  onChange({ ...profile, experience: updated });
                }}
                className="text-xs font-bold underline underline-offset-4 mt-1 inline-flex items-center gap-1 cursor-pointer hover:bg-black hover:text-white transition-colors"
              >
                <Plus className="w-3.5 h-3.5" />
                Adicionar item de conquista
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/** 04 — Atividades de liderança. */
export function LeadershipSection({ profile, onChange }: ProfileSectionProps) {
  const list = profile.leadership || [];
  const add = () => onChange({
    ...profile,
    leadership: [...list, { title: '', company: '', location: '', period: '', description: [] }],
  });

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <SectionLabel index="04" title={`Atividades de liderança (${list.length})`} />
        <button type="button" onClick={add} className="brutal-btn flex items-center gap-1.5 px-3 py-1.5 text-2xs">
          <Plus className="w-3.5 h-3.5" />
          Adicionar Atividade
        </button>
      </div>

      <div className="space-y-4">
        {list.map((lead, idx) => (
          <div key={idx} className="brutal-card p-4 relative">
            <button
              type="button"
              onClick={() => onChange({ ...profile, leadership: list.filter((_, i) => i !== idx) })}
              className="absolute top-4 right-4 text-muted hover:bg-black hover:text-white transition-colors cursor-pointer p-1"
              title="Remover atividade"
            >
              <Trash2 className="w-4 h-4" />
            </button>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 mb-3 pr-8">
              <div>
                <label htmlFor="field-11" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Cargo / Posição</label>
                <input id="field-11"
                  type="text"
                  value={lead.title}
                  onChange={(e) => {
                    const updated = [...list];
                    updated[idx].title = e.target.value;
                    onChange({ ...profile, leadership: updated });
                  }}
                  placeholder="Ex: Líder de Capítulo"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-12" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Organização</label>
                <input id="field-12"
                  type="text"
                  value={lead.company}
                  onChange={(e) => {
                    const updated = [...list];
                    updated[idx].company = e.target.value;
                    onChange({ ...profile, leadership: updated });
                  }}
                  placeholder="Ex: Liga de IA"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-13" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Período / Datas</label>
                <input id="field-13"
                  type="text"
                  value={lead.period || ''}
                  onChange={(e) => {
                    const updated = [...list];
                    updated[idx].period = e.target.value;
                    onChange({ ...profile, leadership: updated });
                  }}
                  placeholder="Ex: 2023 - Atual"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-14" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Local</label>
                <input id="field-14"
                  type="text"
                  value={lead.location || ''}
                  onChange={(e) => {
                    const updated = [...list];
                    updated[idx].location = e.target.value;
                    onChange({ ...profile, leadership: updated });
                  }}
                  placeholder="Ex: Remoto"
                  className="brutal-input"
                />
              </div>
            </div>

            <div className="space-y-1.5 mt-2">
              <div className="text-2xs font-bold uppercase text-muted-strong">
                Impacto e Responsabilidades (Bullets):
              </div>
              {lead.description.map((bullet, bIdx) => (
                <div key={bIdx} className="flex items-center gap-2">
                  <span className="font-bold">•</span>
                  <input
                    type="text"
                    value={bullet}
                    onChange={(e) => {
                      const updated = [...list];
                      updated[idx].description[bIdx] = e.target.value;
                      onChange({ ...profile, leadership: updated });
                    }}
                    className="brutal-input flex-1"
                  />
                  <button
                    type="button"
                    onClick={() => {
                      const updated = [...list];
                      updated[idx].description = updated[idx].description.filter((_, i) => i !== bIdx);
                      onChange({ ...profile, leadership: updated });
                    }}
                    className="text-muted hover:bg-black hover:text-white cursor-pointer p-1.5 transition-colors"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              ))}
              <button
                type="button"
                onClick={() => {
                  const updated = [...list];
                  updated[idx].description.push('Novo item de impacto...');
                  onChange({ ...profile, leadership: updated });
                }}
                className="text-xs font-bold underline underline-offset-4 mt-1 inline-flex items-center gap-1 cursor-pointer hover:bg-black hover:text-white transition-colors"
              >
                <Plus className="w-3.5 h-3.5" />
                Adicionar item de impacto
              </button>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/** 05 — Formação acadêmica. */
export function EducationSection({ profile, onChange }: ProfileSectionProps) {
  const add = () => onChange({
    ...profile,
    education: [
      ...profile.education,
      { institution: '', degree: '', year: '', location: '' },
    ],
  });

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <SectionLabel index="05" title={`Formação acadêmica (${profile.education.length})`} />
        <button type="button" onClick={add} className="brutal-btn flex items-center gap-1.5 px-3 py-1.5 text-2xs">
          <Plus className="w-3.5 h-3.5" />
          Adicionar Formação
        </button>
      </div>

      <div className="space-y-3">
        {profile.education.map((edu, idx) => (
          <div key={idx} className="brutal-card p-3.5 relative">
            <button
              type="button"
              onClick={() => onChange({ ...profile, education: profile.education.filter((_, i) => i !== idx) })}
              className="absolute top-3 right-3 text-muted hover:bg-black hover:text-white transition-colors cursor-pointer p-1"
            >
              <Trash2 className="w-4 h-4" />
            </button>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pr-6">
              <div>
                <label htmlFor="field-15" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Instituição</label>
                <input id="field-15"
                  type="text"
                  value={edu.institution}
                  onChange={(e) => {
                    const updated = [...profile.education];
                    updated[idx].institution = e.target.value;
                    onChange({ ...profile, education: updated });
                  }}
                  placeholder="Ex: USP"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-16" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Curso / Grau</label>
                <input id="field-16"
                  type="text"
                  value={edu.degree}
                  onChange={(e) => {
                    const updated = [...profile.education];
                    updated[idx].degree = e.target.value;
                    onChange({ ...profile, education: updated });
                  }}
                  placeholder="Ex: Bacharelado em Ciência da Computação"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-17" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Ano de Conclusão</label>
                <input id="field-17"
                  type="text"
                  value={edu.year}
                  onChange={(e) => {
                    const updated = [...profile.education];
                    updated[idx].year = e.target.value;
                    onChange({ ...profile, education: updated });
                  }}
                  placeholder="Ex: 2019"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-18" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Local</label>
                <input id="field-18"
                  type="text"
                  value={edu.location || ''}
                  onChange={(e) => {
                    const updated = [...profile.education];
                    updated[idx].location = e.target.value;
                    onChange({ ...profile, education: updated });
                  }}
                  placeholder="Ex: São Paulo, SP"
                  className="brutal-input"
                />
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/** 06 — Habilidades. O campo de digitação continua no estado do wizard. */
export function SkillsSection({ profile, onChange, newSkill, onNewSkillChange }: ProfileSectionProps & {
  newSkill: string;
  onNewSkillChange: (value: string) => void;
}) {
  const add = () => {
    if (newSkill.trim() && !profile.skills.includes(newSkill.trim())) {
      onChange({ ...profile, skills: [...profile.skills, newSkill.trim()] });
      onNewSkillChange('');
    }
  };
  const remove = (skillToRemove: string) =>
    onChange({ ...profile, skills: profile.skills.filter((s) => s !== skillToRemove) });

  return (
    <section>
      <SectionLabel index="06" title={`Habilidades (${profile.skills.length})`} />
      <div className="flex flex-wrap gap-2 mb-3">
        {profile.skills.map((skill) => (
          <span key={skill} className="brutal-tag">
            {skill}
            <button
              onClick={() => remove(skill)}
              className="font-bold ml-1 hover:bg-black hover:text-white px-0.5 cursor-pointer"
            >
              ×
            </button>
          </span>
        ))}
      </div>
      <div className="flex items-center gap-2">
        <input
          type="text"
          value={newSkill}
          onChange={(e) => onNewSkillChange(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && add()}
          placeholder="Digite uma habilidade (Ex: Python, Docker, React)..."
          className="brutal-input flex-1"
        />
        <button type="button" onClick={add} className="brutal-btn-yellow px-4 py-2 text-xs">
          Adicionar
        </button>
      </div>
    </section>
  );
}

/** 07 — Projetos. */
export function ProjectsSection({ profile, onChange }: ProfileSectionProps) {
  const list = profile.projects || [];
  const add = () => onChange({
    ...profile,
    projects: [...list, { name: '', description: '' }],
  });

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <SectionLabel index="07" title={`Projetos (${list.length})`} />
        <button type="button" onClick={add} className="brutal-btn flex items-center gap-1.5 px-3 py-1.5 text-2xs">
          <Plus className="w-3.5 h-3.5" />
          Adicionar Projeto
        </button>
      </div>

      <div className="space-y-3">
        {list.map((proj, idx) => (
          <div key={idx} className="brutal-card p-3.5 relative">
            <button
              type="button"
              onClick={() => onChange({ ...profile, projects: list.filter((_, i) => i !== idx) })}
              className="absolute top-3 right-3 text-muted hover:bg-black hover:text-white transition-colors cursor-pointer p-1"
            >
              <Trash2 className="w-4 h-4" />
            </button>
            <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pr-6">
              <div>
                <label htmlFor="field-19" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Nome</label>
                <input id="field-19"
                  type="text"
                  value={proj.name}
                  onChange={(e) => {
                    const updated = [...list];
                    updated[idx] = { ...updated[idx], name: e.target.value };
                    onChange({ ...profile, projects: updated });
                  }}
                  placeholder="Ex: digiPat"
                  className="brutal-input"
                />
              </div>
              <div>
                <label htmlFor="field-20" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Período</label>
                <input id="field-20"
                  type="text"
                  value={proj.period || ''}
                  onChange={(e) => {
                    const updated = [...list];
                    updated[idx] = { ...updated[idx], period: e.target.value };
                    onChange({ ...profile, projects: updated });
                  }}
                  placeholder="Ex: 2025"
                  className="brutal-input"
                />
              </div>
            </div>
            <div className="mt-2">
              <label htmlFor="field-21" className="text-2xs font-bold uppercase text-muted-strong block mb-0.5">Descrição / destaques</label>
              <textarea id="field-21"
                rows={2}
                value={Array.isArray(proj.description) ? proj.description.join('\n') : proj.description || ''}
                onChange={(e) => {
                  const updated = [...list];
                  updated[idx] = { ...updated[idx], description: e.target.value };
                  onChange({ ...profile, projects: updated });
                }}
                className="brutal-input"
              />
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}

/** Certificações acompanha Idiomas para manter a ordem dos campos (08 e 09). */
function CertificationsSection({ profile, onChange }: ProfileSectionProps) {
  const list = profile.certifications || [];
  const add = () => onChange({
    ...profile,
    certifications: [...list, { name: '' }],
  });

  return (
    <section>
      <div className="flex items-center justify-between mb-3">
        <SectionLabel index="09" title={`Certificações (${list.length})`} />
        <button type="button" onClick={add} className="brutal-btn flex items-center gap-1.5 px-3 py-1.5 text-2xs">
          <Plus className="w-3.5 h-3.5" />
          Adicionar Certificação
        </button>
      </div>
      <div className="space-y-2">
        {list.map((cert, idx) => (
          <div key={idx} className="flex items-center gap-2">
            <input
              type="text"
              value={cert.name}
              onChange={(e) => {
                const updated = [...list];
                updated[idx] = { ...updated[idx], name: e.target.value };
                onChange({ ...profile, certifications: updated });
              }}
              placeholder="Nome da certificação"
              className="brutal-input flex-1"
            />
            <button
              type="button"
              onClick={() => onChange({ ...profile, certifications: list.filter((_, i) => i !== idx) })}
              className="text-muted hover:bg-black hover:text-white cursor-pointer p-1.5 transition-colors"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>
    </section>
  );
}

/** 08 — Idiomas (seguido de Certificações, na mesma ordem de antes). */
export function LanguagesSection({ profile, onChange }: ProfileSectionProps) {
  const list = profile.languages || [];
  const add = () => onChange({
    ...profile,
    languages: [...list, { name: '' }],
  });

  return (
    <>
      <section>
        <div className="flex items-center justify-between mb-3">
          <SectionLabel index="08" title={`Idiomas (${list.length})`} />
          <button type="button" onClick={add} className="brutal-btn flex items-center gap-1.5 px-3 py-1.5 text-2xs">
            <Plus className="w-3.5 h-3.5" />
            Adicionar Idioma
          </button>
        </div>
        <div className="space-y-2">
          {list.map((lang, idx) => (
            <div key={idx} className="flex items-center gap-2">
              <input
                type="text"
                value={lang.name}
                onChange={(e) => {
                  const updated = [...list];
                  updated[idx] = { ...updated[idx], name: e.target.value };
                  onChange({ ...profile, languages: updated });
                }}
                placeholder="Idioma (Ex: Inglês)"
                className="brutal-input flex-1"
              />
              <input
                type="text"
                value={lang.level || ''}
                onChange={(e) => {
                  const updated = [...list];
                  updated[idx] = { ...updated[idx], level: e.target.value };
                  onChange({ ...profile, languages: updated });
                }}
                placeholder="Nível (Ex: fluente)"
                className="brutal-input flex-1"
              />
              <button
                type="button"
                onClick={() => onChange({ ...profile, languages: list.filter((_, i) => i !== idx) })}
                className="text-muted hover:bg-black hover:text-white cursor-pointer p-1.5 transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
              </button>
            </div>
          ))}
        </div>
      </section>
      <CertificationsSection profile={profile} onChange={onChange} />
    </>
  );
}
