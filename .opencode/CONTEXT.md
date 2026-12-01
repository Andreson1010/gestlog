# Contexto da Sessão — épico seguranca-sweep: T5 implementada (PR #84)

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-12-01.
> Branch: `feat/sec-t05-historico` · HEAD: `c1c7e10` (+ consertos do review)

## Estado atual

- **gestlog**: multiagente LangGraph (supervisor + transporte/fornecedores/estoque),
  FastAPI + Jinja2/HTMX/SSE + Postgres (`empresa_id`) + FastAPI Users.
- `main` @ `2f3550e` (ahead 1 de origin). Tags `v0.1.0`..`v0.4.0`.
- **ÉPICO ATIVO `feat/seguranca-sweep`**: T1 (#81), T2 (#82) e T3 (#83)
  MERGEADAS. **T5 (I-9) IMPLEMENTADA** — PR #84 contra a integração, CI verde
  nos 2 jobs (SQLite + Postgres), code review APPROVE WITH NITS (4 LOW
  consertados no PR). Próxima: **merge do #84 → T4 → T6 → ACEITA**.
- **Gates (T5)**: suite completa verde (2026-12-01): **668 passed, 3 skipped,
  99,07% cobertura** via `wsl -d Ubuntu` (L-057); black/ruff limpos.
- **Modelos (tudo pago)**: builders/default `opencode-go/glm-5.3-flash`; revisor
  `code-reviewer-agent` em `opencode-go/deepseek-v4.1-flash`.
- **Harness de dev**: `http://127.0.0.1:8000` (login `demo@gestlog.local` /
  `demo12345`), `serve_dev.py` fora do repo.
- **Codegraph MCP** ativo (`opencode.json`, commit `8f2c097` via T3); índice
  local em `.codegraph/` (git-ignorado, com `.gitignore` interno protetor).
- Docker Desktop NÃO estava rodando nesta sessão — matriz Postgres local
  não executada; validação Postgres foi pelo CI do PR #84.

## O que foi feito nesta sessão (2026-12-01) — CONCLUÍDO

- `/start`: handoff lido e validado contra o repo. Divergência única corrigida
  no arquivo: cabeçalho apontava HEAD `833c097`; real era `4ea0939` (o próprio
  commit de memória da sessão anterior). Resto do estado bateu (ahead 1, PDF
  `??`, T1–T3 mergeadas).
- **T5 implementada** (branch `feat/sec-t05-historico` cortada da integração):
  constraint `uq_conversation_empresa_user` em `Conversation` (models.py);
  migração `f4d5e6f7a8b9` fail-fast (ids em hex canônico, L-061) + batch;
  `get_or_create` com `begin_nested` + releitura (HST-03); `get_by_user` DESC
  (HST-04); 5 testes discriminantes; ADR
  `docs/adr/seguranca-sweep-t5-historico-self-review.md` (procedimento manual
  de resolução de duplicatas). Checklist da T5 em tasks.md `[x]`.
- **Self-review** (`developer-self-reviewer`): 1 MEDIUM corrigido antes do PR
  (portabilidade do `match=` entre dialetos — virou L-061) + 3 menores.
- **PR #84 aberto** (com commit de memória `CONTEXT`/`LESSONS` no PR, per
  handoff); CI verde 2/2; **code review** `code-reviewer-agent`: APPROVE WITH
  NITS, 4 LOW (handoff defasado — corrigido aqui; doc-drift design.md
  `drop_unique_constraint` → corrigido; asserção dos 2 ids no abort-test →
  corrigido; dispose do engine espelho → corrigido).
- Lições novas: **L-059, L-060** (+ L-061 via self-review); LESSONS consolidada
  (~40 linhas, L-056..058 achatadas para uma linha).

## Decisões e regras (não esquecer)

- **Gate local**: sempre WSL2 (`wsl -d Ubuntu bash -lc "cd /mnt/c/Users/ander/
  8_projetos/gestlog && uv run ..."` — caminho COM `/Users/`); host Windows
  bloqueado pelo SAC (L-035). `uv run` direto falha se o `.venv` estiver
  desatualizado — rodar `uv sync --extra dev` antes.
- **Git**: estado do working copy verificado pelo git do HOST — diff/stat do
  WSL em repo Windows é ruído CRLF em massa (L-055).
- **Editar arquivos** SEM cmdlets de conteúdo pwsh (L-050) — usar Read/Edit/Write.
- **Handoff sujo em checkout**: `gh pr merge` sem `--delete-branch` e troca de
  branch com preservação por cópia byte-a-byte (L-058).
- **Processo**: self-review → PR → code review independente → squash-merge;
  `main` nunca recebe push direto; feature-factory / ship-feature canônicos.
- **Convite**: aceite só cria CONTA NOVA — jamais redefine senha de e-mail
  registrado (takeover cross-tenant; L-048/ADR `ad-015-...`).
- **PII**: ordem de redação fixa EMAIL → CNPJ → CPF → TELEFONE → ENDERECO →
  CEP → NOME; redação acontece ANTES do LLM; teste discriminante por categoria.
- **Codegraph**: `codegraph_codegraph_explore` é a primeira ferramenta para
  entender/editar código; 1 chamada equivale a um loop de grep+read.
