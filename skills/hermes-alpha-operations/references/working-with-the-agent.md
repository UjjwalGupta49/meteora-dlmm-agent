# Working with the agent — VM operations, fleet workflow, review standards

Practical knowledge for operating on the live system without breaking it, and for running
multi-agent implementation fleets that ship reviewed PRs.

## Contents
- System map (where everything lives)
- Safety rules when touching the VM
- Deploy procedure
- Post-deploy verification checklist
- The fleet workflow (parallel implementers + strict reviewer)
- Review standards and the failure-mode attack
- Implementer quirks (observed, stable)
- Environment gotchas

## System map

- **VM**: `ssh <HOST>`, repo at `/root/meteora-agent` (this repo), live capital.
- **Five Hermes profiles** under `/root/.hermes/profiles/`: `meteoratrader` (watcher cron
  */5min + gated LLM trade decisions; the only submit authority), `meteorareflect` (daily
  reflection), `meteoraresearch` (scout 6h + market posture 8h), `meteoralab` (feature lab),
  `meteoraeval` (dormant sandbox).
- **Wrappers live OUTSIDE the repo** and are mirrored in `deploy/hermes/profiles/`:
  the trader watcher wrapper (quota guard, health alerts, posture fallback, decision trigger)
  and the shared `learning_watch.py`. Repo changes to these files do nothing until copied to
  `/root/.hermes/profiles/<p>/scripts/`.
- **Authority chain composes by min()**: user `config/trading_limits.json` ≥ posture ceiling
  (`research/market_posture.json` via `scripts/posture.py`) ≥ agent `config/risk_policy.json`
  ≥ per-wake judgment.
- **Ground truth for grading**: `history/position_ledger.jsonl`, `history/equity_curve.jsonl`,
  `history/prediction_grades.jsonl`, `research/strategy_scorecard.json`,
  `research/rubric_report.json`.
- **Decision records** go through `scripts/journal.py` only (schema v2 enforced); direct
  appends to `logs/decisions.jsonl` trigger a schema-leak alert.

## Safety rules when touching the VM

- Never print secrets: `.env` values, signed transaction bytes, private keys, or URLs with
  key query params. Key names only.
- Never run `scripts/execution.py` with `--submit` from an interactive session unless the
  operator explicitly ordered that trade. Simulate paths are fine.
- The live agent EDITS tracked files (MEMORY.md, strategy cards, registries, pools.json) as
  it learns. Before any `git pull` on the VM: check `git status`; if dirty, either commit the
  drift ("Live state sync: ...") or `stash → pull → pop`. NEVER `git reset --hard` — that
  destroys the agent's learned state. Before merging a batch to main, commit the VM drift to
  main first so the batch is built around it.
- Crons fire every 5 minutes. File copies are atomic enough (running Python already loaded
  its code), but avoid editing state files by hand while a tick may be mid-write.
- Destructive vs non-destructive: `git pull --ff-only`, file copies with `.bak-*` backups,
  and `crontab` appends are non-destructive; anything deleting state/, history/, or resetting
  the working tree is destructive and needs explicit operator sign-off.

## Deploy procedure (after a merge to main)

```sh
ssh <HOST>
cd /root/meteora-agent && git status   # handle drift per rules above
git pull --ff-only origin main
# wrappers (only if deploy/hermes/profiles/** changed) — backup then copy:
TS=$(date +%Y%m%dT%H%M%S)
cp -a /root/.hermes/profiles/meteoratrader/scripts/market_watch.py{,.bak-$TS}
cp deploy/hermes/profiles/meteoratrader/scripts/market_watch.py /root/.hermes/profiles/meteoratrader/scripts/
for p in meteorareflect meteoraresearch meteoralab; do
  cp -a /root/.hermes/profiles/$p/scripts/learning_watch.py{,.bak-$TS}
  cp deploy/hermes/profiles/shared/learning_watch.py /root/.hermes/profiles/$p/scripts/
done
# skills changed? copy deploy/hermes/skills/... to /root/.hermes/skills/...
# crontab lines changed? diff deploy/system/root-crontab.txt vs crontab -l, append what's missing
npm test   # full python + node suite ON THE VM
```

Before copying the trader wrapper, verify `TRADE_DECISION_JOB_ID` in the repo copy matches
the live one (`grep TRADE_DECISION_JOB_ID` both files) — it is hardcoded and profile cron
job ids differ per install.

## Post-deploy verification checklist

Run each changed surface against live state and read the numbers back:

1. `npm test` on the VM (362+ tests; node smoke checks included).
2. One manual watcher run: `python3 scripts/market_watch.py`, then confirm the new packet
   fields in `state/latest_market_packet.json` and `state/latest_wake_evaluation.json`.
3. `python3 scripts/posture.py compute && python3 scripts/posture.py show` — sane regime,
   smoothed ceiling.
4. Any new script: run it once, inspect its output file.
5. `python3 scripts/notify.py --event <x> --message <y> --dry-run` if alert paths changed.
6. Read-only executor checks only (e.g. import and call a gate function against live
   `state/open_positions.json`) — never build/submit transactions to "test."
7. Watch the next two real cron ticks: `tail logs/watcher_trigger_runner.log`,
   `tail logs/watcher_triggers.jsonl`, confirm `rc=0` and expected wake behavior.
