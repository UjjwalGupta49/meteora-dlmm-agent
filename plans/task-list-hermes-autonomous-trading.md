# Task List Archive

The original unchecked task list is archived to avoid implying the old paper/prototype state is current.

Current implementation status is tracked by the actual files and test results, not this checklist. Source-of-truth files:
- .hermes.md
- README.md
- MEMORY.md
- config/trading_limits.json
- config/wake_conditions.json
- prompts/trade-decision.md
- prompts/reflection.md
- scripts/market_watch.py
- scripts/execution.py
- scripts/replay_wake_policy.py
- tests/

Operational status:
- Exactly three Hermes cron jobs exist and are paused.
- Gateway remains off.
- Live submission is enabled in config but requires explicit --submit; verifier smokes must not use --submit.
