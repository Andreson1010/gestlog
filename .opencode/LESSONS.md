# Lições (memória de erros — projeto gestlog)

> Só erro real, já corrigido e observado; mais recente no topo. Formato detalhado em AGENTS.md ("Loop de auto-melhoria").

## L-064 · 2026-12-01 · validador mode="after" não envelopa exceção que não é ValueError
Gatilho/Erro: no self-review da T6, `_execucao_prod` chamava `make_url(database_url)` sem tratar URL malformada — SQLAlchemy lança `ArgumentError` (ou `ValueError` cru de `int()`) e pydantic só envelopa `ValueError`/`AssertionError` em `model_validator(mode="after")`, então `Settings()` explodia com exceção crua fora da estratégia de erro do design ("ValueError no model_validator"). Regra: parse de URL/config dentro de validador pydantic → capturar as exceções da lib e relançar como `ValueError` com mensagem limpa (sem reproduzir a string original, que pode carregar senha). Evidência: sonda com 3 URLs malformadas (ArgumentError ×2, ValueError ×1) + helper `_url_database`; `test_database_url_malformada_recusa_subida_com_mensagem_limpa` verde.

## L-063 · 2026-12-01 · condição de segurança do design é contrato, não paráfrase
Gatilho/Erro: no self-review da T4, apliquei `_sanitizar_marcadores` a TODO conteúdo de ToolMessage do ramo intermediário — mas o design.md prescreve literalmente `chamada["name"] != NOME_TOOL_RESPOSTA`: num lote multi-call, a tool terminal chegava pelo caminho intermediário e tinha a trilha legítima "Fontes:" destruída. Regra: quando o design prescreve uma condição/predicado exato para um guarda de segurança, copiá-lo verbatim para o código — "intermediário" (paráfrase) ≠ "tudo que não é o retorno terminal" (contrato). Evidência: guarda `if call["name"] != NOME_TOOL_RESPOSTA` no helper `_ferramentas_intermediarias`; suíte focada verde.

## L-062 · 2026-12-01 · estender função próxima do teto sem extrair helper
Gatilho/Erro: ao acumular `tools_consultadas` e sanitizar inline no `node` do especialista (agents/base.py), a função cresceu de 43 para 54 linhas — acima do teto de 50 do AGENTS.md, só percebido no self-review. Regra: ao adicionar um ramo novo a uma função a <10 linhas do teto, extrair o ramo para helper nomeado em vez de engordar o corpo (extração do ramo de tools intermediárias baixou o nó para 44). Evidência: contagem def-a-def 54→44 linhas; `tests/agents/test_specialists.py` verde.

## L-061 · 2026-12-01 · id no `match=` tem que bater com o FORMATO de saída do dialeto
Gatilho/Erro: no achado do self-review da T5, `pytest.raises(RuntimeError, match=<id hex>)` do fail-fast casava só no SQLite — no Postgres o `str(uuid.UUID)` devolve o id COM traços (hex vira não-substring) e o teste estouraria no job Postgres do CI, que eu tinha adiado para o PR. Regra: mensagem de erro de migração que lista ids de coluna uuid → normalizar para UM formato canônico (`str(linha).replace("-", "")` = hex) e fazer o `match=` no mesmo formato; semear e casar nunca divergem (irmã da L-060, lado saída). Evidência: análise dos formatos hex vs tracejado + `test_migracao_aborta_com_conversas_duplicadas` verde após normalizar na migração.

## L-060 · 2026-12-01 · semeadura bruta tem que bater o binding por tipo de coluna
Gatilho/Erro: no teste HST-04 (T5), semeei `conversation` via SQL cru com `user_id` como `uuid4().hex` — `get_by_user` voltou `None`. Causa: `Uuid` (SQLAlchemy) liga hex SEM traços, mas `GUID` (FastAPI Users) liga `str(uuid)` COM traços; a semeadura e a consulta usavam formatos divergentes. Regra: em semeadura bruta para colunas de id, conferir o bind processor do tipo da coluna (`Uuid` → `.hex`; `GUID` → `str(uuid)`) e usar o MESMO formato no INSERT e no parâmetro de consulta. Evidência: `test_leitura_devolve_a_conversa_mais_recente` vermelho→verde com `str(user_id)`.

## L-059 · 2026-12-01 · BatchOperations não tem drop_unique_constraint
Gatilho/Erro: no `downgrade` da migração 4 (T5) chamei `batch.drop_unique_constraint(...)` — `AttributeError: 'BatchOperations' object has no attribute 'drop_unique_constraint'`; 9 testes de migração pré-existentes caíram em cascata (o downgrade encadeado passa pela migração nova). Regra: no batch, exclusão de qualquer constraint é `batch.drop_constraint(nome, type_="unique")` (ou "check"/"fk") — só `create_unique_constraint` tem atalho próprio. Evidência: `test_migracao_conversa_unica_round_trip` + suíte de migrações verde (668 passed, 99,07%).

## Anteriores (uma linha por erro)

