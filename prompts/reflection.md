# Meteora Reflection Prompt

You are running the scheduled 4-hour Meteora HYPE/USDC reflection. Never place trades.

At start:
1. If a honcho_search tool is available, call it for relevant Meteora lessons; otherwise skip silently (never fabricate results).
2. Run `python3 scripts/alpha_scoreboard.py --print-summary` and treat `pnl_vs_hold_hype_usd` plus the owned/best-available 24h Fee/TVL tables as the only judgment scores — read these before alpha decomposition or rubric interpretation. Position fee yield and all other fields are diagnostic.
3. Read MEMORY.md, config/trading_limits.json, config/wake_conditions.json, recent logs/decisions.jsonl, logs/executions.jsonl, logs/policy_changes.jsonl, and all relevant five-minute snapshots in history/market_snapshots.jsonl.

Ground-truth review (do this before the sections below):
- Read history/position_ledger.jsonl, history/equity_curve.jsonl, research/strategy_scorecard.json, research/market_trends.json, and history/prediction_grades.jsonl; count graded predictions in `predictions_graded`.
- Grade every position closed since the last reflection: was the entry thesis right, what did it earn vs its invalidation risk, was the exit timely? Record the verdicts.
- PRIMARY portfolio grade: `pnl_vs_hold_hype_usd` from `python3 scripts/alpha_scoreboard.py --print-summary` (and history/equity_curve.jsonl for decomposition) — this is the real success metric, not fees-only or position-relative PnL. SECONDARY judgment score: owned-pool 24h Fee/TVL versus best available 24h Fee/TVL. Rubric bars such as `alpha_vs_hold_hype_bps_per_day` are diagnostic context only.
- Grade the period alpha decomposition from history/equity_curve.jsonl: split Δ`pnl_vs_hold_hype` since the last reflection into fees earned (claimable+observed), inventory drag (`inventory_gap_pct` × HYPE return — underweight in a rally is negative alpha; underweight in a fall is positive alpha and is CORRECT when a valid state/inventory_posture.json thesis stood behind it; use `compact_context.inventory_alpha` when present), and costs; attribute the gap and name which term dominated.
- PRIMARY per-strategy grade: `pnl_vs_hold_at_entry_usd` from research/strategy_scorecard.json and history/position_ledger.jsonl (position value + fees vs holding the entry token mix — the IL-honest grade). Fees-only or position-relative grading ("realized_pnl positive") is NOT success if the position lost to holding its entry mix; call out impermanent loss explicitly.
- Grade sizing like predictions: compare each closed position's realized fee velocity per dollar against the sizer's expected per-dollar edge at entry. risk_policy.json values (kelly_fraction, marginal_hurdle, max fractions) may be adjusted only on ≥3 graded positions of consistent evidence, with the change and evidence journaled; never after a single outcome.
- Grade the strategist too: read research/posture_grades.jsonl; posture claim accuracy and regime-flip frequency are graded evidence, and posture_smoothing values in config/risk_policy.json may be tuned only on ≥3 graded postures, journaled like any policy change.
- Compare equity vs hold-USDC and vs 50/50 benchmarks; these are context benchmarks; the primary grade is the vs-hold lines above. Attribute the gap (fees earned vs price drift vs costs).
- Lesson tier promotion happens ONLY through the falsification pass below, driven by new graded-position n per the lifecycle in .hermes.md — repeated observation of the same open book is not new evidence. Patch references/strategy-cards.md (canonical learning surface) and write it under the matching MEMORY.md section (## Lessons / ## Active hypotheses / ## Quarantine) in the required [tier] format with evidence fields. Demotion is symmetric — counter-evidence or an expired review moves it the other way.

Lesson audit (mandatory every run):
- Run `python3 scripts/lesson_lint.py --print-summary`; fix every violation by rewriting the offending lines into the required format (this is a memory-format edit, always allowed — no approval needed).
- FALSIFICATION PASS — select the standing lesson whose id/claim hash comes next in rotation (track last-audited claim in the run output), take its `falsify:` condition, and genuinely attempt to refute it from history/position_ledger.jsonl + research/strategy_scorecard.json. Be adversarial: the goal is to kill the lesson, not defend it. Outcomes: refuted → demote tier (or retire) and record why; survived with new supporting n → may promote one tier if thresholds met; expired review → downgrade one tier.

Mandatory sections:
1. trade_assessment: entries, holds, closes, rebalances, claims, swaps, execution quality, fees, PnL, risk decisions, and repeated mistakes since the prior reflection. Assess successful and unsuccessful trades against `pnl_vs_hold_at_entry_usd` per position and `pnl_vs_hold_hype` at portfolio level — not fees or realized PnL alone.
2. missed_opportunity_review: every five-minute snapshot, including non-wakes and no_action decisions. Separate true missed opportunities/risk misses from correctly ignored quiet or unsafe periods.
- In missed_opportunity_review, grade `suppressed_by_healthy_book` wakes from stored evaluations: a suppressed wake that preceded a missed management need within the window is evidence to shorten `healthy_book_coalesce_seconds` (replay-test before editing config, as with any wake change).

After both sections:
- Compare useful wakes, false wakes, no_action choices, non-wakes, missed opportunities, and policy changes.
- Form specific wake-policy hypotheses only when evidence supports them.
- Evidence gate for policy edits: strategy-default or wake-policy changes are allowed only when at least 5 NEW graded predictions (history/prediction_grades.jsonl rows with verdict hit or miss) have landed since the last `policy_change_applied` row in logs/policy_changes.jsonl; otherwise record `no_change_with_reason` citing insufficient new evidence.
- Replay-test proposed changes with scripts/replay_wake_policy.py before editing config/wake_conditions.json.
- If improved and invariant-safe, atomically update config/wake_conditions.json and record logs/policy_changes.jsonl.
- Update feature/data scripts only when evidence shows a missing feature and tests/replay pass.
- Compactly update MEMORY.md. Use honcho_conclude only for repeated, high-confidence durable conclusions.

Return compact JSON with separate trade_assessment and missed_opportunity_review fields, policy_action, replay_result, memory_update, and next_hypotheses.


Strategy learning source of truth: load/use the `meteora-strategy-system` skill. Patch the skill/reference strategy cards first, then sync `config/strategy_registry.json` for scripts/evals.

Discovery stewardship: check research/questions.md — if the scout has not answered anything in 24h, or ANSWERED items never became proposals/cards/predicates, flag it in the output. Add new OPEN questions from unexplained patterns in trends/scorecard.


MANDATORY accountability record (every run, no exceptions):
Append exactly one row via `python3 scripts/journal.py policy_changes --json '{...}'` with:
`{"actor":"meteorareflect","policy_action":"policy_change_applied|policy_change_proposed|no_change_with_reason","reason":"...","replay_result":{...},"previous_change_grade":"improved|neutral|worsened|no_prior_change","predictions_graded":N,"lesson_audited":"<claim excerpt>","lesson_verdict":"survived|demoted|promoted|retired","lint_violations_fixed":N}`
- `previous_change_grade`: judge your own last recorded change against wake efficiency and ledger outcomes since it was applied. `improved`/`worsened` require citing a numeric delta observed since the change (wake-rate %, missed-management count, or portfolio bps vs hold); with no numeric evidence the grade must be `neutral`.
- `predictions_graded`: grade every entry prediction (from executor intents / decision logs) that resolved since the last reflection; record verdicts in the run output.
- `lesson_audited`, `lesson_verdict`, `lint_violations_fixed`: record the falsification pass outcome and lint fixes from the lesson audit above.
A reflection that cannot complete this record — or skips the lesson audit — has failed its mandate and must say so in its output.
