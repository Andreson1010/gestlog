# Contexto da Sessão — definição do próximo épico F2 (HITL) pós-v0.5.0

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-12-05.
> Branch: `main` · HEAD: `9de57fe` · working copy: 1 `M` (CONTEXT.md) + 1 `??`.

## Estado atual

- **gestlog**: multiagente LangGraph (supervisor + transporte/fornecedores/estoque),
  FastAPI + Jinja2/HTMX/SSE + Postgres (`empresa_id`) + FastAPI Users. Versão **0.5.0**
  (`pyproject.toml`/`uv.lock` bumpados).
- **ÉPICO seguranca-sweep FECHADO E RELEASED** (`main` nunca recebeu push direto de task):
  - D1–D7: #78/#79/#80 · T1–T6: #81–#86 · ACEITA: #87 · release: #88 — todos CI 2/2 verde.
  - Todas as Success Criteria de `docs/specs/features/seguranca-sweep/spec.md` `[x]`.
  - Tag **`v0.5.0`** pushada em `2271de9`.
- **Main local = origin/main = `9de57fe`** (`0b4bfa3` merge + `d76da55` memória +
  `3b5d562` handoff + `9de57fe` L-068/ship-feature — tudo pushado). O `2f3550e`
  nunca pushado em main foi absorvido por `git merge -X theirs` (árvores
  idênticas; ver L-067).
