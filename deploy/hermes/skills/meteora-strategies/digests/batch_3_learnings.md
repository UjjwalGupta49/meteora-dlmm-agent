# Meteora DLMM Strategy Learnings — Batch 3

Synthesized from 59 strategy reference files.

---
## Batch 1 (files 1-5)

### Entry Criteria
- For the Heart Attack Strategy (quick entries on pumping tokens), only enter when: volume is already high (+200k/5min), not too many bundles/snipers, and momentum is clearly in pump phase. (source: 2025-09-06_naoj_1964276229705752623.md)
- For new coins (<12h old), always choose 5% or 10% fee pools — no large LPs competing, so higher fee tiers are achievable and appropriate. (source: 2025-09-04_tendorian9_1963480298836074861.md)
- Coin selection is the foundation — indicators become useless if the coin is fundamentally bad (rugger/bundler). (source: 2025-09-05_tendorian9_1963826122363392035.md)

### Exit & Profit-Taking
- Primary exit trigger: when price breaks Supertrend support, begin looking for exit on the next pump — do NOT exit into weakness. (source: 2025-09-05_tendorian9_1963826122363392035.md)
- RSI(2) exit method: set RSI length to 2, UpperLimit to 90; wait for RSI(2) to spike/close above 90 after Supertrend break, then close. (source: 2025-09-05_tendorian9_1963826122363392035.md)
- MACD exit method: after Supertrend support break, wait for MACD histogram to print its first green bar, then close. (source: 2025-09-05_tendorian9_1963826122363392035.md)
- Bollinger Band exit: after Supertrend break, wait for price to spike/close above the BB Upper Line (2 std devs from 20MA), then exit. (source: 2025-09-05_tendorian9_1963826122363392035.md)
- Best combined signal: RSI(2) above 90 AND BB Upper break both triggering simultaneously — strongest confirmation to close. (source: 2025-09-05_tendorian9_1963826122363392035.md)
- Different exit profiles by entry timing: those entering near highs should exit quickly (fear of rug); those entering after dumps can hold through sideways chop while earning fees. (source: 2025-09-05_tendorian9_1963826122363392035.md)

### Risk & Monitoring
- Do not over-DLMM — if no clear opportunity exists, wait rather than force entries. (source: 2025-09-04_satsmonkes_1963532476992889160.md)
- Avoid selling cascades: in low-cap early coins, even a 1% holder selling can break chart supports and trigger stop-loss cascades — use a safe range width to survive this. (source: 2025-09-05_tendorian9_1963826122363392035.md)

### Regime Recognition
- Good chart for DLMM: strong upward trend with healthy price swings (up & down action) — price keeps pushing higher with volatility. (source: 2025-09-08_lochie_1964925469893210550.md)
- Okay chart: had a run-up but appears topped out, slowly bleeding — still some volatility, suitable only for short plays. (source: 2025-09-08_lochie_1964925469893210550.md)
- Bad chart: downward trending, little fluctuation, flat action in last few hours — avoid locking liquidity here. (source: 2025-09-08_lochie_1964925469893210550.md)

---
## Batch 2 (files 6-10)

### Shape Selection
- For overnight/unmonitored positions: prefer SPOT shape with single-sided SOL entry; Bid-Ask is an alternative if you want better risk/reward and are comfortable with the setup. (source: 2025-09-07_satsmonkes_1964647008284942474.md)
- Single-sided SOL is the coherent risk/reward choice for positions you cannot monitor — limits downside if token dumps while you're away. (source: 2025-09-07_satsmonkes_1964647008284942474.md)

### Entry Criteria
- Overnight pool selection filter: Min Market Cap 5M, Min Base Fee 5%, Max Age 48H — higher base fee (5%) is critical for overnight since arbitrage during the night justifies the position. Tool: Tokleo by KalindroDB. (source: 2025-09-07_satsmonkes_1964647008284942474.md)
- Heart Attack Strategy: a risky follow-up second entry on a pumping token can still secure overall profit even with early exit — scaling in can work if managed carefully. (source: 2025-09-08_naoj_1965051392000999598.md)

