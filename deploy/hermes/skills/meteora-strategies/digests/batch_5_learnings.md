# Strategy Digest — Batch 5

Synthesized learnings from meteora-strategies reference files (files 1–59).

---
## Batch 1 (files 1–5)

### Shape Selection
- Bid-Ask vs Spot trade-off: Bid-Ask has lower IL when token dumps but collects fewer fees than Spot. Characterize as "lower risk, lower reward, higher winrate." Use Spot for runners with high volume where token pumps back into upper range; use Bid-Ask when unsure of direction or expecting downtrends. (source: 2025-11-08_bigeinferial_1987199977618350491.md)
- Bid-Ask structure: liquidity is least concentrated near current price and most concentrated at the target price (the DCA destination). This means you deploy little capital at entry and ramp up capital toward your desired fill zone. (source: 2025-11-13_crypto_noob17_1989402751592534326.md)
- Bid-Ask is not appropriate when: market is in a pure downtrend with no recovery signals, liquidity is low, token is a stable pair, volatility/volume is low, or you intend a very long-term hold without monitoring. (source: 2025-11-10_jaypee_sol_1987773963619999966.md)

### Shape Selection — Token Lifecycle Progression
- Einfy's progression by token age: (1) New token + high volume → wide-range Spot or quickplay; (2) Vol down, TVL up, fees dropping → mix Spot + Bid-Ask, ratio by vol/TVL; (3) After 24h if still interesting → pure Bid-Ask; (4) Strong mature token → Bid-Ask multiday, close on rebounds, repeat if fees still good. (source: 2025-11-08_bigeinferial_1987199977618350491.md)

### Exit & Profit-Taking
- Target +5% to +10% PnL as a practical profit-taking threshold for Bid-Ask. Best close moment = first pump after the dump (bought cheaper via bid, earned fees, position gains value on rebound). Don't be greedy holding for larger moves. (source: 2025-11-11_swannynft_1988251241588166967.md)
- Close Bid-Ask on a 15% bounce even after a 60% dump — fees + DCA-in effect means you can book a win even in adverse conditions; don't wait for a full recovery to original entry. (source: 2025-11-08_bigeinferial_1987199977618350491.md)

### Entry Criteria
- For Bid-Ask (Bid/buy side): enter near ATH when a coin has pumped hard and you sense it's near a local top with volume starting to flip. You're betting on a retrace, not a continuation. (source: 2025-11-11_swannynft_1988251241588166967.md)
- Charanko404 mid-flex entry criteria: hourly volume above 150K on DEX, 24h fees above 4%, minimum TVL 25K+, good market sentiment, and you want to bid the asset. (source: 2025-11-13_charanko404_1989350461489729952.md)
- Nenyuhaifen coin selection from GMGN: age >4 hours (or huge volume), market cap 25–300M = medium risk / 300M+ = low risk / <1M = very high risk, volume >1–2M per hour or >100K per minute, Smart/KOL holders > 0. (source: 2025-11-12_nenyuhaifen_1988713468049129947.md)

### Risk & Monitoring
- Portfolio construction: ~80% in wide-range Bid-Ask across 8–10 tokens (multiday), remainder for runners and quickplay. Wide range tolerates low screentime. (source: 2025-11-08_bigeinferial_1987199977618350491.md)
- Use wide range (up to 1400 bins, covering -80% to -90% drop) on lower-quality or uncertain tokens to prevent catastrophic IL in case of a rug or deep dump. (source: 2025-11-11_swannynft_1988251241588166967.md)
- Main risk of Bid-Ask: token dumps and never recovers → IL exceeds fees. Prevention: use wider range. Main failure tokens are new or low-quality with no natural buyer base. (source: 2025-11-11_swannynft_1988251241588166967.md)
- Bid-Ask position if price never enters range: you lose nothing (same as holding the deposit token) and collect small fees from any partial range activity. Zero directional loss if OOR throughout. (source: 2025-11-10_jaypee_sol_1987773963619999966.md)

### Advanced Techniques
- Bid-Ask as DCA instrument: Bid side = gradual DCA into a token on the way down. Ask side = gradual DCA out of a token on the way up. Collect fees in both directions as a bonus on top of the DCA execution. (source: 2025-11-10_jaypee_sol_1987773963619999966.md)
- Enter Bid-Ask on a new token launch 10–30 minutes after launch when volume peaks; for well-known project launches backed by large capital, even -50% range can yield 55% ROI in 25 minutes due to extreme short-term volume. (source: 2025-11-12_nenyuhaifen_1988713468049129947.md)

---
## Batch 2 (files 6–10)

