---
type: task
summary: |
  Task breakdown for implementing the Hermes autonomous Meteora SOL/USDC trading loop,
  including identity, prompts, market features, dynamic wake policy, memory, cron, and verification.
---

# Task List: Hermes Autonomous Meteora Trading Loop

> Related: [implementation-plan-hermes-autonomous-trading.md](./implementation-plan-hermes-autonomous-trading.md)

## Phase 1: Preserve and Reframe the Existing Agent

### Task 1.1: Create a VM Git baseline

**Files:** `/root/meteora-agent/**`

- [ ] Initialize a private local Git repository without pushing secrets.
- [ ] Add an ignore file for `.env`, caches, runtime state, and secret-bearing artifacts.
- [ ] Commit the current prototype as the pre-redesign baseline.

### Task 1.2: Correct the instruction hierarchy

**Files:** `/root/.hermes/SOUL.md`, `/root/meteora-agent/.hermes.md`, `/root/meteora-agent/README.md`

- [ ] Reduce `SOUL.md` to global personality and evidence-driven/risk-aware temperament.
- [ ] Rewrite `.hermes.md` as the project constitution and native project-level agent instructions.
- [ ] Remove obsolete paper/read-only and old heartbeat statements.
- [ ] Document file ownership and non-editable invariants.
- [ ] Update README with the new three-job flow and operational commands.

### Task 1.3: Replace old prompt/skill artifacts

**Files:** `/root/meteora-agent/heartbeat_prompt.md`, `/root/.hermes/skills/meteora/meteora-agent-cockpit/SKILL.md`

- [ ] Preserve history in Git, then remove or clearly retire the old heartbeat prompt.
- [ ] Replace the paper cockpit skill with the live `trading-orchestrator` skill.
- [ ] Ensure valid YAML frontmatter and verify Hermes discovers the new skill.

## Phase 2: Build the Non-LLM Market and Wake Layer

### Task 2.1: Add configuration and state contracts

**Files:** `/root/meteora-agent/config/*.json`, `/root/meteora-agent/state/*.json`

- [ ] Create user-owned `trading_limits.json` with SOL/USDC scope and $250 per-position cap.
- [ ] Create Hermes-editable `wake_conditions.json` with only bare-bones initial triggers.
- [ ] Define latest packet, latest wake evaluation, pending transaction, and last-known-good policy state.

### Task 2.2: Implement rich market features

**Files:** `/root/meteora-agent/scripts/market_features.py`, `/root/meteora-agent/scripts/market_watch.py`

- [ ] Collect Meteora SOL/USDC pool and fee data.
- [ ] Collect wallet public balances and position state without loading private keys.
- [ ] Collect Jupiter price/quote context and Binance SOLUSDT candles/volume.
- [ ] Calculate price, volume, RSI, MACD, volatility, liquidity, fee-generation, and position deltas.
- [ ] Store short histories and source freshness/disagreement flags.
- [ ] Append full snapshots locally while keeping stdout silent/compact.

### Task 2.3: Implement dynamic wake evaluation

**Files:** `/root/meteora-agent/scripts/market_watch.py`, `/root/meteora-agent/scripts/trade_decision_gate.py`

- [ ] Evaluate editable conditions without an LLM.
- [ ] Enforce cooldowns and position/data/transaction safety events.
- [ ] Validate configuration and fall back to last-known-good on invalid edits.
- [ ] Emit strict final-line `wakeAgent` JSON from the gate.
- [ ] Inject only compact reasons and relevant feature deltas on a true gate.

### Task 2.4: Add Hermes cron wrappers

**Files:** `/root/.hermes/scripts/meteora_market_watch.py`, `/root/.hermes/scripts/meteora_trade_decision_gate.py`

- [ ] Add thin wrappers that invoke canonical project scripts.
- [ ] Verify paths, exit codes, stdout behavior, and workdir handling.

## Phase 3: Build the Trading Brain and Memory Loop

### Task 3.1: Create the trading orchestrator skill

**File:** `/root/.hermes/skills/meteora/trading-orchestrator/SKILL.md`