### Exit & Profit-Taking
- Predefine specific exit triggers before entering: (a) fixed % price drop (e.g., -15%), (b) sudden volume/liquidity drain, (c) volatility spike making range too risky. (source: 2025-09-08_satsmonkes_1965138473540841898.md)
- Never hold a bad position out of hope — a position down big usually signals further weakness; a manageable -10% can become -40% if not cut. (source: 2025-09-08_satsmonkes_1965138473540841898.md)
- Risk/reward check before holding: if downside is -30% but upside only +10%, cut regardless of bullish feelings — verify the math before holding. (source: 2025-09-08_satsmonkes_1965138473540841898.md)

### Regime Recognition
- Overnight play requires token conviction: the token must be able to hold price through the night without active monitoring — Market Cap 5M+ and <48h old is the minimum bar. (source: 2025-09-07_satsmonkes_1964647008284942474.md)

---
## Batch 3 (files 11-15)

### Shape Selection
- Wide BidAsk setup for the post-pump "second phase": use 100-125 binstep pools with a -95% deep range to absorb the full post-pump volatility decay. (source: 2025-09-11_naoj_1966111498574737709.md)
- Low base fee + tighter bins when volume is solid and organic; high base fee + wider bins when rug risk is elevated — fee selection is a protection mechanism. (source: 2025-09-11_naoj_1966111498574737709.md)
- If you missed the early pump, use a Wide BidAsk setup for the second phase: the range and price variations after the top. (source: 2025-09-09_naoj_1965345278476816628.md)

### Entry Criteria
- Hill Hunter Strategy entry: spot a fresh pool on RocketScan, enter on a peak of volume during the pump, use a 200 binstep / 10% base fee pool setup. (source: 2025-09-12_naoj_1966313854763401562.md)
- Hill Hunter pools to target: look for tokens where pump.fun live streams are active and liquidity is actively flowing — these signal real momentum. (source: 2025-09-12_naoj_1966313854763401562.md)
- Advanced Wide BidAsk Strategy: best applied on daily runners that already broke past ~$4M mcap — needs organic volume, patient hold, and RSI-guided exit. (source: 2025-09-11_naoj_1966111498574737709.md)
- In a boring market with few coins to DLMM, the rare opportunity attracts crowded entries — use one-sided SOL + wide -95% range from the top as damage control. (source: 2025-09-13_satsmonkes_1966707674407674244.md)

### Exit & Profit-Taking
- Hill Hunter exit: when volume starts fading, secure profits and stop hunting — do not stay in hoping for another hill. (source: 2025-09-12_naoj_1966313854763401562.md)
- Hill Hunter ultra-fast execution: first position entered on volume peak, exited 6 minutes later on next volume spike. Second position opened on new ATH, closed 3 minutes later on breakout. (source: 2025-09-12_naoj_1966313854763401562.md)
- Hill Hunter exit trigger: when ATH break fails (attempt fails to hold the breakout) — exit immediately, don't hold the bag. (source: 2025-09-13_naoj_1967014989644132635.md)
- Wide BidAsk: monitor RSI for exit — if you miss the RSI peak exit (e.g., at 3AM), wait for the next bounce and take a later profitable exit. (source: 2025-09-11_naoj_1966111498574737709.md)
- MACD first green histogram exit validated by live case: even after a -70% dump in a wide range position, waited for MACD first green and exited profitably on the bounce. (source: 2025-09-11_tendorian9_1966025186320531873.md)

### Advanced Techniques
- Heart Attack Strategy uses Zap-Out to take profits in the quote token (SOL) directly from the fee-earning position — this is a clean way to realize PnL without fully closing. (source: 2025-09-11_molu_1966094407045886009.md)
- Hill Hunter Strategy has two variants: ultra-fast (enter on volume peak, exit in minutes) and wider (20 bins at 250 binstep / 10% fee for -30% coverage, more patience allowed if volume fades). (source: 2025-09-13_naoj_1967014989644132635.md)

