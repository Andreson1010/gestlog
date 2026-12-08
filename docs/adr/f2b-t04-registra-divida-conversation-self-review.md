# ADR: f2b-t04-registra-divida-conversation

## 1. Contexto & Objetivo

A F2b (tools de escrita HITL, AD-010) declarou três dívidas técnicas de arranque
quando o épico foi planejado: a unicidade de conversa por
`UniqueConstraint(empresa_id, user_id)` em `conversation`, a movimentação de
`get_sync_session` para `web/deps.py` e o destino do mock `TOOLS` do REPL. A
T1 (PR #108) e a T3 (PR #111) já quitaram as duas últimas em código; a
constraint de `conversation` nunca precisou de trabalho novo — ela **já existe**
em modelo (`src/gestlog/db/models.py:258`, nome `uq_conversation_empresa_user`)
e migração (`alembic/versions/f4d5e6f7a8b9_uq_conversation_empresa_user.py`,
`create_unique_constraint`/`drop_constraint` com fail-closed para duplicatas).
Faltava apenas o registro documental de que a dívida está encerrada — e é isso,
exclusivamente, que a T4 (F2B-28) entrega: um commit documental sobre
`docs/specs/project/STATE.md` e `docs/specs/project/ROADMAP.md`, sem tocar uma
linha de código (verificado: `git show --stat 5c37239` altera só os dois
documentos; o range completo do PR inclui também `tasks.md` e esta ADR —
4 arquivos `.md`, nenhum código).

O objetivo do self-review aqui não é o de costume — não há função, teste ou
dependência nova a julgar. É a **verificação de fatos**: cada afirmação do
commit foi checada contra a fonte real (código, migração, PRs, design
aprovado), porque um registro de quitação que cita evidência inexistente é pior
que a dívida aberta — ele mente sobre o estado do sistema.

## 2. Decisões de Arquitetura

**1. Registrar a quitação como "já existente em modelo+migração", não como trabalho novo**
O item de dívidas técnicas em `STATE.md` sai de `[ ]` para `[x]` descrevendo as
três quitações com evidência própria para cada uma: a constraint citada por
nome (`uq_conversation_empresa_user`) com localização exata (`db/models.py:258`
e migração `f4d5e6f7a8b9`), a `get_sync_session` com data (2026-12-07, F2b/T1,
PR #108) e o mock `TOOLS` com a decisão que o originou. A escolha de listar
evidência por dívida — em vez de um "todos quitadas" genérico — segue a regra
do repositório de que checkbox marcado exige prova verificável (L-044/L-045):
qualquer leitor futuro pode confutar cada vírgula do registro sem caçar
commits.

**2. Manter a decisão 6 intacta: escopo, não remoção, do mock `TOOLS`**
O texto original da dívida dizia "remover `TOOLS` mock do REPL quando houver
banco". O design da F2b (decisão 6, aprovado no Checkpoint 2 de 2026-12-07)
decidiu o contrário de remover: os mocks **continuam exclusivos do `cli.py`**
(REPL read-only, contrato testado — F2B-26), e o copiloto web recebe tools
ligadas à sessão via fábricas por tenant
(`copilot/service.py:346`, `specialist_tools=self.tools_por_dominio()`). O
registro novo descreve a quitação como "escopado ao REPL read-only (decisão
6)" — coerente com `design.md` (§4, REPL) e `spec.md` (F2B-26/F2B-28), sem
reabrir nem contradizer a decisão. Registrar a quitação como "escopado" em vez
de "removido" é o que impede que o documento prescreva, no futuro, a remoção
que o épico deliberadamente não executou.

**3. Cabeçalho do STATE.md reescrito como estado corrente, com número de gate verificado**
O parágrafo "Current Work" passou a descrever a F2b em execução (Phase 1
quitada: T1–T4; próximas T5–T19) em vez do estado de 2026-12-05 ("próximo épico
a re-definir"). O número de suite citado ("695 passed, 99,08%") foi
re-executado nesta revisão no WSL2 e confere exatamente (695 passed, 3
skipped, cobertura 99,08%, gate de 80% atingido) — o registro não repete um
número herdado, traz a medição corrente do gate.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **A constraint "quitação" é documental, não de código:** a migração
  `f4d5e6f7a8b9` já podia falhar em produção com duplicatas legados
  (fail-closed, resolução manual no ADR da T5 do épico
  seguranca-sweep). A T4 não toca isso — o registro só encerra a dívida
  de *rastreamento* (F2B-28), e o risco operacional da migração permanece
  exatamente como estava, coberto pelo design existente.
* **Header da seção F2b do ROADMAP corrigido no self-review:** o título
  `## F2b — … — PRÓXIMO ÉPICO` (ROADMAP.md:73) ficou obsoleto quando a F2b
  começou a executar; corrigido para `EM EXECUÇÃO` nesta revisão, seguindo o
  padrão de marcador de estado já usado na seção M2 (`[ENTREGUE — v0.3.0]`).
  É uma imprecisão adjacente ao texto editado pelo commit — corrigida aqui,
  fora do escopo original da T4, porque é da mesma seção e não reabre decisão.
* **Citação inexistente removida:** o commit acrescentou "regra 'Backlog antes
  de Pronto' — AGENTS.md" ao STATE.md; a regra não existe no AGENTS.md
  (verificado com busca). A cláusula foi removida — "issues na ordem do plano"
  já cobre a regra real (criação de issues em ordem do Execution Plan,
  `feature-factory/SKILL.md`; movimentação de colunas documentada no
  `.opencode/CONTEXT.md`). Sem fonte verificada, o registro não cita fonte.
* **`design.md` mantém `Status: Awaiting human approval`:** observado como
  obsoleto (o Checkpoint 2 fechou em 2026-12-07, conforme `tasks.md`), mas o
  `seguranca-sweep/design.md` mantém o mesmo padrão pós-aprovação — é
  convenção corrente do repositório, não defeito desta task; registrado aqui,
  sem "correção" que romperia o padrão.

## 4. O que vem a seguir (Roadmap Imediato)

* **T5 (registro declarativo de materialização, `correcoes/materiaizacao.py`):**
  abre a Phase 2 — as três tasks de fábricas de tools de ação (T6–T8, em
  paralelo) passam a depender do catálogo de declarações que a T5 cria.
* **T19 (gate final e fechamento do épico):** fecha F2b contra
  `feat/f2b-tools-escrita` com full suite; o registro da dívida desta T4 já
  alimenta o checklist de fechamento (F2B-28 quitado).

## 5. Validação de Qualidade e Segurança

* **Verificações factuais (1–7) do self-review, todas conferidas na fonte:**
  (1) constraint em `models.py:258` + migração `f4d5e6f7a8b9` criando/derrubando
  `uq_conversation_empresa_user`; (2) PRs #108 (T1, merged 2026-12-07), #109
  (T2, merged 2026-12-08), #111 (T3, merged 2026-12-08) via `gh pr view` —
  títulos e `mergeCommit` batem com os commits da integração; (3) item
  "Calibrar metas numéricas dos KPIs" permanece `[ ]` e cada dívida do item
  `[x]` tem evidência concreta (arquivo/linha, PR, decisão); (4) texto novo
  descreve "escopado (decisão 6)" — sem reabrir a decisão 6; (5) "695 passed,
  99,08%" re-executado hoje no WSL2 e confirmado (695 passed, 3 skipped,
  99,08%); (6) PT-BR e formato "quitado em `<data>`: `<evidência>`" coerentes
  com os itens `[x]` vizinhos do STATE.md; (7) nenhuma mudança de código no
  diff (só os dois documentos).
* **Garantias de Negócio/Privacidade:** nenhuma superfície nova — o commit não
  altera código, rota ou dado; o registro consolida que a unicidade por
  (empresa, usuário) de `conversation` já é garantida em banco (isolamento
  por tenant preservado).
* **Cobertura e Testes Automatizados:** full suite re-executado na revisão:
  695 passed, 3 skipped, cobertura total 99,08% (gate `--cov-fail-under=80`
  atingido).
* **Padrões de Qualidade:** task documental — sem `black`/`ruff` aplicáveis
  (nenhum arquivo Python alterado); correções do self-review via Read/Edit,
  sem cmdlets de conteúdo (L-050).