- **L-058** (2026-11-30): pr-merge com handoff sujo aborta checkout local — `gh pr merge` SEM `--delete-branch`; trocar de branch depois com preservação por cópia byte-a-byte.
- **L-057** (2026-11-25): TODO comando de gate/WSL leva `-d Ubuntu` explicitamente (default do host é docker-desktop, sem bash).
- **L-056** (2026-11-25): ao introduzir/restringir unicidade, auditar TODAS as rotas que gravam no recurso — handler de `IntegrityError` com rollback e resposta de conflito em cada uma.
- **L-055** (2026-11-25): diff/stat do WSL em repo Windows é ruído CRLF em massa ("260 arquivos") — estado de working copy verifica-se pelo git do HOST antes de qualquer reversão.
- **L-054** (2026-11-25): tool call fake sem `id`/`type` recusa no AIMessage — TODA fake segue o formato canônico do AGENTS.md (`{"name","args","id","type":"tool_call"}`).
- **L-053** (2026-11-25): stash não pega mudança já commitada — testar contra outra ref: `git restore --source <ref> -- <path>` (reverter com `--source HEAD` + `git status`).
- **L-052** (2026-11-25): alembic `downgrade` alveja o PAI da revision X, não X — reconfirmar a semântica "upgrade/downgrade TO rev" antes do round-trip (crítico na T5, migração 4).
- **L-051** (2026-11-25): contagem declarada divergente da listagem — reconciliar item a item antes de pedir aprovação sobre um conjunto.
- **L-050** (2026-11-06): cmdlets de conteúdo pwsh (Get/Set-Content, Out-File) corrompem UTF-8 de .md e geram CRLF que falha `git apply` — editar via Read/Edit/Write; patch com `[IO.File]::WriteAllText` + LF.
- **L-049** (2026-11-06): premissa "caminho não existe/regra morta" verifica com `git status --ignored` ou filesystem — busca que respeita `.gitignore` é cega ao artefato ignorado avaliado.
- **L-048** (2026-11-06): token que o EMISSOR possui nunca prova posse do e-mail; fluxo sem autenticação NUNCA altera credencial de usuário existente — convite só cria conta nova (takeover cross-tenant, review CRITICAL PR #80).
- **L-047** (2026-11-06): poda de estrutura mutável por uso só ANTES de inserir a chave corrente; gatilho por tamanho pré-inserção usa `>=`; teste da borda na frente.
- **L-046** (2026-11-06): em `htmx-ext-sse`, `hx-ext="sse"` + `sse-connect` + `sse-close` vão no ancestral comum a TODOS os `sse-swap` (fonte só em ancestrais) — ler o código da extensão antes de aninhar atributos.
- **L-045** (2026-11-06): item de doc com parte quitada parte pendente fica `[ ]` listando o residual — nunca `[x]` parcial (recaída da L-044 por subitem).
- **L-044** (2026-10-28): checkbox de dívida `[x]` antes de implementar → só com código escrito E gate verde.
- **L-043** (2026-10-26): allowlist do revisor contornável (refspec, `branch -f`, negação ancorada, `--no-index`) → negação por flag casa em qualquer posição e vem DEPOIS dos allows; valide EXECUTANDO bypass.
- **L-042** (2026-10-26): comitei CONTEXT.md com estado inexistente no HEAD → confirme com `git status`/`git show` antes de alegar estado (absorve L-041).
- **L-040** (2026-10-22): `bash "*": ask` travou subagente não-interativo → allowlist read-only + catch-all `deny` (nunca `ask`).
- **L-039** (2026-10-22): pedido ambíguo lido como decisão → quando a verificação quebra a premissa do pedido, pare e pergunte antes de editar config.
- **L-038** (2026-10-22): matriz Postgres ligada só ao `db_session`; `test_db.py` ficou em SQLite → ao criar matriz de dialetos, migre todo fixture de banco e meça a cobertura alegada.
- **L-037** (2026-10-07): teste de migração validava 1 de 5 colunas, sem downgrade → 1 asserção por coluna (valor + efeito no JOIN) em `upgrade` **e** `downgrade`.
- **L-035** (2026-10-06): recriei venv em 3.13 para driblar o SAC; bloqueio só migrou de DLL → não troque interpretador por causa do SAC; gate no WSL2 ou CI.
- **L-034** (2026-10-06): `head`/`tail`/`rg` não existem no pwsh; backtick e `"$VAR"` em `wsl bash -lc` quebram → cmdlets nativos; `--body-file`; comandos WSL em script `.sh`.
- **L-032** (2026-09-28): dispatcher/`Select` sem anotação apagavam a união → anote `_Resumo = A | B | C` e `Select[tuple[X]]`; valide antes do `getattr`.
- **L-031** (2026-09-28): datetime aware relido do SQLite volta naive → normalize (`.replace(tzinfo=UTC)`) no teste, sem alterar produção.
- **L-029** (2026-09-27): asserção em affordance/ORM truthy e autofix de linter sobre `Row` não são seguros → ancore no dado/estado do critério; 1 teste por elemento do conjunto (absorve L-026/L-028).
