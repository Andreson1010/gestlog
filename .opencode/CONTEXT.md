# Contexto da Sessão — board GitHub Projects + roadmap F2b→F2c→F3→F4 + story da F2b

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-12-05.
> Branch: `main` · HEAD: `f2e64be` · working copy: 2 `??` (ver "WIP local").

## Estado atual

- **gestlog**: multiagente LangGraph + FastAPI/Jinja/HTMX/SSE + Postgres
  (`empresa_id`) + FastAPI Users. Versão 0.5.0. Suite 693 passed, 99,08%
  (estado da v0.5.0; código não tocado nesta sessão — nenhum gate rodado
  porque nada de src/ mudou).
- **Histórico de releases**: v0.1.0 F1 · v0.2.0 UI · **v0.3.0 F2 HITL (correções
  de cadastro, `correcoes/` em produção)** · v0.4.0 relatórios · v0.5.0
  seguranca-sweep. **A F2 JÁ FOI ENTREGUE** — descoberta/correção desta sessão.
- **Board GitHub Projects (Project #4) OPERACIONAL**:
  https://github.com/users/Andreson1010/projects/4 — colunas `Backlog | Pronto |
  Em progresso | Em review | Feito` (via GraphQL), linkado ao repo, workflow
  "Item closed" → `Feito` ativado na UI pelo usuário, cartão de treino apagado.
  Escopo `project,read:project` concedido no `gh` do host.
- **Sequência de épicos acordada**: **F2b (tools de escrita HITL, AD-010) →
  F2c (envio externo) → F3 (conectores) → F4 (alertas)** — ROADMAP.md
  atualizado, M2 marcado [ENTREGUE].
- **F2b em andamento — Checkpoints 1 e 2 FECHADOS (2026-12-07)**: researcher ✅ +
  story-writer ✅ + **story APROVADA com as 7 decisões** (gravadas em
  `story.md`) + spec-writer ✅ (**spec.md 28 requisitos / design.md /
  tasks.md 19 tasks em 5 fases; gate de rastreabilidade PASS**) + **spec
  APROVADA pelo usuário (Checkpoint 2)**. Semântica por tool aprovada:
  mutação de dado = gerenciar_inventario/qualidade, organizar_envio,
  gerenciar_manuseio_especial, processar_devolucoes, regularizar_fornecedor;
  evento operacional = escalar/coordenar_operacoes, gerenciar_disrupcoes.
  **Próximo: builders (backend-builder primeiro).**

## O que foi feito nesta sessão

- **Segurança (L-068)**: SKILL.md da `ship-feature` limpo de artefatos de
  conversão (restou baseline de segurança) + LESSONS.md commitados `9de57fe`.
- **Decisão (b) fechada**: NÃO instalar skills do `harness-engineering` —
  plataforma genérica duplica o pipeline próprio; skills amarradas ao CLI/MCP
  `.harness/` seriam mortas (`f2f08f8`).
- **Correção de registro (L-069)**: "próximo épico F2" estava errado — F2 já
  entregue em v0.3.0; STATE.md/ROADMAP.md/CONTEXT.md retificados (`b7f32db`).
- **Board**: ADR `docs/adr/board-github-projects-kanban.md` + skills integradas
  (`feature-factory` Board Sync com ordenação do plano + links `Blocked by` do
  DAG; `ship-feature` exige `Fixes #N` no PR) — commits `9726788`, `1853388`,
  `fafed40`, `ccc5d82`. Board criado/configurado; usuário fez o setup da UI.
- **4 branches locais antigas apagadas** (squash-mergadas; `-D` por causa do
  squash).
- **Sequência de épicos** registrada em ROADMAP/STATE (`8d5c5a6`).
- **F2b iniciado**: researcher + story-writer rodados; story salva como
  rascunho NÃO commitado (Checkpoint 1).

## Decisões e regras (não esquecer)

- **L-069 (nova)**: antes de definir próximo épico/estado, verificar código e
  histórico git — docs de planejamento podem estar obsoletos por meses.
- Gate local: WSL2; `make` não existe no WSL; `rg`/heredoc não existem no pwsh.
- Linters não medem teto de linhas — medir por AST após QUALQUER edição (L-066).
- `git reset --hard` é DENY (L-043); editar via Read/Edit/Write, nunca cmdlets
  de conteúdo pwsh (L-050); tool call fake tem `{"name","args","id","type"}` (L-054).
- **Regra de Fluxo do Board (L-071)**: todo item novo entra em `Backlog`;
  promoção a `Pronto` só com os 4 critérios do AGENTS.md; ciclo completo
  branch→`Em progresso`, PR→`Em review`, merge→`Feito` (`Fixes #N` + workflow
  "Item closed"). Board é visão, repo é a fonte de verdade.
- Checkbox `[x]` só com código escrito E gate verde (L-044/45).

## Próximos passos / bloqueios

1. **F2b — execução**: builders sobre a spec aprovada
   (`docs/specs/features/f2b-tools-escrita/{spec,design,tasks}.md`).
   Backend-builder primeiro, depois frontend-builder. Fluxo do épico:
   branch de integração + PR por task (AGENTS.md "Fluxo da feature").
   - **Board Sync FEITO (2026-12-07)**: issues #89–#107 no Project 4 (T1..T19),
     ordem do plano (T1 no topo), **T1 em `Feito`** (PR #108 mergeado,
     self-review ✅ + code review independente APROVADO, issue #89 fechada),
     **T2–T19 em `Backlog`** (regra L-071 — nunca direto em `Pronto`),
     41 links `Blocked by` do DAG.
     Mapa task→issue: T1 #89 · T2 #90 · T3 #91 · T4 #92 · T5 #93 · T6 #94 ·
     T7 #95 · T8 #96 · T9 #97 · T10 #98 · T11 #99 · T12 #100 · T13 #101 ·
     T14 #102 · T15 #103 · T16 #104 · T17 #105 · T18 #106 · T19 #107.
     **`Fixes #N` só fecha issue no PR para `main`** — nos PRs de task
     (integração), fechar a issue manualmente no merge; `Feito` vem do
     workflow "Item closed".
   - Branch de integração: `feat/f2b-tools-escrita` (de `main`).
- Arranque embutido do épico (acordado): gate de spec no `spec-writer` +
  subagente `outcome-verifier` + dívidas (`get_sync_session` → `web/deps.py`,
  mocks `TOOLS` dos módulos; a constraint de `conversation` já existe em
  modelo+migração, quitar o registro).
2. **Pendências menores do usuário**: (a) `bash "*": "ask"` → `deny` no
   `opencode.json`; (b) branches REMOTAS antigas (podar?).
3. Ensino GitHub Projects: usuário fez o treino do board (aula dada no chat;
   workspace de lessons persistente NÃO criado — opcional).

## WIP local (não commitado)

- `?? docs/specs/features/f2b-tools-escrita/`: story.md da F2b (rascunho do
  Checkpoint 1 — comita só após aprovação, no PR da primeira task do épico).
- `?? docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md`: guia de segurança
  convertido do PDF (não rastreado de propósito, decisão do autor).
- `.agents/skills/`, `skills-lock.json`, `.playwright-mcp/`: ignorados.

## Artefatos do graphify

- **Graphify indisponível** — MCP removido da config no PR #78. Números de
  nós/arestas/comunidades: **não verificado** (ferramenta não presente).
- Substituto em uso: codegraph (usado nesta sessão para mapear o fluxo do
  copiloto, HITL da F2 e ferramentas).
- `graphify-out/` LOCAL é ignorado por design — não remover do `.gitignore`.

## Documentos de projeto relevantes

- **Mudaram nesta sessão**: `docs/specs/project/{ROADMAP,STATE}.md`
  (sequência F2b→F2c→F3→F4; M2 entregue); `docs/adr/board-github-projects-
  kanban.md` (novo); `.opencode/skills/{ship-feature,feature-factory}/SKILL.md`
  (baseline de segurança + Board Sync + `Fixes #N`); `.opencode/LESSONS.md`
  (L-069 no topo); `.opencode/CONTEXT.md` (este arquivo).
- **Novo (rascunho)**: `docs/specs/features/f2b-tools-escrita/story.md`.
- **Referência para a F2b**: `docs/specs/features/f1-mvp/design.md:166-234`
  (catálogo AD-010), `docs/specs/features/f2-hitl/{spec,design,tasks}.md`
  (infra HITL entregue), `src/gestlog/correcoes/servico.py`.
- **Intocados**: `AGENTS.md`, `README.md`, `Makefile`, `docs/business/`
  (apenas o ?? acima).

---

# Histórico (sessões anteriores, resumido)

- **2026-12-05 (security baseline)**: L-068 gravada; baseline de segurança no
  `ship-feature` (commit `9de57fe`).
- **2026-12-04 (release v0.5.0)**: épico seguranca-sweep fechado (PRs #78–#88,
  tag `v0.5.0`); L-066/L-067.
- **2026-12-03 (harness)**: MCP playwright removido; chrome-devtools restrito
  por agente; L-065.
- **2026-11/12 (épico T4-T6 + ACEITA)**: PRs #84–#87; aceitação do turno seguro;
  L-059..L-066.
- **2026-11-06 (D1–D7)**: PRs #78/#79/#80; L-045..L-050.
- **2026-10-26/22**: allowlist do revisor (#77); débito Postgres no CI (#74);
  L-038..L-043.
- **2026-09-30**: relatórios operacionais (#66) + release v0.4.0 (#67).
- **2026-09-27**: **release F2 HITL v0.3.0 (PR #61)** — epic já fechado.
- **2026-09-18**: F1 completa (34/34) + release v0.1.0; L-029..L-037.
