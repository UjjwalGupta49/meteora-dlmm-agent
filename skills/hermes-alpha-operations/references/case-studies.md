# Case studies — what actually happened, with numbers

Append-only history of real problems, diagnoses, interventions, and measured outcomes on this
trading agent. Fixed format per case; newest at the bottom. Update `Outcome: pending` entries
when their watch-metric resolves.

## Reusable lessons (index — details in the cases)

1. The agent obeys its instructions; misbehavior traces to a readable sentence. Grep before blaming the model. (Cases 1, 2)
2. Bias survives prompt fixes by hiding inside deterministic tools as "objective arithmetic." Grade every trusted tool against the realized ledger. (Cases 5, 6)
3. Per-position success and portfolio alpha are different ledgers: +$69 position management coexisted with −$50 portfolio alpha. Grade both. (Case 3)
4. Any resource that gates capital on failure (quota→posture→ceiling) is a live trading risk. Deterministic fallback for everything in the sizing chain. (Case 4)
5. On Solana, cost-multiple hurdles don't bind (gas ≈ 0). Gate churn on time + ΔH vs alternatives. (Case 8)
6. Green unit tests against invented fixtures prove nothing; reproduce against real tool output/live state before shipping. (Case 7)
7. Anti-churn/telemetry fails open; safety fails closed. Classify each gate before writing it. (Cases 8, 10)
8. Replay-test wake-policy changes with pre-registered targets; safety wake counts must be byte-identical before/after. (Case 9)
9. Adversarial review by an independent model before shipping a strategy plan; expect it to break parts that looked obvious. (Case 10)
10. Implementer agents have stable quirks (see working-with-the-agent.md); strict review with failure-mode attacks catches the real bugs — 3 of 12 fleet PRs shipped only after a review-found correctness fix. (Case 10)

---

## Case 1 — The pro-entry bias stack (2026-07-04)

**Problem.** Agent deployed max-size positions relentlessly; 20 of 30 ledger entries at exactly
the $250 cap; 5 near-identical clone positions on one pool; the one-sided USDC cohort sat
economically dead 53–82% of its life.

**Investigation.** Full textual audit of every surface the LLM reads each wake (constitution,
5 prompts, 5 SOULs, orchestrator skill, strategy cards, registry flags).

**Root cause.** "Prefer enter over no_action" / "do not wait for perfect indicators" /
"bootstrap is over — experiment" repeated across ~7 surfaces including the *reflection judge's
own identity*; cards explicitly forbade sizing below the cap; a 353-file memecoin community
digest supplied "always prefer the highest-TVL pool" and "single-sided = lowest risk."