- Gates: suite 693 passed, 3 skipped, 99,08% (local WSL2 + Postgres no CI, PR #87/#88).
- Migrações em `main`: `5f1c4d61cc86` → … → `f4d5e6f7a8b9` (4, encadeadas).

## O que foi feito nesta sessão

- **ACEITA (PR #87)**: `tests/acceptance/test_seguranca_sweep.py` — 2 testes
  ponta-a-ponta do turno seguro (padrão `db_session` + `fake_model_cls`):
  1. `test_turno_seguro_encadeia_redacao_quota_conversa_fontes_uso_e_auditoria`
     (PII não chega ao modelo/histórico; conversa ÚNICA I-9; fontes T4; metering C-1;
     auditoria `pergunta` + `recomendacao`).
  2. `test_quota_da_empresa_b_bloqueia_antes_do_modelo_sem_afetar_empresa_a`
     (semente imune a virada de mês; bloqueio antes do LLM; EDG-02).
- Self-review (fase 5.5): ADR `docs/adr/aceita-self-review.md`; teste 66→47 linhas
  via `_assert_pii_redigida` + `_assert_auditoria` + `_segundo_turno_na_mesma_conversa`.
- Code review independente (PR #87): 0 Critical, 1 Important (checkbox de gate
  antecipado) + 6 Minor → Important + 4 corrigidos; re-review apanhou RECORRÊNCIA
  do L-066 (52 linhas) → `_assert_auditoria` extraído. Minor deixados p/ o usuário.
- Mapa discriminante C-1+I-1..I-13 verificado via `git grep` (23 nomes; 2 corrigidos:
  `test_prod_rejeita_segredo_de_dev`+`_curto`, `test_tokens_sem_metadata...` em
  `tests/agents/test_base.py`) e gravado no Success Criteria do spec.
- **Release (PR #88)**: bump 0.5.0, squash-merge em `main`, tag `v0.5.0`, branches
  `feat/sec-aceita`/`release/v0.5.0` apagadas.

## Decisões e regras (não esquecer)

- Gate local: WSL2 (`wsl -d Ubuntu bash -lc "cd /mnt/c/Users/ander/8_projetos/
  gestlog && uv run ..."`); `make` NÃO existe no WSL — comandos individuais.
- `rg`/heredoc não existem no pwsh (L-034) — `git grep` + `--body-file` no `gh`.
- Linters não medem teto de linhas — re-medir função por AST após QUALQUER
  edição (L-066, com recorrência comprovada nesta sessão).
- `git reset --hard` é DENY (L-043): alinhar main com `git merge -X theirs` +
  `git diff origin/main HEAD` vazio (L-067).
- Checkbox `[x]` só com código escrito E gate verde (L-044/45).
- Editar arquivos via Read/Edit/Write; nunca cmdlets de conteúdo pwsh (L-050).
- Codegraph: `codegraph_codegraph_explore` é a primeira ferramenta de leitura.

## Próximos passos / bloqueios

-1. **GitHub Projects (board kanban) — PRONTO**: decisão 2026-12-05 — adotado
   GitHub Projects (Jira via Atlassian MCP descartado; ADR
   `docs/adr/board-github-projects-kanban.md`, commit `9726788`). Skills
   `feature-factory` (Board Sync após Checkpoint 2) e `ship-feature` (PR com
   `Fixes #N`) integradas. Quadro criado e configurado via `gh project` +
   GraphQL: **Project #4 "gestlog"** — https://github.com/users/Andreson1010/projects/4
   — Status com colunas `Backlog | Pronto | Em progresso | Em review | Feito`,
   linkado ao repo `Andreson1010/gestlog`; escopo `project,read:project`
   concedido no `gh` do host. Board Sync estendido (commit `1853388`): issues
   criadas na ORDEM do Execution Plan (topo do Backlog = fila) + links
   `Blocked by` derivados do DAG do `tasks.md`. Treino do usuário: cartão
   "TREINO" criado no quadro para praticar arrastar (apagar depois).
   **Setup one-time que só a UI faz** (pedir ao usuário): no quadro → Settings
   → Workflows → "Item closed" → setar status `Feito` (é o que move o cartão
   no squash-merge do `Fixes #N`).
0. **Feito nesta sessão (2026-12-05)**: (i) artefatos do `ship-feature/SKILL.md`
   limpos (restou o baseline de segurança da L-068); LESSONS.md + SKILL.md em
   `9de57fe`; (ii) **4 branches locais antigas apagadas** (todas squash-mergadas,
   conteúdo em `main` via #79/#87/release v0.1.0 — `-D` por causa do squash);
   (iii) decisão (b) fechada: **NÃO instalar** skills de
   `harness-engineering` (plataforma genérica duplica o pipeline próprio;
   skills amarradas ao CLI/MCP `.harness/` seriam mortas).
1. **CORREÇÃO (2026-12-05): a F2 (HITL escrita com aprovação) JÁ FOI
   ENTREGUE** — release `f0f6ddd` (v0.3.0, PR #61, ~2026-09-27), T1–T12 ✅ em
   `docs/specs/features/f2-hitl/tasks.md`. Entregue: listagem de cadastros
   incompletos, sugestão explicada, aprovar/rejeitar com `PAPEIS_APROVADORES`,
   escrita materializada com auditoria, retenção — `src/gestlog/correcoes/`,
   `web/correcoes.py`, modelo `ItemCorrecao`, aceitação
   `tests/acceptance/test_f2_hitl_{decisao,trilha}.py`. A definição de épico
   feita hoje neste arquivo estava baseada em ROADMAP/STATE obsoletos.
   **O que FICOU FORA da F2 (Out of Scope do spec) e vira candidato a épico:**
   (a) demais tools de escrita/ação do AD-010 (estoque/transporte/fornecedores)
   — "incrementos seguintes"; (b) envio externo de `enviar_resposta_logistica`;
   (c) correção de documentos (regras indefinidas); (d) F3 conectores de API;
   (e) F4 alertas proativos.
   **PRÓXIMO ÉPICO: A RE-DEFINIR com o usuário** — os gates (spec + outcome)
   e as 3 dívidas técnicas continuam acordados como arranque, em QUALQUER
   épico escolhido.
2. **Decisões do usuário ainda pendentes**: (a) `bash "*": "ask"` → `deny` no
   `opencode.json` (risco L-040, achado Minor do review #87).
3. Branches REMOTAS antigas (mesmas 4 + `origin/feat/ui-beautifului` se existir)
   ainda não apagadas — decidir se poda também.

## WIP local (não commitado)

- `M .opencode/CONTEXT.md`: este handoff, atualizado pela sessão.
- `??`: `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md` (convertido do
  PDF; não rastreado de propósito, decisão do autor).
- `.agents/skills/`, `skills-lock.json`, `.playwright-mcp/`: ignorados pelo git.

## Artefatos do graphify

- **Graphify indisponível** — MCP removido da config no PR #78; ferramentas não
  presentes nesta sessão. Nós/arestas/comunidades: **não verificado**.
- `graphify-out/` LOCAL existe (grafo de 2026-09-21) e é ignorado por design —
  não remover do `.gitignore` nem comitar.
- Substituto em uso: codegraph (índice fresco nos módulos explorados nesta sessão).

## Documentos de projeto relevantes

- **Épico (fechado)**: `docs/specs/features/seguranca-sweep/{spec,design,tasks.md}`
  (7/7 tasks `[x]`; Success Criteria completo).
- **ADRs desta sessão**: `docs/adr/aceita-self-review.md` (+ T1–T6 de PRs anteriores).
- **Memória**: `.opencode/LESSONS.md` (L-066/L-067 no topo; consolidado, 40 linhas).
- **Config de agentes**: `opencode.json`, `.opencode/agent/*.md`,
  `.opencode/skills/feature-factory/SKILL.md` (atualizados nesta sessão, no PR #87).
- **Intocados**: `AGENTS.md`, `README.md`, `Makefile`, `docs/specs/project/*`.

---

# Histórico (sessões anteriores, resumido)

- **2026-12-03 (harness)**: MCP playwright removido; chrome-devtools restrito
  por agente (V2); bloco `permission` resgatado de dentro de `mcp`; L-065.
- **2026-12-01 (épico T4+T5+T6)**: PRs #84/#85/#86; 691 passed, 99,08%; L-059..L-064.
- **2026-11-25/30 (T1–T3)**: T1 quota/metering (#81), T2 identidade (#82), T3 PII/LGPD (#83).
- **2026-11-25 (skills)**: skills mattpocock 39→14 (`2f3550e`).
- **2026-11-06**: D1–D7 via PRs #78/#79/#80. Lições L-045..L-050.
- **2026-10-26**: endurecimento da allowlist do revisor (#77); L-043.
- **2026-10-22**: débito Postgres no CI (PR #74); L-039/L-040.
- **2026-10-07**: AD-027 quitado (FKs → GUID, PR #73); L-037.
- **2026-09-30**: relatórios operacionais (#66) + release v0.4.0 (#67); FU-1 (#68).
- **2026-09-18**: F1 completa (34/34) + release v0.1.0.
