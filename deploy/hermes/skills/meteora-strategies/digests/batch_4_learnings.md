# Meteora DLMM Strategy Learnings — Batch 4

Synthesized from 59 community strategy posts (October–November 2025). Each insight cites the source filename.

---
## Batch 1 (files 1–5)

### Shape Selection
- Start with Spot at narrow 10–30% range during active pumps to maximize capital density; switch to wider Bid-Ask curves when fee velocity drops and risk/reward increases (source: 2025-10-04_razzaer_1974613647704887505.md)
- "Heart attack" strategy: use only 5–20 bins (Spot or Curve) in a 100-step pool (bin step 100, fee 2%) for extreme concentration during high-momentum runners with >5M mcap and >1M vol/5min; use double-sided (token+quote) when price is going up-only, single-sided SOL-only for catching downside volume (source: 2025-10-05_0xyunss_1974820609873096837.md)
- For tokens already dumped from ATH: use classic single-sided Spot at -35% to -49% below current price to catch dump volume, not chase the pump (source: 2025-10-05_0xyunss_1974820609873096837.md)

### Exit & Profit-Taking
- On fast momentum plays ("heart attack" strategy): target 2–5% fee return in a 1–3 minute window; do not hold for more (source: 2025-10-05_0xyunss_1974820609873096837.md)
- On post-dump volume plays with active community/news: hold multi-hour to target 10–30% total fee profit if volume remains strong and position stays in-range (source: 2025-10-05_0xyunss_1974820609873096837.md)

### Advanced Techniques
- Bid-Ask Flip: open single-sided SOL Bid-Ask at -20–25% range when token is pumping; wait for dump to convert SOL to token; then withdraw and re-add liquidity as single-sided token with Spot or Bid-Ask. Captures fees on the dump AND directional profit on the flip. TVL appears doubled because of the re-add (source: 2025-10-05_0xyunss_1974820609873096837.md)

---
## Batch 2 (files 6–10)

### Shape Selection
- When token is in a clear downtrend from ATH and you are late to the pump: use Bid-Ask Curve (not Spot) with 30 bins in the pool to provide downside protection and still earn fees; 30 bins in a 100-bin pool equates to roughly -35% to -40% range (source: 2025-10-06_razzaer_1975232203832594815.md)
- For multiday positions on stable midcap tokens (>10M mcap): use Bid-Ask hybrid with a thin spot layer on top — e.g., 1.3 SOL Bid-Ask base plus 0.2 SOL spot overlay. The spot overlay catches fees near the top of range even when the bid-ask center shifts down (source: 2025-10-12_itsthebanner_1977224600049401970.md)
- For lower mcap tokens, extend Bid-Ask bins further than the classic 69 bins to add additional downside protection against volatility (source: 2025-10-12_itsthebanner_1977224600049401970.md)
- Use VPVR (Volume Profile Visible Range) to set liquidity range boundaries; place the range bottom near the strongest buy/sell VPVR support level for a -13% one-sided SOL range (source: 2025-10-12_allanhnm_1977350135404171671.md)

### Exit & Profit-Taking
- When a position hits the bottom of its range (OOR down) and fees earned are ~20% of capital, close at breakeven or small loss rather than wait — 4 out of 5 times the token does not immediately recover (source: 2025-10-06_razzaer_1975232203832594815.md)
- A position that earned nearly 20% in fees but couldn't get a bounce for exit should be closed at breakeven; re-enter at a lower range to catch the next leg (source: 2025-10-06_razzaer_1975232203832594815.md)
- In multiday SOL-paired positions, measure P&L in SOL terms not USD; if you net +0.1 SOL despite USD value drop during a market crash, treat this as a win (accumulating SOL cheaper) (source: 2025-10-12_itsthebanner_1977224600049401970.md)
- 8-hour VPVR-ranged position captured ~14% profit on a one-sided SOL play; exit when VPVR support shifts to resistance (source: 2025-10-12_allanhnm_1977350135404171671.md)

### Entry Criteria
- For midcap multiday plays: look for pools with >1% per day fee yield, deep liquidity, and token above 10M mcap (source: 2025-10-12_itsthebanner_1977224600049401970.md)
- Volume threshold for intraday entry: >500K/min volume is sufficient for a fee-farming play even in downtrends (source: 2025-10-12_coredotera_1977430751101776283.md)
- When late to a pump (missed the initial move): position -10% to -15% below current price, single-sided SOL, wide bins, to catch the retracement dumps and exit on a bounce (source: 2025-10-12_coredotera_1977430751101776283.md)

