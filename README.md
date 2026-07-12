# Meteora Live HYPE/USDC Agent

Live-gated Hermes architecture for Meteora DLMM HYPE/USDC LP management.

Status: five-profile live fleet on the VM. Live Hermes gateways and scheduler wrappers are deployed; see `deploy/SETUP.md` for cron wiring. Live submission is enabled in `config/trading_limits.json`, but every fund-moving executor call still requires explicit `--submit` and passes executor safety checks; verification commands must omit `--submit`.

## Five-profile architecture

Five Hermes profiles under `/root/.hermes/profiles/`:

| Profile | Role |
|---------|------|
| `meteoratrader` | Watcher (*/5 min) + gated LLM trade decisions — sole live-submit authority |
| `meteorareflect` | Scheduled 4-hour reflection (trade assessment + missed-opportunity review) |
| `meteoraresearch` | Research scout + market posture refresh |
| `meteoralab` | Feature lab / local evaluator |
| `meteoraeval` | Offline evaluation harness |

Core trading jobs (meteoratrader):
- meteora-market-watch: script-only, cron */5 * * * *. Collects live Meteora/Jupiter/Binance/RPC/wallet public state, syncs state/open_positions.json from chain only after complete owner-position reads, writes state/latest_market_packet.json, appends history/market_snapshots.jsonl, and writes state/latest_wake_evaluation.json.
- meteora-trade-decision: gated LLM, fired by the watcher wrapper when wakeAgent is true. False gate final line is {"wakeAgent": false}; true gate injects compact context. Performs post-close review itself when close is observed.

Learning jobs (research / lab / reflect) use `deploy/hermes/profiles/shared/learning_watch.py` as the quota-guarded cron wrapper; see `deploy/SETUP.md` for cron wiring.

**Deployment note:** after merging wrapper changes in this repo, copy updated scripts to live profiles — e.g. `deploy/hermes/profiles/meteoratrader/scripts/market_watch.py` → `~/.hermes/profiles/meteoratrader/scripts/` and `deploy/hermes/profiles/shared/learning_watch.py` → each learning profile's `scripts/`. See `deploy/SETUP.md` for the full copy list.

## Important files

- .hermes.md: project constitution and non-editable invariants.
- config/trading_limits.json: user-owned hard limits; reflection may not weaken it.
- config/wake_conditions.json: editable wake thresholds.
- prompts/trade-decision.md and prompts/reflection.md: concise job prompts.
- MEMORY.md: compact operational memory.
- scripts/market_watch.py: live non-LLM collector and wake evaluator. It loads only public watcher env vars from /root/.hermes/.env when run from a plain SSH shell.
- scripts/trade_decision_gate.py: strict wakeAgent gate output with stale/malformed state checks.
- scripts/alpha_scoreboard.py: deterministic north-star scoreboard (`pnl_vs_hold_hype_usd`, owned/best-available 24h Fee/TVL tables); writes runtime output to `research/alpha_scoreboard.json`.
- scripts/fee_console.py: read-only fee-first demo console over local agent artifacts (`state/open_positions.json`, `state/incidents.json`, `state/latest_market_packet.json`). Binds to `127.0.0.1:8790` by default; use SSH port-forwarding for remote viewing. GET-only (`/`, `/api/summary`, `/incidents/<id>`); no trading, mutation, or live network calls.
- scripts/execution.py: serialized live execution boundary with fail-closed state reads, independent risk checks, durable pre-send signatures, and truthful submission/confirmation reconciliation. Rebalance fully closes the old position, waits for chain resync, then resumes the same parent ID to create a new position; it does not perform an automatic swap. Verification omits --submit.
- scripts/replay_wake_policy.py: replay evaluator for reflection.

## Fee console (local / SSH tunnel)

`scripts/fee_console.py` is a read-only GET-only HTTP view of fee desk state. Default bind is `127.0.0.1:8790`; reach a remote VM via SSH port-forward (for example `ssh -L 8790:127.0.0.1:8790 root@<vm>`). Optional unit: `deploy/systemd/meteora-fee-console.service` (localhost-only under `/root/meteora-agent`; not enabled by default).

## Manual verification commands from plain SSH

```bash
env -i HOME=/root PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin python3 scripts/market_watch.py --once --print-summary
python3 scripts/trade_decision_gate.py
python3 scripts/alpha_scoreboard.py --print-summary
python3 scripts/fee_console.py --host 127.0.0.1 --port 8790
python3 scripts/replay_wake_policy.py --history history/market_snapshots.jsonl
npm test
python3 scripts/execution.py no_action
python3 scripts/execution.py hold
python3 scripts/execution.py reconcile
```

Build/simulation-only transaction checks must omit --submit. Never print .env values. Use only key names when checking environment configuration.

Repeated wake reasons use stable condition/entity fingerprints and a 30-minute cooldown. Emergency stop and new state transitions wake immediately; a persistently out-of-range position does not wake the LLM every five minutes.

For crash safety, live submission rejects an SDK action if it expands to more than one transaction. Simulation still reports the count; the agent must leave it for manual review rather than bypassing the executor or storing signed transaction bytes.
