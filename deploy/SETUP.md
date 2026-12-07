# Setup — Hermes Meteora HYPE/USDC LP Agent

Everything needed to rebuild this agent on a fresh Ubuntu VM. The repo root is the
agent workspace (`<REPO_DIR>` in the reference deployment); `deploy/`
captures the pieces that live *outside* the repo at runtime (Hermes profiles, cron
definitions, skills, systemd units, root crontab).

Runtime state (`state/`, `history/`, `logs/`, `research/*.jsonl`, scorecards,
backups) is intentionally not committed — the agent regenerates all of it.

## 1. Base system

- Ubuntu 24.04, 4 GB RAM minimum **plus a 2 GB swapfile** (four gateways ≈ 450 MB
  each; the 2 GB/no-swap configuration caused OOM kills that silently stalled the
  decision layer — see MEMORY.md).
- Packages: `python3` (**3.10 or newer**, tested on 3.11; the test suite fails on 3.9),
  `nodejs` (20+) + `npm`, `git`, `flock` (util-linux),
  `gh` (optional, for repo access).

```sh
git clone <this-repo> <REPO_DIR>
cd <REPO_DIR> && npm ci        # Meteora/Jupiter/Solana JS deps
```

## 2. Hermes agent runtime

Install Hermes (reference deployment: v0.17.0 at `/usr/local/lib/hermes-agent/venv`,
CLI on PATH as `hermes`). Then create the five profiles:

```sh
for p in meteoratrader meteorareflect meteoraresearch meteoralab meteoraeval; do
  hermes --profile $p init   # or first `hermes --profile $p` invocation
done
```

Copy the captured configuration over each fresh profile:

- `deploy/hermes/profiles/<p>/config.yaml` → `~/.hermes/profiles/<p>/config.yaml`
  (model routing: trader = xai-oauth `grok-composer-2.5-fast` with `openai-codex
  gpt-5.5` fallback; reflect/research/lab = `gpt-5.5` with Composer fallback;
  `reasoning_effort: high` everywhere).
- `deploy/hermes/profiles/<p>/SOUL.md` → `~/.hermes/profiles/<p>/SOUL.md`.
- `deploy/hermes/profiles/meteoratrader/scripts/market_watch.py` →
  `~/.hermes/profiles/meteoratrader/scripts/` — this is the **watcher wrapper**
  (quota guard, learning-artifact refresh, health alerts, trade-decision trigger).
  It hardcodes the trade-decision cron job id (`TRADE_DECISION_JOB_ID`); update it
  after recreating the cron jobs below.
- `deploy/hermes/profiles/shared/learning_watch.py` →
  `~/.hermes/profiles/{meteoraresearch,meteoralab,meteorareflect}/scripts/` — shared
  **learning wrapper** (quota guard, jobs.json due check, detached LLM trigger).
  Add it to Hermes cron as `--script learning_watch.py`; it derives the profile
  from its installed profile scripts path and supplies the documented job defaults.

### Skills

`deploy/hermes/skills/` holds the domain skills (meteora, meteora-lp,
meteora-strategies, meteora-typescript-sdk, binance-spot-api, jupiter-swap,
solana-kit, trading, incl. `meteora/trading-orchestrator`). Copy them into the
shared skills dir and/or each profile:

```sh
cp -r deploy/hermes/skills/* ~/.hermes/skills/
for p in meteoratrader meteorareflect meteoraresearch meteoralab meteoraeval; do
  cp -r deploy/hermes/skills/* ~/.hermes/profiles/$p/skills/
done
cd ~/.hermes/skills/meteora-typescript-sdk/scripts && npm ci   # node_modules not vendored
```

The repo's own `skills/meteora-strategy-system` (canonical strategy-learning
surface) is loaded from the workspace; no copy needed.

### Cron jobs

`deploy/hermes/cron/<p>-jobs.json` are the captured Hermes cron definitions:

