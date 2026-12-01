# ADR: seguranca-sweep-t6-config — rede LLM e segredos fail-closed

**Task**: T6 (I-12/I-13, CFG-01..04, EDG-10) · **Branch**: `feat/sec-t06-config` · **Data**: 2026-12-01

## 1. Contexto & Objetivo

Duas superfícies de risco ficaram fora do varredura até aqui. A rede: o
`ChatOpenAI` era construído sem timeout nem limite de retry — uma rede
instável ou um endpoint travado suspende o turno do operador indefinidamente
(ou despenca a chamada sem degradação controlada). Os segredos: `auth_secret`
e `llm_api_key` viviam como `str` solta em `Settings`, aparecendo em claro em
qualquer `repr`/log do objeto, e o guardião de "isto é produção" era
exclusivamente a variável `AMBIENTE` — um deploy esquecido com `AMBIENTE=dev`
subia com o segredo de desenvolvimento apontando para um banco externo. Esta
tarefa fecha as três portas com validação fail-closed na construção da
configuração: se a configuração é insegura, o processo **não sobe**.

## 2. Decisões de Arquitetura

**1. Timeout e retries são parâmetros nativos, não lógica própria (CFG-01)**
`config.py` ganha `llm_timeout_s` (default 60, `> 0`) e `llm_max_retries`
(default 1, `0..5`), e `llm.py::build_chat_model` repassa os dois direto ao
`ChatOpenAI` (`timeout=`, `max_retries=`). Nada de wrapper com `signal`/threads:
a biblioteca já implementa o que se precisa, e a faixa validada (`le=5`)
impede que um erro de digitação transforme o retry em ampedidor de carga.
O teste de fábrica captura os valores no construtor sem tocar rede (I-12).

**2. Segredos tipados como `SecretStr` (CFG-04)**
`auth_secret` e `llm_api_key` passam a `SecretStr`: o `repr(Settings)` — que
acaba em log de erro, telemetria ou sessão de debug — mascara os valores em
vez de expô-los. Os três consumidores que precisam do valor em claro
(`JWTStrategy` em `auth/backend.py`, os dois `*_token_secret` em
`auth/manager.py`) chamam `.get_secret_value()`; o `ChatOpenAI` aceita
`SecretStr` nativamente, então `llm_api_key` segue direto. O tipo no contrato
faz a política visível no código, em vez de depender de disciplina de quem
adiciona um `logger.debug(settings)` amanhã.

**3. Produção é detectada pela geografia da configuração, não por uma flag
(CFG-02/EDG-10)**
Nova heurística `Settings._execucao_prod`: produção é `AMBIENTE=prod` **ou**
o `database_url` apontando para host não-local (fora de
`{localhost, 127.0.0.1, ::1, ""}`; backend `sqlite` é sempre dev — é o banco
dos testes e do desenvolvedor). Em qualquer execução prod-like, segredo
default ou curto (`< 32`) recusa a construção da `Settings` com `ValueError`.
O ganho é o cenário EDG-10: deploy real com `AMBIENTE=dev` esquecido não
sobe — o fail-closed pela configuração que **efetivamente aponta** para
infraestrutura externa, e não por uma etiqueta que pode estar errada.

**4. `AMBIENTE=prod` exige Postgres (CFG-03)**
Com etiqueta explícita de produção, um `database_url` SQLite também recusa a
subida: SQLite não atende a operação multi-tenant do produto (lock de arquivo,
sem rede), e deixar isso explodir só no primeiro acesso seria falhar aberto.
A checagem fica no mesmo `model_validator`, mantendo a configuração como
ponto único de falha segura — quem sobe o serviço descobre o erro no boot,
não no primeiro turno.

## 3. Concessões e Escolhas Práticas (Trade-offs)

* **Heurística por host do `database_url`:** um Postgres local usado como
  "produção de mentira" burla a heurística — mas o risco simétrico (bloquear
  ambiente legítimo de dev por um falso positivo) é pior para o fluxo de
  trabalho; a etiqueta `AMBIENTE=prod` cobre o caso real.
* **Mensagens de erro citam "produção", não `AMBIENTE=prod`:** a mensagem
  antiga ficou mentirosa quando a recusa passa a vir da heurística de host;
  o texto agora descreve a condição real da recusa.
* **URL malformada recusa a subida com `ValueError` limpo (L-064):** sonda do
  self-review revelou que `make_url` lança `ArgumentError`/`ValueError` cru
  (porta não numérica) — pydantic só envelopa `ValueError` em
  `model_validator(mode="after")`, então a string crua escapava fora da
  estratégia de erro do design. O helper `_url_database` traduz para
  `ValueError("DATABASE_URL inválida: ...")` e **não reproduz a string
  original** na mensagem nem na causa encadeada (`raise ... from None` —
  conserto do review #86: a `ArgumentError` do SQLAlchemy embute a URL
  original, com senha, no traceback; o diagnóstico fino cede ao risco de
  vazamento em log de boot).
* **Sem `cache_clear` automático:** o memo de `get_settings` continua igual —
  testes que mudam env seguem o gotcha do AGENTS.md; mudar o mecanismo de
  cache para agradar testes seria acoplar produção ao instrumentation.

## 4. O que vem a seguir (Roadmap Imediato)

* **ACEITA (bateria final do épico):** valida ponta-a-ponta o conjunto das 6
  tasks sobre a configuração endurecida — é a última task antes da release.

## 5. Validação de Qualidade e Segurança

* **Garantias de Segurança:** segredo de dev/curto não sobe com host externo,
  mesmo com `AMBIENTE=dev` (EDG-10 — discriminante I-13); `AMBIENTE=prod`
  recusa SQLite; `repr(Settings)` não expõe segredo nem API key (CFG-04).
* **Cobertura e Testes Automatizados:** `test_timeout_e_retries_chegam_ao_chat_openai`
  (discriminante I-12, sem rede), faixas de validação dos campos novos,
  heurística prod-like nos quatro cenários (prod/externo/local/sqlite), e
  `test_repr_nao_exponha_segredo_nem_api_key`; suíte completa verde.
* **Padrões de Qualidade:** `black --check`/`ruff check` limpos; cobertura
  ≥ 80% mantida; nenhum teste toca rede (FakeChatModel/fábrica com kwargs
  capturados).

## 6. Limitações conhecidas (deferidas)

* **`database_url` segue como `str` em `Settings`:** a senha do banco aparece
  em claro no `repr(Settings)` e em qualquer log que serializasse o objeto —
  o `SecretStr` desta task cobre apenas `auth_secret`/`llm_api_key` (escopo da
  spec). A heurística de host e o parse do helper mascaram a credencial nas
  *mensagens de erro*, não no repr. Dívida candidata para o backlog do épico
  (mesma natureza dos achados LOW).
* **Heurística por host burlável por Postgres local:** um Postgres na própria
  máquina usado como banco "de produção" passa como dev — aceito em §3;
  a etiqueta `AMBIENTE=prod` cobre o caso intencional.
* **Bypass por query-string fechado (review #86, M1):** o psycopg honra
  `?host=` na query-string do `database_url`, então `_execucao_prod` inspeciona
  também `url.query["host"]` quando o netloc não traz host — `?host=dbserver`
  externo é produção com o mesmo rigor.
* **Casos-limite da heurística cobertos por teste (review #86):** `::1`
  (make_url remove os colchetes da notação IPv6), host ausente
  (`postgresql:///gestlog`, socket Unix → local), `sqlite` em `:memory:` e em
  arquivo (sempre dev), host externo no netloc e host externo via `?host=`
  query — todos parametrizados em `tests/test_config.py`.
