# Contexto da Sessão — F2b Phase 1 concluída (T1–T4)

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-12-08.
> Branch: `feat/f2b-tools-escrita` · HEAD: `2e862c8` · working copy: limpa (1 arquivo WIP — ver abaixo).

## Estado atual

- **gestlog**: multiagente LangGraph + FastAPI/Jinja/HTMX/SSE + Postgres
  (`empresa_id`) + FastAPI Users. Suite **695 passed, 3 skipped, 99,08%**
  (WSL2, gates verdes nesta sessão).
- **Épico F2b (tools de escrita HITL, AD-010) — Phase 1 COMPLETA** (T1–T4
  mergeadas na integração; issues #89–#92 fechadas; board T1–T4 = `Feito`):
  - T1 `get_sync_session` → `web/deps.py` — PR #108 (merge 2026-12-07);
  - T2 migração `origem`/`ferramenta`/`parametros` em `item_correcao`
    (`78fa1d59498d`; índice de dedup avaliado e NÃO criado — decisão 5) —
    PR #109 (merge 2026-12-08);
  - T3 mocks `TOOLS` escopados ao REPL read-only (decisão 6/F2B-26, teste de
    contrato com as 9 tools de ação do AD-010) — PR #111 (merge 2026-12-08);
  - T4 registro documental da quitação de dívidas (STATE/ROADMAP) —
    PR #112 (merge 2026-12-08).
- **Board GitHub Projects (Project #4)**: T1–T4 `Feito`, T5–T19 `Backlog`;
  workflow "Item closed" → `Feito` funcionando (issue fechada manualmente após
  merge, pois o PR vai contra a branch de integração).
- **`main` = `8ffba46`** (PR #110 — chore de memória de sessão: regra de fluxo
  do board no AGENTS.md, lições L-070..L-073, guia de segurança). `main` NÃO
  tem os 4 commits de task (estão na integração; PR de release no fim).
- Toda task passou por: self-review (`developer-self-reviewer` + ADR em
  `docs/adr/f2b-tXX-*-self-review.md`) → PR → code review independente
  (`code-reviewer-agent`, APPROVE com Lows corrigidos no mesmo PR) →
  squash-merge → issue fechada manualmente.

## O que foi feito nesta sessão

- **Retomada pós-desligamento acidental (2026-12-07)**: sessão de ontem
  terminou no meio da T2; recuperei estado (commit 759f540 já pushado, PR
  pendente) e concluí T2 de ponta a ponta.
- **T2**: gates (17 passed/1 skipped migrações; full 694; black/ruff verdes) +
  self-review (3 minors corrigidos, lição L-073) + PR #109 + review
  independente (4 LOW corrigidos) + merge + issue #90 fechada.
- **T3**: implementação (docstrings decisão 6/F2B-26 em
  `tools/{inventory,suppliers,transport,__init__}.py` + teste de contrato em
  `tests/test_tools.py` com `READ_ONLY_MOCK` e `TOOLS_ACAO_AD010`) + self-review
  (contrato fortalecido: união == universo de 10 nomes) + PR #111 + review
  (1 LOW: docstring `__init__.py` qualificada) + merge + issue #91 fechada.
- **T4**: docs-only (STATE.md cabeçalho F2b em execução + dívidas quitadas com
  evidência; ROADMAP.md seção F2b "EM EXECUÇÃO") + self-review de fatos (3
  minors) + PR #112 + review (1 MEDIUM: `695 passed` não pertencia ao release
  v0.5.0, que entregou 693 — corrigido; 3 LOW) + merge + issue #92 fechada.
- **Chore #110 mergeado em `main`**: regra "Backlog antes de Pronto" no
  AGENTS.md, skills atualizados, guia de segurança commitado, L-070..L-072.
- **venv reconstruído** no WSL (`rm -rf .venv && uv sync --extra dev`) — o
  `uv run` do Windows deixou o `.venv` inválido (`.venv\lib64`); recorrência
  da L-070 registrada com a causa raiz.
- **Achado**: o código da T3 de ontem foi PERDIDO no desligamento (a lição
  L-070 sobreviveu, o código não) — T3 refeita do zero nesta sessão.

## Decisões e regras (não esquecer)

- **Regra de Fluxo do Board (AGENTS.md, PR #110)**: item novo entra em
  `Backlog`; `Pronto` só com os 4 critérios; ciclo completo
  branch→`Em progresso`, PR→`Em review`, merge→`Feito`. Board é visão,
  `tasks.md` comanda.
- `Fixes #N` não fecha issue em PR contra branch de integração — fechar
  manualmente após o merge (o workflow "Item closed" move o card).
- Gate local: WSL2 (`wsl -d Ubuntu -e bash -lc "cd /mnt/c/... && uv run ..."`);
  ao retomar sessão, `uv sync --extra dev` ANTES do primeiro gate (L-070);
  NUNCA rode `uv run` pelo Windows neste repo (quebra o `.venv`).
- Testes de migração: 1 asserção por coluna em `upgrade` E `downgrade` (L-037);
  semeadura no PAI da revisão para provar backfill (L-052/L-060).
- SQL bruto (`text()`) não aplica processor do SQLAlchemy: JSON volta `dict`
  no Postgres, `str` no SQLite — anotações de teste verdadeiras para os dois
  dialetos (L-073).
- Checkbox `[x]` só com código escrito E gate verde (L-044/45, recorrência
  hoje no item "Calibrar KPIs" — revertido).
- `tasks.md` e testes no mesmo PR da task; ADR de self-review junto;
  lições/LESSONS NÃO entram no PR de task (ficam para chore de sessão).

## Próximos passos / bloqueios

1. **T5 — registro declarativo de materialização** (`src/gestlog/correcoes/
   materiaizacao.py`): `ClasseEfeito` (Literal), `DeclaracaoTool` (frozen
   dataclass: `ferramenta`, `dominio`, `classe`, `campos_alvo`, chave natural),
   `CATALOGO_ACAO` com as 9 declarações do design, `declaracao(ferramenta)`.
   Spec: `tasks.md:153-190`; design: seção 4 + tabela de semântica por tool
   (`spec.md:204-216`).
2. Depois: T6–T8 fábricas de tools de ação (estoque/transporte/fornecedores,
   **parallel OK**) → Phase 3 T9–T12 (captura no grafo) → Phase 4 T13–T15
   (executor/fila web/guardas) → Phase 5 T16–T19 (contrato, E2E P1/P2, gate
   final + release).
3. Dívida pré-existente registrada nas ADRs de T3: `build_inventory_tools`
   (~96 linhas) e `build_supplier_tools` (~67) acima do teto de 50 — task de
   refactor própria, fora da F2b.
4. Pendências menores do usuário (de sessões anteriores, não verificadas):
   `bash "*": "ask"` → `deny` no `opencode.json`; poda de branches remotas.

## WIP local (não commitado)

- `.opencode/LESSONS.md` — consolidado nesta sessão (base = versão da `main`
  via #110 + recorrência da L-044/45 em 2026-12-08; podado ao teto). Commitar
  na próxima sessão via chore PR para `main` (NÃO direto; NÃO incluir em PR de
  task).
- Nada mais — working tree limpa em `feat/f2b-tools-escrita` (HEAD `2e862c8`,
  em par com `origin/feat/f2b-tools-escrita`).

## Artefatos do graphify

- **Graphify indisponível** — MCP removido da config no PR #78 (sem
  `graphify_*` acessível nesta sessão). Números de nós/arestas/comunidades:
  **não verificado**.
- Substituto em uso: codegraph (`codegraph_explore` — usado para mapear
  `TOOLS`/fábricas/fornecedores do épicos F1/F2b nesta sessão).
- `graphify-out/` LOCAL é ignorado por design — não remover do `.gitignore`.

## Documentos de projeto relevantes

- **Mudaram nesta sessão** (via PRs #109/#111/#112, já na integração):
  `docs/specs/features/f2b-tools-escrita/tasks.md` (T2–T4 `[x]`),
  `docs/specs/project/{STATE,ROADMAP}.md` (F2b EM EXECUÇÃO, dívidas quitadas),
  `alembic/versions/78fa1d59498d_*.py` (novo), `src/gestlog/db/models.py`,
  `tests/test_migrations_acoes.py` (novo), `tests/test_tools.py`,
  `src/gestlog/tools/{__init__,inventory,suppliers,transport}.py`,
  `docs/adr/f2b-t0{2,3,4}-*-self-review.md` (novos).
- **Mudaram via #110 (main)**: `AGENTS.md` (Regra de Fluxo do Board),
  `.opencode/skills/{feature-factory,ship-feature}/SKILL.md`,
  `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md` (novo),
  `.opencode/LESSONS.md`, `.opencode/CONTEXT.md`.
- **Referência para T5–T8**: `docs/specs/features/f2b-tools-escrita/{design,spec}.md`
  (catálogo 9 tools: `spec.md:204-212`; semântica por tool: decisão 2;
  fábricas: design seção 4), `src/gestlog/correcoes/servico.py` (F2),
  `src/gestlog/copilot/service.py` (`tools_por_dominio`).
- **Intocados**: `README.md`, `Makefile`, `pyproject.toml`.

---

# Histórico (sessões anteriores, resumido)

- **2026-12-07 (handoff + arranque F2b)**: board configurado pelo usuário;
  sequência F2b→F2c→F3→F4 (L-069); story da F2b aprovada (Checkpoint 1/2
  fechados); T1 concluída (PR #108, issue #89); L-069..L-071.
- **2026-12-05 (security baseline)**: L-068 gravada; baseline no
  `ship-feature` (`9de57fe`).
- **2026-12-04 (release v0.5.0)**: épico seguranca-sweep fechado (PRs #78–#88,
  tag `v0.5.0`; 693 passed); L-066/L-067.
- **2026-12-03 (harness)**: MCP playwright removido; chrome-devtools restrito
  por agente; L-065.
- **2026-11/12 (épico T4-T6 + ACEITA)**: PRs #84–#87; aceitação do turno
  seguro; L-059..L-066.
- **2026-11-06 (D1–D7)**: PRs #78/#79/#80; L-045..L-050.
- **2026-10-26/22**: allowlist do revisor (#77); débito Postgres no CI (#74);
  L-038..L-043.
- **2026-09-30**: relatórios operacionais (#66) + release v0.4.0 (#67).
- **2026-09-27**: release F2 HITL v0.3.0 (PR #61) — épico fechado.
- **2026-09-18**: F1 completa (34/34) + release v0.1.0; L-029..L-037.