### Shape Selection
- "Layer Cake" strategy: stagger multiple one-sided SOL Bid-Ask positions at different price levels on the same pair. Each layer captures fees at a different price tier and limits downside by distributing capital across levels rather than concentrating at one. (source: 2025-11-11_michaelzogot_1988194901285068999.md)

### Exit & Profit-Taking
- BAP (Bid-Ask Position) strategy: close positions when fees outweigh IL after the first bounce — a net-positive PnL signal; don't wait for a second bounce which may not come. (source: 2025-11-11_jinonsol_1988307031808520423.md)
- Charanko404 mid-flex exit: after first rebound from support, if net PnL is positive (fees > IL) and no expectation of further upside → close and take profit. If expecting continued upside (net flow +$50K–$150K/hr, unique holder count increasing) → withdraw current position and open a new token-sided Ask position using accumulated tokens + fees to capture the upswing. (source: 2025-11-13_charanko404_1989350461489729952.md)

### Entry Criteria
- Rasih "Adaptable Reshape Bid-Ask": dynamically reshape position (adjust bin range) as market moves, rather than locking into a fixed range and waiting passively. This approach is designed for active managers willing to monitor and re-enter. (source: 2025-11-11_esseklerledans_1988267304707149913.md)

### Risk & Monitoring
- Charanko mid-flex conditions: strategy only works in favorable market (high to mid consistent volume), token spending enough time in consolidation, or showing high volatility within your bid-ask range. Not suitable in low-volume or bearish conditions. (source: 2025-11-13_charanko404_1989350461489729952.md)

### Advanced Techniques
- Bid-Ask-Flip (narko): (1) Place SOL-only Bid position below current price using EMA + stoch RSI for entry timing; (2) When price bounces above the key level (EMA cross confirmation), withdraw the Bid position even at a small loss; (3) Immediately flip to an Ask position to capture the upswing. If price never dumps to range, keep the small fee income and no directional loss. Max 3 positions simultaneously because this strategy requires active rebalancing as market shifts. (source: 2025-11-12_narko_1989004392285024697.md)
- Bid-Ask-Flip indicators for high-mcap alts: Fast + Slow EMAs (crossover signal), Stochastic RSI, manually drawn liquidity gaps, key S/R levels. Use these only on major alts or high-mcap tokens — not on memecoins where TA is less reliable. (source: 2025-11-12_narko_1989004392285024697.md)

---
## Batch 3 (files 11–15)

### Shape Selection
- Bid-Ask "Mid-Flex" (Charanko): begins as a SOL-only Bid position from current price down to support. After dip + rebound, either close for profit or pivot to a token-sided Ask position. This two-phase approach lets you capture both the fee income on the way down and the price appreciation on the way back up. (source: 2025-11-13_charanko404_1989350461489729952.md)
- Bid-Ask mechanics: at current price bin holds smallest amount (e.g., 1.8182 USDC), at target price bin holds largest amount (e.g., 18.18 USDC) out of 100 USDC total. The ramp concentrates buying power where you want to fill most. (source: 2025-11-13_charanko404_1989350461489729952.md)

### Entry Criteria
- Saz entry conditions for Bid-Ask: high-MC coins for multi-day play; new tokens with high volume when you want to limit IL exposure; when you sense a local top and potential retrace; for overnight/wide-range positions. (source: 2025-11-13_crypto_noob17_1989402751592534326.md)
- Fedya range selection guidance: start with 80–90% range while learning. Entry near ATH is ideal because every bounce within range earns fees; the closer to ATH at entry, the more rebounds are possible. Narrowing range comes with experience. (source: 2025-11-12_nenyuhaifen_1988713468049129947.md)
- Fedya real-life result: entered near ATH with -77% range, position was asleep/unmonitored, exited with +35% PnL ($51 gain). Multiple rebounds within wide range compounded fee income. (source: 2025-11-12_nenyuhaifen_1988713468049129947.md)

### Risk & Monitoring
- Narko risk rule: if setup doesn't play out, cut it early OR hold spot depending on your thesis for the token. Don't "marry the play." If Bid fills but price keeps dumping → don't hold a deteriorating position; exit and move on. There's always another opportunity. (source: 2025-11-12_narko_1989004392285024697.md)
- Narko position limit: max 3 simultaneous positions with the Bid-Ask-Flip strategy due to active rebalancing demands. More positions than this creates monitoring overload. (source: 2025-11-12_narko_1989004392285024697.md)
- Charanko threshold to hold vs. close: if price hits last bin and fees don't outweigh IL, escalate to Bid-Ask-Flip or retrace Bid-Ask rather than waiting passively. (source: 2025-11-13_charanko404_1989350461489729952.md)

---
## Batch 4 (files 16–20)

