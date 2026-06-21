---
type: implementation_plan
summary: |
  Defines how Hermes will receive its trading identity, project rules, job-specific prompts,
  memory loop, rich market feature packet, and autonomously editable wake conditions on the VM.
---

# Implementation Plan: Hermes Autonomous Meteora Trading Loop

## 1. Problem Summary

### Current behavior

The VM has Hermes v0.17.0, six relevant market/trading skills, and a prototype project at `/root/meteora-agent`. The old 30-minute heartbeat cron has been removed and no cron jobs are currently configured.

The current project is a read-only/paper cockpit:

- `/root/.hermes/SOUL.md` contains broad Meteora learning guidance.
- `/root/meteora-agent/.hermes.md` contains project rules and is automatically loaded when a Hermes cron job uses `/root/meteora-agent` as its workdir.
- `/root/.hermes/skills/meteora/meteora-agent-cockpit/SKILL.md` describes the old heartbeat flow.
- `/root/meteora-agent/heartbeat_prompt.md` is the old cron prompt.
- `/root/meteora-agent/scripts/` contains local JSON helpers, but no live Meteora pool collector, wallet-position collector, wake gate, executor, or replay evaluator.
- `/root/meteora-agent/mission_control.json` still says `read_only_paper`.

### Desired behavior

Build a simple live SOL/USDC Meteora loop:

```text
every 5 minutes
  -> non-LLM market watcher collects a rich, compact feature packet
  -> editable wake policy evaluates current values, deltas, trends, and position events
  -> Hermes sleeps when no decision is needed
  -> gated trade-decision job wakes Hermes only when needed
  -> Hermes may enter, hold, close, rebalance, claim, swap, or do nothing
  -> Hermes journals the decision and updates project memory

every 12 hours
  -> Hermes reviews trades, false wakes, missed moves, and all non-wake snapshots
  -> Hermes updates memory and may improve wake conditions or the data layer
```

The initial universe is Meteora SOL/USDC pools. Every position is limited to $250. The exact total concurrent exposure limit remains a required live-activation decision.

## 2. Instruction Hierarchy

Hermes should not receive the entire architecture through one giant prompt. Each layer should have one job:

| Layer | Canonical file | Purpose |
|---|---|---|
| Global personality | `/root/.hermes/SOUL.md` | Temperament and general decision style only: concise, curious, evidence-driven, risk-aware |
| Project constitution | `/root/meteora-agent/.hermes.md` | Native Hermes equivalent of project-level `AGENTS.md`; immutable scope, workflow, file ownership, memory rules, and safety boundaries |
| Trading procedure | `/root/.hermes/skills/meteora/trading-orchestrator/SKILL.md` | On-demand instructions for analysis, tool selection, execution checks, structured output, journaling, and post-close review |
| Trade-decision prompt | `/root/meteora-agent/prompts/trade-decision.md` | The exact task for a wake-triggered live decision |
| Reflection prompt | `/root/meteora-agent/prompts/reflection.md` | The exact task for the 12-hour learning and wake-policy improvement run |
| Compact working memory | `/root/meteora-agent/MEMORY.md` | Current operational lessons, hypotheses, known failure patterns, and recent policy changes |
| Durable cross-session memory | Hermes/Honcho | Only repeated, high-confidence lessons; not updated every turn |

### Why `.hermes.md`, not `AGENTS.md`

Hermes v0.17.0 supports both, but project context is priority-based and loads only the first matching type. `.hermes.md` has higher priority and already exists, so adding `AGENTS.md` would create two competing sources while Hermes would continue loading `.hermes.md`. Update `.hermes.md` and remove its obsolete paper-only statements.

### What belongs in `SOUL.md`

Keep `SOUL.md` short because it is loaded into every Hermes session, including unrelated sessions. It should describe character, not cron schedules, thresholds, tool commands, or trading implementation. The detailed trading job belongs in the project file and trading skill.

## 3. Proposed Project Layout

