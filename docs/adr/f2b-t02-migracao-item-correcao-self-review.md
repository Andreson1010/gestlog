# ADR: f2b-t02-migracao-item-correcao

## 1. Contexto & Objetivo

A fila de correções criada na F2 (`item_correcao`) nasceu para um único tipo de
item: sugestões de completude de cadastro detectadas no ingestão, que o humano
aprova ou rejeita. Com o épico F2b, o copiloto passa a **propor ações** —
chamadas de ferramenta de escrita (`gerenciar_inventario`,
`organizar_envio`, etc.) que também precisam de aprovação humana — e esses
itens têm uma natureza diferente: eles não sugerem "preencher o campo X", eles
pedem "executar a ação Y com estes parâmetros". Sem distinguir a origem do item
no banco, a trilha de auditoria fica cega (qual fila gerou o item?) e o executor
da T13 não teria como saber **qual ferramenta e com quais parâmetros canônicos**
a ação foi proposta — informação indispensável para o no-op cego ser detectado
(parâmetros idênticos ao estado atual) e para o dedup idempotente da decisão 5
(chamada idêntica sobre pendente equivalente é descartada, não empilha).

O objetivo da T2 é, portanto, a base de dados da trilha de origem: uma revision
Alembic nova que adiciona três colunas em `item_correcao` — `origem`
(`String(12)`, obrigatória), `ferramenta` (`String(60)`, opcional) e
`parametros` (`JSON`, opcional) — espelhadas no modelo
(`src/gestlog/db/models.py`) e cobertas por round-trip de migração testado. O
desafio arquitetural central não é adicionar colunas (isso é mecânica); é
decidir **o que acontece com as ~milhares de linhas que já existem em produção**
da F2: elas não podem ficar com `origem` NULL numa coluna NOT NULL, e a resposta
de Backfill precisa nascer junto com a coluna, não depois.

## 2. Decisões de Arquitetura

**1. `origem` nasce NOT NULL com default no banco, e o backfill é o próprio
DDL — nenhuma linha legada fica órfã.**

A coluna é adicionada com `sa.Column("origem", sa.String(length=12),
nullable=False, server_default="completude")`: o default vive no servidor, então
o `ALTER TABLE ADD COLUMN` do Alembic retroalimenta automaticamente todas as
linhas pré-existentes da F2 com `'completude'` — no Postgres (prod, matriz do
CI) e no SQLite (teste), sem script de atualização separado que pudesse ser
esquecido ou rodar fora de ordem. O modelo ORM carrega o par casado
(`default="completude", server_default="completude"`): o `default` Python cobre
inserts via ORM, e o `server_default` mantém o esquema declarativo e o banco
consistentes (sem essa simetria, o autogenerate do Alembic flagaria um diff
fantasma e inserts fora do ORM — semeadura, manutenção — exigiriam o valor
sempre). O domínio de dois valores (`completude` | `copiloto`) é o contrato
implícito dos consumidores da F2b: a T13 brancha em `item.origem ==
"copiloto"` e as telas da T14 separa as filas — é exatamente essa distinção que
evita que o executor trate uma sugestão de completude como ação executável.

**2. `ferramenta`/`parametros` são nullable porque a ausência É a informação —
e o JSON guarda os parâmetros canônicos, não um blob livre.**

Itens de completude não têm ação; forçar valor seria inventar dado. A nulidade
de `ferramenta`/`parametros` num item `completude` é o que permite aos
consumidores distinguir sem query extra, e a tipagem `Mapped[dict | None] =
mapped_column(JSON, nullable=True)` mantém o desserialização automática no ORM
(o que o `ItemCorrecao.parametros` devolve já é dict, não string a ser
reparseada). O conteúdo, por contrato do design (§5), são os **parâmetros
canônicos serializados** da chamada — mesma forma que a captura (T9) gravará —
para que a igualdade do dedup (decisão 5) compare valores com a serialização
canônica da F2 e não a representação de conveniência de quem gravou. O teste de
migração semeia ambos os perfis (legado e copiloto) e afirma o que cada coluna
deve conter em cada um.

**3. O índice de dedup foi avaliado e NÃO criado — e essa não-decisão está
documentada na própria migração.**

O design (§5) pede que o índice `(empresa_id, ferramenta, alvo_chave, status)`
seja avaliado na migração. A avaliação concluiu pelo **não-índice**: a
equivalência do dedup compara os parâmetros canônicos **serializados em JSON**
— comparação que nenhum índice B-tree cobre, permanecendo em nível de
aplicação (T9/T11) — e a busca de pendente equivalente é servida pelo índice
existente `ix_item_correcao_empresa_status`, pois a seletividade dominante é
empresa+status pendente e a fila pendente por empresa é pequena por natureza
(é uma fila de aprovação humana, não um log de alta vazão). Um índice novo só
agregaria custo de escrita em cada decisão de captura sem ganho de leitura
mensurável. O docstring do `upgrade()` registra essa análise — o lugar certo,
porque migração é o artefato que o próximo dev consulta antes de alterar a
tabela — e mantém a migração como fonte única da verdade sobre o esquema.

**4. Testes de migração em arquivo novo (`tests/test_migrations_acoes.py`): o
teto de 800 linhas manda extrair, e a fixture é reusada, não duplicada.**