---
## Batch 4 (files 16-20)

### Entry Criteria
- Coin selection discussion (crimexbt): emphasized learning from past rugs like $CHAD — implies systematic screening for rug signals is essential before entering any position. (source: 2025-09-14_crimexbt_1967324086557966839.md)
- Streamer coin opportunity: monitoring pump.fun streamer tokens can yield 2+ SOL gains if entered before the major pump — timing the pool entry before viral momentum is key. (source: 2025-09-14_crimexbt_1967324920981127290.md)

---
## Batch 5 (files 21-25)

### Shape Selection
- For multi-hour plays (4h+) on higher market cap tokens: use full-range Bid-Ask at -50% — the wide range keeps liquidity in bounds while earning fees on each swing; most unused bins provide psychological safety buffer. (source: 2025-09-14_lochie_1967170631302291654.md)
- Single-sided SOL is the preferred entry method for OG DLMMers: even a -50% token drop can leave you break-even or near it, requiring only a small bounce to flip profitable. 50/50 and single-sided token setups have worse RR because performance depends on where you bought the token. (source: 2025-09-15_satsmonkes_1967486548284457369.md)
- For memecoin first-hour volume bursts: use 10% pool + 200 bins + -50% full range + single-sided SOL — earns heavy fees on the dump while surviving volatility, and profits if it bounces back to ATH. (source: 2025-09-15_lochie_1967739173307363795.md)

### Entry Criteria
- For multi-hour DLMMs, filter for: higher market cap (less rug risk), consistent price action (stay in range), consistent volume, and fees stacking on both sides of the swing. (source: 2025-09-14_lochie_1967170631302291654.md)
- Minimum bar for multi-hour set-and-forget: $20M+ market cap — below this threshold rug risk within a 4-hour window is too high. (source: 2025-09-14_lochie_1967170631302291654.md)
- BidAsk + VPVR combo: when LPing a runner, use VPVR (Volume Profile Visible Range) to find price levels with historical support/resistance, then place BidAsk range aligned with those levels — avoids random entries. (source: 2025-09-15_naoj_1967569007499972686.md)
- DLMM as SOL exit tool: use a DLMM position to gradually unload SOL into a pump while simultaneously farming fees — plan re-entry on big dip or continue unloading toward ATH. (source: 2025-09-14_narko_1967084115150405929.md)

### Risk & Monitoring
- Claiming fees during price action: actively claiming fees and converting back to SOL on the way down is a valid intra-position management strategy (not just exit at the end). (source: 2025-09-14_lochie_1967170631302291654.md)
- Going out of range can be acceptable: if position goes OOR due to a second pump, simply walk away with all claimed fees — no forced close needed. (source: 2025-09-14_lochie_1967170631302291654.md)
- 50/50 and single-sided token positions have structurally bad long-term win rates due to impermanent loss exposure depending on entry price relative to market — avoid over thousands of positions. (source: 2025-09-15_satsmonkes_1967486548284457369.md)

---
## Batch 6 (files 26-30)

### Entry Criteria
- The full repeatable strategy framework: (1) coin screening, (2) pool selection, (3) exit strategy — all three must be defined before any entry. Consistent daily repetition compounds gains. (source: 2025-09-15_tendorian9_1967475431361413302.md)
- Avoid tokens that show a setup not fitting your "A+" playbook — e.g., a coin pumping with signs of imminent hard crack should be avoided even if short-term fees are possible. (source: 2025-09-17_crimexbt_1968401391971397662.md)

### Exit & Profit-Taking
- All-four-indicators-fire exit: when Supertrend break + RSI(2) > 90 + MACD first green histogram + BB Upper break all trigger simultaneously, that is the strongest exit signal — extremely high confidence close. (source: 2025-09-16_tendorian9_1967836812736598498.md)
- Core repeatable exit method: open single-sided SOL from the top, earn fees from the dump, wait for a small pump to trigger indicators, then close — simple and compoundable daily. (source: 2025-09-16_tendorian9_1967836812736598498.md)

