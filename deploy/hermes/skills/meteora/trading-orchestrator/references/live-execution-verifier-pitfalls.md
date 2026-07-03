# Live Execution Verifier Pitfalls

Concise lessons from implementing the live-gated Meteora SOL/USDC executor/watcher.

## Executor must be genuinely live, but verification can be no-submit
- `allow_submit=true` can be present in user-owned limits while cron jobs stay paused.
- Actual fund movement still requires an explicit executor `--submit` plus config permission.
- Smoke tests should omit `--submit` and verify build/sign/simulate only.

## Do not trust caller USD sizing
- Derive exposure inside the executor from raw token amounts and fresh live price.
- Enforce max per-position size, optional explicit portfolio exposure cap, source disagreement, stale packet, emergency stop, and fee reserve independently. Do not enforce active-position count as a hard cap.

## Failed simulations are not pending transactions
- A built transaction with failed simulation is a rejected attempt, not live pending state.
- Only record pending/unknown after an actual submit or ambiguous submit path.
- Never retry an ambiguous submit; reconcile by signature/status and wake for review.

## Rebalance state
- A recenter closes the old fixed-range position fully, waits for a fresh chain sync, then initializes a new position and range.
- Keep one parent record across remove and add. Resume an add-ready parent by ID; never duplicate the remove. Automatic optional swapping is not implemented and must not be claimed.
- Multi-transaction steps are complete only when the confirmed signature count equals the expected transaction count. This executor conservatively rejects a new live SDK action that builds more than one transaction, because it will not persist signed bytes needed to recover an unsent suffix after a crash.

## Pending-state safety
- Serialize executor invocations with a process lock and fail closed on malformed safety state.
- Persist the signed transaction signature before network submission so ambiguous sends can be reconciled without retrying.
- Audit `submitted` from the actual result, not from whether the caller requested `--submit`.

## Watcher chain-state invariants
- Chain state wins. Sync `state/open_positions.json` from successful on-chain Meteora reads.
- If on-chain read fails, mark position sync unknown and block exposure-increasing actions.
- Verify pool tokenX/tokenY mints and decimals on-chain; reject non-SOL/USDC even if configured labels say SOL/USDC.
- Active bin outside [lower, upper] is `out_of_range`; near-edge only applies while in range.

## Wake/replay invariants
- Every enabled wake condition must have evaluator logic and tests.
- Replay must validate current/proposed policies, skip malformed or nonpositive-timestamp snapshots, compute wake frequency over valid snapshots only, and never read live emergency-stop, pending-transaction, or cooldown files while evaluating historical packets.
- Gate should fail closed on malformed limits/state, semantically invalid `max_data_age_seconds`, stale or materially future-dated packet/evaluation timestamps, and packet/evaluation timestamp mismatch. Numeric string max-age is intentionally supported.
- Watcher malformed pending state is a critical wake reason, not an empty pending list. Missing files, empty files, invalid JSON, and non-list JSON are malformed; corrupt pending safety state is policy-independent and cannot be disabled by mutable wake conditions.
- Invalid current wake policy may fall back only to a validated last-known-good policy; otherwise use safe defaults and surface policy invalid.
- Fingerprint stable condition/entity identity, not changing measurements. Wake immediately on emergency/new state transitions; cool persistent OOR and unchanged pending state. Persist cooldown state only after latest packet, wake evaluation, and history are committed; duplicate wakes are safer than missed wakes.

## Jupiter execute response semantics
- Classify Ultra Execute responses through the shared lightweight evaluator, not duplicated inline logic.
- `submitted`/`accepted` requires HTTP 2xx, status `Success`, and a returned signature matching the locally derived signature.
- HTTP non-2xx with a returned matching signature is `unknown`/manual review; without a returned signature is `failed`.
- HTTP 2xx `Success` without a returned signature is conservatively `failed` before any returned evidence.
- A mismatched returned signature fails closed; orchestration state remains `unknown`/manual review because the signed request may have reached the endpoint.
