# F2b — Tools de escrita HITL (AD-010) — Tasks

**Design**: `docs/specs/features/f2b-tools-escrita/design.md`
**Spec**: `docs/specs/features/f2b-tools-escrita/spec.md`
**Status**: Aprovada — Checkpoint 2 fechado em 2026-12-07
**Pipeline**: branch de integração `feat/f2b-tools-escrita`; um PR por task contra
a integração (não contra `main`), nome `feat/f2b-tXX-<slug>`; self-review
(`developer-self-reviewer` + ADR) antes do review e squash-merge (AGENTS.md).
Commits em português, imperativo.

---

## Execution Plan

### Phase 1: Fundação e dívidas técnicas (Sequential)

```
T1 → T2 → T3 → T4
```

*(T1–T3 tocam camadas não paralelas (web/db) — sequência também pelas rotas de teste; T4 é documental.)*

### Phase 2: Catálogo declarativo e fábricas de tools (Parallel OK)

```
T5 ──┬→ T6 ─┐
     ├→ T7 ─┼──→ (Phase 3)
     └→ T8 ─┘
```

### Phase 3: Captura no grafo (Sequential)

```
T9 → T10 → T11 → T12
```

### Phase 4: Decisão, execução e web (Sequential)

```
T13 → T14 → T15
```

### Phase 5: Contrato, aceitação e fechamento (Sequential)

```
T16 → T17 → T18 → T19
```

---

## Task Breakdown

### T1: Mover `get_sync_session` para `web/deps.py`

**What**: criar `src/gestlog/web/deps.py` com `get_sync_session`; removê-la de
`web/ingestion_ui.py`; atualizar os imports em `web/correcoes.py`, `web/chat.py`,
`web/chat_ui.py`, `web/kpis.py`, `web/feedback.py`, `web/relatorios.py` e o
reexport em `web/__init__.py` (sem reexport de compat sobrando).
**Where**: `src/gestlog/web/deps.py` (novo) + 8 arquivos.
**Depends on**: None
**Reuses**: `web/ingestion_ui.py::get_sync_session` (movida, sem mudança de corpo)
**Requirement**: F2B-27

**Done when**:

- [x] `get_sync_session` definida apenas em `web/deps.py`; nenhum import de
      `ingestion_ui` por ela (PR #108)
- [x] Suíte web (`tests/web/`) verde sem alterar comportamento (163 passed)
- [x] Gate check passes: `uv run ruff check src/ tests/ alembic/` + `uv run black --check src/ tests/ alembic/`
- [x] Test count: nenhum teste removido (suíte web íntegra; full 693 passed)

**Tests**: integration (rotas web existentes) — camada `web` não é parallel-safe
**Gate**: quick (`uv run pytest tests/web --no-cov -q`) + full antes do PR
**Commit**: `feat: move get_sync_session para web/deps.py`

---

### T2: Migração — colunas `origem`/`ferramenta`/`parametros` em `item_correcao`

**What**: nova revision Alembic adicionando as três colunas nullable (com
`origem` server_default `'completude'`) e avaliar índice de dedup
(`empresa_id, ferramenta, alvo_chave, status`).
**Where**: `alembic/versions/<nova>.py`, `src/gestlog/db/models.py` (colunas no
modelo), `tests/test_migrations.py` (asserts).
**Depends on**: None (independe de T1)
**Reuses**: padrão das migrações da F2; `[post_write_hooks]` do `alembic.ini`
**Requirement**: F2B-03 (base de dados), F2B-01

**Done when**:

- [x] Colunas no modelo com tipos do design (`String(12)` default,
      `String(60)|None`, `JSON|None`)
- [x] `upgrade()` e `downgrade()` com **1 asserção por coluna** cada (L-037;
      round-trip provado com semeadura no pai — `tests/test_migrations_acoes.py`)
- [x] Revisão gerada com `alembic revision` (`78fa1d59498d`, pós-hooks ruff+black);
      índice de dedup avaliado e não criado (decisão 5, docstring do `upgrade()`)
- [x] Gate check passes: `uv run pytest tests/test_migrations.py
      tests/test_migrations_acoes.py --no-cov -q`
      (17 passed, 1 skipped; full 694 passed, cobertura 99,08%)

**Tests**: integration (SQLite; matriz Postgres no CI)
**Gate**: quick (migrações) + full antes do PR
**Commit**: `feat: adiciona colunas de origem da ação em item_correcao`

---

### T3: Mock `TOOLS` escopado ao REPL

**What**: garantir por contrato que os mocks `TOOLS` dos módulos de agentes
(`tools/{inventory,transport,suppliers}.py`) são exclusivos do REPL read-only e
que **nenhum mock de tool de escrita/ação existe**; teste de contrato afirma que o
REPL nunca recebe tool de ação (decisão 6).
**Where**: `src/gestlog/tools/*.py` (docstrings/export apenas), `tests/test_tools.py`
**Depends on**: None
**Reuses**: estrutura atual de `TOOLS` (AGENTS.md: troque os corpos, não a estrutura)
**Requirement**: F2B-26

**Done when**:

- [x] Nenhum `TOOLS` contém tool de ação; docstring aponta o uso exclusivo do REPL
      (decisão 6/F2B-26 em `tools/{inventory,suppliers,transport}.py` e `tools/__init__.py`)
- [x] Teste de contrato: `TOOLS` de cada domínio ⊆ conjunto read-only
      (`test_contrato_mock_tools_sem_tool_de_acao`, disjunto das 9 do AD-010)
- [x] Gate check passes: `uv run pytest tests/test_tools.py --no-cov -q`
      (174 passed com tests/agents + acceptance; full 695 passed, 99,08%)

**Tests**: unit
**Gate**: quick + full antes do PR
**Commit**: `feat: escopa mocks TOOLS ao REPL read-only`

---

### T4: Registrar quitação da dívida da constraint de `conversation`

**What**: atualizar `docs/specs/project/STATE.md` (e nota no ROADMAP F2b) marcando
a dívida `UniqueConstraint(empresa_id, user_id)` em `conversation` como quitada —
a constraint **já existe** em modelo+migração; só o registro fica.
**Where**: `docs/specs/project/STATE.md`, `docs/specs/project/ROADMAP.md`
**Depends on**: None
**Requirement**: F2B-28

**Done when**:

- [x] STATE/ROADMAP refletem a quitação (sem reabrir decisão)
- [x] Nenhuma mudança de código

**Tests**: none (documentação)
**Gate**: none (docs) — full no PR de fechamento
**Commit**: `docs: registra quitação da dívida da constraint de conversation`

---

### T5: Registro declarativo de materialização (`correcoes/materiaizacao.py`)

**What**: `ClasseEfeito` (`Literal`), `DeclaracaoTool` (frozen dataclass:
`ferramenta`, `dominio`, `classe`, `campos_alvo`, chave natural do alvo) e
`CATALOGO_ACAO` com as **9 declarações** do design; `declaracao(ferramenta)` com
erro de domínio para ferramenta fora do catálogo.
**Where**: `src/gestlog/correcoes/materiaizacao.py` (novo), `tests/correcoes/test_materiaizacao.py`
**Depends on**: None
**Reuses**: padrão declarativo de `_FONTES_CADASTRO`/`_CAMPOS_UPSERT` (servico.py)
**Requirement**: F2B-03

**Done when**:

- [x] 9 declarações (3 estoque, 5 transporte, 1 fornecedores) batem com a tabela do design
- [x] `declaracao()` lança erro de domínio para ferramenta desconhecida
      (`FerramentaDesconhecida(KeyError)`)
- [x] Função dentro do teto de 50 linhas (medir por AST — L-066)
- [x] Gate check passes: `uv run pytest tests/correcoes/test_materiaizacao.py --no-cov -q`
      (43 passed; ruff + black verdes)

**Tests**: unit
**Gate**: quick
**Commit**: `feat: declara semantica de materializacao das 9 tools de acao`

---

### T6: Fábrica de tools de ação — estoque [P]

**What**: `gerenciar_inventario`, `gerenciar_qualidade`, `escalar_operacoes` como
tools tenant-scoped com marcador de ação (wrapper do design, com declaração +
callable de captura injetada) e validação de parâmetros na captura; corpo nunca
executa efeito.
**Where**: `src/gestlog/tools/inventory.py`, `tests/test_tools.py`
**Depends on**: T5
**Reuses**: padrão `build_inventory_tools(repo, empresa_id)` por closure
**Requirement**: F2B-01

**Done when**:

- [ ] 3 tools com assinaturas de negócio e wrapper de ação
- [ ] Nenhum mock delas em `TOOLS` (decisão 6)
- [ ] Testes com fake repo (validação de parâmetros, marcação)
- [ ] Gate check passes: `uv run pytest tests/test_tools.py --no-cov -q`

**Tests**: unit
**Gate**: quick
**Commit**: `feat: adiciona tools de acao do especialista em estoque`

---

### T7: Fábrica de tools de ação — transporte [P]

**What**: `organizar_envio`, `coordenar_operacoes`, `gerenciar_manuseio_especial`,
`processar_devolucoes`, `gerenciar_disrupcoes` — mesmo padrão da T6.
**Where**: `src/gestlog/tools/transport.py`, `tests/test_tools.py`
**Depends on**: T5
**Reuses**: padrão `build_transport_tools(repo, empresa_id)`
**Requirement**: F2B-01

**Done when**:

- [ ] 5 tools com wrapper de ação e validação na captura
- [ ] Testes com fake repo; nenhum mock em `TOOLS`
- [ ] Gate check passes: `uv run pytest tests/test_tools.py --no-cov -q`

**Tests**: unit
**Gate**: quick
**Commit**: `feat: adiciona tools de acao do especialista em transporte`

---

### T8: Fábrica de tools de ação — fornecedores [P]

**What**: nova face de ação de `tratar_conformidade` — `regularizar_fornecedor`
(nome proposto no design) com wrapper de ação; a checagem read-only
`tratar_conformidade` permanece inalterada no conjunto de leitura.
**Where**: `src/gestlog/tools/suppliers.py`, `tests/test_tools.py`
**Depends on**: T5
**Reuses**: padrão `build_supplier_tools(repo, empresa_id)`
**Requirement**: F2B-01

**Done when**:

- [ ] Tool de ação nova com wrapper; checagem read-only preservada e testada
- [ ] Testes com fake repo; nenhum mock em `TOOLS`
- [ ] Gate check passes: `uv run pytest tests/test_tools.py --no-cov -q`

**Tests**: unit
**Gate**: quick
**Commit**: `feat: adiciona face de acao de regularizacao de fornecedor`

---

### T9: Serviço de captura (`correcoes/captura.py`)

**What**: `CapturaService.registrar_proposta(ferramenta, parametros)` — resolve
declaração, valida parâmetros e alvo pelo `empresa_id` da sessão (recusa
inexistente/outra empresa sem vazar), dedup idempotente (pendente equivalente
empresa+ferramenta+alvo+parâmetros canônicos → descarta), cria
`ItemCorrecao(origem="copiloto", ..., valor_no_pedido=snapshot)` e registra o
evento de proposta **sem commit** (UoW do turno). Método
`pendente_equivalente(...)` no `CorrectionRepository`.
**Where**: `src/gestlog/correcoes/captura.py` (novo), `src/gestlog/repositories/correcoes.py`, `tests/correcoes/test_captura.py`
**Depends on**: T2, T5
**Reuses**: serialização canônica da F2 (`completude.py`), `EmpresaScopedRepository`
**Requirement**: F2B-04, F2B-06, F2B-07, F2B-20, F2B-15 (evento de proposta)

**Done when**:

- [ ] Captura cria item pendente com domínio/alvo/parâmetros/justificativa (A3)
- [ ] Duplicata idêntica descartada — não empilha, não atualiza (A5/E1/decisão 5)
- [ ] Alvo inexistente/outra empresa recusado sem vazar (E2)
- [ ] Empresa sempre da sessão; `user_id` do solicitante no evento (A6)
- [ ] Sem commit dentro do serviço (turno comita)
- [ ] Gate check passes: `uv run pytest tests/correcoes --no-cov -q`

**Tests**: integration (SQLite; matriz Postgres)
**Gate**: quick + full antes do PR
**Commit**: `feat: captura chamadas de acao como propostas na fila hitl`

---

### T10: Interceptação no loop ReAct (`agents/base.py`)

**What**: wrapper de ação reconhecido em `_ferramentas_intermediarias`; chamada a
tool de ação invoca a callable de captura injetada e devolve `ToolMessage` com o
feedback fixo (proposta aguarda decisão / duplicata já pendente / recusa neutra);
caminho terminal inalterado (só tool comum, single-call); `tools_consultadas`
coerente.
**Where**: `src/gestlog/agents/base.py`, `tests/agents/test_base.py`, `tests/agents/test_specialists.py`
**Depends on**: T6, T7, T8
**Reuses**: estrutura de `create_specialist_node` (limite de passos, tokens)
**Requirement**: F2B-02, F2B-05

**Done when**:

- [ ] Tool de ação **nunca executa corpo** no loop — nos 3 especialistas, com tool
      call isolada e em lote (A1/A2, com `fake_model_cls`)
- [ ] Feedback no chat é apenas "proposta, aguarda decisão humana" (A4/decisão 7)
- [ ] Nenhuma escrita no catálogo no caminho do loop (assert de estado)
- [ ] Funções dentro do teto de 50 linhas (extração helper se necessário — L-066)
- [ ] Gate check passes: `uv run pytest tests/agents --no-cov -q`

**Tests**: unit (fake model)
**Gate**: quick
**Commit**: `feat: intercepta tools de acao no loop react como proposta`

---

### T11: Integração no CopilotService (copiloto web)

**What**: `tools_por_dominio()` passa a incluir as tools de ação com o serviço de
captura (`session, empresa_id, user_id` da sessão); REPL e `build_graph` sem
tools de ação por padrão (mock fallback); propostas commitadas junto ao turno
(`registrar_turno`).
**Where**: `src/gestlog/copilot/service.py`, `tests/copilot/test_service.py`
**Depends on**: T9, T10
**Reuses**: `build_graph(specialist_tools=...)` (injeção já existe)
**Requirement**: F2B-01, F2B-26, F2B-07

**Done when**:

- [ ] Turno web com tool call de ação cria item pendente + evento de proposta no
      mesmo commit do turno (proposta nunca órfã)
- [ ] REPL/`build_graph` sem captura e sem tools de ação (decisão 6)
- [ ] Gate check passes: `uv run pytest tests/copilot --no-cov -q`

**Tests**: unit (fake model)
**Gate**: quick
**Commit**: `feat: vincula tools de acao ao copiloto web com captura`

---

### T12: Eventos de auditoria no catálogo fechado

**What**: adicionar os 5 eventos semânticos (`EVENTOS` + constantes) e registrar
nos caminhos: proposta (T9), aprovação/rejeição/aplicação/falha (T13). `detalhe`
só metadados (ferramenta, tipo, alvo, item_id, aprovador/motivo-código) — nunca
parâmetros completos, texto livre ou PII.
**Where**: `src/gestlog/audit/eventos.py`, `src/gestlog/correcoes/{captura,servico}.py`, `tests/audit/test_auditoria.py`, `tests/correcoes/`
**Depends on**: T9 (caminho de captura); acopla com T13 nos demais
**Reuses**: `registrar_evento` (validação do catálogo)
**Requirement**: F2B-15

**Done when**:

- [ ] 5 valores novos únicos em `EVENTOS`; `registrar_evento` os aceita
- [ ] `detalhe` sem PII/texto livre (teste afirma chaves permitidas)
- [ ] Gate check passes: `uv run pytest tests/audit --no-cov -q`

**Tests**: unit + integration
**Gate**: quick
**Commit**: `feat: registra eventos de acao no catalogo de auditoria`

---

### T13: Executor de ações aprovadas (`correcoes/servico.py`)

**What**: `aprovar` despacha por `item.origem`: itens de copiloto seguem guardas
da F2 (404/409) + resolução de alvo tenant-scoped + snapshot de conflito + no-op
idempotente + execução pela declaração (mutação via `upsert` / evento operacional /
só trilha) — tudo **depois** da decisão registrada e na mesma transação; falha →
rollback + `falhou` em transação nova; `aplicado_em` + eventos; despacho extraído
em helper (teto de 50 linhas).
**Where**: `src/gestlog/correcoes/servico.py` (+ helper novo), `tests/correcoes/test_servico_acao.py`
**Depends on**: T9, T12
**Reuses**: `_resolver_alvo`, `_falhar`, `_falhar_apos_erro`, upserts de `catalog.py`
**Requirement**: F2B-03, F2B-09, F2B-14, F2B-16, F2B-17, F2B-18, F2B-21

**Done when**:

- [ ] Escrita só ocorre após decisão registrada (B2/C1)
- [ ] Conflito detectado por snapshot — sem escrita às cegas (C4/E3); alvo sumido →
      `falhou` com aviso (E6)
- [ ] Falha no meio → rollback, `falhou`, trilha, dado intacto (C3/E5)
- [ ] Item concluído sai da fila e aparece no histórico (C5)
- [ ] Semântica honrada por classe: mutação escreve no catálogo; evento operacional
      não muta catálogo (C1/C2/F2B-03)
- [ ] Nenhum efeito externo em nenhuma declaração (fronteira F2c)
- [ ] Gate check passes: `uv run pytest tests/correcoes --no-cov -q`

**Tests**: integration (SQLite; matriz Postgres)
**Gate**: quick + full antes do PR
**Commit**: `feat: executa acoes aprovadas conforme semantica declarada`

---

### T14: Fila e histórico web para itens de ação

**What**: `/correcoes` exibe itens de copiloto agrupados por tipo/domínio com
alvo, **parâmetros como vieram** (leitura, sem edição) e justificativa; badge de
origem; `/correcoes/historico` lista origem, ferramenta, alvo, decisão, autor e
timestamp; filtro `desde`/`ate` reusado; estados vazios mantidos.
**Where**: `src/gestlog/web/correcoes.py`, `web/templates/correcoes.html`, `web/templates/correcoes_historico.html`, `tests/web/test_correcoes_ui.py`
**Depends on**: T2, T9
**Reuses**: rotas/guardas/PRG da F2; padrão de templates existentes
**Requirement**: F2B-08, F2B-19, F2B-24

**Done when**:

- [ ] Fila agrupa e exibe parâmetros como vieram, sem campo de edição (B1/decisão 3)
- [ ] Histórico com origem (copiloto) e filtro por período (T1–T3)
- [ ] Estado vazio claro na fila e no histórico (E9/T3)
- [ ] Chat sem elemento de status (decisão 7 — nada muda em `chat.html`)
- [ ] Gate check passes: `uv run pytest tests/web --no-cov -q`

**Tests**: integration (`httpx`/TestClient)
**Gate**: quick + full antes do PR
**Commit**: `feat: exibe acoes do copiloto na fila e no historico`

---

### T15: Guardas e concorrência sobre itens de ação

**What**: testes de integração cobrindo os guardas reusados no caminho de ação:
403 sem papel (sem alterar item), 409 item terminal, 404 cross-tenant sem vazar,
422 rejeição sem justificativa, paralelismo de decisão (apenas uma prevalece),
sessão expirada (redirect sem escrita), retenção purgando itens de ação decididos.
**Where**: `tests/acceptance/test_f2b_guardas.py`, `tests/audit/test_retencao.py`
**Depends on**: T13, T14
**Reuses**: suítes de guardas da F2 (`test_f2_hitl_decisao.py`) como modelo
**Requirement**: F2B-11, F2B-12, F2B-13, F2B-22, F2B-23

**Done when**:

- [ ] Cada guarda com caso positivo e negativo (1 teste por elemento)
- [ ] Quem pediu e é admin/gestor consegue aprovar (decisão 4)
- [ ] Retenção aplica prazo por empresa sobre itens de ação (E8)
- [ ] Gate check passes: `uv run pytest tests/acceptance tests/audit --no-cov -q`

**Tests**: integration
**Gate**: quick + full antes do PR
**Commit**: `test: cobre guardas e concorrencia das acoes do copiloto`

---

### T16: Contrato atualizado — "nenhuma escrita sem aprovação"

**What**: atualizar `tests/acceptance/test_f2_hitl_chat.py` (E10):
`test_chat_read_only_sem_tool_de_escrita` passa a afirmar que as tools de ação
**estão vinculadas** e que **nenhuma executa efeito** no loop;
`test_chat_turno_nao_gera_eventos_de_correcao` passa a permitir eventos de
proposta e a proibir eventos de escrita no caminho do chat.
**Where**: `tests/acceptance/test_f2_hitl_chat.py`
**Depends on**: T10, T11
**Requirement**: F2B-25

**Done when**:

- [ ] Novo contrato verde nos 3 especialistas (A2/E10)
- [ ] Nenhum evento de escrita no caminho do chat (assert mantido para `acao_aplicada` etc.)
- [ ] Gate check passes: `uv run pytest tests/acceptance --no-cov -q`

**Tests**: integration/acceptance
**Gate**: quick + full antes do PR
**Commit**: `test: atualiza contrato do chat para nenhuma escrita sem aprovacao`

---

### T17: Aceitação E2E — P1 (propor → decidir → efeito → trilha)

**What**: e2e do fluxo completo: operador propõe ação via chat → item pendente na
fila (sem alterar dado) → chat informa proposta → admin/gestor aprova → efeito no
dado do tenant + auditoria com autor/timestamp; segundo item rejeitado com
justificativa; isolamento por empresa (duas empresas, cross-tenant negado); falha
de execução simulada (rollback) e conflito de snapshot.
**Where**: `tests/acceptance/test_f2b_fluxo_acao.py`
**Depends on**: T15, T16
**Reuses**: suporte de aceitação (`f2_suporte.py`) estendido
**Requirement**: F2B-01..F2B-18 (caminho P1 completo)

**Done when**:

- [ ] Cenários de A1–A6, B1–B6, C1–C6 executados de ponta a ponta com modelo fake
- [ ] Nenhuma rede/LLM real (convenção do repo)
- [ ] Gate check passes: `uv run pytest tests/acceptance --no-cov -q`

**Tests**: e2e (aceitação)
**Gate**: full antes do PR
**Commit**: `test: aceitacao e2e do fluxo de acao com aprovacao humana`

---

### T18: Aceitação E2E — P2 (trilha de ações)

**What**: e2e da consulta da trilha: duas ações decididas aparecem no histórico
com origem (copiloto), tipo/domínio, alvo, decisão, autor e timestamp; filtro por
período respeitado dentro da empresa; estado vazio quando não há ações no período;
itens de outra empresa nunca exibidos.
**Where**: `tests/acceptance/test_f2b_trilha.py`
**Depends on**: T14, T17
**Requirement**: F2B-19, F2B-07, F2B-13, F2B-24

**Done when**:

- [ ] T1–T4 verificados de ponta a ponta
- [ ] Isolamento por empresa nas duas visões (fila/histórico)
- [ ] Gate check passes: `uv run pytest tests/acceptance --no-cov -q`

**Tests**: e2e (aceitação)
**Gate**: full antes do PR
**Commit**: `test: aceitacao e2e da trilha de acoes do copiloto`

---

### T19: Gate final e fechamento do épico

**What**: suíte completa + lint + formatação; atualização de
`docs/specs/project/STATE.md`/`ROADMAP.md` (F2b DONE, com os requisitos
verificados); conferência da trilha de rastreabilidade da spec (Status → Verified).
**Where**: repo todo (gate); `docs/specs/project/*.md`
**Depends on**: T1–T18
**Requirement**: todos (fechamento)

**Done when**:

- [ ] `uv run pytest` verde com gate de 80% de cobertura
- [ ] `uv run ruff check src/ tests/ alembic/` e `uv run black --check src/ tests/ alembic/` verdes
- [ ] Funções novas dentro do teto de 50 linhas (AST)
- [ ] Docs de projeto atualizados; PR de release da integração preparado
      (`feat/f2b-tools-escrita → main` + tag)

**Tests**: full suite
**Gate**: full + lint + format
**Commit**: `docs: fecha epico f2b tools de escrita hitl`

---

## Parallel Execution Map

```
Phase 1 (Sequential):  T1 → T2 → T3 → T4
Phase 2 (T5, depois Parallel):
                        T5 ──┬→ T6 [P]
                             ├→ T7 [P]
                             └→ T8 [P]
Phase 3 (Sequential):  T9 → T10 → T11 → T12*
Phase 4 (Sequential):  T13 → T14 → T15
Phase 5 (Sequential):  T16 → T17 → T18 → T19
* T12 depende de T9; os eventos de decisão/acoplam em T13.
```

**Constraint de paralelismo (TESTING.md):** apenas camadas unit (declarativo,
fábricas de tools com fake repo) são parallel-safe → só T6/T7/T8 levam `[P]`;
qualquer camada com DB compartilhado ou TestClient roda sequencialmente.

---

## Task Granularity Check

| Task | Scope | Status |
| --- | --- | --- |
| T1 | 1 módulo novo + atualização de imports | ✅ Granular |
| T2 | 1 migration + modelo | ✅ Granular |
| T3 | Contrato dos mocks (1 conceito) | ✅ Granular |
| T4 | 1 mudança documental | ✅ Granular |
| T5 | 1 módulo declarativo | ✅ Granular |
| T6/T7/T8 | 1 fábrica por domínio cada | ✅ Granular |
| T9 | 1 serviço + 1 método de repositório | ✅ Granular |
| T10 | 1 mecanismo (interceptação) | ✅ Granular |
| T11 | 1 integração (CopilotService) | ✅ Granular |
| T12 | 1 catálogo de eventos | ✅ Granular |
| T13 | 1 executor (helper próprio) | ✅ Granular |
| T14 | 2 templates + rota de exibição | ⚠️ Coeso (mesma camada web, mesmo requisito visual) |
| T15 | 1 suíte de guardas | ✅ Granular |
| T16 | 1 arquivo de teste de contrato | ✅ Granular |
| T17/T18 | 1 fluxo de aceitação cada | ✅ Granular |
| T19 | Gate + docs de fechamento | ✅ Granular |

## Diagram-Definition Cross-Check

| Task | Depends On (body) | Diagram Shows | Status |
| --- | --- | --- | --- |
| T1/T2/T3/T4 | None | Sequência sem setas de dependência cruzada | ✅ Match |
| T6/T7/T8 | T5 | T5 → {T6,T7,T8} | ✅ Match |
| T9 | T2, T5 | T9 depois de T2/T5 | ✅ Match |
| T10 | T6, T7, T8 | Phase 3 após Phase 2 | ✅ Match |
| T11 | T9, T10 | T9 → T10 → T11 | ✅ Match |
| T12 | T9 (+acoplamento T13) | T9 → T12 | ✅ Match |
| T13 | T9, T12 | T12 → T13 | ✅ Match |
| T14 | T2, T9 | T13 → T14 (ordem de fase; T2/T9 concluídos) | ✅ Match |
| T15 | T13, T14 | T14 → T15 | ✅ Match |
| T16 | T10, T11 | Phase 5 após Phase 3 | ✅ Match |
| T17 | T15, T16 | T15 → T16 → T17 | ✅ Match |
| T18 | T14, T17 | T17 → T18 | ✅ Match |
| T19 | T1–T18 | Fechamento | ✅ Match |

## Test Co-location Validation

| Task | Code Layer Created/Modified | Matrix Requires | Task Says | Status |
| --- | --- | --- | --- | --- |
| T1 | web rotas (refactor) | integration | integration | ✅ OK |
| T2 | DB models / migrations | integration (matriz Postgres) | integration | ✅ OK |
| T3 | tools (mocks) | unit | unit | ✅ OK |
| T4 | docs | none (documentação) | none | ✅ OK |
| T5 | correcoes declarativo | unit | unit | ✅ OK |
| T6/T7/T8 | tools tenant-scoped | unit | unit | ✅ OK |
| T9 | correcoes/repositories | integration | integration | ✅ OK |
| T10 | agents | unit (fake model) | unit | ✅ OK |
| T11 | copilot service | unit (fake model) | unit | ✅ OK |
| T12 | audit | unit + integration | unit + integration | ✅ OK |
| T13 | correcoes servico | integration | integration | ✅ OK |
| T14 | web rotas/templates | integration | integration | ✅ OK |
| T15 | guardas/retenção | integration | integration | ✅ OK |
| T16 | acceptance contrato | integration/e2e | integration/acceptance | ✅ OK |
| T17/T18 | fluxos de aceitação P1/P2 | e2e | e2e | ✅ OK |
| T19 | gate/docs | full gate | full | ✅ OK |