---
## Batch 7 (files 31-35)

### Shape Selection
- Single-sided SOL + SPOT full range is the simplest effective setup for beginners — particularly on short timeframes with daily plays. (source: 2025-09-18_satsmonkes_1968541153969717680.md)
- When DLMM market is boring/slow, pivot to DAMM (constant product AMM) for low-activity shitcoins as an alternative fee-farming approach. (source: 2025-09-17_tendorian9_1968110991167943068.md)

### Entry Criteria
- Tight-range Heart Attack entry conditions (satsmonkes version): big bullish leg visible on chart, only trade the FIRST retracement (not subsequent ones), volume above 100K per 5 minutes. (source: 2025-09-17_satsmonkes_1968316814561309022.md)
- DAMM provides a different kind of win when DLMM opportunities are scarce — useful for market conditions where no clear DLMM candidates exist. (source: 2025-09-17_tendorian9_1968110991167943068.md)

---
## Batch 8 (files 36-40)

### Shape Selection
- Bin steps 101 (official Meteora): smaller bin steps = tighter concentration of liquidity (better for stable prices), larger bin steps = wider spread (better for volatile tokens). Selection directly impacts fee generation efficiency. (source: 2025-09-19_meteora_1968848967388799107.md)
- For overnight unmonitored holds: use -95% range SOL SPOT from the top — if token dumps -90% overnight, the wide range keeps you from going OOR and lets you recover on the bounce. (source: 2025-09-21_tendorian9_1969569869701267788.md)

### Entry Criteria
- Community calls (e.g., LP Army Discord) are valid entry catalysts for regular -50% single-sided SOL Spot plays — but still follow personal filters for pool selection. (source: 2025-09-19_naoj_1968902587228303569.md)
- Repeatable memecoin strategy: find a coin passing all personal filters, confirm good volume and safe appearance on 5-minute chart, set up a safe range DLMM and earn fees. (source: 2025-09-19_tendorian9_1968916369472373077.md)

### OOR Recovery
- Three rebalancing options when weakness detected: (1) Full close/reopen — ideal for >20% projected drawdowns, zeros out IL, lets you re-enter lower; (2) Partial rebalance — close 40% liquidity, adjust bin step/tiers, reopen rest, keeps skin in game; (3) Add a Layer Cake additional position on top. (source: 2025-09-20_michaelzogot_1969335930268852456.md)

### Risk & Monitoring
- Trading sessions as LP danger zones: rebalance BEFORE low-liquidity windows to avoid slippage and IL spikes. Pattern observed: some tokens pump 00:00-2:00 AM UTC and dump by 8:00-10:00 AM UTC — close on the pump, re-enter after the dump. (source: 2025-09-20_michaelzogot_1969335930268852456.md)
- Chart weakness signals to trigger rebalance action: (a) clean break below a support level that had 3+ touches, (b) Head & Shoulders / double tops / descending triangles forming, (c) price rising but volume fading (divergence). (source: 2025-09-20_michaelzogot_1969335930268852456.md)
- If position is >30% through its range toward the downside boundary, consider it a danger zone and rebalance immediately. (source: 2025-09-20_michaelzogot_1969335930268852456.md)
- Weak support levels = price can pass through rapidly without bounces — if support at the bottom of your range is weak, rebalance at or immediately after the break rather than waiting. (source: 2025-09-20_michaelzogot_1969335930268852456.md)

---
## Batch 9 (files 41-45)

### Entry Criteria
- RocketScan (rocketscan.io) shows newly created pools immediately upon creation — far faster than Meteora's own DLMM/DAMM tab which can lag 5-10 minutes due to API delays. Essential for quick in/out plays. (source: 2025-09-22_l0cc_1969978435629154791.md)
- Volume Hunter Strategy: even trashy/ruggish tokens become viable plays when volume explodes — enter for the volume spike, not for the token fundamentals. (source: 2025-09-23_naoj_1970318987297968359.md)
- Rug signal: if a token's Twitter/X account gets suspended, that is a hard rug indicator — check social account status before opening a second position after the first succeeds. (source: 2025-09-22_tendorian9_1970017611187671314.md)
- Never open a second position overnight on the same token after a successful first exit unless social and fundamentals are confirmed still healthy. (source: 2025-09-22_tendorian9_1970017611187671314.md)

