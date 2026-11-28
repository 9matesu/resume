Plano de teste do resuMe
Entrega em 03/12/2026. Apresentacao em 04/12/2026.

Alvo testado: commit eb6896e, de 24/11/2026.

O que esta em cada pasta

relatorio/Relatorio_Tecnico.docx e .pdf
  Relatorio com as 12 secoes pedidas na avaliacao, apendice com os 13 casos
  e indice de evidencias. Arial, corpo entre 8 e 12 pontos.

planilha/Casos_Teste.xlsx
  Quatro abas: Casos de teste, Rastreabilidade, Riscos e Metricas.
  Todos os 13 casos com os 11 campos do enunciado.

slides/Apresentacao.pptx
  14 slides, Arial, com notas do orador em cada slide.

diagramas/
  Diagramas Mermaid e PNG do atlas do proprio repositorio, mais o diagrama
  de estados do fallback de IA desenhado para a apresentacao.

evidencias/
  Logs reais de pytest, node --test, Playwright, cobertura e latencia.
  Os dois arquivos defeito_*.txt mostram a saida dos defeitos confirmados.
  Os PNG sao os screenshots gerados pelo Playwright.

testes/resume/
  Copia do repositorio com a suite adicional backend/tests/test_plano_cts.py
  e o workflow em testes/ci/plano-teste.yml.

Numeros obtidos

  13 casos do plano: 11 aprovados e 2 xfailed estritos.
  Backend: 78 aprovados, 3 pulados, 2 xfailed.
  Node: 37 aprovados.
  Playwright: 13 aprovados em 23,7 segundos.
  Cobertura do pacote app: 77%.
  Latencia p95 de /api/health: 14,58 ms.

Sobre a escolha do bug

  O atlas do repositorio afirma que validate_pdf nunca e chamado. Isso era
  verdade no commit 933f89e, de 12/10/2026, mas o commit testado ja chama a
  funcao em engine.py:327. O bug report foi trocado por dois defeitos reais:
  o nome do PDF em RF-07 e o retry de erro nao transitorio em RNF-04.

Como reproduzir

  cd testes/resume/backend
  .\.venv\Scripts\python.exe -m pytest tests/ -q --cov=app

  cd testes/resume
  node --test extension/test/chooser.test.mjs extension/test/sw-contract.test.mjs

  cd testes/resume/ui
  npx playwright test

Limitacoes declaradas

  Nao houve teste de carga com k6, varredura DAST com OWASP ZAP nem analise
  estatica no SonarQube. O ambiente nao tem essas ferramentas. A compilacao
  LaTeX real foi substituida por stub porque nao ha Tectonic ou MiKTeX.