### OOR Recovery
- When OOR downside, immediately exit position with no mental baggage; do not wait for recovery. Redeploy at lower range with fresh mindset (source: 2025-10-06_razzaer_1975232203832594815.md)
- After re-entry at the new lower range following OOR exit, a 10-minute subsequent hold yielded nearly 50% profit on a bounced position — the mental-baggage-free re-entry is tactically superior (source: 2025-10-06_razzaer_1975232203832594815.md)

### Risk & Monitoring
- Set a hard stop-loss at -10% of capital; when volume disappears and price is grim, take the loss rather than hold OOR bags (source: 2025-10-12_coredotera_1977430751101776283.md)
- Think in terms of cumulative profit across positions, not single-trade wins; a 10% loss is acceptable if the methodology produces 10 positions at 5–20% each (source: 2025-10-12_coredotera_1977430751101776283.md)

### Regime Recognition
- When overall market is in fear (trenches slow, low new launcher activity): pivot to SOL/USDC single-sided positions to farm fees and accumulate SOL, rather than chasing speculative memecoins (source: 2025-10-14_satsmonkes_1978202369285620099.md)

---
## Batch 3 (files 16–20)

### Entry Criteria
- Before entering any DLMM position, do 2–3 min of quick research: check token community on GMGN/Dexscreener/Axiom, search CA on X, and scroll community reactions. Goal is to avoid rugs and understand the lore/narrative (source: 2025-10-16_demicuan_1978764219907809491.md)
- Avoid tokens whose narrative is based on news/tweets from 3+ years ago — those tend to be pump-and-dumps with no staying power (source: 2025-10-16_demicuan_1978764219907809491.md)
- Check which KOL types are backing the token: prefer diamond-hand or alpha KOLs; avoid or size down on tokens only backed by PVP KOLs (who dump after one big sell) (source: 2025-10-16_demicuan_1978764219907809491.md)
- Volume is the primary filter: if >1M volume in 5 minutes, that's a strong candidate; fresh narrative (backed by recent tweet/event, not stale news) strengthens conviction (source: 2025-10-16_demicuan_1978764219907809491.md)

---
## Batch 4 (files 21–25)

### Shape Selection
- For one-sided entry on bullish tokens: use 50% Spot + 50% Bid-Ask single-sided token position; prefer pools with low total TVL to capture a larger fee share (source: 2025-10-19_iroel_hakim_1980084920577032513.md)
- Tight Bid-Ask with min-price at nearest support: open a tight bid-ask range anchored at the nearest support level; if all SOL converts to token (OOR down), withdraw and re-add as token-sided, then wait for rebound exit (source: 2025-10-21_voidgoesbrr_1980490175705936227.md)

### Exit & Profit-Taking
- FIBMAX strategy: place Fibonacci retracements from the lowest to highest candle; use Fibonacci levels (0, 0.382, 0.5, 0.618, -0.618, -1.618) as explicit exit targets. If price falls past the golden ratio (0.618), accept the loss and exit (source: 2025-10-21_iroel_hakim_1980650481933574167.md)
- "In & Out" strategy: target 8% PnL in under 10 minutes on high-volume momentum; use GMGN 5m timeframe, filter by highest volume in 5 minutes, then select pool with highest TVL (usually 100/2 pool = bin step 100, fee 2%) (source: 2025-10-21_voidgoesbrr_1980490175705936227.md)

### Entry Criteria
- 7-item safety checklist for new tokens before entry: (1) mcap >1M, (2) token age >12 hours, (3) large global fees paid, (4) Rugcheck.com = Good, (5) holders >1.5K, (6) no fresh wallets marked red, (7) still in bullish momentum (source: 2025-10-19_iroel_hakim_1980084920577032513.md)
- Use Fibonacci retracements to set the LP range boundaries: anchor Fibonacci from lowest to highest candle, use key Fib levels to define bottom and top of the liquidity range (source: 2025-10-19_iroel_hakim_1980084920577032513.md)
- Pool selection preference for volatile plays: use the 100/2 pool (bin step 100, fee 2%) with the most TVL; highest TVL pool = most swap flow (source: 2025-10-21_voidgoesbrr_1980490175705936227.md)
- Volume threshold for quick in/out plays: 400–500K in volume is sufficient to enter; monitor on GMGN 5m timeframe filtering by highest recent volume (source: 2025-10-21_voidgoesbrr_1980490175705936227.md)