### Exit & Profit-Taking
- For sub-1M market cap tokens (daily shitters): take profit at 5% and never stay in longer than 30 minutes — hard rules that define the system. (source: 2025-09-23_satsmonkes_1970414453918446062.md)
- Beginner TP rule: 5% take profit on single-sided SOL positions for small-cap volatile tokens, time-limited to 30 minutes max. (source: 2025-09-23_satsmonkes_1970414453918446062.md)

### Risk & Monitoring
- Three core psychological traps in DLMM management: Fear (exits too early when OOR), Greed (no predefined TP, always wanting more), Impatience (makes unnecessary moves when nothing is happening). Define rules pre-entry to remove all three. (source: 2025-09-22_satsmonkes_1970239049182175716.md)
- Unnecessary position changes during quiet periods are often the costliest LP mistakes — inaction is frequently the correct choice. (source: 2025-09-22_satsmonkes_1970239049182175716.md)

---
## Batch 10 (files 46-50)

### Entry Criteria
- Influencer wallet buy signal: when an influencer buys from their wallet, the first minutes of the ensuing volume spike produce the fattest fee print — enter immediately on detection of this pattern. (source: 2025-09-25_0xmrbeefman_1971258775068868760.md)

### Exit & Profit-Taking
- DCA-out via DLMM: buy a token low, open a DLMM position above current price, then let the position DCA you out as price rises — close early if position gains 100%+ (strong discipline). (source: 2025-09-24_tendorian9_1970739795405275383.md)
- Single-sided full-range SOL: stick to 5% profit target and exit quickly — dislike lingering in positions. Consistency of execution compounds over time. (source: 2025-09-24_satsmonkes_1970763601469378620.md)

### Advanced Techniques
- DLMM as DCA tool: use a DLMM position above current price to DCA out of holdings with no slippage — simultaneously farms fees while executing the exit at better prices than a market sell. (source: 2025-09-25_narko_1971358867897696686.md)
- DCA-in variant: also possible to use DLMM below current price to DCA into a position at better average price while earning fees during the accumulation. (source: 2025-09-25_narko_1971358867897696686.md)
- Dry DLMM market adaptation: revert to token accumulation + DLMM-as-DCA-exit strategy when no quality DLMM momentum plays are available. (source: 2025-09-24_tendorian9_1970739795405275383.md)

---
## Batch 11 (files 51-55)

### Shape Selection
- SOL/USDC 1 binstep experiment: Meteora's Dynamic Positions Update enabled meaningful 1-bin-step positions (~14% range) on major pairs — ultra-tight concentration trades off low base fee (0.01%) against maximum fee per swap captured. (source: 2025-09-26_gosha_1971679048351854724.md)
- Tight range + high volume breakout (coredotera): aggressive strategy requiring entry on a high-volume breakout from a consolidation — primary requirement is volume, not range width. (source: 2025-09-28_coredotera_1972388165961818304.md)

### Entry Criteria
- Heart Attack setup: look for an extremely aggressive first leg with high volume — if the first leg is violent and volume is massive, that is the ideal entry signal. Heart Attack exiting 14% in just a few minutes is achievable on the right setup. (source: 2025-09-29_satsmonkes_1972765805772415206.md)
- Weekend/slow market entry: tight range + high volume breakout from consolidation is a valid aggressive strategy even in quiet periods. (source: 2025-09-28_coredotera_1972388165961818304.md)

### Exit & Profit-Taking
- Two-indicator convergence exit (confirmed again): RSI(2) closing above 90 + price closing above BB Upper Line simultaneously = close position and take profits, regardless of market speed. (source: 2025-09-27_tendorian9_1971901806298255747.md)
- Always exit on the pump (confirmed): the exit rule must be on a pump, not when price is falling — wait for the bounce/pump even after indicators fire in a downtrend. (source: 2025-09-27_tendorian9_1971901806298255747.md)

