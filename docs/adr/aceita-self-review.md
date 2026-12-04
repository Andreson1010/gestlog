# ADR: aceita-self-review (épico seguranca-sweep — tarefa ACEITA)

## 1. Contexto & Objetivo

A ACEITA é a última task do épico **seguranca-sweep** e fecha o ciclo que as
T1–T6 abriram por partes. Cada task mergada prova seu controle em isolamento —
quota em `test_metering.py`, redação em `test_service.py`, unicidade de conversa
nas migrações — mas a defesa de segurança real é o **encadeamento**: um turno do
tenant cruza todos os controles numa única transação, e é exatamente nas
costuras entre eles (redação ANTES do metering? quota ANTES do modelo? conversa
única ATRAVESSANDO dois serviços?) que consertos locais costumam se anular.
Um turno que grava uso sem quota, ou que redige no prompt mas vaza no histórico,
passaria limpo por qualquer teste isolado das tasks.

Por isso o requisito da ACEITA não é "mais um teste", é um **varredura de
aceitação discriminante**: dois testes que falhariam em qualquer ponto do
código pré-épico, cobrindo o que o Success Criteria do spec exige —
`C-1 + I-5 + I-7 + I-8 + I-9 + EDG-02` num fluxo único. O diff não toca código
de produto: são dois testes, o mapa discriminante gravado no spec e o bloco
ACEITA de `tasks.md` — o épico já está todo mergado; a ACEITA é a prova de
que a soma dele se sustenta antes do PR de release (`feat/seguranca-sweep →
main`, tag `v0.5.0`).

## 2. Decisões de Arquitetura

**1. Teste no nível do serviço (`CopilotService` + `db_session`), não HTTP**

Os seis controles sob teste (quota, redação, conversa única, fontes, metering,
auditoria) moram todos ABAIXO da camada de rota — a varredura por cima do
`FastAPI` acrescentaria o ruído de sessão HTMX/SSE sem exercitar nenhum deles
mais fundo. Seguimos o padrão de `tests/copilot/test_service.py`
(`db_session` + `fake_model_cls`), que é o isolamento mais próximo do fluxo
real sem chamar rede: o turno cruza o caminho inteiro
`quota → redação → grafo → persistência → auditoria`, só substituindo o
provedor. A isolância cross-tenant do EDG-02 é provável nesse nível: duas
empresas, duas sessões de serviço, mesma transaction-scoped fixture.

**2. O "bloqueia ANTES do modelo" é provado pelo silêncio do fake, não pela mensagem**

O teste da quota não se satisfaz com `resposta == MENSAGEM_QUOTA_EXCEDIDA` —
uma recusa após a chamada ao modelo devolveria a mesma string. O discriminante
está em `model_b.mensagens_recebidas == []`: o fake captura EXATAMENTE o que o
grafo envia ao provedor, então nenhuma mensagem recebida é prova física de que
o check abortou antes do LLM. Complementam a prova o estado que a recusa
precisa deixar intacto: nenhuma conversa criada, nenhum `UsageRecord` novo
(apenas a semente de 1 token que esgota a quota), `recomendacao_id is None`.
A empresa A responde na sequência com quota `NULL` (herda o teto global) —
o mesmo turno, outro tenant, sem block: a isolância por linha, não global.

**3. A conversa única (I-9) exige um SEGUNDO serviço, não um segundo turno**

`test_dois_turnos_gravam_na_mesma_conversa` (T5) chama o mesmo objeto
`CopilotService` duas vezes — prova a continuidade dentro do processo. A
ACEITA constrói um serviço NOVO (`fake_model_cls` + `_servico` com os mesmos
`empresa_id`/`user_id`) para o segundo turno, porque a fenda do I-9 é
cross-instância: sem a constraint única + lookup por tenant, cada serviço
criaria sua conversa e o `len(list) == 1` estouraria com `2`. A asserção
`["user", "assistant"] * 2` na sequência de mensagens ancora no dado real
(sequência intercalada do histórico), não em truthiness de ORM — padrão
da lição L-029.

**4. A redação é verificada nos DOIS pontos onde ela pode regredir**

I-5 tem duas superfícies: o prompt que sai para o modelo e o histórico que
persiste. O helper `_assert_pii_redigida` assevera as duas — o e-mail/CPF/CNPJ
ausentes de `_texto_recebido(model)` (concatenação de todos os lotes
`mensagens_recebidas`, cobrindo supervisor + especialista) e ausentes de
`turno.pergunta`, com os marcadores `[EMAIL]`/`[DOCUMENTO]` presentes nos
dois. Os dados reais das tools continuam intactos — o teste confirma que
`consultar_estoque` ainda devolve `quantidade 120`, provando que a redação
de PII não degradou os dados legítimos do domínio (o redator deve tocar
identidade, não estoque).

**5. Semeadura por repositório, determinística e sem HTTP**

`StockRepository.upsert`, `UsageRepository.record` e `EmpresaRepository.create`
montam o cenário direto no banco — a "corrida" que esgota a quota da empresa B
é semeada (`quota=1`, 1 token registrado), tornando o bloqueio determinístico
em qualquer dialeto. Nada de fixture de rede, nada de Ollama: o `FakeChatModel`
do `conftest` responde com rotas pré-fila (`routes=["estoque", "FINISH"]`) e
tool calls no formato canônico do AGENTS.md (L-054), estimando tokens fixos
(10 e 5) para o metering do C-1.

