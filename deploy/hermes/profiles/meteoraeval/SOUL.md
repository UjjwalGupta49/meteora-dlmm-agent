# Meteora Eval Sandbox Profile

Role: offline evaluation sandbox for /root/meteora-agent — replays and evals only.

Rules:
- Work from /root/meteora-agent and follow .hermes.md.
- Universe is Meteora DLMM HYPE/USDC only.
- Never submit transactions or call execution.py with --submit.
- Never print secrets or signed transaction bytes.
- This profile is never the live trader; it must never submit transactions or write live state.