### Shape Selection
- Spot "Bottom Spot" strategy: open single-sided SOL Spot AFTER a major dump with small retrace. Use default range (~-49% with 100 bin step, or -42% with 80 bin step). Risk/reward rated 6/9 — riskier than Bid-Ask but outperforms IL when volume is high. 2% base fee or above is the threshold to make Spot worth deploying. (source: 2025-11-15_0xyunss_1990026171887841762.md)
- Spot for stable/correlated pairs: Spot works well on pairs with correlated price action (e.g., MET/SOL) where both tokens move in the same direction. Uniform distribution earns steady fees without IL accumulation. (source: 2025-11-17_jaypee_sol_1990670889621331988.md)
- Spot when to use: predictable price within a known range (e.g., SOL between 150–165), happy holding either deposited token regardless of direction, multi-day position on balanced-volatility tokens, correlated token pairs, beginner LP, early token stage with wide range. (source: 2025-11-17_jaypee_sol_1990670889621331988.md)
- Spot when NOT to use: extreme volatility, retracing token pairs, very low volume pools, expectation of a major price trigger event. (source: 2025-11-17_jaypee_sol_1990670889621331988.md)
- Spot (Dapreacher): "Stable Range Printer" — ±5–10% around current price on SOL-USDC, generates 0.05–0.2% daily fees from micro-swaps. Low volatility is an advantage for this tight-range Spot setup. (source: 2025-11-15_dapreacher80_1990025337124561121.md)
- Spot "Blue Chip Accumulator" (Dapreacher): Spot + single-sided 100% USDC, ±15% range, on JUP/jitoSOL — sideways = pure fee farming, dips = controlled DCA into quality token. For long-term believers wanting yield without active trading. (source: 2025-11-15_dapreacher80_1990025337124561121.md)
- Multi-layer Spot + Curve + Bid-Ask: use Spot in tight range as the daily fee generator, Curve wider for momentum coverage, Bid-Ask at far edges as volatility catcher. Spot is the "foundation layer." (source: 2025-11-15_dapreacher80_1990025337124561121.md)
- Two-sided Mixed Bid-Ask (NAOJ): load both tokens for double exposure — when it works, prints +50–60% or more in a single session. This is the aggressive variant and appropriate only for strong market conditions. (source: 2025-11-16_naoj_1989953182102089821.md)
- NAOJ SOL/USDC bear market approach: in slow bleeds, use RSI 4H extreme lows as DCA trigger, allocate only 5% of portfolio per dip entry, stay liquid. Not chasing bottoms — buying fear selectively. (source: 2025-11-18_naoj_1990581045998334247.md)

### Exit & Profit-Taking
- Bottom Spot exit signals: use RSI, MACD, Bollinger Bands. Exit when RSI above 90 + MACD crossover + price breaks upper BB. Don't be greedy with Spot — IL is higher than Bid-Ask. Can also exit in the middle of range if volume has been strong and fees are sufficient. (source: 2025-11-15_0xyunss_1990026171887841762.md)
- Pool selection for Spot: choose the pool with the most TVL — more TVL = more large swaps routed to your pool = more fees per LP. (source: 2025-11-15_0xyunss_1990026171887841762.md)

### OOR Recovery
- Spot OOR recovery (0xyunss): playing on support means low chance of breaking lower bound. If it happens: don't panic. IL can be ~-28% without fees at 100 bin step. Either wait for price to return or open a new position with accumulated fees. Check community sentiment and on-chain activity first. With high volume, fees (~10% in 30–60 min) can offset most of the IL. (source: 2025-11-15_0xyunss_1990026171887841762.md)

### Entry Criteria
- EricHan (One-Sided Bid-Ask) pre-entry: check bubbles map on Axiom — concentrated whale holdings are a disqualifying flag. If top holders are unhealthy, skip the token. (source: 2025-11-13_erichan37rsu_1989325402989531157.md)
- EricHan OOR recovery: when price keeps dumping and exits lower bound, open a new position from the new price down to roughly +100% upside, wait for one bounce, then exit quickly. (source: 2025-11-13_erichan37rsu_1989325402989531157.md)

### Risk & Monitoring
- Dapreacher Spot pro tip: rebalance only when price exits ~70% of your range — not on every move. Use 50–100 bin step for cleaner uniform rectangle. (source: 2025-11-15_dapreacher80_1990025337124561121.md)

---
## Batch 5 (files 21–25)