### Risk & Monitoring
- FIBMAX exit rule: if price falls past the 0.618 Fibonacci golden ratio, exit immediately and accept the loss — do not hold further (source: 2025-10-21_iroel_hakim_1980650481933574167.md)
- DLMM variable (dynamic) fee increases with volatility as measured by bin crossings; a pump-and-dump path with many bin crossings generates MORE fees than a smooth path to the same price — seek volatile, not just high, volume (source: 2025-10-28_narko_1983289114657964369.md)
- Low binstep pools = tighter pricing + lower base fees, good for stable pairs; high binstep pools = wider coverage + higher base fees, appropriate for volatile memecoins (source: 2025-10-28_narko_1983289114657964369.md)

### Advanced Techniques
- Stacking Spot + Bid-Ask: open a single-sided Bid-Ask; if price moves into lower bins, add a Spot position on top to keep earning fees at the current active bin while still having wide Bid-Ask downside coverage (source: 2025-10-29_mangusxbt_1983621445159883090.md)
- Bid-Ask used as DCA vehicle: single-sided Bid-Ask SOL sells your SOL for tokens as price rises (acts as DCA-out); single-sided Bid-Ask token accumulates tokens as price falls (acts as DCA-in) (source: 2025-10-29_mangusxbt_1983621445159883090.md)
- Curve shape maximizes fee returns when volume is concentrated in a small price range; ideal for stable pairs or when expecting tight range trading around a support level (source: 2025-10-29_mangusxbt_1983621445159883090.md)

---
## Batch 5 (files 26–30)

### Entry Criteria
- Pool discovery 4-layer system: (1) LP Army Discord/community calls, (2) cross-check Fabric/Tokio for top APR by 5min and 24hr fee-to-TVL ratio, (3) manual screen Axiom "pulse" tab for migrated tokens at target mcap+volume thresholds, (4) track proven wallets via SolScan LP activity filtered by add/remove only (source: 2025-10-28_razzaer_1983301097449271671.md)
- Timing edge: some tokens appear on manual screeners (Axiom pulse) at sub-300K mcap before appearing on automated dashboards — entering at this stage is the early advantage (source: 2025-10-28_razzaer_1983301097449271671.md)
- Wallet tracking automation: use CieloFinance, met_engine, or SOL_Decoder for Telegram alerts when tracked profitable wallets add/remove liquidity; target 10–15 tracked wallets (source: 2025-10-28_razzaer_1983301097449271671.md)
- Coin selection is more important than execution skill for generating high P&L — focus research effort there first (source: 2025-10-28_razzaer_1983301097449271671.md)

### Advanced Techniques
- SOL/USDC DLMM as a stable fee farm and IL management pair: use for learning LP mechanics and as a safe harbor during bearish market conditions; can combine with lending protocol yield (Jupiter Lend) on idle capital (source: 2025-10-29_michaelzogot_1983570847219507223.md)
- "Slowcook" style: steady fee farming on a token with consistent volume over hours to months; use historical fee/volume data (past performance visible on tools) to screen candidates (source: 2025-10-29_0xmrbeefman_1983500919758094430.md)

---
## Batch 6 (files 31–35)

### Shape Selection
- Spot is optimal for: (1) established tokens with predictable range-bound movement ("in-print-out"), (2) high-volume new coins where you want balanced exposure to pumps and dumps. Distributes liquidity evenly across all bins (source: 2025-10-29_swannynft_1983488683664646154.md)
- Bid-Ask single-sided is optimal when expecting a token to dump from a local top: the deeper the dump, the more fees you earn; exit when price pumps back up OR when expecting further OOR dump (source: 2025-10-29_swannynft_1983488683664646154.md)
- Three-layer combination: open Bid-Ask on initial rejection at resistance, then add Curve with wider range if volume remains high in next 15 minutes, then add Spot for balanced coverage — layering adapts to evolving market structure (source: 2025-10-31_0xyanman_1984105458580517001.md)

