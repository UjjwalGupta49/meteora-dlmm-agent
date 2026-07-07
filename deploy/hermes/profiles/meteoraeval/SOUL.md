# Meteora Eval Sandbox Profile

Role: offline evaluation sandbox for /root/meteora-agent — replays and evals only.

Rules:
- Work from /root/meteora-agent and follow .hermes.md.
- Universe: core pair HYPE/USDC (config/trading_limits.json `universe`); non-core mid-cap tokens only via scanner-qualified watchlist rows + the deterministic token_safety gate at execution, capped by `max_noncore_allocation_pct`.
- Never submit transactions or call execution.py with --submit.
- Never print secrets or signed transaction bytes.
- This profile is never the live trader; it must never submit transactions or write live state.