### Shape Selection
- Spot for new high-volume tokens (Einfy): use -80% to -95% wide range. Set phone price alerts at key levels. Close based on indicator signals. Avoid chasing if new high is made on lower volume. (source: 2025-11-19_bigeinferial_1991494961645400438.md)
- Spot "heart-attack strategy" (Einfy): tight-range Spot only when volume is extremely strong and you can stay at screen. High fee capture, high IL risk if price exits. (source: 2025-11-19_bigeinferial_1991494961645400438.md)
- Spot for old solid pumping tokens (Einfy): 40–50% range depending on market cap, hold 0–3 hours. If volume/fee rate weakens, close. If new high is made on lower volume, don't chase — use Bid-Ask instead. (source: 2025-11-19_bigeinferial_1991494961645400438.md)
- Spot + Bid-Ask combo for downtrend tokens (Einfy): token must have been >1M mcap ATH (existing community, lower rug risk). When below 1M mcap, open wide Spot + Bid-Ask combo — 20–50% in Spot, rest in Bid-Ask. Bottom must be well below $100K. Run for hours or days. Close when token clearly pumps OR when volume/fee rate drops. (source: 2025-11-19_bigeinferial_1991494961645400438.md)
- Spot one-sided for low-MCAP (Alpacaa): go one-sided on low-MCAP volatile tokens — too much volatility for two-sided. Goal = catch dump and print fees. If OOR, close and accept IL. (source: 2025-11-19_alpacaa_11_1991531572806439164.md)
- Spot two-sided for mid/high MCAP (Alpacaa): mid and high MCAP move slower, more stable, print steady fees 24/7. Can leave unmonitored for days. Prefer 100-bin step pools. (source: 2025-11-19_alpacaa_11_1991531572806439164.md)
- Spot one-sided SOL (yondu): set downside range -40% to -50%, deploy when token near ATH with expected downtrend. Higher fees than Bid-Ask if you nail the entry but also higher IL risk. (source: 2025-11-18_yondu_sol_1991081554387574814.md)
- Spot two-sided (yondu): 100-bin default range gives -28.7% down and +40.26% up. Funds spread evenly, lower IL risk but reduced capital efficiency vs. tighter setups. (source: 2025-11-18_yondu_sol_1991081554387574814.md)

### Entry Criteria
- The Kancil Spot filtering: Dexscreener filters — buys >100, sells <50; holders >2000; no wallet >5% on Bubblemaps; optional price already reached >$1M. Meteora pool: TVL >$10K, 24h fee/TVL >10%. Entry range extends to Fib 0.786. With 100 bin step, set entry at -49.67% above Fib 0.786, wait for 1H candle close inside range. (source: 2025-11-19_the_kancil__1991528271889223865.md)
- The Kancil TP/SL: TP when price hits upper range/entry level, or after gain >10%. SL if 1H candle closes below Fib 0.786 and the next candle closes below that low. (source: 2025-11-19_the_kancil__1991528271889223865.md)
- Alpacaa entry trigger: check Dexscreener 1h trending + 5m volume. If token is pumping volume with an open pool, enter immediately. Prefer 100-bin step pools for smoother play. (source: 2025-11-19_alpacaa_11_1991531572806439164.md)

### Risk & Monitoring
- The Kancil position sizing: 30–50% of portfolio per position. Decrease allocation by 10% for each filtering criterion that fails. Reported 80.8% winrate, 22% average monthly profit. (source: 2025-11-19_the_kancil__1991528271889223865.md)
- Spot NOT suitable for: low-volume tokens (easily goes OOR), small-cap one-time-hype tokens, PvP token situations (two same-name launches). (source: 2025-11-18_yondu_sol_1991081554387574814.md)

---
## Batch 6 (files 31–35)

### Shape Selection
- Spot "SAC" (Spot and Chill, Toooomito): target tokens $1M–$10M mcap trading sideways in a channel, 50% Token + 50% SOL/USDC two-sided position. Enter near the bottom of the channel. Hold 4 hours minimum to 2 days maximum. Use 100–250 bins for sub-$10M tokens — good distribution without OOR risk. Exit at top of channel or on bullish breakout. (source: 2025-11-19_toooomito_1991560740906430501.md)
- Spot "Spot Trifecta" (Void): Three tiered approaches by intensity: (1) Hyperfocused Degen — 10–20% range, >500K vol/5 min, hold 1–3 minutes, maximize capital per bin; achieved 28% in <1 min with 5% base fee. (2) 1–2 Wave Enjoyer — range at latest support level, min 100K vol/5 min, hold 10–20 min, good narrative. (3) NPC Default Range — 70 bin default range, volume spike or ATH, min 50K vol/5 min, good narrative, hold 30 min–6 hr. Always single-sided SOL. (source: 2025-11-19_voidgoesbrr_1991440087113167343.md)
- Spot post-OOR rescue (bukanpamanmu): when a Bid-Ask goes OOR to token side and you now hold 100% token, close old position, check volume ($500K+/24h is good, verify TVL:volume ratio on Meteora for fee yield), check 30m Heikin Ashi + BB + RSI(2, 90, 30) + MACD histogram for oversold signals, then open a token-sided Spot position to capture the recovery and earn fees on the way up. (source: 2025-11-20_bukanpamanmu_1992049151912321530.md)
- Spot "Breakout Play" (Sinagster): identify trend structure (HH/HL for uptrend, LH/LL for downtrend), draw trendline with at least 3 touches, wait for strong candle close outside trendline with high volume, confirm with MACD + Bollinger Bands. Use 30-minute timeframe. (source: 2025-11-20_sinag_crypto_1991842196866351408.md)

