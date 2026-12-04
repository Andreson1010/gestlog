# Contexto da Sessão — release v0.5.0 do épico seguranca-sweep (epic closed)

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-12-04.
> Branch: `main` · HEAD: `d76da55` · working copy limpa exceto 1 `??`.

## Estado atual

- **gestlog**: multiagente LangGraph (supervisor + transporte/fornecedores/estoque),
  FastAPI + Jinja2/HTMX/SSE + Postgres (`empresa_id`) + FastAPI Users. Versão **0.5.0**
  (`pyproject.toml`/`uv.lock` bumpados).
- **ÉPICO seguranca-sweep FECHADO E RELEASED** (`main` nunca recebeu push direto de task):
  - D1–D7: #78/#79/#80 · T1–T6: #81–#86 · ACEITA: #87 · release: #88 — todos CI 2/2 verde.
  - Todas as Success Criteria de `docs/specs/features/seguranca-sweep/spec.md` `[x]`.
  - Tag **`v0.5.0`** pushada em `2271de9`.
- **Main local** (`0b4bfa3` merge de sincronização + `d76da55` memória) pushada:
  `origin/main` = `d76da55`. O `2f3550e` nunca pushado em main foi absorvido por
  `git merge -X theirs` (árvores verificadas idênticas; ver L-067).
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

1. **Decisões do usuário (pendentes)**: (a) `bash "*": "ask"` → `deny` no
   `opencode.json` (risco L-040, achado Minor do review #87); (b) instalar as
   16 skills restantes de `intense-visions/harness-engineering`; (c) limpar
   branches locais antigas (`feat/d2d4-texto-carimbo-feedback`, `feat/f1-fase1`,
   `feat/f1-fase2`, `feat/seguranca-sweep`).
2. Roadmap pós-v0.5.0: ver `docs/specs/project/{ROADMAP,STATE}.md` (não tocados
   nesta sessão — próximo épico a definir com o usuário).

## WIP local (não commitado)

- `??`: `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md` (convertido do
  PDF nesta sessão; não rastreado de propósito, decisão do autor). Nada mais.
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