O spec indica asserts em `tests/test_migrations.py` (Where), mas o arquivo
irmão já carrega 773 linhas — os 114 novos estourariam o teto de 800 linhas do
repositório, cuja prescrição é exatamente extrair. O módulo novo documenta o
desvio no docstring e reusa a fixture `alembic_config` de `test_migrations.py`
pelo **nome canônico** com `# noqa: F811` na linha do parâmetro anotado (padrão
L-072: o pytest registra a fixture importada pelo nome do binding no módulo, e
alias quebra a descoberta). A anotação segue a do irmão (`tuple[Config, str]`),
e a semeadura usa `uuid4().hex` (32 hex, sem traços), coerente com o bind do
tipo `Uuid` do modelo (L-060) — compatível tanto com o CHAR(32) do SQLite quanto
com a entrada UUID nativa do Postgres.

**5. Round-trip com semeadura ANTES do upgrade: a migração é provada contra o
cenário real de produção, não contra banco vazio.**

A ordem do teste é deliberada: sobe até o pai (`f4d5e6f7a8b9`), **semeia uma
linha legada no esquema antigo**, então aplica o upgrade e verifica (a) as três
colunas existem, (b) a linha legada tem `origem='completude'` com
`ferramenta`/`parametros` NULL — provando o backfill em dado pré-existente, que
é o risco real desta migração —, (c) semeia um item de copiloto já no esquema
novo e afirma os três valores, e então faz o downgrade e afirma a ausência das
três colunas: **1 asserção por coluna em ambas as direções** (L-037 — a lição
que nasceu do teste de migração da F2 que validava 1 de 5 colunas e sem
downgrade). A semeadura bruta por `text()` é o padrão do arquivo irmão e
mantém o teste independente do ORM (que mudaria junto com o modelo).

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **`'completude'` literal duplicado entre migração e modelo.** O valor default
  aparece em três lugares (docstring, `server_default` da migração,
  `server_default` do modelo). A duplicação é consciente: é o custo aceitável de
  manter o esquema autogenerável sem `server_default` implícito que o Alembic
  não enxerga; centralizar numa constante Python não removeria o literal do DDL
  do banco, que é o que precisa bater.
* **Sem CHECK constraint no domínio de `origem`.** Um domínio de dois valores
  poderia virar `CHECK (origem IN ('completude','copiloto'))`. Fica em nível de
  aplicação (como `status`, que também não tem CHECK na F2) por consistência
  com o padrão pré-existente da tabela e para não complicar o round-trip do
  downgrade no SQLite (drop de constraint em batch); se a F2b introduzir um
  terceiro valor de origem, a constraint merece revisão junto.
* **JSON no SQLite é TEXT sem validação de forma.** Na matriz SQLite a coluna
  não valida conteúdo; a validação da estrutura dos parâmetros é responsabilidade
  da captura (T9), que grava a serialização canônica, e o teste usa `str()`
  defensivamente na asserção porque o SQL bruto não aplica o processor do
  SQLAlchemy — no Postgres o psycopg2 devolve `dict`, no SQLite `str` (L-073).
* **Dois engines no teste virou um.** O teste criava um segundo engine
  `create_engine(db_url)` apenas para inspecionar as colunas pós-downgrade;
  o self-review reduziu a reuso do engine já aberto — `inspect()` não cacheia
  esquema entre chamadas, então não há risco de leitura obsoleta, e sobra um
  recurso a menos sem dispose.

## 4. O que vem a seguir (Roadmap Imediato)

* **T3 (Mock `TOOLS` escopado ao REPL):** contrato que garante que nenhum mock
  de escrita/ação chega ao REPL read-only — protege as colunas de `origem`
  contra itens falsos de copiloto fora do caminho aprovado.
* **T9 (Serviço de captura `correcoes/captura.py`):** primeiro produtor dos
  novos campos — materializa `origem='copiloto'` com `ferramenta` e
  `parametros` canônicos e implementa o dedup sem índice (decisão 5).
* **T13 (Executor de ações aprovadas):** primeiro consumidor executável —
  brancha em `origem == 'copiloto'` e resolve a ação a partir de
  `ferramenta`/`parametros` gravados por esta migração.
* **T14 (Fila e histórico web):** apresenta itens de ação na UI de correções,
  separando as filas pelo `origem` que esta revision estabeleceu.

## 5. Validação de Qualidade e Segurança

* **Garantias de negócio/privacidade:** nenhuma linha existente é alterada
  além do backfill de `origem='completude'` (que não vaza dado nenhum — é um
  rótulo de proveniência); `ferramenta`/`parametros` nascem NULL e só recebem
  conteúdo do copiloto autenticado na F2b. O downgrade é simétrico e testado —
  reverter o deploy não deixa resíduo de esquema.
* **Cobertura e testes automatizados (re-rodados neste self-review, via WSL):**
  gate de migrações `uv run pytest tests/test_migrations.py
  tests/test_migrations_acoes.py --no-cov -q` → **17 passed, 1 skipped** (skip
  é o teste Postgres-only da matriz, sem `GESTLOG_TEST_DATABASE_URL` local).
  Round-trip cobre as três colunas nas duas direções + os dois perfis de
  semeadura (legado F2 e copiloto).
* **Padrões de qualidade:** `uv run black --check src/gestlog/db/models.py
  alembic/versions/ tests/test_migrations_acoes.py` → *13 files would be left
  unchanged*; `uv run ruff check src/ tests/ alembic/` → *All checks passed!*;
  teto de 50 linhas por função verificado por AST (máx. 33 — o `upgrade()`,
  majoritariamente docstring). Cadeia de revisões linear:
  `f4d5e6f7a8b9` era o head na base e `78fa1d59498d` é o único filho — sem
  branching.
