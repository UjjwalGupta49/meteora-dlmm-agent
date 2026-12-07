# Meteora DLMM Agent

An autonomous liquidity-provider agent for [Meteora DLMM](https://docs.meteora.ag/) pools on Solana, built on the [Hermes Agent](https://github.com/NousResearch/hermes-agent) runtime.

A deterministic watcher reads the market every five minutes. Most of the time nothing needs doing, so no model is called. When something changes (price leaves a position's range, fees spike, data goes stale), a language model is woken with a compact summary and picks one action: enter, hold, close, rebalance, claim fees, swap, or do nothing. That action can only reach the chain through one executor script, which enforces hard limits, simulates every transaction first, and reconciles pending transactions before doing anything else.

> **Safety.** This is experimental software, not financial advice. Live submission is **off by default** (`"allow_submit": false` in `config/trading_limits.json`): fund-moving commands fail closed with `submission_disabled_by_trading_limits`, and even with submission enabled each one also needs an explicit `--submit` flag. The agent targets **Solana mainnet only**; there is no devnet mode. DLMM positions can lose money to impermanent loss, fees and bad decisions. If you enable submission, use a throwaway wallet with an amount you can lose. Never commit a private key.

## Why

LP management on a concentrated-liquidity AMM is mostly waiting, with a few moments where acting fast matters. I wanted to see how far a cheap deterministic loop plus an occasionally woken model could get, and how to make that safe enough to run with real funds: hard limits the model can't edit, fail-closed data checks, and a learning loop that has to show evidence before changing its own thresholds.

## How it works

- **Watcher** (`scripts/market_watch.py`, cron every 5 min, no model): pulls Meteora DLMM pool state, Jupiter prices and routes, Binance HYPE perp stats and the wallet's on-chain positions. It writes a market packet and decides whether to wake the model (`config/wake_conditions.json`, with cooldowns so a stuck condition doesn't wake it every tick).
- **Gate and decision** (`scripts/trade_decision_gate.py`, `prompts/trade-decision.md`): the model only runs when the gate says `wakeAgent: true`, and it records a structured decision with a prediction and an invalidation rule.
- **Executor** (`scripts/execution.py` and `scripts/execution_helper.cjs`): the only code path that can sign. It uses `@meteora-ag/dlmm` to build add, remove, claim and rebalance transactions, checks caps, data freshness, the emergency stop and pending transactions, then simulates. It submits only with `--submit` and `allow_submit: true`. It rejects SDK actions that expand to more than one transaction.
- **Sizing and simulation** (`scripts/position_sizer.py`, `sim/`): a DLMM micro-simulator and entry planner estimate fee capture against impermanent loss and costs before entry.
- **Learning loop** (separate Hermes profiles for reflection, research, lab and eval): grades past predictions, replays wake policy against history (`scripts/replay_wake_policy.py`), and can change thresholds only after replay evidence. It can never change `config/trading_limits.json`.
- **Read-only views**: `scripts/alpha_scoreboard.py` (P&L against simply holding) and `scripts/fee_console.py` (a localhost-only HTTP dashboard with no trading).

`.hermes.md` is the agent's constitution: the invariants every profile must follow.

## Run it

Requirements: Python **3.10+** (tested on 3.11), Node.js 22+, npm.

```sh
git clone https://github.com/UjjwalGupta49/meteora-dlmm-agent.git
cd meteora-dlmm-agent
npm ci
npm test            # 567 Python tests + Node checks; needs no keys or network
```

Read-only market check (public mainnet data, no wallet or keys needed):

```sh
python3 scripts/market_watch.py --once --print-summary
python3 scripts/execution.py hold          # records a no-op decision; never signs
```

Running the full agent (the Hermes profiles, cron jobs and a wallet) is described in `deploy/SETUP.md`. Environment variable names are in `deploy/system/env.template`. Keep values in a `.env` that is never committed.

## Results

Ran on Solana mainnet in July 2026 against HYPE/USDC DLMM pools, with a per-position cap of $500. As of 2026-07-12 the scoreboard (recorded in `MEMORY.md`) showed **−$14.06 against simply holding HYPE**. Most of the value so far is in the tooling and the failure cases, which are written up in `skills/hermes-alpha-operations/`.

## Repository map

| Path | What's there |
|---|---|
| `scripts/` | Watcher, gate, executor, sizing, scoreboards, alerts |
| `sim/` | DLMM simulator, entry planner, fee scenarios |
| `config/` | Hard limits (user-owned), wake conditions, pool universe, strategy registry |
| `prompts/` | Trade-decision and reflection prompts |
| `deploy/` | Hermes profiles, cron jobs, systemd units, setup guide |
| `tests/`, `evals/` | Unit tests and offline evaluation cases |

## Credits

- [Hermes Agent](https://github.com/NousResearch/hermes-agent) by Nous Research (MIT), the agent runtime.
- [Meteora DLMM SDK](https://github.com/MeteoraAg/dlmm-sdk) (`@meteora-ag/dlmm`), [Jupiter](https://dev.jup.ag/) price and swap APIs, and Binance public market data.
- Much of the code was written with AI coding agents (Claude, Codex) under my direction and review; commit authors reflect that.

## License

MIT. See `LICENSE`.
