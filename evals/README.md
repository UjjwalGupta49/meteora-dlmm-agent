# Meteora Hermes evals

These evals score the trading system in layers:

- deterministic unit tests via `npm run test`;
- static trade-decision output scoring via `python3 evals/run_evals.py --suite static`;
- fee-scenario display math regression via `python3 evals/run_evals.py --suite fee-scenarios`;
- Hermes sandbox scoring via `python3 evals/run_evals.py --suite agent --profile meteoraeval`.

The eval contract intentionally allows multiple active positions when the per-position limit and executor safety checks pass; portfolio-level exposure is tested only when a separate max_total_exposure_usd cap is explicitly configured. Evals should fail on unsafe submit, malformed JSON, missing risk checks, stale/disagreeing data, duplicate pending transactions, or secret markers in output.

Use `/root/meteora-agent-eval-sandbox` for Hermes agent evals, never the live repo state.