```text
/root/meteora-agent/
  .hermes.md
  README.md
  MEMORY.md
  config/
    trading_limits.json
    wake_conditions.json
  prompts/
    trade-decision.md
    reflection.md
  scripts/
    market_watch.py
    trade_decision_gate.py
    market_features.py
    execution.py
    journal.py
    replay_wake_policy.py
  state/
    latest_market_packet.json
    latest_wake_evaluation.json
    wake_conditions.last_good.json
    open_positions.json
    pending_transactions.json
    emergency_stop
  history/
    market_snapshots.jsonl
  logs/
    decisions.jsonl
    executions.jsonl
    policy_changes.jsonl
  tests/
    fixtures/
    test_market_features.py
    test_wake_policy.py
    test_trading_limits.py

/root/.hermes/
  SOUL.md
  scripts/
    meteora_market_watch.py
    meteora_trade_decision_gate.py
  skills/meteora/trading-orchestrator/
    SKILL.md
```

The two files under `/root/.hermes/scripts/` are thin wrappers because Hermes cron requires attached scripts to live under that directory. Canonical, editable logic remains versioned in `/root/meteora-agent/scripts/`.

## 4. Market Feature Packet

`scripts/market_watch.py` runs without an LLM and writes one compact snapshot. It can read public market APIs/RPC and wallet public state, but it must not read the private key or submit transactions.

### Required inputs

- Meteora SOL/USDC pools: pool identity, bin step, active bin/price, liquidity, TVL, volume, swaps, base/dynamic fees, and fee generation.
- Wallet public state: SOL/USDC balances, current Meteora positions, range, active-bin distance, claimable fees, and position value.
- Jupiter: SOL/USDC price and quote context.
- Binance: SOLUSDT candles and volume for short and higher-timeframe context.

### Required current values, deltas, and short histories

- Price returns over 5m, 15m, and 1h.
- Volume totals, percentage changes, ratios to recent baseline, and short volume history.
- RSI current value, the latest 6-12 observations, slope, and threshold crossings.
- MACD, signal, histogram, short histogram history, histogram delta, and crossovers.
- Volatility and its recent change.
- Liquidity/TVL changes.
- Fee generation over 5m/15m/1h, fee velocity, fee-rate change, and short fee history.
- Position value/PnL change, range-edge distance, out-of-range status, and claimable-fee change.
- Source timestamps, stale-data flags, and price disagreement between sources.

The full snapshot stays on disk. If Hermes wakes, the gate injects only a compact reason list and the most decision-relevant feature values. Hermes can read the full snapshot when necessary.

## 5. Dynamic Wake Conditions

### Canonical editable file

`/root/meteora-agent/config/wake_conditions.json` is the primary file Hermes updates when it wants to change thresholds, lookbacks, combinations, cooldowns, or enabled conditions.

Thresholds belong in configuration rather than being hard-coded in `market_watch.py`. Hermes edits the collector only when a genuinely new feature or data source is needed.

### Bare-bones initial conditions

- Position is near/outside its range or otherwise requires risk attention.
- Material SOL price movement.
- Large or persistently growing volume.
- Unresolved/stale transaction or inconsistent/stale market data.
- Closed trade has not yet received its post-close review.

RSI and MACD should initially be evidence fields rather than noisy standalone wake triggers. The reflection job may later promote combinations such as rising volume plus RSI slope or MACD crossover when replay evidence supports doing so.

### Autonomous update loop

The 12-hour reflection job owns wake-policy improvement:

1. Review every five-minute snapshot, including those that did not wake Hermes.
2. Compare useful wakes, false wakes, missed moves, trade outcomes, and position-management events.
3. Form a specific hypothesis about a threshold, condition, feature, or data source.
4. Replay the proposed policy against stored snapshots.
5. If it improves the intended behavior without violating invariants, update `wake_conditions.json` atomically and record the change.
6. If a new indicator is needed, update `market_features.py`/`market_watch.py`, run tests and replay, then activate it.

### Non-editable invariants

Hermes may improve conditions but may not remove or weaken:

- SOL/USDC-only scope.
- $250 maximum per position.
- Emergency-stop behavior.
- Data-freshness and source-integrity checks.
- Transaction simulation/confirmation and duplicate-execution protection.
- Wallet-secret handling rules.
- The 12-hour reflection job itself.