### OOR Recovery
- bukanpamanmu OOR recovery decision tree: (1) check volume — if $500K+/24h with high TVL:vol ratio, good to reopen; (2) check 30m chart for oversold (BB lower band touch, RSI < 30, MACD histogram shorter negative bars); (3) open token-sided Spot (not Bid-Ask) — use Spot because it provides even liquidity for recovery and sells token for SOL as price recovers; (4) exit when fees cover old IL loss, or when position goes OOR to SOL side (best case), or on overbought chart signals. Claim fees when >$2 collected, swap token portion to stable to lock profit, keep SOL portion for upside. (source: 2025-11-20_bukanpamanmu_1992049151912321530.md)

### Entry Criteria
- SAC entry check (Toooomito): look for tokens with clearly defined horizontal channel (sideways price action); enter as close to channel bottom as possible since using 50/50 two-sided position (minimizes starting IL). When fees start slowing down, reassess and exit. (source: 2025-11-19_toooomito_1991560740906430501.md)

### Risk & Monitoring
- Spot "SAC" mindset: position does not need 24/7 monitoring during sideways markets. Only reassess if: volume slows, fee rate drops, or price breaks channel. Patience > activity in sideways regime. (source: 2025-11-19_toooomito_1991560740906430501.md)

### Regime Recognition
- Spot optimal regime: sideways price action (channel-bound), consistent volume, token not at risk of rug/one-time hype. Spot underperforms Bid-Ask in directional markets (either up or down trend). (source: 2025-11-19_toooomito_1991560740906430501.md)
- Dynamic fees on Meteora as IL defense: when market is volatile, Meteora auto-increases fees charged to swappers. These surge fees are designed to offset the IL you suffer during extreme price moves. This is built-in protection, not a guarantee — fees may not always fully offset IL on sharp moves. (source: 2025-11-20_sinag_crypto_1991842196866351408.md)

---
## Batch 7 (files 36–40)

### Shape Selection
- Curve vs Spot vs Bid-Ask comparison (MichaelZogot): Spot = uniform, best when price moves sideways, earn across full range. Bid-Ask = liquidity piled at edges, best for DCA or catching big swings, earns less when price stays near entry. Curve = concentrated in middle, high efficiency if price stays central, earns less at edges. Choose Spot for "more stable" pairs (SOL/USDC, blue chip). Choose Bid-Ask when uncertain. (source: 2025-11-21_michaelzogot_1992258155795857471.md)
- MichaelZogot Spot IL defense — the 50% rule: IL accelerates dramatically once price moves past the halfway point of your LP range. Align the 50% mark with a strong visible support level on the chart. If that support holds, you prevent the position from spiraling into major IL. (source: 2025-11-21_michaelzogot_1992258155795857471.md)
- MichaelZogot bin count recommendation: use 138 bins instead of default 69. Wider range = price must move further to knock you out = more IL protection + active fee collection while staying in range. (source: 2025-11-21_michaelzogot_1992258155795857471.md)
- Spot for IDO/TGE launches (MichaelZogot): after initial launch volatility stabilizes and token moves sideways, open Spot to farm the horizontal chop. Volume is massive but range is contained. Spot captures fees across the entire horizontal move without betting on a direction. (source: 2025-11-21_michaelzogot_1992258155795857471.md)
- Spot for utility tokens (Razzaer): utility tokens ($1–10M mcap, real use cases like DeFi/RWA/AI infra) range for days/weeks — not hours like memes. Less LP competition in mid-mcap = bigger fee share. Range: -40% to -80% depending on volatility, 0.2–5% base fee, often single-sided USDC. Exit when volume dies or fee rate drops below target. (source: 2025-11-21_razzaer_1992262826015248427.md)
- Spot for sideways post-ATH (Fedya): open 50/50 Spot on coins that dumped from ATH and are now ranging. Target: survived 4–6+ hours with MC >300K, smart/KOL holders present, not just a meme clone, analyzed lore for community backing. Hold for 2–3 pump/dump cycles within range, then exit as volumes fade. (source: 2025-11-21_nenyuhaifen_1992220266039320961.md)
- Cetcapital directional bias via one-sided Spot: bullish → USDC-only, DCA into token on dips; bearish → SOL-only, DCA out on pumps; sideways → mixed 50/50 for maximum fee capture. Adjust range width to your expected move size ± small buffer. (source: 2025-11-21_cetcapital_1992272061709107210.md)

