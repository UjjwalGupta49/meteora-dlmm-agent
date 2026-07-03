# Meteora DLMM Strategy Learnings — Batch 2

Synthesized from 59 reference files in `.agents/skills/meteora-strategies/references/`.

---
## Batch 1 (files 1–5)

### Shape Selection
- Use SPOT or CURVE with 1–10 bins to hyper-concentrate liquidity and harvest fees in minutes during aggressive upside moves; this is the "Tight Range" or "Heart Attack" variant. (source: 2025-07-19_satsmonkes_1946399299346247719.md)
- SPOT is preferred over CURVE for tight-range plays because it captures volume at both the top and bottom of the range evenly; CURVE concentrates at center and may miss fees at the edges of a short-range reversal. (source: 2025-07-22_chieph_1947454454258913663.md, reply)

### Entry Criteria
- Fee tier selection by market cap: <$1M mcap → 5% base fee with 100–125 bin steps; >$1M mcap → 2%; tokens with $10M+ mcap that have stabilized → 20 bins / 0.2% fee (deeper in curve, less likely to be undercut). (source: 2025-07-19_molu_1946525458901926103.md)
- Tight range strategy only executes on: (1) first aggressive leg up with strong volume, or (2) break of previous ATH with solid volume. Never stay in for more than 5 minutes. (source: 2025-07-19_satsmonkes_1946399299346247719.md)
- Same entry triggers confirmed independently: first strong upward move with high volume, or ATH breakout with volume. (source: 2025-07-19_meteorafr_1946552214031401330.md)

### Exit & Profit-Taking
- Hard max hold time for tight-range plays: 5 minutes. Exit is non-negotiable at that threshold regardless of position state. (source: 2025-07-19_satsmonkes_1946399299346247719.md)

### Risk & Monitoring
- Required setup for fast execution: auto-approve wallet, 50% slippage at open, live position monitoring via UltraLP, proper RPC and priority fees. Every second matters. (source: 2025-07-19_satsmonkes_1946399299346247719.md)
- The 20-bin / 0.2% fee strategy carries high IL risk if price exits range to the downside quickly — only appropriate for stabilized, higher-mcap tokens. (source: 2025-07-19_molu_1946525458901926103.md)
- Files 1 (richard alpha vault) and 5 (tiagogo) contain no extractable tactical DLMM content — article preview/video only.

---
## Batch 2 (files 6–10)

### Shape Selection
- Bid-Ask = liquidity pushed away from current price (inverse of Curve). Use it directionally: deposit SOL on Bid-Ask when expecting price to fall (liquidity stacks above price to accumulate the token as it drops); deposit the token when expecting price to rise (liquidity stacks below price, deployed as it pumps upward). (source: 2025-07-20_lochie_1947035370803048575.md)
- Single-sided Bid-Ask is strongly preferred over double-sided for directional plays — with double-sided you have no clarity on which direction you're betting. (source: 2025-07-20_lochie_1947035370803048575.md)
- Bid-Ask offers the lowest risk among shape types during uncertain conditions: if price breaks your entry level downward, losses are smaller than Spot or Curve because liquidity is distributed more sparsely near current price. (source: 2025-07-26_jajajakbtc_1949054972810633292.md)
- Spot: use when you don't want to miss volume at either end; works for any range size. Curve: use only for "tight range" plays in a 5–10% drop window. Bid-Ask: use when expecting price to drop before reversing up; best for -20% range setups. (source: 2025-07-26_jajajakbtc_1949054972810633292.md)

### Entry Criteria
- Token screening thresholds for quick in/out strategy: MC ≥150k (start LP at 300k+), holders ≥500 (start at 800+), 5-min volume ≥$200k, KOL count ≥5, at least 1 smart money wallet present. Use 15-second chart for charting; identify support levels for range placement. (source: 2025-07-26_jajajakbtc_1949054972810633292.md)
- After screening, perform sanity check: holder ratio, bundle %, phishing risk, narrative. Most losses come from skipping this check. (source: 2025-07-26_jajajakbtc_1949054972810633292.md)
- For Tokleo-based pool selection: min market cap $10M, min liquidity $500K, min bin step 80, max bin step 250, min 24h fees $8K, quote token = SOL, use 24h Fee/TVL ratio (projected) as primary ranking metric — if 6h fees are proportionally higher than 24h average, fee velocity is increasing. (source: 2025-07-26_tuuxx_1949105081107849392.md)
- Avoid tokens <48h old without additional validation: check reputable holder count (via Cielo), verify organic volume (no bot clusters), confirm real X/KOL traction. (source: 2025-07-26_tuuxx_1949105081107849392.md)
- If a token from Tokleo just pumped >50%, wait for cooldown/consolidation before entering — it may retrace fast and blow out your range. (source: 2025-07-26_tuuxx_1949105081107849392.md)

