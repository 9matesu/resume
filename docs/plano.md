# Plano — texto mínimo, parser com IA e edição por palavra

Status: **planejado, não executado**. Data: 2026-11-28.

## Reclamação (nas palavras do usuário)

> "existem muitas labels e flavor text, explicando o óbvio, nao quero nada explicativo nem porra nenhuma de labelzinha, nem coisa repetida. o layout fica maior em um e menor em outro. o chatbot tá cheio de porcaria em cima, deixe limpo, quanto menos texto melhor; o wrapper latex é horrivel, quero escolher palavras individuais, python, linux, etc. o motor deve parsear o curriculo aqui corretamente, todos os campos em todos os campos previstos, sem enfiar info demais em outros. deve haver parcimonia e usar IA para parsear tambem. ou seja, conectar IA antes de qlqr coisa."

## Primeira mudança visível

Ao abrir a extensão, o onboarding começa pelo provedor de IA (provedor, modelo, chave e teste). Sem isso, não avança. Só depois vem o upload do currículo, já parseado pela IA. O chat abre com mensagens e campo de texto, sem cabeçalho, chips, sugestões, passos ou rodapé. Clique em uma palavra do PDF abre um campo inline para trocá-la.

## Fluxo piloto

Configurar IA → enviar `modelo currículo SE .pdf` → perfil preenchido nos campos certos, com sobras separadas → capturar vaga → ajustar no chat limpo → clicar em "Python" no PDF e trocar → baixar PDF.

## Decisões aprovadas no grill

| Tema | Decisão |
| --- | --- |
| Arquivo do plano | `docs/plano.md` |
| Ordem do onboarding | IA primeiro e obrigatória; sem chave, não avança |
| Chat | só mensagens + campo; X discreto para fechar |
| Palavras | clique na palavra abre edição inline (sem aba LaTeX) |
| Parser do modelo MTE | mapear nos campos atuais e deduplicar; nenhum campo novo |
| Informação que não cabe | lista de sobras para o usuário conferir; nada vai para outro campo |
| Estilo | sem labels, sem flavor text, sem repetição; escala única |
| Layout | uma escala compartilhada entre painel, chat e folhas |
| Mobile | fora de escopo (decisão anterior: o app é desktop) |

## Estado atual que motivou o plano

- `/api/parse-resume` chama somente `importer.parse_resume_text`, o parser heurístico.
- `build_profile_prompt` e `PROFILE_BUILDER_RULES` existem em `prompts.py`, mas **nenhum endpoint os chama**. Ligar a IA no parse é trabalho novo, não troca de texto.
- `OnboardingWizard.tsx` hoje faz upload no passo 1 e IA no passo 3.
- `ChatPanel.tsx` tem cabeçalho, chips de aderência/ATS, quatro sugestões, três passos de progresso, rótulo de alvo e rodapé explicativo.
- O PDF de referência anexo é um currículo do MTE com "Dados pessoais", "Cargo efetivo", "Cargo comissionado", "Órgão de exercício" repetido, "Formação acadêmica" e "Experiência profissional".

## Fases (sequenciais, mesma branch, um agente hy4 high por fase, `@ponytail-review` entre fases)

### Fase 0 — taste e escala (build-design-system)

1. Registrar em `.design-system/taste.md` os bans aprovados: rótulo explicativo, flavor text, texto repetido, valor de tamanho avulso.
2. Declarar a escala única de largura/altura/espaçamento em `ui/src/index.css`; nenhum componente inventa valor próprio.
3. Medir os valores crus hoje com `scripts/check-system.mjs --no-allowlist --no-self-test --json` e guardar a contagem inicial.
4. Sem mobile: capturas apenas na largura desktop suportada.

Saída: bans escritos, contagem inicial registrada, nenhuma tela alterada.

### Fase 1 — IA antes de tudo e parser correto

Arquivos: `backend/app/api/routes.py`, `backend/app/services/ai/prompts.py`, `backend/app/services/resume/importer.py`, `ui/src/components/onboarding/OnboardingWizard.tsx`, `backend/tests/test_api.py`.

