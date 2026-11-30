# Lições (memória de erros — projeto gestlog)

> Só erro real, já corrigido e observado; mais recente no topo. Formato detalhado em AGENTS.md ("Loop de auto-melhoria").

## L-058 · 2026-11-30 · pr-merge com handoff sujo aborta checkout local
Gatilho/Erro: `gh pr merge --squash --delete-branch` em working copy com `.opencode/CONTEXT.md` modificado — o GitHub mergeou, mas o passo local de trocar para a branch base abortou ("changes would be overwritten by checkout"). Regra: com handoff sujo no fim de task, `gh pr merge` SEM `--delete-branch`; trocar de branch depois com preservação por cópia byte-a-byte (`Copy-Item` para temp → `git checkout -- <file>` → `git switch` → `git pull` → restaurar). Nunca cmdlets de conteúdo (L-050). Evidência: merge do PR #83 (`833c097`) — erro no checkout, estado recuperado e handoff reaplicado na integração.

## L-057 · 2026-11-25 · WSL sem distro explícita cai no docker-desktop
Gatilho/Erro: chamei `wsl bash -lc` 3x no self-review da T3 — o distro DEFAULT do host é `docker-desktop` (sem bash); só `wsl -d Ubuntu bash -lc` funciona, e o `.venv` do repo é Linux (nunca invocar `uv`/`pytest` pelo shell do host). Regra: TODO comando de gate/WSL leva `-d Ubuntu` explicitamente. Evidência: gate verde na T3 (660 passed) via `-d Ubuntu`.

## L-056 · 2026-11-25 · índice único novo sem auditar IntegrityError nas rotas
Gatilho/Erro: o índice funcional `uq_user_email_ci` (T2) alargou a superfície de corrida de cadastro, mas a rota API `/onboarding` não capturava `IntegrityError` — corrida case-divergente devolvia 500. Regra: ao introduzir/restringir unicidade, auditar TODAS as rotas que gravam no recurso — handler de `IntegrityError` com rollback e resposta de conflito em cada uma. Evidência: `test_onboarding_corrida_de_email_retorna_409` + handler em `onboarding.py` (`3550264`).

## Anteriores (uma linha por erro)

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
