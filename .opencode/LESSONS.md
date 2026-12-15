# Lições (memória de erros — projeto gestlog)

> Só erro real, já corrigido e observado; mais recente no topo. Formato detalhado em AGENTS.md ("Loop de auto-melhoria").

# L-071 · 2026-12-15 · linha assinatura >88 estoura E501 no gate
Gatilho/Erro: escrevi assinatura de teste parametrizado com 90 chars — ruff E501 deixou o gate vermelho e o "check rápido" virou round-trip na WSL. Regra: ao criar assinaturas longas (params: tuple[str, ...] + nome longo em pt-br), quebrar em parênteses de cara, não esperar o lint apontar. Evidência: gate E501 → wrap manual → 44 passed verde (`tests/correcoes/test_materiaizacao.py`).

# L-070 · 2026-12-15 · "polimento" de diretiva type:ignore quebrou o gate
Gatilho/Erro: no self-review da T5 troquei `d.classe = "so_trilha"  # type: ignore[misc]` por `setattr(d, "classe", ...)` para eliminar um comentário fora de docstring — ruff B010 recusou o setattr com atributo constante e o gate ficou vermelho. Regra: diretivas de tooling (`# type: ignore`) não são comentários de prosa e têm exceção implícita na regra "sem comentários fora de docstrings"; antes de "limpar" uma diretiva, verificar qual linter a exige (B010 proíbe setattr constante) e rodar o gate por cima do polimento. Evidência: gate B010 → revertido para atribuição + diretiva, 43 passed verde em `tests/correcoes/test_materiaizacao.py`.