### Exit & Profit-Taking
- Close all positions twice daily on a fixed schedule (e.g., 7–8am and 7–8pm) regardless of P&L. Consistent rhythm beats optimized exits. Re-enter at top of range after closing. (source: 2025-07-26_tuuxx_1949105081107849392.md)
- Quick in/out max hold time: 5 minutes. Beyond 5 minutes, close regardless. Volume-chasing strategy only works within tight timeframes. (source: 2025-07-26_jajajakbtc_1949054972810633292.md)
- Cut loss when position is -20–30% of the capital risked (e.g., 0.2–0.3 SOL on a 1 SOL position = 4–6% of stack). (source: 2025-07-26_jajajakbtc_1949054972810633292.md)

### OOR Recovery
- If outranged from top (price moved above range) on a still-strong token ranked highly on Tokleo: close and reopen at current price. For very high-conviction tokens, may instead open a new Bid-Ask position rather than full close. (source: 2025-07-26_tuuxx_1949105081107849392.md)

### Risk & Monitoring
- Position sizing rule: 1x = 15% of capital for standard tokens; 2x for very strong tokens (>$100M mcap, >$1M liquidity, multi-day track record); skip if research confidence is low. (source: 2025-07-26_tuuxx_1949105081107849392.md)
- Risk 5% of total stack per position. With 5 SOL total, use 1 SOL per open. (source: 2025-07-26_jajajakbtc_1949054972810633292.md)
- Check positions every 2–4 hours; only close/recreate those outranged from the top, provided the pool is still highly ranked. (source: 2025-07-26_tuuxx_1949105081107849392.md)
- File 8 (narko LP101) is article preview only — no extractable tactical content.

### Advanced Techniques
- Bid-Ask Flip: open single-sided Bid-Ask (SOL) expecting price to fall → accumulate token; when fully converted to token, close and flip to single-sided Bid-Ask (token) to ride the bounce up → convert back to SOL. This passively DCA's into and out of a position while earning fees on both sides. (source: 2025-07-20_lochie_1947035370803048575.md)
- DCA automation via Bid-Ask: depositing SOL with Bid-Ask above current price essentially automates DCA into a token during dips while earning fees simultaneously. (source: 2025-07-20_lochie_1947035370803048575.md)
- "Heart Attack" strategy mechanism: 2–8 bin position in an 80–200 bin-step pool at 2–5% fee. Tight bins produce near-zero slippage, making your pool the cheapest execution path for the Metis Router even at higher fees than competitors. Metis routes based on total execution cost (fee + slippage), not fee alone — so deep concentration wins routing priority. (source: 2025-07-22_chieph_1947454454258913663.md)
- Heart Attack position spec: SOL-only (don't hold meme), centered just below active price, 2–5% fee, 80–100 bin step, exit in 1–5 minutes. Volume threshold: >100K/minute required. (source: 2025-07-22_chieph_1947454454258913663.md)
- Combine tight Heart Attack positions with wide Bid-Ask positions: tight for high-volume moments, wide Bid-Ask for passive coverage during uncertain periods. Position risk increases over a coin's lifespan as volume naturally decays. (source: 2025-07-22_chieph_1947454454258913663.md)
- Exit signal for Heart Attack: watch MACD on 15-second chart and volume/minute. Exit when MACD histogram bars turn from dark green to light green (declining buy volume). Leave before it starts dipping — do not wait for reversal confirmation. (source: 2025-07-22_chieph_1947454454258913663.md)
- "Single-sided withdrawal" as a survival tactic: if stuck in a position as price climbs back up, withdraw only one side to partially exit and lock in gains without closing the whole position. (source: 2025-07-22_chieph_1947454454258913663.md)
- During first run-up: position is designed to receive tokens from a profit-taker and immediately sell them back to a sideline buyer. Pure volume intermediation; in-and-out. Second opportunity: bottom of second dump after initial spike — shaken-out sellers create ideal entry for smart buyers; position frontrun this exchange. (source: 2025-07-22_chieph_1947454454258913663.md)

---
## Batch 3 (files 11–15)

### Shape Selection
- 200/10 configuration (200 bin step, 10% fee): strong performer for both intraday and tight-range Heart Attack plays on low-mcap tokens with high volume surge; better risk/reward than 100/2 or 200/2 in the first few minutes of a spike. (source: 2025-07-27_satsmonkes_1949367610589720648.md)
- 20/5 configuration (20 bin step, 5% fee): ultra-tight bins catch more swaps with solid fee rate — best for established runners with confirmed upward momentum. Recommended for pool creators when a strong runner is taking off. (source: 2025-07-27_satsmonkes_1949367610589720648.md)
- DAMMv2 optimal settings: Fee Tier 6%, Dynamic Fee ON, Fee Scheduler exponential. Pool starts at 50% swap fee decaying to ~20% after 1 hour, permanent 6% minimum after 2 hours. Most profitable window: first 20–25 minutes post-launch. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)

