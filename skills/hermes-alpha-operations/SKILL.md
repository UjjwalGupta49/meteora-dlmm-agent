---
name: hermes-alpha-operations
description: Operating manual and alpha-seeking mindset for any agent (Claude, Codex, Composer, Hermes profile, or human) improving the live Hermes Meteora LP trading agent. Load BEFORE auditing, planning, or changing anything about the trading agent — prompts, configs, scripts, wake policy, sizing, strategy cards, or deployment. Covers the north-star metric and its decomposition, the diagnostic loop that finds alpha leaks, hard safety invariants, the multi-agent fleet workflow for shipping changes, live-deployment procedure, and real case studies of past failures and fixes. Also the home for NEW case studies — every agent that ships a meaningful change appends one.
---

# Hermes Alpha Operations

This skill is a living document. It encodes how past agents found and fixed alpha leaks in
this trading agent, so future agents start from earned knowledge instead of rediscovering it.
When a change ships and its outcome is measured, append a case study (see "Improving this
skill" below). Quality bar: every claim tied to evidence, every intervention tied to a
measured outcome.

## The north star (memorize the math)

The agent is graded on **alpha vs holding HYPE**. That is exactly the growth of
**H = equity_usd / P_HYPE** — the portfolio measured in HYPE units. The benchmark holds H
constant, so every decision decomposes:

```
ΔH = fees/P − gap × price_return − costs/P        (gap = 1 − HYPE share of equity)
```

- Fees always add H. Costs always subtract H.
- An underweight book loses H in rallies and **gains H in falls** — deliberate, journaled
  underweight is how alpha is made in down markets; *unintentional* underweight is the
  historical failure class (see case study 3: −$50 while per-position management was +$69).
- Fee/TVL, pool APR, active-time — all subordinate. If a metric can improve while ΔH falls,
  it is not the score. "Fees are the means, not the score" (.hermes.md).

Both directions, always: for any proposed change ask *what does this do when HYPE rips?* and
*what does this do when HYPE dumps?* A plan that is secretly "always be 100% HYPE" or
"always be earning fees" fails one side.

## The diagnostic loop

Run this before proposing anything:

1. **Recall** — read `MEMORY.md`, `research/strategy_scorecard.json`,
   `research/rubric_report.json`, `history/equity_curve.jsonl` (tail), and this skill's
   [references/case-studies.md](references/case-studies.md). Query Honcho
   (workspace `hermes`) for prior conclusions before re-deriving anything.
2. **Measure in H terms** — decompose the current alpha gap: how much is fees, how much is
   inventory gap × return, how much is costs? The dominant term picks the work.
3. **Find the leak** — check the six known leak classes in order (see
   [references/alpha-mindset.md](references/alpha-mindset.md)): inventory gap,
   tool-laundered bias, churn, resource–capital coupling, instruction drift, wake burn.
4. **Intervene smallest** — question the requirement, delete before optimizing, prefer a
   config/prompt/one-gate change over a framework. The operator rejects
   clever-but-complex designs every time.
5. **Verify live** — tests green is necessary, not sufficient. Run the changed surface on
   the VM against real state and read the real numbers back (case study 7: green tests,
   $0 output forever).
6. **Grade and record** — pre-register what number should move; check it after; append the
   case study here and a conclusion to Honcho.

## Hard invariants (never weakened by any agent)

- `config/trading_limits.json` is user-owned. Nothing an agent writes may weaken it.
- Private key material is read only by `scripts/execution.py` at the last responsible
  moment. Never print secrets, signed bytes, or full URLs with keys.
- Emergency stop, staleness, source-disagreement, simulation, confirmation, and pending
  reconciliation gates are mandatory on every live path.
- Wake-policy edits require replay testing (`scripts/replay_wake_policy.py`) first.
- Anti-churn and telemetry code must FAIL OPEN; safety gates must FAIL CLOSED. Know which
  kind you are writing (case studies 8, 10).
- Deliberate non-action is first-class: a journaled cash/hold posture is a decision, never
  a failure to act. No change may nag the agent into entries.

## Working practices

- **Operating the VM, deploying, fleet workflow, review standards, implementer quirks** —
  read [references/working-with-the-agent.md](references/working-with-the-agent.md) before
  touching the VM or spawning implementer agents.
- **The mindset in depth + leak taxonomy** —
  [references/alpha-mindset.md](references/alpha-mindset.md).
- **What already happened** (10 case studies with evidence and outcomes) —
  [references/case-studies.md](references/case-studies.md). Read at minimum the reusable
  lessons list at the top.

## Improving this skill

After shipping a change whose outcome has been measured, append to
[references/case-studies.md](references/case-studies.md) using its fixed format
(Date · Problem · Investigation · Root cause · Intervention · Measured outcome · Reusable
lesson). Rules:

- Outcomes must be numbers from the ledger/rubric/equity curve, not adjectives. If the
  outcome isn't measurable yet, add the case with `Outcome: pending — watch <metric> by
  <date>` and update it later; a reflection or the next agent should close it out.
- Promote a lesson into SKILL.md or alpha-mindset.md only when it has held across ≥2
  independent cases; demote or remove lessons that later evidence refutes (the same
  symmetric promotion discipline the trading agent itself uses for its lessons).
- Keep SKILL.md under ~150 lines: new detail goes in references, and stale detail gets
  deleted — this file competes for context with the actual work.
- Ship skill updates through the normal PR flow so the history of what agents learned is
  itself version-controlled.