# L-069 · 2026-12-05 · definição de roadmap a partir de docs obsoletos
Gatilho/Erro: declarei "próximo épico: F2 (HITL)" com base em ROADMAP/STATE desatualizados há 3 meses — a F2 já estava entregue (v0.3.0, PR #61, T1–T12 ✅, código `correcoes/` em produção); só descobri ao explorar o código para explicar. Regra: ANTES de definir próximo épico/estado do projeto, verificar o código e o histórico git (release tags, specs `[x]`, módulos existentes) — docs de planejamento podem estar obsoletos; conferir `git log -- <área>` e a existência real dos artefatos. Evidência: correção registrada em `b7f32db` (STATE.md/ROADMAP.md/CONTEXT.md retificados).

## L-068 · 2026-12-04 · diretrizes de segurança embutidas no ciclo de código e auditoria
Gatilho/Erro: aplicar regras de segurança apenas no fim deixa passar validação frouxa na entrada, SQL concatenado, IDOR/BOLA por falta de filtro de posse/tenant, segredos em cliente/logs e "falso verde" em revisão sem prova. Regra: validar entrada no servidor antes (`model_validate + extra="forbid"`), parametrizar consultas no driver e manter lista fixa para ordenação/colunas; filtrar leitura/atualização/exclusão por identidade autenticada e `tenant` (nunca confiar em IDs enviados pelo cliente); em revisão, exigir evidência real (arquivo, linha, reprodução mínima, casos positivo e negativo). Evidência: guia em `docs/business/KipperDev-Guia-Seguranca-Vibe-Coding.md`; baseline embutida no `ship-feature/SKILL.md` (commit `9de57fe`).

## L-067 · 2026-12-04 · main divergida com commit contido na base
Gatilho/Erro: `git pull` em main conflitou (main local tinha `2f3550e` nunca pushado, já contido na integração) e `git reset --hard` é DENY (L-043). Regra: conteúdo contido ≠ reescrever — alinhar com `git merge -X theirs origin/main` e conferir árvore por `git diff origin/main HEAD` vazio. Evidência: `0b4bfa3`, árvore idêntica ao `origin/main`.

## L-066 · 2026-12-04 · lint verde ≠ função dentro do teto de linhas
Gatilho/Erro: dei teste por pronto com black/ruff verdes — nenhum mede tamanho; 66 linhas contra o teto de 50 (e recorrência: docstring/asserção nova empurram de volta). Regra: linters não checam teto de linhas — medir função por AST após QUALQUER edição; >50 → extrair helper preservando o nome do spec. Evidência: 66→47 linhas, re-review apanhou 52 → `_assert_auditoria` extraído.

## Anteriores (uma linha por erro)
- **L-065** (2026-12-03): editar JSON/YAML por string-match pode cair no pai errado → verificar o CAMINHO da chave nova (parse + nível), não apenas "JSON válido".
- **L-064** (2026-12-01): validador pydantic `mode="after"` não envelopa exceção que não é ValueError → capturar a exceção da lib e relançar como `ValueError` (sem reproduzir a string original).
- **L-063** (2026-12-01): guarda prescrita pelo design é contrato — copiar verbatim; paráfrase destruiu trilha legítima.
- **L-062** (2026-12-01): função a <10 linhas do teto + ramo novo → extrair helper, não engordar.
- **L-061** (2026-12-01): id uuid em mensagem de erro/teste em hex canônico (`replace("-","")`) — Postgres imprime tracejado, `match=` estoura no CI.
- **L-060** (2026-12-01): semeadura bruta tem que bater o bind processor — `Uuid` liga `.hex` SEM traços, `GUID` liga `str(uuid)` COM traços.
- **L-059** (2026-12-01): batch drop de unique é `drop_constraint(nome, type_="unique")` — `BatchOperations` não tem `drop_unique_constraint`.
- **L-058** (2026-11-30): pr-merge com handoff sujo aborta checkout — `gh pr merge` sem `--delete-branch` + troca com cópia byte-a-byte.
- **L-057** (2026-11-25): TODO comando WSL leva `-d Ubuntu` explicitamente (default é docker-desktop, sem bash).
- **L-056** (2026-11-25): ao introduzir unicidade, auditar TODAS as rotas que gravam no recurso (handler de `IntegrityError` + rollback + conflito).
- **L-055** (2026-11-25): diff/stat de WSL em repo Windows é ruído CRLF — estado de working copy verifica-se pelo git do HOST.
- **L-054** (2026-11-25): tool call fake sem `id`/`type` recusa no AIMessage — formato canônico `{"name","args","id","type":"tool_call"}`.
- **L-053** (2026-11-25): stash não pega mudança commitada — testar contra outra ref: `git restore --source <ref> -- <path>`.
- **L-052** (2026-11-25): alembic `downgrade` alveja o PAI da revision X, não X — reconfirmar semântica antes do round-trip.
- **L-051** (2026-11-25): contagem declarada divergente da listagem — reconciliar item a item antes de pedir aprovação.
- **L-050** (2026-11-06): cmdlets de conteúdo pwsh corrompem UTF-8/CRLF que falha `git apply` — editar via Read/Edit/Write; patch com `[IO.File]::WriteAllText` + LF.
- **L-049** (2026-11-06): busca que respeita `.gitignore` é cega ao artefato ignorado avaliado — verificar com `git status --ignored` ou filesystem.
- **L-048** (2026-11-06): token que o EMISSOR possui nunca prova posse do e-mail — convite só cria conta nova (takeover cross-tenant, review PR #80).
- **L-047** (2026-11-06): poda de estrutura mutável por uso só ANTES de inserir a chave corrente; gatilho por tamanho pré-inserção usa `>=`.
- **L-046** (2026-11-06): em `htmx-ext-sse`, `hx-ext`/`sse-connect`/`sse-close` vão no ancestral comum a TODOS os `sse-swap`.
- **L-044/45** (2026-10/11): checkbox `[x]` só com código escrito E gate verde; item com parte quitada fica `[ ]` listando o residual.
- **L-043** (2026-10-26): allowlist do revisor contornável → negação por flag casa em qualquer posição e vem DEPOIS dos allows; valide EXECUTANDO bypass.
- **L-042** (2026-10-26): comitei estado inexistente no HEAD → confirme com `git status`/`git show` antes de alegar estado.
- **L-040** (2026-10-22): `bash "*": ask` travou subagente não-interativo → allowlist read-only + catch-all `deny`.
- **L-039** (2026-10-22): pedido ambíguo lido como decisão → quando a verificação quebra a premissa, pare e pergunte.
- **L-038** (2026-10-22): matriz Postgres ligada só ao `db_session`; `test_db.py` ficou em SQLite → migre todo fixture de banco e meça a cobertura alegada.
- **L-037** (2026-10-07): teste de migração validava 1 de 5 colunas, sem downgrade → 1 asserção por coluna em `upgrade` **e** `downgrade`.
- **L-035** (2026-10-06): não troque interpretador por causa do SAC; gate no WSL2 ou CI.
- **L-034** (2026-10-06): `head`/`tail`/`rg` não existem no pwsh; cmdlets nativos; `--body-file` no gh; comandos WSL em script `.sh`.
- **L-032** (2026-09-28): dispatcher/`Select` sem anotação apagavam a união → anote `_Resumo = A | B | C`; valide antes do `getattr`.
- **L-031** (2026-09-28): datetime aware relido do SQLite volta naive → normalize no teste, sem alterar produção.
- **L-029** (2026-09-27): asserção em affordance/ORM truthy e autofix de linter sobre `Row` não são seguros → ancore no dado/estado; 1 teste por elemento do conjunto.
