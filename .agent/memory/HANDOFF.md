# Interruption Recovery & Multi-Agent Handoff Protocol (`HANDOFF.md`)

Use this protocol whenever a session is interrupted by rate limits, network errors, context compaction, or handed off to a different agent or contributor.

---

## Step 1: Orient in 60 Seconds
Run or read in this exact order:
1. Read `AGENTS.md` (rules & boundaries).
2. Read `.agent/memory/STATE.json` (find `current_phase`, `active_module`, `next_action`, `blockers`).
3. Check `git status` and `git log -n 5 --oneline` to confirm whether uncommitted edits exist.
4. Read `.agent/memory/LESSONS.md` for known environment gotchas.

## Step 2: Verify Before Coding (Never Trust Stale State)
If `active_module` was in progress before interruption:
1. Run the existing test suite for that area (`pytest` and/or `npm run test`) to see what currently passes or fails.
2. Inspect uncommitted diffs (`git diff`) to determine whether partial code is clean or needs cleanup.

## Step 3: Execute One Module at a Time
1. Load ONLY the relevant doc in `docs/` (e.g., `docs/06-DB-DICTIONARY.md` for DB models, `docs/08-DESIGN-SYSTEM.md` for UI).
2. Implement the module cleanly (small, single-purpose functions, docstrings, zero duplicated logic).
3. Write and run unit + integration tests immediately (`pytest` / `vitest`).
4. Run lint & type checks (`ruff`, `mypy`, `eslint`, `tsc --noEmit`).
5. **Do not mark a module complete or move on until all checks pass.**

## Step 4: Checkpoint Before Stopping
Always update:
- `.agent/memory/STATE.json`
- `.agent/memory/PROGRESS.md` and `progress.txt`
- `.agent/memory/LESSONS.md` and `LESSONS.md` (if any pitfall or ADR occurred)
And create a clean Conventional Commit on the current branch.