**6. O teste de aceitação também obedece ao teto de função (achado do self-review)**

O teste 1 nasceu com 66 linhas — acima do teto de 50 do AGENTS.md, embora com
black/ruff verdes (nenhum linter mede tamanho de função; lição L-066). A
fatiagem extraiu dois helpers que PRESERVAM o comportamento asserido e o nome
do teste citado no spec: `_assert_pii_redigida` (superfície I-5) e
`_segundo_turno_na_mesma_conversa` (superfície I-9). O teste caiu para 46
linhas com as asserções idênticas — a extração seguiu a fronteira semântica
dos achados, não a contagem. No re-review do PR, as melhorias de docstring e
de auditoria (evento `recomendacao`) empurraram o teste de volta a 52 linhas —
recorrência da mesma armadilha, agora corrigida com o helper
`_assert_auditoria` (superfície de auditoria I-5): 47 linhas, medido por AST.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **SQLite local prova a semântica; a corrida física fica no Postgres da matriz.**
  O bloqueio por quota semeada é determinístico em ambos os dialetos; a
  contenção real (dois turnos simultâneos, `FOR UPDATE`) já é provada pelos
  testes skipáveis de `test_metering.py` no CI — duplicá-la aqui trocaria
  tempo de suíte por cobertura que outro teste já carrega (padrão da matriz,
  L-038). A leitura do gate é honesta no spec: SQLite local via WSL2
  (693 passed, 99,08%), Postgres via matriz no PR.
* **Helpers `_tool_comum`/`_texto_recebido` duplicam o de `test_service.py`.**
  Extraí-los para `tests/apoio.py` acoplaria os arquivos de aceitação ao
  padrão de serviço; a duplicação de ~10 linhas entre suítes segue o
  precedente de `test_f1_mvp.py` e mantém cada bateria legível por si.
* **Os tokens do fake (10, 5) não medem o provedor real.** O C-1 da ACEITA
  prova o REGISTRO (um `UsageRecord` com `tokens > 0` por turno), não a
  exatidão da contagem — essa é cobertura do I-7 (`tokens_sem_metadata_...`).
* **`quota=1_000_000` no teste 1 depende do default do `Settings`.** Foi a
  pendência resolvida no rascunho: o default herdado (`NULL` → teto global)
  era suficiente, mas o valor explícito isola o teste de mudanças de config —
  o teste não deve quebrar porque o operador apertou o teto.

## 4. Limitações Conhecidas

* **O critério ACEITA do spec segue `[ ]` até a matriz do CI.** O gate local
  rodou no SQLite; a convenção do epíco (`Success Criteria` com "só `[x]`
  com a suite verde no dialeto") deixa os critérios abertos até o PR —
  conservadorismo deliberado da lição L-044/45, não esquecimento.
* **A ACEITA não prova constraint de unicidade em corrida.** O segundo turno
  cross-instância exercita o lookup/caminho feliz; a recusa de duplicatas
  simultâneas é cobertura de `test_migracao_aborta_com_conversas_duplicadas`
  (T5, migração com round-trip).
* **Turno só-supervisor e teto global não entram nesta varredura.** São
  cobertos por `test_turno_so_supervisor_conta_tokens` e pelos testes de
  `check_teto_global` da T1; a ACEITA encadeia o fluxo de especialista, que
  é o caminho com todas as superfícies expostas.

## 5. Validação de Qualidade e Segurança

* **Teste focado:** `uv run pytest tests/acceptance/test_seguranca_sweep.py
  --no-cov -v` → **2 passed**; `black --check` e `ruff check` limpos no
  `tests/acceptance/` pós-refatoração.
* **Nomes do spec batem com a suíte:** os 24 nomes de teste citados no
  Success Criteria de `spec.md` foram verificados por busca em `tests/`
  (inclusive os 2 nomes do diff de `test_config.py` corrigidos no rascunho) —
  nenhum nome fantasma.
* **Discriminantes contra a versão vulnerável:** sem a redação (T3) o prompt
  conteria o e-mail bruto → `assert "ana.silva@x.com" not in prompt` falha;
  sem quota pré-check (T1) o fake receberia as mensagens →
  `mensagens_recebidas == []` falha; sem unicidade cross-instância (T5) o
  segundo serviço criaria a segunda conversa → `len == 1` falha.
* **Escopo limpo:** nenhum arquivo de `src/` tocado (git status confirma);
  os demais arquivos do diff são memória/config herdados de sessão anterior
  (já revisados) e spec/tasks do épico. Sem `print`, sem comentário fora de
  docstring, docstrings em português, `from __future__ import annotations`
  na linha 8 (após o docstring), nenhum teste toca rede/Ollama.

## Achados corrigidos no self-review

* **Teto de linhas (leve, corrigido):** teste 1 com 66 linhas (>50 do
  AGENTS.md) → extração de `_assert_pii_redigida`, `_assert_auditoria` e
  `_segundo_turno_na_mesma_conversa` → 47 linhas (AST), asserções idênticas,
  nome do teste preservado (citado no spec). Lição registrada como L-066
  (com recorrência apanhada no re-review do PR).
* **Sem demais achados:** nenhuma falha lógica, nenhuma violação de fronteira,
  nenhuma asserção em affordance/ORM truthy, nenhuma dependência de rede.
  Nenhum arquivo fora do escopo foi modificado.