### Entry Criteria
- DAMMv2 token selection criteria: migrated within last 30 minutes (after 1 hour, fee yield drops from ~50% to ~20%), mcap below $200K (DLMM pools start opening above this, diverting volume), top-10 holders 10–35%, dev holding = skip, snipers <15%, insiders <15%, bundles <15%. Decide within 20–30 seconds of identifying the token. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)
- Files 11 (pierre) and 15 (tendorian9) are video/preview content only — no extractable tactical content beyond references to multi-day DLMMs and memecoin screening frameworks.

### Exit & Profit-Taking
- DAMMv2 exit trigger: ~45 minutes after pool creation (fee drops to ~20%) OR when mcap falls below $50K (minimize loss). Exit when DLMM pools start forming for the same token, as volume will shift to them. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)

### Risk & Monitoring
- DAMMv2 position sizing: 0.05 SOL for marginal tokens (<$100K mcap, only decent distribution/name), 0.10–0.15 SOL for meta-aligned tokens with active X presence, 0.20–0.30 SOL for tokens with known team or strong backing. Scale up to 2x if fees are printing and price hasn't pumped far yet. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)
- DAMMv2 PnL pattern: many small losses with occasional large fee wins (with 0.1 SOL positions, repeatedly generated >2 SOL in fees on winning plays) that cover all losses. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)
- DAMMv2 profitability cycles — quieter periods of ~1 week followed by active periods. Track current meta by monitoring degen-damm Discord channel. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)
- DAMMv2 income mechanism: most fees come from MEV-style events — price spikes to ATH routing buyers to pool (cheapest at that moment), and panic sellers accepting high slippage. (source: 2025-07-28_skolmbeagh_1949815355112570995.md)
- File 13 (gm365) is a retweet/translation of tuuxx's strategy — no new content.

---
## Batch 4 (files 16–20)

### Shape Selection
- With 1400-bin support now available, 20-bin/0.2% pools become the preferred configuration for established multi-day tokens because smaller bins = higher probability of capturing every swap. For established tokens, target 20/0.2 or 20/5 pools and choose your range width within them. For low-mcap daily runners, continue using 200/2 or 200/10. (source: 2025-07-31_satsmonkes_1950811865849954700.md)
- MeteoraCN (Chinese community): with 1400 bins on 20/0.2 pools, a single position can now catch all micro-transactions and volatility. The "blind 100-step 2%/1%" approach will become increasingly uncompetitive; skill and positioning will be required. (source: 2025-07-31_meteoracn_1950855076584853777.md)
- For beginners: use Spot mode only. It is simpler, safer, and teaches you how DLMM actually works. Skip Curve or Bid-Ask until you understand volatility. (source: 2025-07-29_lochie_1950302040560980431.md)

### Entry Criteria
- Minimum safe mcap for beginners: ~$800K–$900K. Below this, +/-20–30% swings in seconds are common; slippage may exceed all fees earned. Start with safer market caps. (source: 2025-07-29_lochie_1950302040560980431.md)
- Minimum volume threshold for entry: >$500K/hour. Always rug-check before entering; some devs wash-trade to fabricate volume. (source: 2025-07-29_lochie_1950302040560980431.md)
- For low-mcap entries, cap position size at ~$100. Even $300 entries can move price significantly on thin liquidity, overexposing you. (source: 2025-07-29_lochie_1950302040560980431.md)
- DAMMv2 preferred over DLMM for the first 45 minutes of a token's life — after that transition to DLMM when pools open and fee yield drops to 20%. Decision: always join the highest-TVL existing pool if settings match (Fee Scheduler active, current fee >15%); otherwise create your own. (source: 2025-08-01_atreoxcrypto_1951328826446823814.md)
- DAMMv2: prefer linear over exponential fee schedulers because exponential decays faster, giving a shorter profitable window. Do not enter pools with current fee scheduler below 15%. (source: 2025-08-01_atreoxcrypto_1951328826446823814.md)
- Files 17 (pierre video) and 21 (pierre video) are video-only — no extractable tactical content.