---
## Batch 12 (files 56-59)

### Shape Selection
- DAMM v2 + DLMM hybrid: use DAMM v2 at launch (surviving the initial dump) then switch to DLMM for the recovery phase — achieved x4 stack on $2Z using this combo. (source: 2025-10-02_naoj_1973785358166081966.md)
- Fee compounding via Bid-Ask redeployment: when a token is in a sustained pump, instead of swapping earned fees to SOL, redeploy them into a concentrated single-sided Bid-Ask positioned at the +40% range above current price — fees get sold at the next ATH. (source: 2025-10-03_lochie_1974044751356965240.md)
- Spot -20% to +40% range for 50/50 entries: buy token + SOL in equal amounts, set range -20% to +40%, earns fees on dips (token side receives SOL), profits if token continues pumping to ATH. (source: 2025-10-03_lochie_1974044751356965240.md)
- Tight range on high-volume post-peak dump: 20-bin, 0.2% fee pool during a 500k+/min volume dump — fees can outprint impermanent loss even on straight red candles when volume is extreme. (source: 2025-10-03_razzaer_1974046739922362876.md)

### Entry Criteria
- Razzaer retracement entry: wait for 50% pullback from peak before entering tight 20-bin range — avoids the volatile early phase when most LPs get rekt going too narrow too early. Pool selection: highest TVL pool. (source: 2025-10-03_razzaer_1974046739922362876.md)
- Heart Attack pattern consistency: it's almost always the same pattern — first leg extremely aggressive with high volume; find this setup daily and make small compounding plays. (source: 2025-10-03_satsmonkes_1973962491601510521.md)

### Exit & Profit-Taking
- Volume-based exit trigger (razzaer): when fee generation drops from 0.4 SOL to near zero as volume dries up, exit — risk/reward flips when approaching range limits with fading volume. (source: 2025-10-03_razzaer_1974046739922362876.md)
- Active fee compounding exit protocol: every ~30 seconds claim fees, redeploy into Bid-Ask at higher price target, keep some SOL fees as safety net — creates an uphill compounding curve. Resulted in 5 SOL → +1.15 SOL profit (+23%) in a short window. (source: 2025-10-03_lochie_1974044751356965240.md)
- Switching shapes mid-position: if single-sided SOL gets almost no fees because token keeps running (never pulling back into range), close and switch to a 50/50 range or Bid-Ask covering a wider band — adapt when the setup isn't working as expected. (source: 2025-10-03_lochie_1974044751356965240.md)

### OOR Recovery
- Switch pool type mid-trade: at 10B mcap, switch from Spot tight range to Bid-Ask wider range to mitigate risk as the token's price behavior changes. (source: 2025-10-03_razzaer_1974046739922362876.md)

### Risk & Monitoring
- Active monitoring during fee compounding: checking and redeploying every ~30 seconds is required for the fee-compounding strategy — not a set-and-forget approach. High execution cost but high returns. (source: 2025-10-03_lochie_1974044751356965240.md)
- Exit risk: when buying a token for a 50/50 DLMM position, if token dumps below your buy price, the entire position gets rekt — this is the main risk of the Spot with token purchase strategy. (source: 2025-10-03_lochie_1974044751356965240.md)

### Advanced Techniques
- Fee compounding loop: claim fees as token → redeploy token fees into single-sided Bid-Ask at top of expected range → if ATH is hit, those compounded fees get sold at peak price. Simultaneously keep SOL fees as safety net. (source: 2025-10-03_lochie_1974044751356965240.md)
- Fees outprinting IL on straight dumps: possible only when volume is extraordinarily high (500k+ per minute) — 0.2% fee on 20 bins generates enough to overcome IL even during a 60% retracement. (source: 2025-10-03_razzaer_1974046739922362876.md)
