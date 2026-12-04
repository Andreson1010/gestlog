# Contexto da Sessão — RELEASE v0.5.0 FEITA: épico de segurança fechado

> Handoff persistente. `/end` grava, `/start` lê. Última atualização: 2026-12-04.
> Branch atual: **`main`** · `origin/main` = `2271de9` (squash do PR #88) ·
> **tag `v0.5.0` criada e pushada** em `2271de9`.
> Working copy: só `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md` `??`
> (intencional). Branches `feat/sec-aceita` e `release/v0.5.0` apagadas.
> **Main local tem commit de sincronização próprio (`0b4bfa3`, merge com
> `-X theirs` sobre `2f3550e` redundante) NÃO pushado** — a allowlist do
> revisor (L-043) bloqueia `git reset --hard`; conteúdo das árvores é
> IDÊNTICO ao `origin/main` (verificado por `git diff` vazio). Próximo
> `git pull` em main local vai divergir de novo; alinhar com
> `git reset --hard origin/main` NO HOST (pedir aval do usuário) ou aceitar
> o merge local recorrente.

## Estado atual

- **gestlog**: multiagente LangGraph (supervisor + transporte/fornecedores/estoque),
  FastAPI + Jinja2/HTMX/SSE + Postgres (`empresa_id`) + FastAPI Users.
- **ÉPICO FECHADO + RELEASED**: T1 (#81) a T6 (#86) + ACEITA (#87) + release
  (#88) — **v0.5.0**. Todas as Success Criteria do spec `[x]` (incl. gate nos
  dois dialetos). `pyproject.toml` em `0.5.0`.
- **ACEITA**: `tests/acceptance/test_seguranca_sweep.py` (2 testes, padrão
  `db_session` + `fake_model_cls` de `tests/copilot/test_service.py`):
  1. `test_turno_seguro_encadeia_redacao_quota_conversa_fontes_uso_e_auditoria` —
     dois turnos: PII não chega ao modelo/histórico (marcadores `[EMAIL]`/`[DOCUMENTO]`),
     conversa ÚNICA com 4 mensagens, `Recommendation.fontes == ["estoque"]`,
     `UsageRecord.tokens > 0`, auditoria com eventos `pergunta` + `recomendacao`.
  2. `test_quota_da_empresa_b_bloqueia_antes_do_modelo_sem_afetar_empresa_a` —
     semente de uso (created_at = now+1d, imune a virada de mês) bloqueia B ANTES
     do modelo (fake em silêncio, sem conversa, sem uso novo) e A responde (EDG-02).
- **ACEITA**: `tests/acceptance/test_seguranca_sweep.py` (2 testes, padrão
  `db_session` + `fake_model_cls` de `tests/copilot/test_service.py`):
  1. `test_turno_seguro_encadeia_redacao_quota_conversa_fontes_uso_e_auditoria` —
     dois turnos: PII não chega ao modelo/histórico (marcadores `[EMAIL]`/`[DOCUMENTO]`),
     conversa ÚNICA com 4 mensagens, `Recommendation.fontes == ["estoque"]`,
     `UsageRecord.tokens > 0`, auditoria com eventos `pergunta` + `recomendacao`.
  2. `test_quota_da_empresa_b_bloqueia_antes_do_modelo_sem_afetar_empresa_a` —
     semente de uso (created_at = now+1d, imune a virada de mês) bloqueia B ANTES
     do modelo (fake em silêncio, sem conversa, sem uso novo) e A responde (EDG-02).
- **Self-review (fase 5.5)**: `docs/adr/aceita-self-review.md`; achado corrigido
  (teste 1 extraído 66→46 linhas via `_assert_pii_redigida` +
  `_segundo_turno_na_mesma_conversa`; lição L-066 em `LESSONS.md`).
- **Code review independente (PR #87)**: 0 Critical, 1 Important + 6 Minor.
  Important (checkboxes de gate antecipados) e 4 Minor CORRIGIDOS em commit novo:
  spec.md/tasks.md separados em "SQLite `[x]` / Postgres `[ ]`"; docstring do
  teste 1 honesta (C-1+I-5+I-9); tool de tenant lida via `tools_por_dominio()`
  (não `model.bound_tools`, que só guarda o último especialista); semente de
  quota imune a virada de mês; asserção do evento `recomendacao` na auditoria.
- **Minor NÃO corrigidos** (para o usuário decidir):
  1. `opencode.json` catch-all `bash "*": "ask"` na raiz — risco L-040 de
     travar subagente (builders usam `git -C ...` que não casa com allowlist).
     Sugestão do revisor: catch-all `deny` + allows read-only. É config do
     harness da sessão anterior — mudar só com aval do usuário.
  2. Helpers `_tool_comum`/`_texto_recebido` duplicam os de
     `tests/copilot/test_service.py` — precedente de `test_f1_mvp.py`; deixar.
- **Gate**: SQLite local verde (693 passed, 3 skipped, 99,08%); **falta a
  matriz Postgres do CI** no PR (critério `[ ]` no spec/tasks — só vira `[x]`
  com CI verde).
- Migrações no head da integração: `5f1c4d61cc86` → … → `f4d5e6f7a8b9` (T5).
  T4/T6/ACEITA não têm migração.

## Divergências corrigidas no mapa discriminante (verificado via git grep)

- `test_prod_recusa_segredo_default_e_curto` (nome citado em tasks.md:289-300)
  NÃO existe — na real são dois: `test_prod_rejeita_segredo_de_dev` +
  `test_prod_rejeita_segredo_curto` (tests/test_config.py:53,58).
- `test_tokens_sem_metadata_sao_estimados_nunca_zero` vive em
  `tests/agents/test_base.py` (não em metering, como o mapa antigo dizia).
- Os outros 21 nomes existem e foram verificados. Success Criteria do spec.md
  e o bloco ACEITA de tasks.md ATUALIZADOS com os nomes reais + checkbox
  do teste de aceitação marcado (`[x]` com gate verde).

## Plano do teste de aceitação (EXECUTADO)

Arquivo `tests/acceptance/test_seguranca_sweep.py` (padrão `db_session` +
`fake_model_cls` de `tests/copilot/test_service.py`, `_tool_comum` incluso),
exatamente como planejado no rascunho da sessão anterior — ver "Estado atual".
O mapa VERIFICADO dos testes discriminantes (C-1 + I-1..I-13) agora mora no
Success Criteria de `spec.md` (linhas ~490-535) — fonte única, não duplicar aqui.

## Decisões e regras (não esquecer)

- **Permissões opencode (formato V2)**: action de tool MCP = `<server>_<tool>`
  (hífen preservado), wildcard `chrome-devtools_*` funciona; `agents.<id>`
  mergeia com o `.md` do mesmo ID (last-match vence). Não misturar V1/V2 no
  MESMO arquivo de agente.
- **Config do opencode não é hot-reload** — reiniciar a sessão após editar
  `opencode.json` ou `.md` de agente/skill.
- **Gate local**: sempre WSL2 (`wsl -d Ubuntu bash -lc "cd /mnt/c/Users/ander/
  8_projetos/gestlog && uv run ..."`); host Windows bloqueado pelo SAC
  (L-035/L-057). `.venv` sumido: `uv sync --extra dev`.
- **Git**: estado do working copy pelo git do HOST (L-055). `rg` NÃO existe no
  pwsh (L-034) — usar Grep/`git grep`/`Select-String`.
- **Editar arquivos** SEM cmdlets de conteúdo pwsh (L-050) — usar Read/Edit/Write.
- **Editar JSON/YAML**: string-match pode cair no pai errado — verificar o
  CAMINHO da chave após editar (L-065).
- **Checkbox `[x]`** só com código escrito E gate verde (L-044/45) — o mapa
  discriminante acima só vira `[x]` no spec/tasks depois da suite passar.
- **Processo**: self-review → PR → code review independente → consertos →
  squash-merge; `main` nunca recebe push direto. PR da ACEITA leva os 6 `M`
  de memória junto (precedente).
- **Codegraph**: `codegraph_codegraph_explore` é a primeira ferramenta para
  entender/editar código.

## Próximos passos / bloqueios

1. **Decisão do usuário**: (a) trocar `bash "*": "ask"` → `deny` no
   `opencode.json` (L-040 — risco de travar subagente, achado Minor do review
   do PR #87)? (b) instalar as outras 16 skills de
   `intense-visions/harness-engineering`? (c) alinhar main local ao
   `origin/main` com `git reset --hard` (exige aval, L-043)?
2. Docker Desktop (`docker start gestlog-pg`) se quiser matriz Postgres local.
3. Limpar branches locais antigas, se quiser: `feat/d2d4-texto-carimbo-feedback`,
   `feat/f1-fase1`, `feat/f1-fase2`, `feat/seguranca-sweep` (esta última tem
   o handoff local `3650e88` — conteúdo já refletido aqui e na main após o
   próximo commit de memória).

## WIP local (não commitado)

- ` M` (memória/config, sessão 2026-12-03 — harness): `opencode.json`
  (MCPs + agents.permissions + permission na raiz),
  `.opencode/agent/{backend-builder,frontend-builder,developer-self-reviewer}.md`,
  `.opencode/skills/feature-factory/SKILL.md`, `.opencode/LESSONS.md` (L-065).
- ` M` (ACEITA, sessão 2026-12-04): `.opencode/CONTEXT.md` (este handoff),
  `docs/specs/features/seguranca-sweep/{spec,tasks}.md` (discriminantes +
  checkboxes).
- `??` novos: `tests/acceptance/test_seguranca_sweep.py` (código da ACEITA);
  `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md` (convertido do PDF pela
  sessão 2026-12-04; não rastreado de propósito, decisão do autor).
- `.agents/skills/`, `skills-lock.json`, `.playwright-mcp/`: ignorados pelo git.

## Artefatos do graphify

- **Graphify indisponível** — MCP removido da config no PR #78; ferramentas não
  presentes nesta sessão. Nós/arestas/comunidades: **não verificado**.
- `graphify-out/` LOCAL existe (grafo de 2026-09-21) e é ignorado por design —
  não remover do `.gitignore` nem comitar.
- Codegraph (substituto): usado nesta sessão para explorar service/metering/
  repositories/conftest; índice fresco nos módulos lidos (nenhum editado).

## Documentos de projeto relevantes

- **Épico**: `docs/specs/features/seguranca-sweep/{spec,design,tasks.md}`
  (T1–T6 `[x]`; ACEITA em `tasks.md:306`; Success Criteria em `spec.md:490-513`).
- **Padrões de teste lidos**: `tests/acceptance/test_f1_mvp.py`,
  `tests/copilot/test_service.py` (padrão alvo), `tests/conftest.py`
  (FakeChatModel/fixtures), `tests/apoio.py`.
- **Código lido (não editado)**: `src/gestlog/copilot/{service,metering}.py`,
  `src/gestlog/privacy/redacao.py`, `src/gestlog/audit/eventos.py`,
  `src/gestlog/repositories/{empresas,conversations}.py`.
- **Memória**: `.opencode/LESSONS.md` (L-065 topo; sem lição nova nesta sessão).
- **Projeto**: `docs/specs/project/{PROJECT,ROADMAP,STATE}.md`, `AGENTS.md`,
  `README.md`, `Makefile` intocados.

---

# Histórico (sessões anteriores, resumido)

- **2026-12-04 (release v0.5.0)**: PR #88 (release) squash-mergeado em `main`
  + tag `v0.5.0` pushada; main local alinhada via merge `-X theirs` (bloqueio
  L-043 de reset). Épico seguranca-sweep: 7 task PRs + 1 release, todos CI 2/2.
- **2026-12-04 (ACEITA)**: PR #87 squash-mergeado (épico 7/7; 693 passed,
  99,08% local + Postgres verde no CI); code review 0 Critical/1 Important +
  6 Minor (Important + 4 corrigidos; 2 ficaram p/ decisão do usuário); L-066
  com recorrência documentada (52→47 via `_assert_auditoria`).
- **2026-12-03 (harness)**: MCP playwright removido; chrome-devtools restrito
  por agente (V2); bloco `permission` resgatado de dentro de `mcp`;
  dessincronias SKILL.md × agentes corrigidas; L-065.
- **2026-12-01 (épico T4+T5+T6)**: PRs #84/#85/#86 squash-mergeados (T5
  unicidade de conversa, T4 injeção/fontes, T6 config/rede fail-closed).
  Suite 691 passed, 99,08%; lições L-059..L-064.
- **2026-11-25/30 (T1–T3)**: T1 quota/metering (#81), T2 identidade (#82),
  T3 PII/LGPD (#83, migração `f3c4d5e6f7a8`).
- **2026-11-25 (skills)**: skills mattpocock 39→14; commit `2f3550e` em `main`.
- **2026-11-06**: D1–D7 via PRs #78/#79/#80. Lições L-045..L-050.
- **2026-10-26**: endurecimento da allowlist do revisor (#77); L-043.
- **2026-10-22**: débito Postgres no CI (matriz de dialetos, PR #74).
- **2026-10-07**: AD-027 quitado (FKs → GUID, PR #73).
- **2026-09-30**: relatórios operacionais (#66) + release v0.4.0 (#67); FU-1 (#68).
- **2026-09-18**: F1 completa (34/34) + release v0.1.0.