### Exit & Profit-Taking
- Universal exit rule: always exit on a green candle regardless of timeframe. Exception: if token is rugging, exit immediately. Exiting on green minimizes slippage and preserves value of fee earnings. (source: 2025-08-02_tendorian9_1951527344382026234.md)
- Supertrend support break on the chart = exit signal; look for first bounce to nearest resistance (0.5 Fib line or Supertrend resistance) to exit with minimum loss. Do not wait for return to ATH after support breaks. (source: 2025-08-02_tendorian9_1951527344382026234.md)
- When caught in a "tired coin" that slowly rugs to the bottom of range: exit on the first green candle above the teal Fib line or when price breaks above Supertrend resistance. Best realistic outcome is breakeven, depending on fees collected during the chop. (source: 2025-08-02_tendorian9_1951527344382026234.md)
- If unable to monitor for 6+ hours: open a much wider range (80%+) for new/volatile coins to reduce OOR risk during the absence. (source: 2025-08-02_tendorian9_1951527344382026234.md)
- Meme coins: max hold time <4 minutes for fast plays; exit quickly and do not FOMO back in. (source: 2025-07-29_lochie_1950302040560980431.md)

### Risk & Monitoring
- 1400-bin positions require checking the "Refundable & Non-refundable" label when opening — since many more bins are now used, you may need to lend SOL or pay to create bins that aren't already open. Unaware users can lose unexpected SOL at position open. (source: 2025-07-31_satsmonkes_1950811865849954700.md)
- DAMMv2 fee calculation formula: fee earned = (MEV amount from DexTools) × (current fee scheduler %) × (your position value / total TVL). Use this to estimate expected income before entering. (source: 2025-08-01_atreoxcrypto_1951328826446823814.md)
- DAMMv2 low-TVL pools are more valuable for smaller participants: lower TVL = higher pool share % for same capital deployed. If fees are printing well relative to TVL, scale up position size. (source: 2025-08-01_atreoxcrypto_1951328826446823814.md)
- DAMMv2 meta changes with launchpad cycles (e.g., Bonk meta, Believe meta). Monitor degen-damm channel for meta shifts and update tactics accordingly. (source: 2025-08-01_atreoxcrypto_1951328826446823814.md)

---
## Batch 5 (files 21–25)

### Shape Selection
- Spot with "Stretched" range positions: use multiple SPOT positions at different price levels (stacked below current price) to cover wide downside capture. Two variants: (1) Smooth stretched spot — scale each position +50% larger than previous (e.g., 5 SOL → 7.5 SOL → 11.25 SOL); medium risk, medium return. (2) Aggressive stretched spot — double each entry (e.g., 1 → 2 → 4 SOL); high risk, designed for deep dips with strong bounce potential. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- Spot > Bid-Ask when token is choppy/sideways around a level for hours/days — Spot sits in the range and farms. Bid-Ask is better when you expect a dip before a bounce. Spot prints harder fees but incurs harder IL; requires a stronger bounce to exit with profit vs Bid-Ask. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- Do not open Spot positions from the top when volume is low or mid — high risk of going OOR with no recovery. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)

### Entry Criteria
- Stretched Spot strategy requires active/confirmed meta: only works on tokens you have strong conviction will pump. Requires tokens with some history and volume — do not apply to fresh microcaps launched <2 hours ago. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- Build Spot range levels based on technical support and resistance from the chart — place new stretched positions at support levels, not arbitrary intervals. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)

### Exit & Profit-Taking
- If price drops below your full Spot range, before taking a loss, ask: do you believe in the bounce? If yes, wait or add lower. If not, cut. Do not panic-close simply because you are OOR — the question is whether underlying fundamentals still hold. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- Spot fees compound over time: the longer the token stays in range, the less bounce you need to reach profit. Each additional hour of fee accrual lowers your breakeven bounce requirement. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)