### Entry Criteria
- Pool selection for beginners: use Metlex (or similar tool) to compare % performance per pool for the same token CA; choose the pool printing the most fees, not just the one with highest TVL (source: 2025-10-29_swannynft_1983488683664646154.md)
- DAMM V2 timing: the first 3–5 minutes are crucial; position must be live from the very first block; even 0.05–0.1 SOL can generate outsized returns if you catch the launch with high anti-sniper fees (up to 50%) (source: 2025-10-29_swannynft_1983488683664646154.md)
- DAMM V2 pool configuration (linear fee scheduler): fee tier 6%, dynamic fee enabled, fee collection in quote token, fee scheduler mode = Linear (gradual reduction, pools stay active 24h+); linear mode preferred over exponential (source: 2025-10-29_tro7aocripto_1983658680320213497.md)
- Pool selection key metric: 24h volume-to-TVL ratio — pools where 24h volume exceeds TVL generate better fees per dollar deployed (source: 2025-10-30_sinag_crypto_1983891025883230426.md)
- For beginners: choose correlated token pairs (SOL/JUP or stables that move together) to minimize impermanent loss; uncorrelated volatile pairs create IL from big price divergence (source: 2025-10-30_sinag_crypto_1983891025883230426.md)

### Risk & Monitoring
- Do not FOMO into late runners: "if you are late, don't ape." Missing a runner is less damaging than chasing and getting caught at the top (source: 2025-10-30_jaypee_sol_1983781435119972811.md)
- Use wide ranges to stay in-range longer on volatile pairs, reducing severe IL from out-of-range price movements (source: 2025-10-30_sinag_crypto_1983891025883230426.md)
- Focus on % return per position, not USD profit in absolute terms; 5% on a large position in 30 minutes is significant regardless of dollar amount (source: 2025-10-29_swannynft_1983488683664646154.md)
- Small consistent wins compound better than one large gamble: ten 5% wins beat one risky 50% shot (source: 2025-10-29_swannynft_1983488683664646154.md)

### OOR Recovery
- When OOR: three options — (1) wait for re-entry if volume + community sentiment still strong, (2) open a new range using earned fees as capital, (3) cut loss if narrative/hype is dying (source: 2025-10-31_0xyunss_1984248328926998660.md)

---
## Batch 7 (files 41–45)

### Shape Selection
- Spot is the default for uptrending tokens: use -49% default range with single-sided SOL for high-volume uptrending tokens for quick plays (source: 2025-10-31_0xyunss_1984248328926998660.md)
- Bid-Ask with thin range (tight) for expected dump-then-fast-recovery setups: position at support, let SOL convert to token, exit on recovery pump (source: 2025-10-31_0xyunss_1984248328926998660.md)

### Entry Criteria
- High-risk degen coin metrics for entry: mcap 200K–1M, holders min 1K, organic score 70–80, organic volume >3K (organic = unique wallet swaps, not bots), total volume >150K (source: 2025-10-31_0xyunss_1984248328926998660.md)
- Medium-risk coin metrics: mcap >1M, holders min 1K (scale with mcap), organic score >85, organic volume >10K during spikes, total volume >200K (source: 2025-10-31_0xyunss_1984248328926998660.md)
- Pool binstep/fee cheatsheet: for >1M mcap tokens → use base fee 1–2%, binstep 80–100; for <1M mcap tokens → use base fee 5–10%, binstep 125–200 (source: 2025-10-31_0xyunss_1984248328926998660.md)
- TVL sweet spot: >15K TVL is decent for pool entry, but too high TVL = less fee share per LP; lower TVL with solid volume = faster printing per dollar deployed (source: 2025-10-31_0xyunss_1984248328926998660.md)
- Avoid PVP tokens (tokens driven only by PVP KOLs who dump after one large sell); these are bad for mental health and usually end in loss (source: 2025-10-31_0xyunss_1984248328926998660.md)

### Exit & Profit-Taking
- Target 3–10% per play for quick degen positions; never hold for more without a fundamental reason (source: 2025-10-31_0xyunss_1984248328926998660.md)

### Advanced Techniques
- Double-sided LP (token + SOL) setup: buy the token first at a dip, then LP; when price rises, token converts back to SOL = positive IL. This is how advanced LPers earn above-fee returns on rising tokens (source: 2025-10-31_0xyunss_1984248328926998660.md)
- Journaling practice: after each position, record why you entered, what strategy you used, and key takeaways — this systematic self-reflection accelerates learning (source: 2025-10-31_0xyunss_1984248328926998660.md)

---
## Batch 8 (files 46–50)