**Intervention.** Single capital-posture doctrine in `.hermes.md` replacing the bootstrap
stack; role-pure SOULs; pair-agnostic orchestrator; memecoin digest quarantined with an
applicability warning; cash/token posture made first-class vocabulary (PRs #31–#41).

**Measured outcome.** Next forced reassessment: ONE right-sized position instead of five
max-size clones; journaled cash posture for the remainder. Text edits changed behavior within
one wake.

**Reusable lesson.** The instructions are the bug. Audit what the agent reads before touching
what it does.

## Case 2 — Template anchors (2026-07-04)

**Problem.** Every live position registered the same prediction ("fee velocity ≥ 0.08/h in
6h") and the same invalidation string — templated compliance; the learning loop was grading
copies of an example.

**Root cause.** The prompt's literal example numbers were copied verbatim into every
registration (value nudged just enough to pass a duplicate check).

**Intervention.** Schema-only examples; predictions must derive from `sim/entry_planner.py`
rows; the journal rejects predictions identical to an open position's.

**Measured outcome.** Subsequent entries carried sim-derived, position-specific predictions
(0.04–0.148/h across venues/widths); prediction grading became informative (hit/miss spread
instead of uniform misses).

**Reusable lesson.** Any literal number in a prompt example will be worshipped. Give schemas
and derivations, not examples with plausible values.

## Case 3 — The −$50 inventory failure (2026-07-05)

**Problem.** North-star metric negative: equity $1,163.79 vs hold-HYPE $1,213.98
(−43.9 bps/day) after 10 days — while vs-USDC was +$44.67 and summed per-position
`pnl_vs_hold_at_entry` was **+$68.85**. The agent was winning every battle and losing the war.

**Investigation.** Decomposed alpha in H terms: fees ≈ +$76 gross; the inventory term
dominated (book ~44% deployed in two-sided structures that are half USDC, plus $449 idle
wallet HYPE, through a +8.5% HYPE move from an all-USDC inception).

**Root cause.** No surface computed the inventory gap; the posture said bull/hype-bias but
nothing translated it into holdings; `one_sided_hype_ask_lp` (long + fee overlay) had 0
trials in 38 positions; the idle-wallet wake only watched USDC (market_watch.py:710).

**Intervention.** H/hype_share/gap telemetry in every packet and equity row (PR #67); 70%
exposure band + journaled underweight thesis records, idle-wallet nag removed (PR #74);
structure playbook by evidence with ask-ladder constraints (PR #71); reflection grades the
daily decomposition (PR #75).

**Measured outcome.** Pending — watch `pnl_vs_hold_hype` slope and the decomposition's
inventory term over the weeks after 2026-07-05; the first `inventory_below_band` wake; the
first ask-ladder cohort grades.

**Reusable lesson.** #3 above. Also: a benchmark you don't hold inventory against is a beta
bet you didn't choose to make.

## Case 4 — Quota throttled capital (2026-07-05)

**Problem.** Deployment ceiling silently dropped 0.7 → 0.5.

**Investigation.** Traced the sizing chain: sizer ← posture ceiling ← `market_posture.json`
12h TTL ← LLM strategist cron ← model quota. The strategist had been dying with HTTP 429 for
days; the posture expired; `posture.py` cliffed to the conservative default. Scout and lab
were also 429-dead. Nothing alerted.

**Intervention.** Deterministic `posture.py compute` (2-of-3 HTF vote with a drawdown guard)
invoked by the watcher when the posture is stale; expiry now freezes 6h then decays over 24h
instead of cliffing; Telegram pages on cron `last_status=error` and stale posture
(PRs #70, #73).

**Measured outcome.** Live: compute wrote bull/0.7; effective ceiling 0.65 via smoothing. The
ceiling is no longer coupled to any API rate limit.

**Reusable lesson.** #4 above. Walk the full dependency chain of anything that sizes capital;
every link needs a fail-safe that is *neutral*, not conservative-by-accident.

## Case 5 — The bin-step trap (2026-07-04)

**Problem.** After all the prompt de-biasing of Case 1, the agent still picked the same pool
(ANCx, binStep 20) every time, citing "objective" simulator rankings.

**Investigation.** `sim/entry_planner.py` swept raw bin counts across pools with different bin
steps: radius 24 = ±4.9% on ANCx but ±2.4% on 6F4r → the narrower-step pool showed 16% vs 70%
active time in every replay and structurally lost — even with 1.6× higher per-dollar velocity
in the same replay data.

**Intervention.** Price-equivalent sweeps (`--range-pcts`, `price_range_pct` on every row);
prompt rule: cross-pool comparisons only at equal price range, never equal radius.

**Measured outcome.** Re-run with the fixed tool: agent correctly ranked F2Bst > 6F4r > ANCx
at equal ±4.8% and reasoned a defensible hold on migration math — the first evidence-based
venue decision in the ledger.

**Reusable lesson.** #2 above. A unit mismatch inside a trusted tool is a thumb on the scale
that no prompt can remove.

## Case 6 — The TVL-share fee model (2026-07-04)

**Problem.** Even at equal price ranges, replays still favored the widest range on the
biggest-TVL pool; live positions earned 3–5× what the model predicted (ledger validator:
median sim/observed fee ratio 0.303 over 28 positions).

**Root cause.** `simulate_position` fee share = `value / pool_TVL` — independent of width and
of where pool liquidity actually sits. Real DLMM fees split pro-rata by *active-bin*
liquidity, so the model charged narrow positions the out-of-range penalty while paying none
of the concentration credit.

**Intervention.** Active-bin depth plumbed into packets/features (the data was already being
fetched, then stripped); fee share = pos_per_bin/(depth+pos_per_bin) with a coverage
annotation; the ledger validator kept as the permanent model-grading harness (PRs #49–#52).

**Measured outcome.** Validator median fee ratio 0.303 → **1.099** (centered). ANCx's phantom
3.4× advantage became a legitimate, regime-sensitive ~1.4×.

**Reusable lesson.** Model accuracy is a graded, ledger-anchored number, not an assumption.
Build the validator before trusting the model.

## Case 7 — Green tests, zero dollars (2026-07-04)

**Problem.** The position-sizer integration returned $0 recommendations forever — while its
unit tests were all green.

**Root cause.** Tests were written against invented fixtures; real planner rows carry no USD
basis and the size curve is side-keyed. The implementer validated against its own
imagination.

**Intervention.** Fix round reproducing against real `entry_planner` output; standing review
rule: every integration is exercised against real tool output before shipping.

**Measured outcome.** Sizer live the same day: recommended $412.54 (risk-budget bound
binding) on a real entry; the agent executed $290 with a journaled deviation — exactly the
designed behavior.

**Reusable lesson.** #6 above.

## Case 8 — Cadence churn and the toothless gas hurdle (2026-07-05)

**Problem.** 15 of 35 closed positions lived under 6h; median lifetime 7.5h ≈ the 6h review
cadence; 336 executor intents produced $75.78 gross fees; cost accounting recorded 0 for
every transaction.

**Investigation.** The first proposed fix — "expected fees ≥ 3× round-trip gas" — died in
adversarial review: Solana gas is so cheap the hurdle passes everything. The real churn costs
are adverse selection and being re-centered wrong after a move.

**Intervention.** Executor `min_position_lifetime_hours: 6` gate — a young position closes
only if OOR / econ-OOR / invalidation-breached, or with a journaled `--override-min-lifetime`
reason persisted on the intent. Unknown age and unreadable packet FAIL OPEN (an anti-churn
gate must never block risk management). Cost accounting fixed: fee lamports persisted,
once-only SOL delta per intent (PRs #72, #77).

**Measured outcome.** Pending — watch median closed-position lifetime and the under-6h share
in the ledger over the weeks after 2026-07-05.

**Reusable lesson.** #5 and #7 above. Review found the fail-open hole (a strict packet reader
inside the gate) — attack every new gate with "what happens when its inputs are broken?"

## Case 9 — The wake diet (2026-07-05, PRs #64–#66, then #78)

**Problem.** 214 LLM sessions/day (73% of all ticks): `position_near_edge` 212/day (chronic
once widths went narrow), `fee_velocity_change` 171/day (5-minute noise, ±2600% swings).

**Intervention.** Edge distance in bps (width-aware) instead of pct; fee-velocity
sustained-LEVEL gate (stamp the pre-spike baseline; naive consecutive-changes fails both
directions); thresholds replay-tuned from 4 candidates against a pre-registered target
(≤45/day). Later (#78): healthy-book coalescing with a 90-minute heartbeat for the residual
formulaic holds (~55/day baseline).

**Measured outcome.** Replayed wakes 972 → 442 = 45/day, exactly on target; safety wake
counts byte-identical before/after (out_of_range 140, liquidity_inactive 140, post_close 27,
stale 10). Coalescing suppression rate: pending — compare decisions/day by action type after
2026-07-05.

**Reusable lesson.** #8 above. Wake tuning is safe exactly when safety counts are proven
invariant and the target was written down before the replay ran.

## Case 10 — The fleet6 alpha overhaul (2026-07-05, PRs #67–#79 → main 41e54f7)

**Problem.** Everything in Case 3, plus the quota fragility (Case 4), churn (Case 8), and
instruction drift ($250 prose vs $500 config) — 12 work items spanning telemetry, doctrine,
executor gates, and ops.

**Method (the template for big waves).** Audit → adversarial plan review (an independent
model told to *refute* the plan; it broke 3 of 5 draft pillars: posture-accuracy-driven
bands, gas hurdles, per-position-H grading) → 12 parallel implementers (Codex gpt-5.5-high
for subtle semantics, Composer 2.5 for mechanical pattern work) in isolated git worktrees off
an integration branch → strict per-item review with failure-mode attacks → one PR per item →
live-state sync commit from the VM *before* the main merge → single PR to main → wrapper
deploy with backups → live verification of every changed surface.

**Review catches that mattered (each would have been a live bug).** (a) SOL-delta re-fill on
every reconcile would contaminate cost data with unrelated transactions → once-only guard.
(b) A strict packet reader inside the churn gate would block closes exactly when state was
broken → fail open. (c) Unreadable pending state treated as "no pendings" would let
coalescing suppress wakes blind → treated as unhealthy.

**Measured outcome.** 362 tests green on the VM; every surface verified live (inventory
78.24% share computed; perp funding/basis/OI in the packet; deterministic posture 0.7 →
effective 0.65 smoothed; pair scan live with the top scanned pair ~19× the current pair's
fee-per-dollar; churn gate correctly allowing all 3 aged positions; two clean cron ticks).
Alpha outcome pending — the Case 3 decomposition is the scoreboard.

**Reusable lessons.** #9, #10 above; plus the live-state sync rule: commit the VM's
learned-state drift (MEMORY.md, registries, pools, cards) to main *before* merging any batch,
or the deploy collides with the live agent's own edits.

## Case 11 — The midcap-income fleet: product pivot to realized income (2026-07-08)

**Problem.** Operator redefined the product after the market-making analysis: not benchmark
tracking, not directional timing — a fee-desk whose primary metric is REALIZED income swept to
USDC, expanding beyond HYPE/USDC into scanner-qualified mid-cap pools with agent-autonomous
token selection behind a deterministic safety gate. Nothing existed: no income realization, no
universe machinery, no non-core stops, one liquidity shape ever used.

**Method (fleet7).** 10 work items; specs with fixed schemas/contracts written before launch;
3–4 Codex gpt-5.5-high + 3 Composer 2.5 in parallel worktrees off `midcap-income`; orchestrator
strict review per diff PLUS a fresh-context Fable 5 reviewer per branch with failure-mode-attack
mandates; every finding fixed before merge; live end-to-end runs (scanner against real APIs)
before deploy; wave 1 (8 items) merged to main PR #90 and deployed same-day, W6 watcher +
W10 executor pricing serialized behind extra review.

**Review catches that mattered (each would have been live).** (a) Income sweep idempotency
state persisted only after the claim loop — a mid-loop crash could double-claim and sell
wallet HYPE that wasn't fee income. (b) Safety gate: `json.loads` accepts NaN → NaN mcap/
topHolders PASSED the comparisons (fail-open); tests also polluted the live `state/` dir.
(c) Scanner: spec'd API host was DEAD (dlmm-api.meteora.ag 404s; live host is
dlmm.datapi.meteora.ag with a different schema) — the spec itself was the phantom source; plus
universe paging infeasible (116k pools → per-token discovery via DexScreener). (d) Price legs:
a 5-minute outage of both price feeds yields fresh-looking value_usd≈0 rows → net PnL −100% →
would market-close a healthy position with the min-lifetime override while the LLM is dead;
fixed value<=0 → unevaluable. (e) Watcher: non-core pool errors would silently DROP non-core
positions from authoritative state, junk watchlist strings could poison the whole meteora read
via ','.join, and non-core pools leaked into HYPE fee analytics.

**Live-run catches AFTER green tests (real-output rule vindicated thrice).**
`organicScoreLabel` read from stats24h but it is a top-level token field (fixtures had encoded
the same wrong placement — green tests, zero tokens ever qualifying); `from scripts import x`
fails when the script runs as `python3 scripts/x.py` (twice: executor gate + scanner);
gas-reserve SOL passed intake as a "candidate". Also: my own `grep -E '^(OK|Ran)'` pattern
does not match "FAILED" — two commits landed with failing suites before I caught the pattern
bug. Verification greps must include FAILED.

**Measured outcome (deploy-day).** 459 tests green on VM (was 376). Live-verified: scanner
funnel 32→6→0 (honest empty watchlist on the day's tape; cbBTC failed the gate fail-closed,
25MB RSS), income sweep dry-run correct below threshold, core_metrics live (maxDD 2.10%
computed from real curve), enforcer unchanged, watcher ticks rc=0. Product metrics
pre-registered: income $30/wk by week 2 → $50/wk by week 6; midcap cohort net ≥+0.4%/day and
>0 per rolling 10; stop-outs <1/6; scanner precision@24h ≥60%; maxDD ≤6%.
Outcome: pending — first weekly core-metrics line ~2026-07-13. Wave 2 (watcher non-core
support + executor non-core pricing, PRs #91–#93) deployed same-day after TWO independent
review rounds each; final-round catches: spurious close events + silent position loss on
non-core read failures, a 1000x per-lamport price fallback, executor freeze on non-core pair
errors. 479 tests on VM; live income-sweep cron fired correctly on its first scheduled run.

**Reusable lessons.** (1) A spec can be the phantom data source — capture one real API
response before writing schema contracts into specs. (2) `from scripts import x` breaks under
direct script execution; dual-path import for any intra-repo import in a cron script.
(3) Funnel-count telemetry catches calibration and field-placement bugs that green unit tests
cannot — build it into every multi-stage screen and run the tool live once before deploy.
(4) Fresh-context adversarial reviewers with attack mandates found live-capital defects in 7
of 9 branches that both the implementer's tests and my first-pass review missed.

## Case 12 — The 6-hour silent outage and the unpassable gate (2026-07-08)

**Problem.** Post-deploy audit ~9h after fleet7 found: (1) the trader wrapper had crashed on
every tick for ~6 hours — `health_alerts()` (telemetry) hit a decisions row whose
`execution_status` was a string (the LLM's historical norm, ~130 rows) and died BEFORE
`enforce_invalidations()` and the LLM decision trigger, while all three positions sat out of
range in a falling market; nothing paged. (2) The token-safety gate had rejected 100% of
candidates across 6 scans — scanner precision (a core metric) had zero data.

**Investigation.** Funnel telemetry + rejects sampling localized the gate failure in minutes:
rugcheck 'danger' ownership risks fire on essentially every real token (AMM pools and CEX
wallets ARE top holders — ANSEM 63%, CARDS 82% on Jupiter's pools-inclusive metric), making
blanket danger-rejection structurally unpassable AND redundant with our own numeric bar. The
wrapper crash was found via the gateway job's last_error (full traceback), not via any alert.

**Interventions (fleet8, PR #94).** Emergency live hotfix within minutes (defensive parsing +
telemetry steps fail open), then permanent: wrapper mirror + enforcer got the same guards (the
final-round reviewer found the IDENTICAL crash shape in the safety enforcer itself); journal
coerces execution_status to dict and appends atomically; a 15-min watcher-health pager (job
error / unreadable / missing-job all page); gate recalibrated on live evidence (name-based
decisive risks, Token-2022 program rejected wholesale, holder bar 30→90 for the
pools-inclusive metric, stables/LSTs excluded at intake); scanner admits SOL-quoted pools for
discovery+paper only, recommendations and the live packet stay USDC-executable.

**Measured outcome.** Wrapper rc=0 on real ticks; pager quiet-healthy; first token PASSED the
gate (CARDS — pools then honestly rejected on TVL band); ANSEM caught by the new Token-2022
rule; 500 tests green on VM. Precision-metric data flow: pending — first qualified pool +
paper grades over the coming days.

**Reusable lessons.** (1) Classify EVERY function in the tick path: telemetry that can crash
before a safety step is a fail-closed bug even if the code "only logs" — wrap telemetry, keep
safety unconditional, and page when safety steps fail. (2) A gate that rejects 100% of a
population is miscalibrated until proven otherwise — check the metric's SEMANTICS against the
population (Jupiter's topHoldersPercentage includes pools; LP-Army's 10-35% doctrine is for
pool-excluded metrics). (3) The same defect ships in multiple copies (wrapper + enforcer had
identical parsing) — grep for the pattern everywhere before closing the incident. (4) An
unpaged failure mode will be found only by audit; every cron that guards money needs an
external watchdog, not self-reporting.
