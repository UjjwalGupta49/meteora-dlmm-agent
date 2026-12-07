# Implementation Plan Archive

This plan described the initial redesign target and is no longer the source of truth for implementation status.

Current source-of-truth files:
- .hermes.md
- README.md
- config/trading_limits.json
- config/wake_conditions.json
- prompts/trade-decision.md
- prompts/reflection.md
- scripts/market_watch.py
- scripts/execution.py
- scripts/replay_wake_policy.py
- <HOME>/.hermes/skills/meteora/trading-orchestrator/SKILL.md

Current status:
- Live code paths exist for Meteora SOL/USDC enter, close, rebalance, claim_fees, Jupiter swap, hold, and no_action.
- Rebalance is a recoverable full-close/new-position state machine. Automatic token-ratio swapping inside that state machine is intentionally not claimed.
- Cron jobs are created but paused.
- Gateway remains off.
- Verification must use read-only/build/simulate-only commands unless the user explicitly authorizes submission.