The watcher must validate edited configuration before activation. Invalid configuration keeps the last-known-good conditions and records an error rather than waking continuously or disabling itself.

## 6. Trading Orchestrator Skill

Create `/root/.hermes/skills/meteora/trading-orchestrator/SKILL.md` with valid YAML frontmatter and attach it only to LLM trading jobs.

The skill should teach Hermes:

- Which installed skills are available and when to use them:
  - `meteora-lp` and `meteora-typescript-sdk` for pool/position operations.
  - `meteora-strategies` for strategy references.
  - `binance-spot-api` for market context.
  - `jupiter-swap` for SOL/USDC quotes/swaps.
  - `solana-kit` for RPC, transaction, signing, simulation, submission, and confirmation.
- How to load the injected market packet, current positions, trading limits, recent decisions, and `MEMORY.md`.
- How to ask: what is happening; should I enter, hold, close, rebalance, claim, or do nothing; what could make this wrong?
- How to enforce live limits before execution.
- How to simulate, submit once, confirm, and reconcile transaction state.
- How to perform a compact post-trade review whenever a close is observed.
- How to append a compact decision record and update `MEMORY.md` after every completed trading run.
- How to return a compact structured result rather than prose.

The skill defines the reusable procedure. It should not contain frequently changing wake thresholds.

## 7. Cron Job Prompts

### Job 1: `meteora-market-watch`

- Schedule: every five minutes.
- Mode: `--no-agent`.
- Script: `/root/.hermes/scripts/meteora_market_watch.py`.
- Workdir: `/root/meteora-agent`.
- LLM prompt: none.
- Behavior: collect/write the snapshot, evaluate conditions, and write the latest wake evaluation. Empty stdout keeps it silent.

### Job 2: `meteora-trade-decision`

- Schedule: every five minutes, offset after market watch.
- Mode: LLM job with `/root/.hermes/scripts/meteora_trade_decision_gate.py`.
- Workdir: `/root/meteora-agent`.
- Attached skill: `trading-orchestrator` only. The orchestrator may load other market skills on demand instead of preloading all six into every wake.
- Canonical prompt: `/root/meteora-agent/prompts/trade-decision.md`.

Prompt responsibilities:

1. Read the injected wake reasons and current market packet.
2. Load only the additional data needed for this decision.
3. Decide `enter`, `hold`, `close`, `rebalance`, `claim`, `swap`, or `no_action`.
4. Enforce scope, size, emergency-stop, data-freshness, simulation, and transaction-state rules.
5. Execute live when appropriate and permitted by the hard limits.
6. If a position closed, perform the post-close review in the same run.
7. Append a compact decision/execution record.
8. Update `MEMORY.md` with a compact useful change; do not append repetitive noise.
9. Return structured JSON.

If the gate's final line is exactly `{"wakeAgent": false}`, Hermes does not run and no tokens are used. If true, the gate includes compact wake context.

### Job 3: `meteora-reflection`

- Schedule: every 12 hours.
- Mode: LLM job.
- Workdir: `/root/meteora-agent`.
- Attached skill: `trading-orchestrator`.
- Canonical prompt: `/root/meteora-agent/prompts/reflection.md`.

Every reflection run has two mandatory review sections:

1. **Trade assessment:** Review entries, holds, rebalances, claims, closes, execution quality, fees, PnL, risk decisions, and repeated mistakes since the previous reflection. Assess both successful and unsuccessful trades.
2. **Missed-opportunity review:** Review every five-minute snapshot where Hermes did not wake or chose no action. Identify important moves, fee-generating periods, range opportunities, or risk events that the wake policy missed. Also identify correct non-wakes so the policy is not made noisier without evidence.

After completing both sections, Hermes must:

3. Compare trade outcomes, useful wakes, false wakes, non-wakes, missed opportunities, and policy changes.
4. Update `MEMORY.md` with compact conclusions from both reviews.
5. Promote only repeated/high-confidence lessons to Honcho; do not write Honcho every run merely because the job ran.
6. Propose and replay-test wake-condition changes against stored five-minute snapshots.
7. Autonomously apply validated edits to `wake_conditions.json`.
8. Add or change data-layer indicators only when evidence shows a gap, then test and replay before activation.
9. Never place trades during reflection.
10. Append one compact reflection record containing separate `trade_assessment` and `missed_opportunity_review` results.

Cron stores a short, self-contained bootstrap prompt that explicitly says to read and follow the canonical prompt file. The full prompt remains in the project so changes are auditable.

## 8. Memory Model

### `MEMORY.md`

Replace `learned_patterns.md` with a compact operational memory containing:

- Current market/strategy stance.
- Validated lessons.
- Active hypotheses.
- Repeated failure patterns.
- Recent wake-policy changes and why they were made.
- Data or indicator gaps worth investigating.

Every completed trade-decision and reflection run rewrites the relevant section compactly. It should not grow as an append-only transcript.

### JSONL records

Raw, chronological facts stay in `history/market_snapshots.jsonl` and `logs/*.jsonl`. They are not loaded wholesale into every LLM run.

### Honcho

Honcho receives only durable cross-session conclusions after repeated evidence. It does not need an update every turn.

## 9. Live Execution and Safety

`config/trading_limits.json` is separate from the self-editable wake policy. It contains user-owned live constraints and is treated as read-only by Hermes.

Minimum fields:

- Allowed tokens/pair: SOL/USDC only.
- Maximum USD value per position: 250.
- Emergency-stop path.
- Data maximum age.
- Transaction simulation required.
- Confirmation required before another action on the same position.
- Idempotency/pending-transaction handling.

The private key remains only in `/root/.hermes/.env`. Market-watch code must not import it, print it, or receive it. Only the execution path loads signer material at the last responsible moment.

## 10. Testing and Activation

### Tests

- Feature calculations: RSI histories/slopes, MACD/histogram/crossovers, volume ratios/deltas, fee velocity, price returns, and missing-data handling.
- Wake evaluation: true/false output is strict JSON on the final stdout line.
- Configuration: invalid edits fall back to last-known-good conditions.
- Replay: stored fixtures identify useful wakes and non-wakes deterministically.
- Trading limits: any position over $250 or non-SOL/USDC action is rejected.
- Execution: simulation failure, stale blockhash, timeout, retry, duplicate submission, and confirmation reconciliation.
- Secret safety: market watcher never reads or emits private-key values.

### Activation sequence

1. Initialize Git in `/root/meteora-agent` and commit the current VM state as a baseline.
2. Have a fresh interactive Hermes session implement the plan in the project.
3. Codex reviews the complete diff, scripts, prompts, skill, and cron definitions.
4. Run unit tests and fixture replays.
5. Create all three cron jobs paused, then manually run market-watch and gated decision tests.
6. Verify a false gate uses no LLM and a true gate injects only compact context.
7. Resolve the total concurrent exposure limit.
8. Resume jobs only after live-execution verification.

## 11. Risks and Mitigations

| Risk | Mitigation |
|---|---|
| Hermes makes wake conditions too sensitive | Cooldown, replay evaluation, policy-change journal, and last-known-good fallback |
| Hermes makes conditions too quiet | Mandatory 12-hour review of all non-wake snapshots |
| Indicator packet creates token bloat | Store full snapshot locally; inject only wake reasons and decision-relevant deltas |
| Self-edit breaks collector | Tests, dry run, atomic configuration update, Git history, last-known-good fallback |
| Duplicate live transaction | Pending-transaction state, idempotency key, confirmation before another action |
| Secrets leak into logs | Read-only watcher never loads signer env; redact URLs/headers/errors in execution logs |
| Global persona becomes bloated | Keep operational rules in `.hermes.md`, skill, and prompt files rather than `SOUL.md` |

## 12. Open Question Before Live Activation

- The user specified `$250 per position`. What is the maximum total concurrent active exposure? The recommended simple starting rule is one active position and therefore `$250 total`, but this must be explicitly confirmed before enabling live cron execution.