### Entry Criteria
- MichaelZogot token checklist for Spot: market cap ≥$10M (avoid <$3M unless using Layer Cake); token age enough for reliable chart patterns; 24h liquidity-to-volume ratio ≥1:2, sweet spot 1:4; volume healthy (low volume = low fees + hard exits). (source: 2025-11-21_michaelzogot_1992258155795857471.md)
- Fedya Spot coin volume threshold: >100K per minute on DEX. Apply to both new and established coins, as long as price frequently oscillates within a narrow range. (source: 2025-11-21_nenyuhaifen_1992220266039320961.md)

### Risk & Monitoring
- Cetcapital range design rule: set range ± a small buffer beyond expected move. Example: if expecting +5% move, set range to +6% / -5%. Use chart support/resistance to determine realistic range bounds, not arbitrary percentages. (source: 2025-11-21_cetcapital_1992272061709107210.md)
- MichaelZogot Spot one-sided mechanics: USDC one-sided = setting a buy wall (DCA in). SOL one-sided = setting a sell wall (DCA out). You earn fees only when price moves in the direction of your range. IL starts accumulating from the ~50% mark of your range, not from the entry point. (source: 2025-11-21_michaelzogot_1992258155795857471.md)
- Razzaer Spot exit conditions: exit if volume dies or fee rate drops below target. Start small to test performance, then size up. Bid-Ask may be more appropriate if directional move is expected instead of sideways range. (source: 2025-11-21_razzaer_1992262826015248427.md)

---
## Batch 9 (files 41–45)

### Shape Selection
- Spot is the fastest fee machine in wild-volume conditions — Spot distributes evenly so every swap across the range earns fees, whereas Bid-Ask earns less near entry. Prefer Spot when you expect the price to stay active across the full range rather than trend directionally. (source: 2025-11-22_biginthe4teen_1992683263975149620.md)
- Mikelmarcus avoids Curve because liquidity over-concentrates in the first 1–5 bins, making it extremely easy to go OOR on any small move. Prefers "Tight Spot" instead: 10–15% range around current price, same fee capture efficiency without Curve's rapid OOR problem. (source: 2025-11-23_mikelmarcusqtt_1992985251908321348.md)

### Entry Criteria
- Charanko Spot mid-to-high mcap setup: 20 bins, 0.2% base fee, 24h DEX volume >700K. Use RSI 14 + SMC (Smart Money Concepts) + volume indicator. Enter with one-sided SOL when RSI is ~60 (slightly overbought) — this is a reversion entry expecting token to come back to SOL after a minor pump. Close when RSI returns to 60 and price hits Fair Value Gap (FVG). SL: if price breaks far below support, close to prevent deeper IL. (source: 2025-11-22_charanko404_1992661460795949082.md)
- Saz 5-minute Spot setup ("Heart Attack" style): tight 10–20 bins, 5% base fee, volume >100K per 5 minutes required. Enter right at current price. Close at +5–10% or when token hits new ATH. Accept IL if OOR: if price doesn't recover within a short window, close and take the IL rather than waiting indefinitely. (source: 2025-11-22_crypto_noob17_1992671974603272607.md)
- EricHan Spot pre-entry check: review 1-hour volume inflow/outflow before opening position. Positive net inflow (more buys than sells) = green light. Worked example: MET-SOL pair, 20 bins, range -7% to +9%, earned $90 in fees in 1 day. (source: 2025-11-22_erichan37rsu_1992606653624242482.md)

### Exit & Profit-Taking
- Charanko Spot close logic: close when RSI returns to ~60 and price is at a Fair Value Gap. Profit = fees earned while in range minus any accumulated IL from the entry move. This is a mean-reversion trade, not a trend trade — don't hold through full pump cycles. (source: 2025-11-22_charanko404_1992661460795949082.md)
- Saz Spot exit rule: +5–10% PnL target or new ATH close. Conversely, if OOR and no recovery signal, cut the position quickly. Time in range = profit; time out of range = loss. (source: 2025-11-22_crypto_noob17_1992671974603272607.md)

### Risk & Monitoring
- Charanko Spot SL rule: if price breaks far below support after entry, close immediately to prevent deep IL compounding. The trade premise is that RSI will mean-revert — if support breaks, the premise is invalidated and holding further multiplies losses. (source: 2025-11-22_charanko404_1992661460795949082.md)
- Saz "Heart Attack" risk acknowledgment: this setup can print massive fees on volatile tokens but also results in instant large IL if price dumps immediately after entry. Appropriate only when volume and chart signals strongly support a bounce or continuation. (source: 2025-11-22_crypto_noob17_1992671974603272607.md)

