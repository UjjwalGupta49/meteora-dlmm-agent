# The alpha-seeking mindset

How to think when the assignment is "make the agent beat holding the token." This file is the
reasoning layer; [case-studies.md](case-studies.md) is the evidence layer.

## Contents
- Why H-denomination is the right lens
- The both-sides discipline
- The six alpha-leak classes (diagnostic taxonomy)
- Structure selection in H terms
- Attitude rules that produced results

## Why H-denomination is the right lens

"Alpha vs hold-HYPE" sounds like a comparison; it is actually a *unit change*. Divide equity
by the HYPE price and the benchmark becomes a constant — every gain in H is alpha, every loss
is negative alpha, in both market directions, with no benchmark bookkeeping. Consequences that
fall out for free:

- **Every USDC balance is a short-HYPE position.** There is no neutral "cash on the side."
  Idle USDC either has a directional thesis or it is an unintentional bet.
- **Idle HYPE is benchmark-aligned** (beta 1, zero alpha drag). Its only cost is foregone
  fees. It must never be treated as a problem to nag about — that pressure produces exactly
  the churn and forced entries that lose H.
- **Two-sided LP is a short-vol overlay**: it buys as price falls and sells as it rises, so
  vs the benchmark it wins falls, loses rallies, plus fees. It is optimal only in chop.
- **Per-position grades can all be positive while the portfolio loses.** Position management
  (fees vs the position's entry mix) and inventory choice (what the wallet holds overall)
  are separate ledgers. Grade both; never let one stand in for the other.

## The both-sides discipline

Every proposed change gets two stress questions:

| Scenario | Question |
|---|---|
| HYPE rips +20% | Does this change leave the book accidentally underweight? Does it sell strength too early (two-sided at trend highs, unlimited ask ladders)? |
| HYPE dumps −20% | Does this change block the deliberate-underweight path (the only way to beat the benchmark in a fall)? Does it force buying the knife (bids without stabilization evidence)? |

Design answers that passed review:
- **Exposure band, not target**: HYPE share 70–100% default. Inside: silence. Below: allowed
  *with* a journaled thesis record (reason, review-at, falsifiable invalidation). The band
  caps unintentional gap in rallies; the record makes intentional gap gradeable in falls.
- **No continuous gap-chasing**: rebalancing the gap after the move realizes IL (buy high /
  sell low). Steer inventory through *structure choice* (which side new liquidity takes);
  swap only on band breach with a thesis.
- **Asymmetric respect for non-action**: matching the benchmark in a fall is alpha-neutral
  and correct-by-default; missing a rally is the expensive failure. Defaults protect the
  upside; theses unlock the downside.

## The six alpha-leak classes

Checked in this order because that's the descending order of observed dollar impact.

1. **Inventory gap** — the book's composition drifts from the benchmark without a thesis.
   Detector: `derived.inventory.inventory_gap_pct` vs the band; equity decomposition's
   gap×return term dominating. (Case study 3: −43.9 bps/day, the entire loss.)
2. **Tool-laundered bias** — a deterministic tool (simulator, planner, sweep grid) encodes an
   assumption that systematically favors one venue/width/shape, and the LLM "objectively"
   obeys it. Detector: the agent keeps making the same choice across prompt fixes; grade the
   tool against realized ledger outcomes (validator median sim/observed fee ratio). (Case
   studies 5, 6: raw-bin sweeps and TVL-share fee model both structurally favored ANCx.)
3. **Churn** — position lifecycle driven by review cadence, not economics. Detector: median
   closed-position lifetime clustering near a review interval; fees-per-position under
   round-trip cost. Note: on Solana, gas-multiple hurdles are toothless (gas ≈ 0) — gate on
   ΔH vs alternatives and minimum lifetime instead. (Case study 8.)
4. **Resource–capital coupling** — an infrastructure resource (model quota, API limit, TTL)
   silently gates deployed capital. Detector: trace every input of the sizing chain back to
   its failure mode; anything that degrades a ceiling on error is a coupling. (Case study 4:
   429 → posture expiry → ceiling 0.7→0.5.)
5. **Instruction drift** — prose rules disagree with configs or with each other; the LLM pays
   the contradiction as nondeterminism every wake. Detector: grep hardcoded numbers in
   prompts/cards/SOULs vs config values; look for rules the agent must "selectively disobey."
   (Case studies 1, 2: the instructions are the bug; the agent obeys them.)
6. **Wake burn** — LLM sessions spent on formulaic outcomes, starving the learning plane and
   (via 4) capital itself. Detector: decisions/day by action type; % hold/no_action.
   (Case studies 9, 10: 214 sessions/day → 45; then healthy-book coalescing on the ~80%
   formulaic-hold share.)

## Structure selection in H terms

| Market | Structure that grows H | Why | Guardrail |
|---|---|---|---|
| Chop (low trend_efficiency) | Tight two-sided | Buys dips, sells rips, max fee capture | Requires mean-reversion *evidence* (`structure_regime_now.suits_two_sided`), not just low vol — a slow grind masquerades as calm and bleeds H while fees look fine |
| Uptrend | Hold HYPE + one-sided ask ladder above price | Beta 1 below range; sells strength for fees; zero IL vs benchmark until filled | Breakout veto (strong momentum → just hold); ≤~40% of HYPE inventory laddered; re-arm only with fresh journaled thesis |
| Downtrend, no conviction | Stay in band | Alpha-neutral by construction; existing two-sided converts USDC→HYPE cheaply on the way down | Don't force "earning" — no fresh USDC-heavy structures at trend highs |
| Downtrend, with evidence | Journaled underweight (USDC tilt) | gap×return term goes positive — the only benchmark-beating move in a fall | Thesis record with invalidation price; a graded miss forces re-entry, bounded loss |

Width: concentration is the main fee multiplier; calm regimes justify narrow, but narrow exits
range on small moves — the min-lifetime gate and rebalance-check math decide whether the extra
capture pays for the extra churn. Fee timing (`fee_timing.best_hours_utc`, ~2.9× spread) is
free scheduling signal.

## Attitude rules that produced results

- **Follow the dominant term.** Decompose first; work on whatever term of ΔH is largest. Six
  weeks of fee-side polish cannot recover one inventory-side −$50.
- **Attack your own plan before shipping.** Adversarial review (a second model prompted to
  refute) broke 3 of 5 pillars of a draft plan that read as obviously correct — the fixes
  (exposure-first bands, gas-hurdle deletion, portfolio-level H) all survived contact with
  production. Plausible-and-agreed is not verified.
- **The agent obeys its instructions; the instructions are the bug.** Before blaming the
  model, grep what it was told. Every observed misbehavior to date traced to a sentence,
  a hardcoded number, or a tool default.
- **Evidence over enthusiasm, symmetric.** Lessons carry n, falsification conditions, and
  review dates; promotion and demotion are symmetric. The same applies to this skill's own
  content.
- **Simplicity is a hard requirement, not taste.** The operator will ask "are you
  overcomplicating this?" — have the honest answer ready before he asks. Question → delete →
  simplify → only then optimize/automate.
- **Respect the quiet paths.** The most valuable sessions often end in no_action with full
  citations. Never build pressure toward action into any surface the agent reads.