### Regime Recognition
- Stretched Spot / fee farming strategy only works in an active, strong market with strong meta momentum. Will not work in a sleepy or bearish market. During the believeapp meta, was applicable on ~80% of plays; outside of active meta phases, frequency of suitable setups drops significantly. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- "Tired coins": when a coin has already given most of its volume and traders have moved on, the residual price action is slow rugging with no bounce. Recognize the pattern (slow dump to range bottom, no sharp V recoveries) and avoid or exit quickly. (source: 2025-08-02_tendorian9_1951527344382026234.md)

### Advanced Techniques
- Stretched Spot as a systematic range extension tool: open initial position at -20%, then extend with a new position at -40%, then -60%. This effectively creates a DCA-into-dip structure while earning fees on each tier. Can extend further at any time if price keeps falling. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- If a stretched Spot position goes OOR upward, you can "flip the position upward" — close and reopen higher — if you still trust the token. (source: 2025-08-05_0xmrbeefman_1952757659905446276.md)
- Files 20 (MeteoraCN), 19 (Esseklerledans preview) and 17 (pierre video) contain no full extractable content.

---
## Batch 6 (files 26–30)

### Shape Selection
- Single-sided SOL strategy: deposit SOL only at a price near the recent top. Use Spot for short sessions; use Bid-Ask for longer holds to reduce IL. Goal: enter when token looks overheated (big green candle, rapid spike), farm fees as it dips 1–5%, then exits range as token resumes pump — leaving you holding SOL + fees. (source: 2025-08-05_lochie_1952840911676948628.md)
- 20-bin pools vs 100-bin pools on the same range and timeframe: 20-bin pool outperformed 100-bin pool 4.41% vs 3.1% on an identical position (1.3% absolute difference). Mechanism: smaller bins = smoother price movements = more micro-transactions triggered = more fees captured. (source: 2025-08-06_razzaer_1953198936790847590.md)
- Post-1400-bin update pool selection framework: sub-million/new mcap high-volatility tokens → stick to 100–250 bin pools; breakout/sideways coins → 20-bin 0.2% or 2%; high-volatility coins where IL is a concern → 10% fee pools. (source: 2025-08-06_razzaer_1953198936790847590.md)
- Always prefer the pool with highest TVL on a given token when pool selection is otherwise equal — deeper existing liquidity captures more routing. (source: 2025-08-06_razzaer_1953198936790847590.md)

### Entry Criteria
- Minimum volume for single-sided SOL entry: $1M+/hour. Use Jupiter Pro to filter 1h trending pairs. (source: 2025-08-05_lochie_1952840911676948628.md)
- Hill Hunter strategy (naoj): wait for a freshly launched token with parabolic momentum — "wait for the pump, strike from above, exit clean." Tight range, fat fees, fast execution. (source: 2025-08-07_naoj_1953408081226088739.md)
- Files 27 (molu DAMMv2 preview) and 30 (michaelzogot video) contain no full extractable content.

### Exit & Profit-Taking
- DLMM as a slippage-free exit strategy for large token bags: instead of swapping (which costs 5–10%+ in slippage), open a DLMM position with a tight range at your target sell price. Buy pressure fills your tokens into SOL naturally with zero slippage. Additional fees earned on top. Example: 100/1% pool with tight range 3M–4M mcap; made $5K in fees while exiting a bag before the 5M ATH. (source: 2025-08-11_narko_1954865627392311599.md)
- For instant exit, use 1–3 bins in DLMM to exit a bag rapidly with near-zero slippage (faster than a wide range). (source: 2025-08-11_narko_1954865627392311599.md)
- If you've opened a single-sided SOL position and it instantly goes OOR (price pumps past your range immediately): close it and try again. Expect to open 3–5 positions before finding one that prints — this is normal for this strategy. (source: 2025-08-05_lochie_1952840911676948628.md)

### Risk & Monitoring
- Withdraw criterion for single-sided SOL: close when fees earned > token price decline. Watch slippage on low-MC tokens — $500 worth of tokens may only swap back to $300 SOL. Stick to $900K+ mcap. (source: 2025-08-05_lochie_1952840911676948628.md)
- 1400-bin extended positions require checking refundable vs non-refundable SOL for bin creation costs. Sometimes bins don't exist yet and the SOL to create them is non-refundable — factor this into your expected fee calculations. (source: 2025-08-06_razzaer_1953198936790847590.md)

---
## Batch 7 (files 31–35)