1. `/api/parse-resume`: depois de `importer.extract_text`, chamar a IA com `build_profile_prompt`. Validar as chaves devolvidas contra `EMPTY_PROFILE`. Fallback heurístico só se a IA falhar, e a resposta diz quando isso aconteceu.
2. `PROFILE_BUILDER_RULES`: regras explícitas de mapeamento (Cargo efetivo → título de experiência; Órgão de exercício → empresa; Formação → education), deduplicação de linhas repetidas e proibição de colocar um trecho em campo que não seja o seu.
3. A IA devolve também `unmapped`: trechos que não couberam em nenhum campo. O wizard mostra essa lista para o usuário decidir; nada é inventado nem realocado automaticamente.
4. Reorder do wizard: passo 1 IA (provedor/modelo/chave/teste), passo 2 currículo, passo 3 perfil. Sem teste de IA aprovado, o botão de avançar fica desativado.
5. Testes: parse com IA (mock do provider), dedupe do modelo MTE, sobras separadas, bloqueio do wizard sem IA.

Risco: onboarding passa a exigir provedor configurado; sem chave não há como importar currículo. É a decisão aprovada.

### Fase 2 — chat limpo

Arquivos: `ui/src/components/studio/ChatPanel.tsx`, `ui/e2e/studio.spec.ts`.

1. Remover cabeçalho (ícone, título, empresa), chips de aderência/ATS, quatro sugestões, três passos de progresso, rótulo de alvo e rodapé explicativo.
2. Manter: lista de mensagens, campo de texto, botão de enviar, X discreto, diff recolhido e desfazer (evita retrabalho).
3. Limpar imports que sobrarem sem uso. Atualizar os testes E2E que procuravam pelos textos removidos.

Saída: um painel com mensagens e campo, sem texto acessório.

### Fase 3 — escala compartilhada e texto mínimo

Arquivos: `ui/src/index.css`, `ui/src/components/workspace/MetricsPanel.tsx`, `ui/src/components/workspace/Workspace.tsx`, `ui/src/SidePanelApp.tsx`, `ui/src/components/onboarding/OnboardingWizard.tsx`.

1. Aplicar a escala da Fase 0 a painel, chat e folhas. Nenhuma largura/altura/espaçamento avulso.
2. Remover frases que explicam o óbvio e rótulos repetidos. O que sobra é texto acionável ou dado.
3. Rodar `check-system.mjs` com os bans da Fase 0 e comparar capturas antes/depois com `pixdiff.mjs` no tolerance 0. Diferença sem decisão por trás é defeito.

Saída: contagem de valores crus menor ou igual, zero diferenças não explicadas.

### Fase 4 — palavra inline no PDF

Arquivos: `ui/src/components/workspace/PdfViewer.tsx`, `ui/src/components/workspace/VisualEditor.tsx`, `ui/src/components/workspace/document.ts`, `ui/e2e/studio.spec.ts`.

1. Reusar o mecanismo de palavra clicável que já existe. O clique abre um campo inline pequeno com o texto da palavra; Enter confirma, Esc cancela.
2. A confirmação usa o autosave existente (`saveResumeEdit`) e recompila o PDF na mesma URL.
3. Sem aba LaTeX nova e sem wrapper LaTeX visível. O LaTeX continua sendo o formato interno do PDF.

Saída: trocar "Python" ou "Linux" no PDF custa um clique, um campo e um Enter.

## Verificação (somente quando o plano for executado)

- Backend: `cd backend; .\.venv\Scripts\python.exe -m pytest tests/ -q -p no:cacheprovider`
- UI: `cd ui; npx.cmd tsc --noEmit` e `npm.cmd run build`
- Node: `node --test extension/test/*.mjs` e `node --test ui/test/*.mjs`
- E2E: `cd ui; npx.cmd playwright test` (desktop, sem viewport mobile)
- Design system: `check-system.mjs`, capturas antes/depois e `pixdiff.mjs`
- Revisão: `@ponytail-review` no diff de cada fase antes da próxima

## Fora de escopo

Mobile, schema novo de perfil, telemetria externa, dependências novas sem aprovação, mudança no fluxo de captura da vaga.

## Riscos conhecidos

- Onboarding com IA obrigatória torna o app inutilizável offline na primeira vez.
- Currículos do tipo MTE têm texto repetido e quebrado; a IA pode precisar de retries e ainda assim deixar sobras.
- Remover textos do chat e do painel pode quebrar testes que os procuram por rótulo; os testes são atualizados na mesma fase.
- Um campo inline por palavra pode conflitar com o clique que hoje abre a folha Estrutura; a Fase 4 define qual dos dois ganha quando a palavra também é um campo editável.
