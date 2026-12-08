---
name: ship-feature
description: End-to-end delivery pipeline for this repo — branch, implement, test, open PR, MANDATORY code review, fix findings, squash-merge. Trigger with /ship-feature, or whenever the user asks to "ship", "deliver", "finish", or "merge" a feature/fix the full way through.
---

# Ship Feature

Seven steps, in order. Do not skip step 5. Do not commit to `main` directly — that is the #1 recurring failure this skill exists to prevent.

Read `AGENTS.md` at the repo root first for the exact branch naming, commit language, test commands, and gate thresholds.

---

## 1. Create feature branch

Never work on `main`. Branch off latest `main` first:

```bash
git checkout main
git pull origin main
git checkout -b feat/<short-name>   # or fix/<short-name> for bug fixes
```

Use the branch naming convention from `AGENTS.md` (e.g. `feat/`, `fix/`, `refactor/`, `data/`). Keep `<short-name>` kebab-case and descriptive. Follow the project's commit language and convention — when in doubt, match existing `git log` entries.

If currently on `main` with uncommitted work, branch first (`git checkout -b feat/<name>`), then commit — never commit to `main` and branch afterward.

**Board:** ao criar a branch da task, mova a issue correspondente para **`Em progresso`** (transições no `AGENTS.md` — "Regra de fluxo do board"; issue nasce em `Backlog` e só vai a `Pronto` com os 4 critérios preenchidos).

---

## 2. Implement

Follow the `build-with-tests` skill:

- Read `AGENTS.md` and match the existing patterns for the layer you're touching (backend/frontend/config/data).
- No hardcoded values — everything configurable goes in the project's config module.
- Functions < 50 lines, nesting < 4 levels, immutable data where the project uses it.
- `from __future__ import annotations` on line 1 of every `.py` file.
- `pathlib.Path` for paths, `logger = logging.getLogger(__name__)` instead of `print()`.
- No comments outside docstrings unless the project allows them.
- **Security baseline:** validate inputs on the server before use (rejecting unexpected fields/invalid formats), use parameterized queries + allowlists for dynamic columns/order, enforce authenticated user and `tenant` ownership on read/update/delete (never trusting client-supplied owner/tenant IDs), keep secrets out of client code/logs/errors, and consult the security guide in `docs/` when changing auth, data access, external calls, or rendering.
- Write tests alongside the code, not after.

Commit with the project's conventional commit format:

```bash
git add <specific files>
git commit -m "<type>(<scope>): <descrição curta>"
```

---

## 3. Run tests

Gate check — must pass before opening a PR. Use the commands from `AGENTS.md` / `Makefile`; the typical Python shape is:

```bash
uv run pytest          # full suite + coverage gate
uv run ruff check src/ tests/ alembic/
uv run black src/ tests/ alembic/
```

- All tests pass.
- Coverage stays at or above the project's threshold — write more tests if it drops, don't weaken assertions.
- New code has: happy path, empty/edge case, and failure-path tests (including unauthorized/invalid input cases when touching boundaries or access control).
- External services (LLM, HTTP, DB, vector store) are mocked — no test touches the network.
- Every boundary/empty-result path has a test.

If anything fails, fix it before proceeding. Do not open a PR with a red test suite.

---

## 4. Open PR

The task must have a board issue (created by `feature-factory` from `tasks.md`). Reference it in the PR body with `Fixes #<número>` — the merge closes the issue and the GitHub Projects card moves to Done. If the task has no issue, create it first (`gh issue create --label <feature-slug>`) and add it to the `gestlog` project board.

```bash
git push -u origin feat/<short-name>

gh pr create \
  --title "<type>(<scope>): <descrição curta>" \
  --body "$(cat <<'EOF'
## O que foi feito
- ...

## Por que foi feito
...

## Como testar
1. ...

## Checklist
- [ ] Testes passam
- [ ] Cobertura no alvo do projeto
- [ ] Segurança checada (entrada validada, queries parametrizadas, escopo por usuário/tenant, sem segredos/logs sensíveis)
- [ ] Lint ok
- [ ] Formatação ok

Fixes #<número da issue da task>
EOF
)"
```

Store the PR URL/number — needed for step 5.

**Board:** com o PR aberto, mova a issue para **`Em review`**.

---

## 5. MANDATORY code review

**Not skippable.** This is the step that has been missed before, causing findings to slip into merged code.

Spawn the **`code-reviewer-agent` subagent** (Task tool) against the opened PR diff. It runs on an independent model (`opencode-go/deepseek-v4.1-flash`), so it does not share the author's blind spots — this is the QA / Sênior / Tech Lead peer review, distinct from the author's self-review (phase 5.5 of `feature-factory`). Pass it the PR URL, the base branch, the `feature_slug` and the ADR path. **Before spawning, sync the base**: `git fetch origin` (the reviewer can also fetch, but a fresh `origin/<base_branch>` locally avoids reviewing against a stale base). It reports only (`edit: deny`); the builder fixes. Wait for the report before doing anything else. Don't invoke a plugin/cloud review variant (e.g. "ultra") automatically — that's billed and user-triggered only.

Do not proceed to step 6/7 until the review has actually run and you have its findings in hand.

---

## 6. Fix findings

Route findings by severity:

| Severity | Action |
|---|---|
| Critical / Important | Fix now, on the same branch, before merge |
| Minor | Fix now if trivial, otherwise note in PR and let the user decide |

Push fixes as **new commits** (never amend/force-push a PR others may have pulled):

```bash
git add <files>
git commit -m "fix(scope): endereça apontamento do code review"
git push
```

If findings were Critical/Important, re-run step 5 (`code-review`) on the updated diff before moving on.

---

## 7. Squash-merge

Only after the review is clean (or all blocking findings addressed):

```bash
gh pr merge --squash
```

Then sync local `main` (per `AGENTS.md`):

```bash
git checkout main
git pull origin main
git branch -d feat/<short-name>
```

**Board:** o merge fecha a issue (`Fixes #N`) e o workflow "Item closed" a move para **`Feito`** — confirme no board que a transição aconteceu.

---

## Hard rules

1. **Branch before commit, always.** If you're on `main`, stop and branch first.
2. **Step 5 is mandatory.** A PR with no code-review report is not done.
3. **Critical/Important findings block merge.** Only Minor findings are optional.
4. **Squash-merge, then pull `main`.** Don't leave local `main` stale after merging.
5. **Never force-push or amend commits already pushed to the PR branch** — push new commits instead.
