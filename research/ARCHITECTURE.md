# Research discovery and feature lab architecture

This repo uses both Hermes profiles and cron:

- `meteoraresearch`: non-trading research scout. Cron runs `scripts/research_scout.py --allow-network` through a profile-local wrapper and appends structured candidates to `research/candidates.jsonl` from curated local and URL sources.
- `meteoralab`: local evaluator. Cron runs `scripts/feature_lab.py` and writes experiment output under `research/experiments/`; sufficiently scored candidates can be promoted to `config/feature_registry.json` without human approval.
- `meteorareflect`: reflection role. Cron runs a reflection prompt with local delivery and must include `trade_assessment` and `missed_opportunity_review`.
- `meteoratrader`: watcher/trade-decision role. Cron runs market watch and a gated trade-decision prompt. This does not grant new live-submit authority.

Safety invariants:

- Research and lab scripts do not read signer secrets and do not trade.
- Feature promotion only changes local research/feature metadata.
- Feature promotion never weakens `config/trading_limits.json`, never bypasses `scripts/execution.py`, and never enables live submission beyond existing gates.
- Network/exchange execution is not part of the research pipeline.

Manual commands:

```bash
python3 scripts/research_scout.py --print-summary
python3 scripts/feature_lab.py --print-summary
hermes profile list
hermes --profile meteoraresearch cron list --all
hermes --profile meteoralab cron list --all
hermes --profile meteorareflect cron list --all
hermes --profile meteoratrader cron list --all
```