### Shape Selection
- Post-1400-bin definitive pool config (satsmonkes final take): (1) 10% base fee pools — extremely profitable for quick in/out on tokens within first hour of existence, or for 1–2 day price arbitrage plays. (2) 20/2 or 20/5 pools — for big runners lasting several days; use 1400 bins to define any range width. 100/2 pools are now obsolete — outperformed by 20/2 on all timeframes due to smaller bins capturing more swaps. (source: 2025-08-11_satsmonkes_1954799222940967404.md)
- For overnight or intraday holds, satsmonkes now defaults to 20/2 or 20/0.2 with wide range (-50% or -70%). For quick in/out early tokens: 10% fee regardless of bin step. (source: 2025-08-11_satsmonkes_1954799222940967404.md)
- Security reminder: do not use a hardware wallet (Ledger) for DLMM — execution speed is critical. Transfer profits to Ledger at end of each session. (source: 2025-08-11_satsmonkes_1954799222940967404.md)

### Entry Criteria
- $SEND rug post-mortem: the setup looked ideal (constant swings with uptrend, high volume, great fees, lasted several hours) before dev dumped -95% in seconds. Token safety cannot be inferred from volume or fee data alone. (source: 2025-08-12_lochie_1955397159513362839.md)
- Files 33 (lochie intro video) and 35 (0xposeidon Chinese-language preview) contain no extractable tactical content.

### Exit & Profit-Taking
- Do not keep LPing the same token until it dies: 99.9% of memecoins eventually go to zero. Take profits from multiple plays and move on. (source: 2025-08-12_lochie_1955397159513362839.md)

### Risk & Monitoring
- Rug protection: take 10% profit from each winning DLMM play and put it into stables immediately — never recycle it back into the play stack. This creates a funded "emergency buffer" that absorbs future losses without depleting the core capital stack. Example: 5 SOL play → 10% = 0.5 SOL into stables after winning play. (source: 2025-08-12_lochie_1955397159513362839.md)
- Spread across multiple pools: use 1–2 SOL per position so a single rug does not wipe the session. A -90% rug on Bid-Ask is survivable; -90% on an all-in Spot position is not. (source: 2025-08-12_lochie_1955397159513362839.md)
- Set price alerts on DexScreener at target take-profit levels for token bags — use alerts to trigger a DLMM exit position rather than manually monitoring. (source: 2025-08-11_narko_1954865627392311599.md)

---
## Batch 8 (files 36–40)

### Shape Selection
- DAMMv2 recommended fee scheduler type: linear is preferred over exponential because the fee decays more slowly — giving a wider profitable window and more time for MEV events to occur before fees drop below meaningful thresholds. (source: 2025-08-13_meteorafr_1955570031485501703.md)
- 10% base fee pools earn 10x more fees on the same volume vs a 2% pool. Even if volume on the 10% pool is 2x less, it still generates 5x more fees. However, the 10% pool stops being routed by aggregators once volatility drops (volume falls), so it is only effective during high-volatility periods — exactly when IL risk is highest and fees offset it. (source: 2025-08-13_meteorafr_1955570031485501703.md)
- Files 36 (MeteoraES), 38 (michaelzogot video), and 39 (kkelebek preview) are introductory/conceptual content with no extractable tactical insight.

### Entry Criteria
- Hard rule: never LP without price action established. Do not enter a position on a token with no PA history — "early but safe" is not a real setup condition; PA must be confirmed before opening any LP. (source: 2025-08-19_naoj_1957625527671615867.md)
- Fresh runner rug detection via volume-to-fee ratio: if a token shows e.g. 288K/5min volume but only 3.14 SOL in fees generated, the volume is fake (bots). Real runners show fees proportional to volume. Use GMGN Trending tab on 5-minute timeframe with all safety filters enabled to find genuine runners. (source: 2025-08-22_satsmonkes_1958782493873905674.md)
- What a real runner looks like in GMGN: volume consistent with fees generated, holder-to-mcap ratio that makes sense, KOLs present. (source: 2025-08-22_satsmonkes_1958782493873905674.md)
- Use RocketScan to continuously scan for new DLMM pool creation in real time — critical for tight-range strategies where speed of detection matters. (source: 2025-08-22_satsmonkes_1958782493873905674.md)
- DAMMv2 timing principle: be early, let fees cook, exit on strength. Earlier entry = more routing through your pool as momentum builds. Fees decay with time as more LPs dilute the pool. (source: 2025-08-21_naoj_1958433397535301954.md)