- Regras detalhadas: ADRs em `docs/adr/` e `.opencode/LESSONS.md` (até L-058).

## Próximos passos / bloqueios

1. **T5 (histórico, migração 4)** — PENDENTE, próxima task. Branch
   `feat/sec-t05-<slug>` cortada da integração (que carrega o handoff local);
   detalhes e checklists em `docs/specs/features/seguranca-sweep/tasks.md`
   (T1–T3 `[x]`). Atenção à L-052 na migração (downgrade alveja o PAI).
2. Depois: T4 (fontes, sem migração) → T6 (config/rede, sem migração) → ACEITA
   (bateria final).
3. **Backlog do épico**: achados LOW da varredura (CSRF token, pool_pre_ping,
   dedup ItemCorrecao etc.) + débito `ConviteRepository.purgar_email` (MEDIUM
   do review #83, sancionado) + TLD IDN (limitação documentada).
4. Docker Desktop precisa estar rodando para a matriz Postgres local (`docker
   start gestlog-pg`).

## WIP local (não commitado)

- Nada no código — este handoff é reescrito a cada `/end`; a versão commitada
  no PR #84 reflete a T5 implementada.
- `??`: `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.pdf` (não rastreado
  de propósito, decisão do autor).
- `.agents/skills/` e `skills-lock.json`: ignorados pelo git.

## Artefatos do graphify

- **Graphify indisponível** — MCP removido da config no PR #78; ferramentas
  não presentes nesta sessão. Nós/arestas/comunidades: **não verificado**.
- `graphify-out/` LOCAL existe (grafo de 2026-09-21, commit `5845358f`) e é
  ignorado por design — não remover do `.gitignore` nem comitar.
- Codegraph (substituto de leitura estrutural): índice local em
  `.codegraph/codegraph.db`; frescor não verificado nesta sessão (sem editas
  de código, deve estar atual).

## Documentos de projeto relevantes

- **Épico**: `docs/specs/features/seguranca-sweep/{spec,design,tasks}.md` —
  tasks.md com T1–T3 `[x]`; design.md doc-drift RESOLVIDO na sessão de
  2026-11-30 (regex §T3 + assinatura da purga).
- **ADRs**: `docs/adr/seguranca-sweep-t{1,2,3}-*-self-review.md` — ADR da T3
  editado em 2026-11-30 (§2.1 ordem CNPJ↔CPF; §4 limitação TLD IDN).
- **Projeto**: `docs/specs/project/{PROJECT,ROADMAP,STATE}.md`.
- **Codebase**: `docs/specs/codebase/TESTING.md` (matriz Postgres).
- **Memória**: `.opencode/LESSONS.md` (até L-058, consolidada ~40 linhas;
  nenhuma lição nova nesta sessão).
- **Config**: `AGENTS.md`, `README.md`, `Makefile` intocados; `opencode.json`
  com codegraph MCP — commitado em `8f2c097`.
- **Skills**: `.opencode/skills/{build-with-tests,code-reviewer,feature-factory,
  git-workflow,ship-feature,write-fluid-hybrid-adr}` canônicas.
- **Código tocado (sessão de 2026-11-30)**: `src/gestlog/audit/retencao.py`,
  `src/gestlog/privacy/redacao.py`, `tests/audit/test_retencao.py`.

---

# Histórico (sessões anteriores, resumido)

- **2026-11-30 (T3, fechamento)**: consertos baratos do review do #83 em
  `4ac77ec` (rowcount, doc-drift, testes de isolamento/fail-safe); gate verde
  (663 passed, 99,10%) → CI verde → squash-merge PR #83 (`833c097`); branch de
  task apagada; lição L-058; LESSONS consolidada.
- **2026-11-26 (T3, parte 1)**: fix de e-mail Unicode (`9ffbbee`) + code
  review APPROVE do PR #83 (1 MEDIUM sancionado + 5 LOW). Handoff gravado.
- **2026-11-25/26 (épico T1–T3)**: T1 quota/metering (PR #81) e T2 identidade
  (PR #82) mergeados; T3 PII/LGPD commitado na task branch (redação PII,
  purga de convites, fail-safe retention, migração `f3c4d5e6f7a8`). LESSONS
  até L-057 (L-052 downgrade pai, L-053 stash/restore, L-054 tool call fake
  canônica, L-055 diff cross-EOL, L-056 IntegrityError em rotas).
- **2026-11-25 (skills)**: skills mattpocock 39→14 em `.agents/skills/`
  (git-ignoradas); L-051; commit `2f3550e` em `main`.
- **2026-11-06**: quitação D1–D7 via PRs #78/#79/#80. Lições L-045..L-050.
- **2026-10-26**: endurecimento da allowlist do revisor (#77); L-043.
- **2026-10-22**: débito Postgres no CI (matriz de dialetos, PR #74); L-040/L-039.
- **2026-10-07**: AD-027 quitado (FKs de `user.id` → GUID, PR #73).
- **2026-09-30**: relatórios operacionais (#66) + release v0.4.0 (#67); FU-1 (#68).
- **2026-09-18**: F1 completa (34/34) + release v0.1.0.