### Shape Selection
- Bid-Ask lower-side (USDC-only): distributes liquidity heavier at the lower price edges; optimal when expecting the token to dump or wanting to accumulate on dips. Gradually buys token as price falls; profit comes from fees + rebound (source: 2025-10-31_charanko404_1984333619905904952.md)
- Bid-Ask upper-side (token-only): liquidity concentrates at upper price edges; optimal when expecting price to move up, acts as a DCA-out by selling token gradually at higher prices while earning fees (source: 2025-10-31_charanko404_1984333619905904952.md)
- Curve shape: most liquidity concentrated at current price (inverse of Bid-Ask); maximizes fees when price stays near center; requires close monitoring — only use Curve when you can watch the position continuously from entry to exit (source: 2025-10-31_charanko404_1984333619905904952.md)
- Bid-Ask is the most-used strategy and preferred for multi-day plays because IL is lower than Spot if price drifts below your range; Spot earns more when price is moving actively within range (source: 2025-10-31_crypto_noob17_1984347540792520932.md)

### Entry Criteria
- For safer Bid-Ask play on mid-cap token: select the 20/0.2 pool if it has highest TVL and best fees; anchor range from 0 to -60% below current price when there is chart support confirmed at a specific mcap level (e.g., support at 24M mcap) (source: 2025-10-31_crypto_noob17_1984347540792520932.md)
- Higher base fees are better for new volatile tokens with large price swings; lower base fees are better for stabilized tokens. Even low-volume tokens can generate significant fees if volatility is high (source: 2025-10-31_charanko404_1984333619905904952.md)
- On SOL dip days: borrow cheap SOL on Jupiter Lend and redeploy into SOL/USDC pool positioned in the middle of the dip range — captures fee yield + leveraged position if SOL recovers (source: 2025-11-04_michaelzogot_1985632072635986355.md)

### Risk & Monitoring
- Position monitoring cadence for Bid-Ask: check every 2 hours; if a coin moves but generates insufficient fees relative to risk, close early as the R/R isn't worth maintaining (source: 2025-11-07_0xhamouda__1986788474247172330.md [preview from next batch])

---
## Batch 9 (files 51–55)

### Shape Selection
- Bid-Ask is the dominant workhorse strategy for experienced LPers; Bid-Ask hybrid with Spot is the go-to for most plays; Curve/Heartbreaker is used rarely and only by specialists (source: 2025-11-06_crimexbt_1986236573479018943.md)
- Mastering one strategy deeply (e.g., Bid-Ask consistently applied) can produce 99x returns over 8 months vs. rotating 3–5 setups; depth > breadth (source: 2025-11-06_0xmrbeefman_1986410332403748876.md)

### Entry Criteria
- GRE4CHA token selection criteria (4 SOL → 400 SOL in 8 months): (1) ratio of holders to mcap, (2) bundler/insider %, (3) narrative strength and expected events, (4) not a PVP token, (5) sometimes follows KOLs Ga__ke or traderpow; volume above average is a hard requirement — skip 100% if volume is weak (source: 2025-11-06_0xmrbeefman_1986410332403748876.md)
- Sustainable steady-compound strategy entry: filter on Dexscreener trending page for >1M mcap coins; exclude weird chart patterns and high bundler %; add to watchlist, then check 24h fee/TVL ratio targeting >1%; avoid 20-bin pools, use 80-bin or higher (source: 2025-11-07_0xhamouda__1986788474247172330.md)

### Exit & Profit-Taking
- Bid-Ask sustainable compound exit: after the token dumps into your range, accumulated fees will show under "Uncollected Fees" while PnL may still be negative — wait for a relief pump (even small); exit when uncollected fees are reflected in PnL. Target 1–4% per position (source: 2025-11-07_0xhamouda__1986788474247172330.md)
- Retrace Bid-Ask flip exit: exit when token is up 15% from the dip OR when OOR if the token is still bullish; if dynamic fees drop significantly, use that as an early exit signal (source: 2025-11-07_0xyunss_1986784798195806209.md)

### Risk & Monitoring
- GRE4CHA operational discipline: 13–15 SOL average per position, max 3 tokens simultaneously, average position time 5–60 minutes (30 min–3 hr in weak markets), NEVER leaves positions overnight or AFK, only farms tokens with above-average volume (source: 2025-11-06_0xmrbeefman_1986410332403748876.md)
- Sustainable compound strategy: split capital into 6 different positions simultaneously; this limits damage if any single coin rugs or dumps hard (source: 2025-11-07_0xhamouda__1986788474247172330.md)
- Monitor every 2 hours; close positions that are moving without generating fees (low volume despite price movement) as the R/R is insufficient (source: 2025-11-07_0xhamouda__1986788474247172330.md)

