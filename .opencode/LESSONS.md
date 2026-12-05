# Lições (memória de erros — projeto gestlog)

> Só erro real, já corrigido e observado; mais recente no topo. Formato detalhado em AGENTS.md ("Loop de auto-melhoria").

# L-068 · 2026-12-04 · diretrizes de segurança embutidas no ciclo de código e auditoria
Gatilho/Erro: aplicar regras de segurança apenas no fim ou de forma solta deixa passar validação frouxa na entrada, SQL concatenado, IDOR/BOLA por falta de filtro de posse/tenant, segredos em cliente/logs e "falso verde" em revisão sem prova concreta. Regra: validar entrada no servidor antes (`model_validate + extra="forbid"` quando aplicável), parametrizar consultas no driver (`%s/$1`) e manter lista fixa para ordenação/colunas; filtrar leitura, atualização e exclusão por identidade autenticada e `tenant` (nunca confiar em IDs/dono enviados pelo cliente); em revisão/auditoria, consultar o guia completo em `docs/`e exigir evidência real (arquivo, linha, reprodução mínima, casos positivo e negativo e separação entre código e infraestrutura). Evidência: guia de segurança salvo em `docs/`´como referência sob demanda e diretrizes incorporadas ao fluxo do agente sem inflar o `/START`.

## L-067 · 2026-12-04 · main divergida com commit contido na base
Gatilho/Erro: `git pull` em main conflitou (main local tinha `2f3550e` nunca pushado, já contido na integração mergeada) e `git reset --hard` é DENY na allowlist do revisor (L-043). Regra: conteúdo contido ≠ reescrever — alinhar com `git merge -X theirs origin/main` e conferir árvore por `git diff origin/main HEAD` vazio; não pushar o merge local. Evidência: `0b4bfa3` local, árvore idêntica ao `origin/main` (`2271de9`), release segue via tag.

## L-066 · 2026-12-04 · lint verde ≠ função dentro do teto de linhas
Gatilho/Erro: no teste de aceitação da ACEITA dei a função por pronta com black/ruff verdes — nenhum dos dois mede tamanho de função; o teste 1 nasceu com 66 linhas contra o teto de 50 do AGENTS.md (todos os demais de `tests/acceptance/` cumpriam). Regra: linters não checam teto de linhas/aninhamento — medir a função (AST ou contagem) antes de dar por pronta E RE-MEDIR após qualquer edição (docstring/asserção nova empurram de volta); >50 → extrair helper preservando o nome citado no spec. Evidência: `test_seguranca_sweep.py` 66→46 linhas; re-review do PR apanhou RECORRÊNCIA (docstring + asserção de auditoria → 52) → `_assert_auditoria` extraído → 47 (AST), 2 testes + black + ruff verdes.

## Anteriores (uma linha por erro)
- **L-065** (2026-12-03): editar JSON/YAML por string-match caiu no pai errado (âncora `"permission": {` vivia aninhada em `mcp`) → após editar, verificar o CAMINHO da chave nova (parse + nível), não apenas "JSON válido" (`mcp`/`agents`/`permission` movidos à raiz do opencode.json).
- **L-064** (2026-12-01): validador pydantic `mode="after"` não envelopa exceção que não é ValueError/AssertionError → capturar a exceção da lib e relançar como `ValueError` com mensagem limpa (sem reproduzir a string original, que pode carregar senha).
- **L-063** (2026-12-01): condição de guarda prescrita pelo design é contrato, não paráfrase — copiar verbatim (`chamada["name"] != NOME_TOOL_RESPOSTA`); paráfrase "intermediário" destruiu a trilha "Fontes:" de um turno legítimo.
- **L-062** (2026-12-01): função a <10 linhas do teto de 50 + ramo novo → extrair helper, não engordar (node do especialista 54→44 linhas).
- **L-061** (2026-12-01): id de coluna uuid em mensagem de erro/teste em hex canônico (`str(...).replace("-","")`) — Postgres imprime tracejado e o `match=` estouraria no CI.
- **L-060** (2026-12-01): semeadura bruta tem que bater o bind processor por tipo de coluna — `Uuid` liga `.hex` SEM traços, `GUID` liga `str(uuid)` COM traços; INSERT e consulta no MESMO formato.
- **L-059** (2026-12-01): no batch, exclusão de constraint é `batch.drop_constraint(nome, type_="unique")` — `BatchOperations` não tem `drop_unique_constraint` (cascata de 9 testes de migração).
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
- **L-044/45** (2026-10/11): checkbox `[x]` só com código escrito E gate verde; item com parte quitada fica `[ ]` listando o residual (L-045 é recaída da L-044).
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