- [ ] Describe the installed Meteora, Binance, Jupiter, and Solana skills and when to load each.
- [ ] Define the self-questioning decision loop.
- [ ] Define live risk checks, execution sequence, structured output, journaling, and post-close review.
- [ ] Define memory-update behavior and context discipline.

### Task 3.2: Create job-specific prompts

**Files:** `/root/meteora-agent/prompts/trade-decision.md`, `/root/meteora-agent/prompts/reflection.md`

- [ ] Write the wake-triggered trade-decision prompt.
- [ ] Include enter/hold/close/rebalance/claim/swap/no-action choices.
- [ ] Include post-close review in the trade-decision flow.
- [ ] Make trade assessment a mandatory reflection section covering entries, holds, rebalances, claims, closes, execution, fees, PnL, risk decisions, and mistakes.
- [ ] Make missed-opportunity review a mandatory reflection section covering non-wake snapshots, no-action decisions, missed moves, missed fee periods, and correct non-wakes.
- [ ] Require the reflection output/journal to report `trade_assessment` and `missed_opportunity_review` separately.
- [ ] Use conclusions from both sections for learning, replay, and wake-policy improvement.
- [ ] Prevent reflection from executing trades.

### Task 3.3: Implement compact memory and journals

**Files:** `/root/meteora-agent/MEMORY.md`, `/root/meteora-agent/scripts/journal.py`, `/root/meteora-agent/logs/*.jsonl`

- [ ] Replace `learned_patterns.md` with structured compact `MEMORY.md`.
- [ ] Add compact decision, execution, and policy-change record schemas.
- [ ] Update `MEMORY.md` after every completed trade-decision and reflection run without repetitive append-only growth.
- [ ] Keep Honcho for repeated high-confidence conclusions only.

## Phase 4: Implement and Verify Live Execution

### Task 4.1: Implement the execution boundary

**File:** `/root/meteora-agent/scripts/execution.py`

- [ ] Load signer material only in the execution path.
- [ ] Support SOL/USDC enter, close, rebalance, fee claim, and required swap actions.
- [ ] Enforce $250 per-position cap and configured total exposure cap.
- [ ] Require simulation, single submission, confirmation, and state reconciliation.
- [ ] Record pending/unresolved transactions and prevent duplicate actions.

### Task 4.2: Add feature, wake, risk, and execution tests

**Files:** `/root/meteora-agent/tests/**`

- [ ] Test RSI/MACD/volume/fee/price delta calculations.
- [ ] Test wake/no-wake conditions and invalid-policy fallback.
- [ ] Test non-editable trading limits.
- [ ] Test stale data, simulation failure, timeout, retries, duplicates, and confirmation.
- [ ] Verify watcher and logs cannot expose private keys.

### Task 4.3: Add replay-based policy evaluation

**File:** `/root/meteora-agent/scripts/replay_wake_policy.py`

- [ ] Replay current and proposed policies against stored snapshots.
- [ ] Report useful wakes, false wakes, missed moves, and wake frequency.
- [ ] Make this the required reflection step before autonomous policy activation.

## Phase 5: Configure and Activate Cron

### Task 5.1: Create paused jobs

- [ ] Create `meteora-market-watch` every five minutes with `--no-agent`.
- [ ] Create offset `meteora-trade-decision` with the gate script, workdir, and trading skill.
- [ ] Create `meteora-reflection` every 12 hours with the reflection prompt and trading skill.
- [ ] Keep all jobs paused during verification.

### Task 5.2: Verify end-to-end behavior

- [ ] Manually run market-watch and inspect feature/delta packet correctness.
- [ ] Prove a false gate does not start Hermes or consume LLM tokens.
- [ ] Prove a true gate injects compact context and loads the correct project/skill instructions.
- [ ] Run reflection on fixtures and verify a policy edit is tested, journaled, and reversible.
- [ ] Verify live actions remain blocked until concurrent exposure is configured.

### Task 5.3: Activate after review

- [ ] Resolve maximum total concurrent exposure.
- [ ] Have Codex review the Hermes-authored Git diff and test output.
- [ ] Run one monitored live dry path through quote/simulation without submission.
- [ ] Resume market-watch, then trade-decision, then reflection.
- [ ] Check the first cycles for wake frequency, token use, logs, and transaction state.
