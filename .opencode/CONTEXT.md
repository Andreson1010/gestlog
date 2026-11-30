# Contexto da Sessão — épico seguranca-sweep: T3 (PR #83) MERGEADA

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-11-30.
> Branch: `feat/seguranca-sweep` · HEAD: `833c097`

## Estado atual

- **gestlog**: multiagente LangGraph (supervisor + transporte/fornecedores/estoque),
  FastAPI + Jinja2/HTMX/SSE + Postgres (`empresa_id`) + FastAPI Users.
- `main` @ `2f3550e` (ahead 1 de origin). Tags `v0.1.0`..`v0.4.0`.
- **ÉPICO ATIVO `feat/seguranca-sweep`**: T1 (#81), T2 (#82) e **T3 (#83)
  MERGEADAS** (squash `833c097`; branch `feat/sec-t03-pii` apagada local e
  remota). Próxima: **T5 → T4 → T6 → ACEITA**.
- **Gates**: suite completa verde (2026-11-30): **663 passed, 3 skipped,
  99,10% cobertura** via `wsl -d Ubuntu` (L-057); black/ruff limpos; CI do PR
  #83 verde nos 2 jobs (pytest Postgres incluído).
- **Modelos (tudo pago)**: builders/default `opencode-go/glm-5.3-flash`; revisor
  `code-reviewer-agent` em `opencode-go/deepseek-v4.1-flash`.
- **Harness de dev**: `http://127.0.0.1:8000` (login `demo@gestlog.local` /
  `demo12345`), `serve_dev.py` fora do repo.
- **Codegraph MCP** ativo (`opencode.json`, commit `8f2c097` via T3); índice
  local em `.codegraph/` (git-ignorado, com `.gitignore` interno protetor).
- Handoff/LESSONS commitados localmente na integração (NÃO empurrados) —
  entram no PR da T5.

## O que foi feito nesta sessão (2026-11-30) — CONCLUÍDO

- `/start` leu o handoff e validou contra o repo; divergências corrigidas no
  arquivo (HEAD avançado, WIP do codegraph não listado).
- **WIP do codegraph resolvido**: commit `8f2c097` (chore) — registro do MCP
  `codegraph` em `opencode.json` + `.codegraph/` no `.gitignore`.
- **Caminho "a" escolhido pelo autor**: consertos baratos do review do #83
  antes do merge. Consertos em `4ac77ec`:
  - `max(0, rowcount)` em `retencao.py:55` (evita propagar -1);
  - doc-drift `design.md` — regex Unicode do `_EMAIL` e assinatura real de
    `purgar_emails_de_convites(session, empresa_id, agora)`;
  - docstring `_regras`/ADR corrigidos — ordem CNPJ↔CPF reclassificada como
    defesa de documentação (máscaras disjuntas pelo `\b`); discriminante
    comportamental real é `test_telefone_sem_mascara_de_onze_digitos_vira_documento`;
  - limitação TLD IDN (`ana@empresa.рф`) documentada no ADR §4 (backlog);
  - testes novos: `test_purgar_emails_de_convites_isola_entre_empresas` e
    `test_excecao_inesperada_propaga_e_nada_e_commitado` (fail-closed, sem
    commit parcial).
- Gate local verde (663 passed, 99,10%) → CI verde (2 jobs) → **squash-merge
  do PR #83** (`833c097`) → branch de task apagada (local + remota).
- Handoff preservado na troca de branch por cópia byte-a-byte (checkout abortou
  com CONTEXT.md sujo — lição L-058).
- Lição nova registrada: **L-058**; LESSONS consolidada (detalhadas L-056..058,
  resto em uma linha, ~40 linhas).

## Decisões e regras (não esquecer)

- **Gate local**: sempre WSL2 (`wsl -d Ubuntu bash -lc "cd /mnt/c/Users/ander/
  8_projetos/gestlog && uv run ..."` — caminho COM `/Users/`); host Windows
  bloqueado pelo SAC (L-035). `uv run` direto falha se o `.venv` estiver
  desatualizado — rodar `uv sync --extra dev` antes.
- **Git**: estado do working copy verificado pelo git do HOST — diff/stat do
  WSL em repo Windows é ruído CRLF em massa (L-055).
- **Editar arquivos** SEM cmdlets de conteúdo pwsh (L-050) — usar Read/Edit/Write.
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

- Nada — handoff e LESSONS commitados localmente (commit de memória desta
  sessão; entra no PR da T5). `main`/integração: o commit local NÃO está
  empurrado.
- `??`: `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.pdf` (não rastreado
  de propósito, decisão do autor).
- `.agents/skills/` e `skills-lock.json`: ignorados pelo git.

## Artefatos do graphify

- **Graphify indisponível** — MCP removido da config no PR #78; ferramentas
  não presentes nesta sessão. Nós/arestas/comunidades: **não verificado**.
- `graphify-out/` LOCAL existe (grafo de 2026-09-21, commit `5845358f`) e é
  ignorado por design — não remover do `.gitignore` nem comitar.
- Codegraph (substituto de leitura estrutural): índice local fresco em
  `.codegraph/codegraph.db` (~10 MB); consultas via `codegraph_codegraph_explore`.

## Documentos de projeto relevantes

- **Épico**: `docs/specs/features/seguranca-sweep/{spec,design,tasks}.md` —
  tasks.md com T1–T3 `[x]`; design.md doc-drift RESOLVIDO nesta sessão
  (regex §T3 + assinatura da purga).
- **ADRs**: `docs/adr/seguranca-sweep-t{1,2,3}-*-self-review.md` — ADR da T3
  editado nesta sessão (§2.1 ordem CNPJ↔CPF corrigida; §4 limitação TLD IDN).
- **Projeto**: `docs/specs/project/{PROJECT,ROADMAP,STATE}.md`.
- **Codebase**: `docs/specs/codebase/TESTING.md` (matriz Postgres).
- **Memória**: `.opencode/LESSONS.md` (até L-058, consolidada ~40 linhas).
- **Config**: `AGENTS.md`, `README.md`, `Makefile` intocados; `opencode.json`
  alterado (codegraph MCP) — commitado em `8f2c097`.
- **Skills**: `.opencode/skills/{build-with-tests,code-reviewer,feature-factory,
  git-workflow,ship-feature,write-fluid-hybrid-adr}` canônicas.
- **Código tocado nesta sessão**: `src/gestlog/audit/retencao.py`,
  `src/gestlog/privacy/redacao.py`, `tests/audit/test_retencao.py`.

---

# Histórico (sessões anteriores, resumido)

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
