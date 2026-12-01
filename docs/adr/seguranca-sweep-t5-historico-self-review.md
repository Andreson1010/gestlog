# ADR: seguranca-sweep-t5-historico — unicidade da conversa por empresa e usuário

**Task**: T5 (I-9, HST-01..04) · **Branch**: `feat/sec-t05-historico` · **Data**: 2026-12-01

## 1. Contexto & Objetivo

O histórico do copiloto é o registro do que o operador perguntou e do que o
sistema recomendou — a base da trilha de decisão do produto. Até aqui, porém, a
tabela `conversation` aceitava quantas conversas fossem para o mesmo par
`(empresa_id, user_id)`: qualquer corrida entre dois turnos simultâneos do
mesmo usuário podia criar duas linhas e fragmentar o histórico, deixando
mensagens "perdidas" em uma conversa que a tela nunca carrega (a leitura pegava
sempre a mais antiga). Esta tarefa fecha essa porta: um usuário tem exatamente
uma conversa ativa por empresa, e a criação dela passa a ser segura sob
concorrência.

## 2. Decisões de Arquitetura

**1. A unicidade é responsabilidade do banco, não da aplicação (HST-01/02)**
A garantia vive na constraint `uq_conversation_empresa_user` sobre
`(empresa_id, user_id)` em `db/models.py::Conversation`, espelhada pela
migração `f4d5e6f7a8b9` (que encadeia de `f3c4d5e6f7a8`, o head da integração).
A migração é **fail-closed**: antes de criar a constraint, ela lista os ids das
conversas de pares duplicados e aborta o `upgrade` com `RuntimeError` — o
mesmo padrão da migração de e-mails (T2). Prefere-se uma migração vermelha com
instrução explícita a uma constraint criada "por cima" de dados que violam sua
semântica (no Postgres o `ADD CONSTRAINT` recusa a operação; no SQLite, o
`batch_alter_table` recriaria a tabela e falharia na cópia das linhas com um
``IntegrityError`` bruto, sem dizer o que precisa ser resolvido). O `batch_alter_table`
cobre os dois dialetos: recria a tabela no SQLite, que não aceita
`ADD CONSTRAINT`, e segue nativo no Postgres.

**2. Resolução manual de duplicatas: manter a mais recente (procedimento)**
O ambiente que falhar no upgrade terá pares `(empresa_id, user_id)` com mais de
uma conversa, listados na mensagem de erro. O procedimento, nesta ordem:
(a) identificar, para cada par, a conversa **mais recente** por
`created_at DESC, id DESC` — é a que a leitura (já ordenada assim) considera
ativa; (b) mover ou preservar, se necessário, `message`/`recommendation`
das conversas antigas (normalmente não há nada: a leitura antiga só via a
primeira conversa, e as duplicatas nasceram vazias); (c) excluir as conversas
não-recentes respeitando as FKs na ordem `feedback → recommendation → message →
conversation` (a ordem já implementada em
`ConversationRepository.purgar_expiradas`, que pode ser usada como referência
de instrução SQL); (d) reexecutar `alembic upgrade head`. A exclusão definitiva
em produção é decisão do operador, não da migração — o código nunca apaga
histórico por conta própria.

**3. Corrida do `get_or_create` resolvida com SAVEPOINT, não com lock (HST-03)**
`ConversationRepository.get_or_create` cria a conversa dentro de
`session.begin_nested()` — um savepoint, transação aninhada que pode falhar
sozinha sem contaminar a transação externa. Em corrida, o perdedor recebe
`IntegrityError` da constraint; o rollback do savepoint expurga o objeto não
persistido e devolve a sessão limpa, e a releitura devolve a conversa do
vencedor. Sem o savepoint, no Postgres, o erro abortaria a transação inteira e
o turno do perdedor morreria com 500. A alternativa — `SELECT ... FOR UPDATE`
preventivo — serializaria todos os turnos de um usuário e ainda assim precisaria
da constraint como rede de segurança; aqui a constraint é a autoridade única e
o savepoint só cuida do caminho de recuperação.

**4. Leitura fica na conversa mais recente durante a transição (HST-04)**
`get_by_user` ordena por `created_at DESC, id DESC` e devolve a primeira linha.
Em ambientes com duplicatas pré-migração, isso torna a leitura determinística
na conversa ativa (a mais recente), em vez de na mais antiga como hoje — o
histórico passa a mostrar o que o usuário escreveu por último, não o que
escreveu no primeiro dia. Após a constraint, o par tem linha única e a
ordenação torna-se inócua, mas permanece correta; o desempate por `id` cobre
clocks com resolução grosseira.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **Uma conversa por usuário-empresa, sem troca de conversa:** o modelo mental
  do produto é "o histórico do operador" (append-only, sem mux de sessões). Se
  o produto um dia quiser "novas conversas", a constraint vira
  `(empresa_id, user_id, sessao_id)` — mudança de migração nova, não desta.
* **Releitura em vez de upsert:** em vez de dialetos específicos
  (`INSERT ... ON CONFLICT`), a recuperação é reconsultar. Custa uma query a
  mais só no caminho de corrida, que é o raro por definição.
* **Fail-fast sem migração automática de dados:** a migração poderia fundir
  duplicatas no lugar; decide-se não fazê-lo porque histórico é dado
  regulatório (LGPD/auditoria) e fundição automática silenciosa de registros
  é pior do que um upgrade explícito com procedimento documentado.

## 4. O que vem a seguir (Roadmap Imediato)

* **T4 (Prompt injection/fontes, I-6):** com a conversa única garantida, o
  fluxo de sanitização de `ToolMessage` e validação de fontes opera sempre
  sobre o histórico canônico.
* **T6 (Config/Rede LLM, I-12/I-13) e ACEITA:** bateria final do épico sobre o
  schema já consolidado pelas 4 migrações encadeadas.

## 5. Validação de Qualidade e Segurança

* **Garantias de Negócio/Tenancy:** a constraint inclui `empresa_id`, de modo
  que a unicidade é por tenant (dois usuários homônimos de empresas distintas
  coexistem); a leitura continua restrita ao par, sem novo vetor de
  vazamento entre empresas.
* **Cobertura e Testes Automatizados:** `test_migracao_aborta_com_conversas_duplicadas`
  (upgrade vermelho com duplicata — discriminante de I-9, falha no código de
  hoje), `test_migracao_conversa_unica_round_trip` (constraint nasce, recusa
  par repetido e some no downgrade), `test_get_or_create_concorrente_tem_uma_linha`
  (savepoint não envenena a transação), `test_leitura_devolve_a_conversa_mais_recente`
  (determinismo na transição) e `test_dois_turnos_gravam_na_mesma_conversa`
  (fluxo do service: 2 turnos → 1 conversa, 4 mensagens).
* **Padrões de Qualidade:** gate completo (`black --check`, `ruff check`,
  `pytest` com cobertura ≥ 80%) executado via WSL2 (L-035/L-057); matriz de
  dialetos SQLite local + Postgres no CI.