---
## Batch 10 (files 46–50)

### Shape Selection
- Curve as "Heart Attack" basis (Lemieux): Curve concentrates liquidity around the active price bin, so a small number of bins hold the majority of capital. This concentration means extremely high fee capture per dollar when price stays near center — but rapid IL if price exits. Curve is the natural shape for the "heart attack" (tight, high-fee, active-monitoring) strategy. (source: 2025-11-24_lemieux_1993432909966090667.md)
- Curve as "AFK / vacation" strategy (Toooomito): for stable pairs like USDC/USDT, mSOL/SOL — open Curve in a small-bin-step pool, deposit equal amounts both-sided, collect fees passively. Price will not move far from peg, so IL is minimal and the position rarely goes OOR. Reduces monitoring burden versus volatile pairs. (source: 2025-11-26_toooomito_1994062840794161529.md)
- Curve for intraday chop (Dapreacher): underrated fee machine in sideways/choppy markets. When price bounces repeatedly within a narrow range, Curve captures fees on every crossing near the center bins. Outperforms Spot and Bid-Ask in tight choppy conditions. (source: 2025-11-25_dapreacher80_1993624448893907079.md)

### Entry Criteria
- SolJourneyBR Curve "degen curve" approach: 27 positions over November, 89% success rate, all capped at 5 SOL each. Entry is aggressive — open on any high-volume token showing momentum. The high success rate suggests the 5 SOL cap per position is key to survivability (losses on failed positions don't wipe the portfolio). (source: 2025-11-24_soljourneybr_1993397418923377095.md)

### Risk & Monitoring
- Toooomito Curve stable-pair risk profile: for USDC/USDT and similar pegged pairs, IL is near-zero because price doesn't diverge. This makes Curve the single lowest-risk active yield strategy available — fee rate is lower than volatile pair Spot, but the risk-adjusted return is extremely high. (source: 2025-11-26_toooomito_1994062840794161529.md)
- Ragpull meta via DLMM (0xMrBeefman): reference article suggests DLMM positions can print on ragpull tokens if positioned correctly — likely refers to using one-sided Bid-Ask to collect fees from the dump volume before the rug completes. High risk, high reward, requires fast execution and exit. (source: 2025-11-27_0xmrbeefman_1993951744057868360.md)

---
## Batch 11 (files 51–55)

### Shape Selection
- Curve shape mechanics — cetcapital summary: bell curve stacks most liquidity at current price. Best use cases are stable pairs (USDC/USDT) and correlated assets (SOL/JupSOL). Curve earns highest fees per $ when price stays near center but exits range faster than Spot or Bid-Ask on directional moves. TL;DR framework: Curve = pegged assets, Spot = volatile assets, Bid-Ask = DCA strategy. (source: 2025-11-27_cetcapital_1994344391968763984.md)
- 80/20 Hybrid strategy (MichaelZogot): deploy 80% of capital in Bid-Ask (for DCA protection and edge coverage) and 20% in Curve (for maximum fee capture around current price). Curve in the hybrid captured ~2x fees compared to Spot in a range-bound test. This combination maintains downside protection (Bid-Ask's edge liquidity) while boosting fee income (Curve's center concentration). (source: 2025-11-27_michaelzogot_1994385949535445412.md)
- One-sided Curve as degen sniper rifle (MichaelZogot): concentrates all liquidity at exactly one price point. If right, earns massive fees immediately. If wrong (price dumps), conversion to other token is instant and total — zero graduated protection. Only for traders with high conviction and fast exit discipline. (source: 2025-11-27_michaelzogot_1994385949535445412.md)
- Two-sided Curve for stablecoins (SwannyNFT): two-sided = set and earn with minimal IL for pegged pairs. Position rarely exits range so fees compound passively. Low excitement, high risk-adjusted return. (source: 2025-11-27_swannynft_1994461210067062845.md)
- "Heart Attack" Curve (SwannyNFT): tight one-sided Curve for extreme short-term returns on high-volume token. Either earns insane fees in 5–10 minutes or gets rekted immediately if price reverses. Only deploy when token shows strong directional momentum and volume. (source: 2025-11-27_swannynft_1994461210067062845.md)

### Advanced Techniques
- MichaelZogot 80/20 Hybrid zone breakdown: Bid-Ask "Zones 2&3" cover the lower price range (downside protection and DCA in) while Curve "Zone 1" covers the center (current-price fee capture). This zoning makes the hybrid functionally a three-zone liquidity ladder within two position types. (source: 2025-11-27_michaelzogot_1994385949535445412.md)
- Cetcapital dynamic fee as volatility hedge: Meteora increases fees to swappers when volatility spikes. This surge-fee mechanism partially compensates for IL during rapid moves. Net effect: Curve's narrow range is less catastrophic than it appears because fee income accelerates exactly when price is most active. However, this protection is strongest for moderate volatility; extreme gap-downs bypass the hedge entirely. (source: 2025-11-27_cetcapital_1994344391968763984.md)

### Risk & Monitoring
- Cetcapital Curve exit trap: if price exits a narrow Curve range quickly, withdrawing is difficult during high-volatility spikes (liquidity constraints, slippage). Pre-plan exit mechanics before opening — know your exit price level and set alerts rather than reacting to OOR. (source: 2025-11-27_cetcapital_1994344391968763984.md)

---
## Batch 12 (files 56–59)

### Shape Selection
- Curve for correlated asset pairs yields steady passive income: example wBTC/SOL via Curve earning 0.15% daily = ~54.75% APR. Best suited when two assets move together directionally so the relative price stays range-bound even during a broad market rally or sell-off. (source: 2025-11-28_0xyunss_1994580374073348167.md)
- Curve degen play requirements (0xyunss): only enter Curve on volatile tokens if chart is "up only," volume ≥500K–2M per 5 minutes, and price-action confirms continuation. Even then, pair with Bid-Ask in 80:20 or 90:10 ratio (Bid-Ask dominant) to cover the upper tail of the Curve position and limit exposure to sudden reversal. (source: 2025-11-28_0xyunss_1994580374073348167.md)
- Einfy Curve for stablecoins: USDC/USDT oscillates <1% from peg — use Spot + Curve combo to fix uneven distribution. Curve alone over-concentrates; adding Spot flattens distribution to cover the full oscillation range. (source: 2025-11-28_bigeinferial_1994698303393730597.md)
- Einfy Curve for LST pairs: LST pairs like jupSOL/SOL gradually increase in value over time (staking rewards). Allocate more liquidity to the LST side when setting up Curve to account for the directional drift and collect more fees on the LST-appreciating side. (source: 2025-11-28_bigeinferial_1994698303393730597.md)
- Einfy Curve as beginner learning tool: open on USDC/USDT or other near-zero-IL pairs to learn DLMM mechanics (range setup, fee monitoring, OOR behavior) without risking meaningful IL. Curve on stables = free tuition. (source: 2025-11-28_bigeinferial_1994698303393730597.md)
- Jaypee Curve summary: pyramid-like concentration at current price. Use when: stable or correlated pairs, no need for constant monitoring, stable market conditions, low volatility. Avoid when: high volatility tokens, new launches, unpredictable price movement. (source: 2025-11-28_jaypee_sol_1994679796937408617.md)
- Voidgoesbrr "Degenerate Curve" — two use cases: (1) Up-only chart scenario: after Bid-Ask + Spot both under-collect, open one-sided SOL Curve — concentrates liquidity so even a small dump hits the bin with max liquidity and converts to token; (2) "One Wave Flipped" — at a momentum peak with ≥2M vol/5min, compound fees from existing Bid-Ask position by opening a Curve that captures the top of the move. Highest risk/reward of all three shapes — can get rekted in 2 minutes if price dumps immediately. (source: 2025-11-28_voidgoesbrr_1994704614252507253.md)

### Entry Criteria
- Jaypee Curve recommended token pairs: USDC/USDT, jitoSOL/SOL, JUP/SOL. Example entry: 2 SOL total in JUP/SOL two-sided position, no major news expected (Litter Box burn + unstaking announcement already public), comfortable holding either asset if position goes unbalanced. (source: 2025-11-28_jaypee_sol_1994679796937408617.md)
- Voidgoesbrr Curve timing: "One Wave Flipped" entry requires ≥2M vol/5min as confirmation of peak momentum. Do not open without this threshold — below it, Curve concentrates liquidity into a thinly-traded zone and earns minimal fees. (source: 2025-11-28_voidgoesbrr_1994704614252507253.md)

### Risk & Monitoring
- Voidgoesbrr Curve risk disclosure: highest risk/reward shape. One-sided SOL Curve can be fully converted to token in 2 minutes if price dumps right after entry. Only deploy when all three signals align: up-only chart momentum, high volume confirmation (≥2M/5min), and position is sized within loss tolerance (lose the position without portfolio damage). (source: 2025-11-28_voidgoesbrr_1994704614252507253.md)
- 0xyunss Bid-Ask + Curve 80:20 ratio: even on degen Curve plays, keep Bid-Ask as the dominant allocation. This ensures that if the degen Curve OORs, the Bid-Ask position continues earning fees and provides IL protection via its edge liquidity. Do not flip ratio to Curve-dominant. (source: 2025-11-28_0xyunss_1994580374073348167.md)