| profile        | job                    | schedule                | kind |
|----------------|------------------------|-------------------------|------|
| meteoratrader  | meteora-market-watch   | `*/5 * * * *`           | `no_agent` script (`market_watch.py` wrapper) |
| meteoratrader  | meteora-trade-decision | disabled / event-fired  | LLM, fired by the wrapper via `hermes cron resume+run` |
| meteoraresearch| meteora-learning-watch | `0 * * * *`             | `no_agent` script (`learning_watch.py`) |
| meteoraresearch| meteora-research-scout | disabled / event-fired  | LLM, fired by `learning_watch.py` via `hermes cron run` |
| meteoralab     | meteora-learning-watch | `0 * * * *`             | `no_agent` script (`learning_watch.py`) |
| meteoralab     | meteora-feature-lab    | disabled / event-fired  | LLM, fired by `learning_watch.py` via `hermes cron run` |
| meteorareflect | meteora-learning-watch | `0 * * * *`             | `no_agent` script (`learning_watch.py`) |
| meteorareflect | meteora-reflection     | disabled / event-fired  | LLM, fired by `learning_watch.py` via `hermes cron run` |

Recreate them with `hermes --profile <p> cron add ...` using the prompts embedded
in the captured JSON (the `prompt` field is the full job instruction; the
trade-decision job also references skill `trading-orchestrator`). Then put the new
trade-decision job id into the wrapper's `TRADE_DECISION_JOB_ID`.

## 3. Secrets

Create `~/.hermes/.env` from `deploy/system/env.template`. Required keys:
`SOLANA_PRIVATE_KEY_BS58`/`_BS64`, `SOLANA_PUBLIC_KEY`, `SOLANA_RPC_URL`,
`JUPITER_API_KEY`, `TELEGRAM_BOT_TOKEN`, `TELEGRAM_HOME_CHANNEL`,
`TELEGRAM_ALLOWED_USERS`. Provider OAuth lives in `~/.hermes/auth.json` (log in
via Hermes; never commit). **Only `scripts/execution.py` may read the private
key.** Nothing in this repo prints `.env` values; keep it that way.

## 4. Services and host cron

Gateways run as systemd **user** units (root user, lingering enabled):

```sh
loginctl enable-linger root
cp deploy/systemd/hermes-gateway-*.service ~/.config/systemd/user/
XDG_RUNTIME_DIR=/run/user/0 systemctl --user daemon-reload
for p in meteoratrader meteorareflect meteoraresearch meteoralab; do
  XDG_RUNTIME_DIR=/run/user/0 systemctl --user enable --now hermes-gateway-$p
done
```

Root crontab (`deploy/system/root-crontab.txt`): Weekly
`scripts/rotate_history.py`, daily auth-backup sweep.

## 5. Trading configuration and rules

- `.hermes.md` — project constitution (invariants, three-job architecture, memory
  loop, pending-transaction scope rule). Read it first.
- `config/trading_limits.json` — hard limits, owner `user`, not editable by the
  agent: $250/position, simulation + confirmation required, SOL reserve ≥ 0.25,
  HYPE/USDC Meteora DLMM only, allowed mints pinned.
- `config/wake_conditions.json` — watcher wake policy; reflection may edit it only
  after `scripts/replay_wake_policy.py` shows improvement.
- `config/strategy_registry.json` + `skills/meteora-strategy-system/` — strategy
  cards (canonical) and machine projection.
- `prompts/*.md` — per-job instructions (trade-decision, reflection,
  research-scout, feature-lab).
- Emergency stop: `touch state/emergency_stop` halts all live actions.

## 6. Verify

```sh
npm test && python3 -m pytest tests/ -q          # unit + safety tests
python3 scripts/market_watch.py --once --print-summary   # sources ok, packet written
python3 scripts/strategy_registry.py --print-summary     # registry valid
python3 evals/run_evals.py --suite static                # decision-output evals
```

First live checks: `allow_submit` in `config/trading_limits.json` starts `true` in
this capture — set it `false` until you've verified sources, wallet funding
(USDC + ≥ 0.25 SOL gas), and a full dry-run decision cycle.