8. Confirm the alert channel is quiet (no unexpected Telegram pages).

## The fleet workflow (how the big waves shipped)

Roles: one orchestrator acting as **context-gatherer + strict reviewer** (never writes app
code except as a disclosed fallback when an implementer is blocked); N **implementers**
(Codex CLI `gpt-5.5` high reasoning, Cursor Composer 2.5) each in an **isolated git
worktree** on its own branch off the integration branch.

1. Decompose the plan into work items with minimal file overlap. Items touching the same
   file (`market_watch.py` is the usual collision) either serialize or accept a manual
   rebase-conflict resolution by the reviewer.
2. Per item, gather task-specific repo context and write a prompt with: role split, exact
   boundaries (files it may touch), named nearby patterns to follow (file:line), simplicity
   constraints, verification command (`python3 -m unittest discover -s tests`), "do NOT git
   commit," and a required final-response format. Pattern guidance is mandatory — never send
   a generic prompt into an established repo.
3. Launch implementers in parallel (background). Review each diff as it lands: full diff, not
   the summary; run the suite yourself; attack with failure modes (below). Fix rounds go back
   to the implementer with file:line findings and the smallest acceptable correction.
4. Reviewer commits (only the intended files), rebases onto the integration branch, opens a
   PR per item with a holistic description (what/why + a test section explaining what the
   tests assert and the command run), merges, moves on.
5. Integration branch → main as ONE PR after: full suite at HEAD, live-state sync from the
   VM committed to main, and the branch rebuilt around it.
6. Scale judgment: Codex-high for anything with subtle semantics (executor gates, wake
   policy, posture math); Composer for well-specified mechanical/pattern work. When an
   implementer hangs or loops, inspect the worktree first — the work is often complete.

## Review standards and the failure-mode attack

The bar (rejected work is cheaper than shipped bugs):

- **Simplicity first**: could this be smaller? Any new abstraction must already exist as a
  pattern in this repo. "Are these changes overcomplicated?" gets asked on every diff.
- **Nearby-pattern evidence**: every changed surface should look like its neighbors
  (stdlib-only Python, per-file load/write helpers, compact JSON prints, unittest style).
- **All uncommitted changes reviewed**, not just the headline file.
- **The failure-mode attack** — for each new code path ask, in order: What happens when its
  input file is missing? Malformed? Stale? When RPC fails? When it runs twice? When it runs
  during a broken tick? Classify the path (safety → fail closed; telemetry/anti-churn → fail
  open) and verify the code matches the classification. This attack found every
  would-have-been-live bug in fleet6.
- **Real-output verification**: integrations run against real tool output or live-shaped
  state in tests, not invented fixtures (case study 7).
- **Test minimalism**: every test asserts concrete behavior of the change; no
  framework-plumbing or duplicate-coverage tests.

## Implementer quirks (observed, stable)

- **Composer 2.5**: fast (50–120s), excellent on exact specs; twice crashed with "Agent
  Looping Detected" *after* completing all edits and running tests — always inspect the
  worktree before declaring a failed run lost; the work usually landed. Weaker on judgment
  gaps (missing None-guards, persistence edge cases) — spec precisely.
- **Codex gpt-5.5 high**: right choice for subtle semantics; produces good root-cause
  analyses. Fix rounds occasionally hang silently for 5+ minutes — kill, retry once, then
  apply the fix directly as a disclosed reviewer fallback if it's trivial. Watch for tests
  written against invented fixtures (case study 7).
- **Both**: will edit out-of-scope files if boundaries aren't explicit (a `.bak` file, an
  unrelated prose file); the prompt's "touch ONLY" list plus reviewer's selective `git add`
  is the defense.

## Environment gotchas

- **macOS case-collision**: the repo tracks both `SKILL.MD` and a `SKILL.md` symlink in
  `deploy/hermes/skills/meteora-strategies/` — on a Mac checkout one clobbers the other and
  every worktree shows a phantom typechange/deletion. Never commit that path;
  `git update-index --assume-unchanged deploy/hermes/skills/meteora-strategies/SKILL.MD`
  per worktree. (Fine on the Linux VM.)
- **zsh over ssh** mangles `==`, `=====`, and f-string quotes in heredocs — use double quotes
  and avoid bare `=`-runs in remote one-liners.
- Hermes cron `last_status`/`last_error` live in
  `/root/.hermes/profiles/<p>/cron/jobs.json`; `learning_watch.py` treats non-ok status as
  due (retry) and now pages Telegram on error.
- `quote-api.jup.ag` does not resolve on the VM — Jupiter quotes go through
  `lite-api.jup.ag/swap/v1/quote`, and pair-pool route probes need
  `onlyDirectRoutes=true` + `dexes=Meteora DLMM` or multi-hop SOL legs drown the signal.
- Interactive `hermes chat` sessions can hit command-approval auto-denials mid-action and can
  RACE the 5-minute cron (two simultaneous decisions) — pause or account for the next tick
  when running operator-directed sessions.
- Model quota is shared and finite: check `codex_usage`/auth state before launching large
  LLM workloads from the VM; the wrapper's quota guard shields the trader, and learning jobs
  reschedule when exhausted.