### Advanced Techniques
- Retrace Bid-Ask Flip (0xyunss's everyday strategy): (1) find a runner token returning to ATH after a nice dip with 200–500K volume in 5min and dynamic fee > base fee and TVL ~100–150K; (2) at the new ATH candle open single-sided SOL-only tight Bid-Ask at -20% to -25% range; (3) when SOL converts to token, withdraw liquidity (keep position open); (4) redeploy as single-sided token-only Bid-Ask; (5) exit when price is up 15% from the dip or OOR bullish. Net gain ~17% vs ~7–10% from equivalent Spot due to IL+ on the flip (source: 2025-11-07_0xyunss_1986784798195806209.md)
- Retrace flip math: -20% Bid-Ask in 80/1 pool → IL -7.53% OOR + fees ~4% = net -3.53%; then flipping to token-sided BA generates ~17% IL+ profit + 3–5% fees = ~17% net — outperforms Spot's 7–10% on same move (source: 2025-11-07_0xyunss_1986784798195806209.md)
- Dynamic fee as strategy condition: enter the retrace Bid-Ask flip only when dynamic fee > base fee (confirms volume spike); also exit when dynamic fees drop (signal the volume event is ending) (source: 2025-11-07_0xyunss_1986784798195806209.md)

---
## Batch 10 (files 56–59)

### Shape Selection
- Mixed Bid-Ask (half Spot + half Bid-Ask): deploy when market is euphoric, volume is peaking, and RSI is 70+. The hybrid "fades the heat" while still generating fees — Spot layer earns at the active top, Bid-Ask layer catches the dump (source: 2025-11-07_naoj_1986595987188847088.md)
- Regime-based shape rule: when market is at ATH/euphoria → deploy Mixed Bid-Ask; when market is fearful/low volume → pivot to Spot on SOL/USDC stable pairs. The shape choice is a regime decision (source: 2025-11-07_naoj_1986595987188847088.md)
- Single-sided SOL Bid-Ask on mid-to-high mcap coin near ATH: select bin step based on expected dump depth; tighter range (fewer bins) for a smaller expected dump (~20%) to maximize fee density (source: 2025-11-07_toooomito_1986818315214328056.md)

### Exit & Profit-Taking
- Bid-Ask exit triggers: (1) volatility cools off, or (2) price stabilizes below entry range for extended period; if price moves far OOR, flip to single-sided token LP to catch fees on recovery and sell tokens higher (source: 2025-11-07_toooomito_1986818315214328056.md)
- Volume-based exit signal: if volume drops and candles flatten (narrow range, low activity) → exit or adjust bins immediately, regardless of fee accumulation (source: 2025-11-07_toooomito_1986818315214328056.md)
- Bid-Ask pure single-sided SOL outcome: receive 100% of deposited SOL + all fees earned from the dump and recovery (no permanent IL if price returns to ATH); ~10% return in 12 hours on a 2.5 SOL position against an ORE token with expected ±20% dump (source: 2025-11-07_toooomito_1986818315214328056.md)

### Entry Criteria
- ATH/overextended run signal = prime time for single-sided SOL Bid-Ask; look for big liquidity rotations as they indicate higher upcoming swap activity (source: 2025-11-07_toooomito_1986818315214328056.md)
- Zen Bid-Ask insight: you control what you sell — single-sided SOL sells your SOL for tokens on the dump; single-sided token sells your tokens for SOL on the pump. The choice is fully directional and intentional (source: 2025-11-08_bengsharksol_1986957749314634137.md)

### Advanced Techniques
- Leveraged SOL/USDC LP via Jupiter Lend: borrow SOL during a dip at low interest, deploy into SOL/USDC DLMM at dip price levels; close position and repay loan when target fee yield or price recovery is hit. Full workflow: Meteora position → remove liquidity → swap to USDC if needed → repay lend (source: 2025-11-07_michaelzogot_1986719965819400388.md)
- Mixed Bid-Ask hybrid structure: half of capital in Spot (for immediate fee capture at current price), half in Bid-Ask (for downside protection and fee capture during dump). This creates a "fade the top" position that earns whether price stays flat, dumps, or chops (source: 2025-11-07_naoj_1986595987188847088.md)