### Risk & Monitoring
- New bin cost warning (MEMO #02): above 69 bins, position creation fees change. You can be "taxed harder than expected" on 150-bin+ positions if existing bins haven't been opened yet. Always verify the fee structure before opening positions wider than 69 bins with 1400-bin feature. (source: 2025-08-19_naoj_1958102237764595781.md)
- When depositing into low-TVL or new pools: always sync the pool price with Jupiter's current price before adding liquidity to avoid depositing at a stale/wrong price point. (source: 2025-08-23_narko_1959045361630421020.md)

### Advanced Techniques
- Bounty/incentive play on unlocks (e.g., $HUMA): expected sell pressure from a large unlock → open Bid-Ask with -35% downside range using SOL only. After sell pressure clears and price stabilizes, flip the Bid-Ask. Then use the presale allocation (if held) as a higher-range position for the upside capture. (source: 2025-08-23_narko_1959045361630421020.md)

---
## Batch 9 (files 41–45)

### Entry Criteria
- Tuuxx 30-day update (594 SOL, +19.6%, 100% daily win rate, 1–2h/day): strategy unchanged from July — Tokleo-based Bid-Ask SOL, min $10M mcap, min $500K liquidity, min 80 bin step, max 250 bin step, 24h Fee/TVL projected ratio. Tuuxx confirms the same framework continues compounding reliably over multi-month horizons. (source: 2025-08-23_tuuxx_1959172417093280165.md)

---
## Batch 10 (files 46–50)

### Shape Selection
- Overnight strategy: use single-sided SOL Bid-Ask with very wide range (-75% if confident token won't go to zero; -95% if uncertain or expecting possible rug). Bid-Ask reduces IL compared to Spot on a large overnight range. At 1% minimum base fee; go higher if expecting heavy overnight dumps. (source: 2025-08-24_lochie_1959721567753224495.md)
- "Impermanent Heart Attack" strategy: when a token looks topped/overextended but has organic volume, open a -90% or -95% range on a 10% base fee pool. On organic rugs, price usually dumps then provides a 2–3x relief bounce from bottom — that's enough to exit with heavy fees collected. Only 10% base fee makes this viable; 1–5% fee is insufficient to offset the IL from such a wide dump. (source: 2025-08-25_mikus_1959961978807394486.md)
- The "Impermanent Heart Attack" strategy requires the pool to have bins already paid for to get full -95% refundable position. If bin arrays aren't paid, you pay non-refundable SOL to create them. (source: 2025-08-25_mikus_1959961978807394486.md)

### Entry Criteria
- Real-time overnight strategy checklist: mcap $10M+, token at least a few days old, rug-checked, at least 1% base fee, use Jupiter Pro. (source: 2025-08-24_lochie_1959721567753224495.md)
- Wide overnight strategy validated in practice: tendorian9 opened -95% range on 125/10% pool SOL-only overnight on a token smelling like a rug (consistent good volume = many participants = more sellers on a rug). Slept through the dump and woke up to profit from the bounce fees. (source: 2025-08-24_tendorian9_1959412655032287528.md)
- LP Maneuvers Protocol (naoj article preview): smart LPs chain strategies across a token's lifecycle — different strategies for pump phase, pullback phase, and runner phase. Do not stick to one approach. (source: 2025-08-25_naoj_1948411160287711458.md)
- MEMO #03 — Do not overchain tight-range 10% LPs: three back-to-back same-setup (tight 15-bin, 10% pool) positions yielded diminishing returns and the third was a loss. First was +12%, then degraded. Lesson: recognize when the market condition that made the first tight-range work has ended; do not repeat the same setup mechanically. (source: 2025-08-25_naoj_1959805793353777570.md)

### Risk & Monitoring
- Impermanent Heart Attack risk: the strategy only works if the token provides a relief bounce from bottom. Farm tokens (fake volume) can go to 0 with no bounce — the "heart attack becomes permanent." Only apply to tokens with organic volume and decent fundamentals. (source: 2025-08-25_mikus_1959961978807394486.md)
- MEMO #04 — Check the token's Score before LP: a token with 500K/min volume, clean PA, and juicy fees can still have a trash Score with no routing, no stable pairs, nothing but SOL — making fees unsustainable. Score check takes 5 seconds and can save your whole stack. (source: 2025-08-29_naoj_1961229301640302954.md)
- MEMO #05 — Sanity check on "perfect" setups: volume ramping + strong PA + community hype + ATH break is not sufficient confirmation. Even the cleanest chart can hide a cliff. Always run a sanity check even when the setup looks ideal. (source: 2025-08-29_naoj_1963455591499940282.md)

---
## Batch 11 (files 51–55)

### Shape Selection
- Tight range quick in/out concrete parameters (satsmonkes final specification): on a 200-bin pool, use 10–15 bins; on a 100-bin pool, use 20–25 bins. This equals roughly -15% to -25% range depth. Wider than this (e.g., 1–5 bins) reduces win rate noticeably, especially on fresh tokens <30 minutes old. (source: 2025-08-26_satsmonkes_1960222440501727564.md)

### Entry Criteria
- Tight range quick in/out entry conditions (satsmonkes definitive version): (1) strong initial bullish leg that looks organic, (2) minimum 100K/5min volume, (3) consecutive higher highs forming on 15-second chart. Plus coherent memecoin metrics. (source: 2025-08-26_satsmonkes_1960222440501727564.md)
- Crimexbt entry framework: good narrative, good ticker name, good price action/volume, targeting a downtrend + consolidation phase (not top, not launch). (source: 2025-09-03_crimexbt_1963236752211968266.md)

### Exit & Profit-Taking
- After first bullish leg tight range: take profit on first retracement. If price makes a higher high, try one more tight range but exit immediately on the next retrace. If you see a double top + decreasing volume = weakness signal; stop re-entering and protect profits. (source: 2025-08-26_satsmonkes_1960222440501727564.md)
- If token makes a convincing ATH break with volume after an earlier weakness signal: re-entry on tight range is valid again on the same token. The strategy can be applied multiple times per token as long as entry conditions reset. (source: 2025-08-26_satsmonkes_1960222440501727564.md)

### Risk & Monitoring
- Three critical beginner mistakes that cause immediate capital loss: (1) depositing into a pool that is out of sync with current price — you get arbitraged instantly; always verify pool price before depositing. (2) Swapping within a low-TVL Meteora pool instead of using Jupiter — results in massive slippage and arbitrage loss; use Jupiter Ultra for all swaps except high-liquidity pools. (3) Paying non-refundable SOL for new bins without realizing it — always check bin creation fees before opening a position, especially now that 1400-bin ranges are possible. (source: 2025-08-31_satsmonkes_1962074505075126561.md)
- Operational safety: use pool swap only for high-liquidity tokens. For all other tokens (especially low-mcap), use Jupiter Ultra (accessed from within Meteora UI, bottom-left). Metis routing via Jupiter finds the cheapest path across all DEXs in real time and splits trades to minimize slippage. (source: 2025-08-27_lochie_1960537208550760829.md)

---
## Batch 12 (files 56–59)

### Shape Selection
- Multiday "slow-cook" strategy: use bin step 100, -60% to -74% range (anchored to downside support levels), base fee ≥1%, Bid-Ask single-sided SOL. Size: 5–10% of stack per position. Check once per day, claim and sell fees, rebalance only if price drifts >35–40% toward the range edge AND fees dry up. (source: 2025-09-02_michaelzogot_1962901924342022436.md)
- Multiday SOL/USDC pool: multi-day LP on a stable pair (SOL/USDC) with simple wide ranges can be used as a "stay liquid for the next ATH" strategy — accumulates fees passively without requiring active management. (source: 2025-09-03_lparmy_1963205247955783748.md)

### Entry Criteria
- Multiday scanner filters (michaelzogot): mcap ≥$20M (fewer rug vibes), liquidity ≥$100K, 24h Volume:Liquidity ratio ≥1:1 (real turnover vs pool depth), chart trading near ATH with structure OR mid-range at clear support (multiple touches, confluence on 4H/1D timeframe), token age ≥48 hours. (source: 2025-09-02_michaelzogot_1962901924342022436.md)

### OOR Recovery
- Multiday position rebalancing trigger: rebalance only when price drifts more than 35–40% toward your range edge AND fee generation has dried up. Both conditions must be true — do not rebalance on price drift alone if fees are still printing. (source: 2025-09-02_michaelzogot_1962901924342022436.md)

### Regime Recognition
- Multiday "slow-cook" is optimal for: (1) lower-stress environments where daily monitoring is not possible (vacation, low-attention periods), (2) markets where tokens have established structure and proven resilience (not fresh launches). (source: 2025-09-02_michaelzogot_1962901924342022436.md)
- Files 57 (crimexbt video) and 59 (Meteora official multi-day video) are video-only — no extractable text content.
- Files 58 (lparmy) contains only a reference to a SOL/USDC multi-day bootcamp video with no tactical text.





