# Strategy Digest — Batch 6

Synthesized learnings from meteora-strategies reference files (58 files).

---
## Batch 1 (files 1-5)

### Shape Selection
- Curve concentrates liquidity at the center of a price range — ideal for stable, low-volatility, or sideways markets where price oscillates around a midpoint. (source: 2025-11-29_yondu_sol_1995025501451423856.md)
- Curve with 6-8 bins narrow range maximizes APR for stablecoin pairs (USDT-USDC); accept that price periodically goes OOR to keep APR high. (source: 2025-11-29_nenyuhaifen_1994858620421640649.md)
- Curve works for LST pairs (SOL-JitoSOL, JLP-SOL, BTC wrappers) because correlated assets fall and rise together, minimizing IL risk — fees are captured whenever prices momentarily diverge and revert. (source: 2025-11-29_nenyuhaifen_1994858620421640649.md)
- For mid-term SOL-USDC Curve: use 20-bin setup targeting expected trading range (example: $130-$149 SOL). Liquidity concentrates in center where most trades occur. (source: 2025-11-29_yondu_sol_1995025501451423856.md)
- Switch away from Curve to Bid-Ask or Spot if a big price movement is anticipated — Curve is only suitable for stable/sideways conditions. (source: 2025-11-29_yondu_sol_1995025501451423856.md)

### Entry Criteria
- Curve entry criteria for established coins (e.g., MON-USDC): 1-day volume ≥ $1M, no large price swings past 1-2 days, slowed hype/momentum. Choose pools with lower bin steps and lower base fees for high-liquidity pairs. (source: 2025-11-30_charanko404_1995223143900975539.md)

### Advanced Techniques
- Layered Curve + Bid-Ask combo for volatile low-cap tokens: (1) open a wide one-sided SOL Bid-Ask position at -75% to -83% below last support as baseline; (2) if token shows >100k volume in 5 minutes, add a tight one-sided Curve position at -10% to -15% below current price to capture the spike; (3) close the Curve position when volume slows, let the BA position run. This layers fee-maximization during spikes over a protective baseline. (source: 2025-11-30_charanko404_1995223143900975539.md)
- Curve also prints heavily on insanely high-volume, high-liquidity tokens (like $TRUMP, $LAUNCHCOIN) — not just stablecoins. (source: 2025-11-30_charanko404_1995223143900975539.md)

### Risk & Monitoring
- Beginners: start Curve with stable pairs only (SOL-USD with tight range). Use GMGN tools to filter tokens that are range-bound on higher timeframes before applying Curve to non-stable pairs. (source: 2025-11-30_solsaintt_1995122413181489636.md)
- Always check the market chart before setting up Curve — if a big directional move is coming, Curve is wrong shape. A sharp price drop quickly takes liquidity OOR causing heavy IL. (source: 2025-11-29_yondu_sol_1995025501451423856.md)

---
## Batch 2 (files 6-10)

### Shape Selection
- Curve with ±20% range works for non-stablecoin sideways pairs (example: HUMA-SOL) — especially effective on token reward claiming days when volume surges; yielded 2-3% in 24 hours. (source: 2025-11-30_findocere_1995145170682278193.md)
- Curve is worth considering for sideways token pairs where both assets are price-stable relative to each other and to the broader market — not just pairs with absolute USD stability. (source: 2025-11-30_findocere_1995145170682278193.md)
- Curve liquidity spreads +20% to -25% from center with maximum concentration at midpoint; outer-edge bins still generate some fees if price exits range temporarily, preventing full OOR blackout. (source: 2025-11-30_solsaintt_1995122413181489636.md)

### Entry Criteria
- For sideways non-stable pairs, validate via liquidity distribution chart on Meteora before entering Curve — look for high bin concentration near current price confirming mean-reversion behavior. Time entries near expected volume catalysts (e.g., token claiming day). (source: 2025-11-30_findocere_1995145170682278193.md)
- One-sided Curve entry: if token sits at lower end of range enter token-sided; if at upper end enter SOL-sided. Read current price position within range before choosing sided vs. bilateral entry. (source: 2025-11-30_solsaintt_1995122413181489636.md)

### Risk & Monitoring
- Curve can produce heavy IL if misapplied — most LP-ers default to Bid-Ask or Spot over Curve, making it an underutilized edge for those who can correctly identify sideways conditions. (source: 2025-11-30_solsaintt_1995122413181489636.md)
- Long-term strategic insight: 17 months of consistent DLMM farming by 0xMrBeefman produced 7k SOL profit and 20k SOL in fees — signals that disciplined repeated execution outperforms chasing "working strats." (source: 2025-12-15_0xmrbeefman_2000578895242813506.md)

---
## Batch 3 (files 11-15)

### Advanced Techniques
- "Evil Panda Strat" (tendorian9): designed for hostile/bear markets. Core principle: stop chasing price, let volume come to you — fees first, emotions last. Applied to coins that are pumping hard then dump, entering LP to capture the rug/recovery fee volume. (source: 2026-01-07_tendorian9_2008841036878213519.md)
- DAMM V2 token filtering: start on Jupiter filtering by volume only (~$50k threshold). Ignore fully bundled launches and large tokens. Preference for newer tokens with organic volume and real trades. Avoid tokens with large green candles from dev wallets/bots. Take early entries with small size, focus on steady fee generation not pumps. (source: 2026-01-19_olawande0x_2013177501179085191.md)
- DAMM V2 exit rule: only exit if token shows rug behavior or completely stops generating fees — goal is consistent fee output, not large wins. (source: 2026-01-19_olawande0x_2013177501179085191.md)
- Solr strategy: $600 → $5,000 in 10 days using GMGN tool to screen tokens with momentum. (source: 2025-12-29_ssolr_sol_2005653212364431474.md)

### Regime Recognition
- "Evil Panda" context: when a coin is pumping and pumping, wait — the strategy uses the dump phase for LP entry, capturing the high fee volume during post-pump volatility rather than chasing the pump. (source: 2026-01-07_tendorian9_2008841036878213519.md)

---
## Batch 4 (files 16-20)

### Shape Selection
- Evil Panda Strat uses Spot over Bid-Ask in certain dump scenarios — tendorian9 explained Spot vs Bid-Ask selection depends on how you feel about the price action during dumps: Spot for less directional exposure, Bid-Ask when you're confident in catch-the-falling-knife entries. (source: 2026-01-17_olawande0x_2012455879677735057.md)

### Advanced Techniques
- Dual-position hedge structure: (1) token-sided LP (100% upside token exposure, no selling into pumps); (2) SOL-sided LP with wide -80% range as a downside hedge that generates fees during dumps. In the example case, the SOL-sided LP generated ~200% of its original value in fees while the token bled — at pump recovery the SOL side value multiplied from $217 to $3,760 from accumulated fees. Exit at the 2nd lower ATH after the pump. (source: 2026-01-21_gzabrielz_2014073340827164736.md)
- Diversification article (MichaelZogot): don't put entire bag into one "perfect" pool — LPs who treat liquidity providing like gambling by concentrating into one position lose. Spread across multiple pools to turn volatility into a fee-generating machine. (source: 2026-01-23_michaelzogot_2014643002531070185.md)
- Bear market quick play (CryptoWhiskers): spot high-volume memecoin → ape in 50/50 immediately to start printing fees fast → if strong buy pressure, narrative, and community hype continue, buy more token on Jupiter and add to pool for double-dip (fees + token appreciation). (source: 2026-01-27_crypto_whiskers_2016073542710800643.md)

### Exit & Profit-Taking
- Exit dual-position structure at the 2nd lower ATH after price pumps — not at first ATH, to capture the full recovery while having a defined exit trigger. (source: 2026-01-21_gzabrielz_2014073340827164736.md)

---
## Batch 5 (files 21-25)

### Shape Selection
- One-Side Bid (accumulation mode) for bear/chop: enter only the buy side (bids) with short tight range on SOL-USDC — tight range = higher fee per dollar, lower capital required. Rationale: in downtrends or chop, volume still happens inside ranges; sitting on bids means you accumulate SOL while collecting swap fees — getting paid to buy. (source: 2026-02-12_azukosol_2021982211487199401.md)

### Entry Criteria
- Article on coins to avoid for SOL-sided DLMM (tendorian9, Feb 2026) — signals there is a curated negative screening list for which token types fail the SOL-sided model. (source: 2026-02-06_tendorian9_2019606663280619857.md)
- Pool selection: stick to the most dominant TVL and volume pools in the last 24h. For SOL-USDC, the 10 bin/0.1% and 20 bin/0.2% pools are typical targets. Uncheck "Autofill" toggle when setting custom ranges. (source: 2026-02-10_in2nguyen_2021335590579601785.md)

### Regime Recognition
- Bear market regime: short-term oriented (capture fees, manage ranges, rotate capital) worked well in bull conditions; in bear, shift to long-term positioning approach. (source: 2026-02-08_satsmonkes_2020626039316394101.md)
- When market is bearish, avoid memecoins for LP (lose volume quickly and die). Shift to major coins: BTC, ETH, SOL, HYPE for more durable volume. (source: 2026-02-12_windofblade1_2021949783951196538.md)

### Risk & Monitoring
- One-sided bid risk: if price dumps hard below the range you'll be fully in SOL. Only run this on pairs where accumulating SOL at lower prices is an acceptable outcome. (source: 2026-02-12_azukosol_2021982211487199401.md)
- Safer bear strategy has lower returns — explicitly acknowledged as the tradeoff for reduced risk. (source: 2026-02-10_eisbedog_2021096223336431919.md)

---
## Batch 6 (files 26-30)

### Shape Selection
- Bear market strategy "EB strategy" (FXNobody): prints consistent fees even in bear market using Meteora DLMM — headline claim, no tactical details recoverable from preview. (source: 2026-02-12_fxnobody_2021881832036610285.md)
- Bear market: don't LP memecoins, they lose volume too fast. LP major coins (BTC, ETH, SOL, HYPE) for sustained fee generation. (source: 2026-02-12_windofblade1_2021949783951196538.md)

### Exit & Profit-Taking
- Alpacaa bear exit rule: close position after accumulating 10-20% fees on liquidity; sometimes stays for 30% but warns against getting greedy. During bear market, do NOT hold a position longer than needed — failure to close led to -37% IL when token crashed overnight. (source: 2026-02-13_alpacaa_11_2022163221545877797.md)

### Entry Criteria
- Alpacaa bear entry: uses LP Army discord degen-dlmm calls, enters with 2 SOL per position, then applies SOL one-sided Bid-Ask wide range (-75% or -90% for Evil Panda). (source: 2026-02-13_alpacaa_11_2022163221545877797.md)
- Bear market entry (gabrielogict): bot pings new pool → enter after it seeds → SOL single-sided Bid-Ask → let fees do the work. The key is being early after pool seeding, not chasing established pools. (source: 2026-02-13_gabrielogict_2022407421461959060.md)

### Advanced Techniques
- "Tide Accumulation Strategy" (NAOJ): in bear market, use Spot LP to accumulate altcoins that don't bleed with BTC. Goal is positioning not pumping — fees finance the accumulation. Strategy: find altcoins holding up while BTC bleeds, enter Spot LP, accumulate slowly funded by swap fees. (source: 2026-02-13_naoj_2022184437212229703.md)
- Bear market DLMM article (BigEinferial): easy to execute, low risk, resilient in bearish conditions, fits lifestyle of not watching charts all day — suggests a set-and-monitor-less approach for bear. (source: 2026-02-13_bigeinferial_2022362978746798419.md)

### Risk & Monitoring
- During bear market: 0.5-1 SOL daily return on 2 SOL entries per position is achievable. Never sleep on an open position without a planned exit — one overnight crash cost -37% IL. (source: 2026-02-13_alpacaa_11_2022163221545877797.md)

---
## Batch 7 (files 31-35)

### Entry Criteria
- Bear market token selection (LYonChriSt "Reverse Flow" strategy): hunt 1-2 new tokens daily that have a profile picture on Dexscreener, live >3h, 24h volume >$1M and gradually increasing, MC >$100k. Then check: hype, DEV work, community size, DCA in/out flows, holders (1k+), SOL balances/funding, % bundlers, total fees on GMGN. "Token selection is KEY — wait patiently before LPing. No Emotions." (source: 2026-02-15_lyonchrist_2022977940670321112.md)
- Bear market entry (molu): prefer 500K+ MC, 100+ holders, $10K+ TVL. Use Bid-Ask strategy, remove Auto-Fill, supply SOL/USDC. (source: 2026-02-15_molu_2023774442816786515.md)

### Shape Selection
- "Reverse Flow" setup: 80/100/125 bins, low TVL pool, base fee 5% or volume-dependent, 80% Curve + 20% Spot SOL-only, large 90% range (246 bins) for easy Zap Out. Two positions: first at ATH 90%, second at ~50% down to support or below Supertrend — rebalance 90% if OOR to downside (switches to BidAsk). (source: 2026-02-15_lyonchrist_2022977940670321112.md)

### Exit & Profit-Taking
- "Reverse Flow" exit signals: RSI ~90, BB cross, Supertrend bullish. (source: 2026-02-15_lyonchrist_2022977940670321112.md)
- molu bear exit rule: take 5-10% profit per trade. Cut losses, don't bag hold. (source: 2026-02-15_molu_2023774442816786515.md)
- Accumulated jajajak data point: 34.46 SOL profit in 20 days during bear market using "Triangle of DLMM" approach. (source: 2026-02-15_jajajakbtc_2022954105652826263.md)

### Regime Recognition
- "Bear season" for memecoins in DLMM context is different from macro bear — memecoin volume dries up regardless of macro phase. When meme volume is dead, pivot to majors (SOL, BTC) or use bear-specific positioning strategies. (source: 2026-02-19_esseklerledans_2024441963257225630.md)
- "Heart Attack Strategy" (web3_theo) is the opposite of passive LP — fast, reactive, demands full focus. Bear market edition. Designed for traders who can monitor constantly and react quickly. (source: 2026-02-14_web3_theo_2022710808786903177.md)

### Advanced Techniques
- HawkFi automation integration: use HawkFi on Meteora pools for automation + accumulation with "Precision Curve + Rebalance" preset for specific tokens. Handles rebalancing when OOR, removing need for manual monitoring. (source: 2026-02-15_lyonchrist_2022977940670321112.md)
- Bear market article (otherw1se_x): use volatility to accumulate high-conviction assets (primarily Bitcoin) during bear — positioning strategy not flip strategy. (source: 2026-02-14_otherw1se_x_2023680972009464084.md)
- Meta-observation from wallet tracking (razzaer): tracked 50+ profitable wallets through 3 market shifts — suggests bear market edge erodes when shared publicly ("alpha dies in 48 hours"). Implies using strategies before they become mainstream. (source: 2026-02-14_razzaer_2024264556869017751.md)

---
## Batch 8 (files 36-40)

### Entry Criteria
- Bear market strategy: focus on Bid-Ask Flip positions on tokens with strong fundamentals. (source: 2026-02-16_jaypee_sol_2023307325260357813.md)
- Bear market best LP strategy for newcomers (0xMrBeefman): study everything that already exists on risk management first — education before capital deployment in bear conditions. (source: 2026-02-16_0xmrbeefman_2023317825021001926.md)

### Advanced Techniques
- DLMM fees are driven heavily by real trading volume in the bin model — capital can be maximally concentrated; choosing bins correctly is the primary lever. (source: 2026-02-17_syncthra_2023893689437733300.md)

### Regime Recognition
- February 2026 macro context: BTC dropped 25% to $60k, SOL dropped 33% to $70-$80 zone. This is characterized as the kind of extreme fear zone that still generates significant LP fees via Bid-Ask on well-chosen tokens. (source: 2026-02-15_sinag_crypto_2024032467036913772.md)
- "Thriving in Bear Market by LP": even in slow conditions, fees are better than nothing. Bear market LPs generate slower returns but consistent fee income persists regardless of market direction. (source: 2026-02-15_voidgoesbrr_2022996004245557759.md)

---
## Batch 9 (files 41-45)

### Advanced Techniques
- Bear market accumulation (magicat): use Meteora to accumulate SOL at discounted bear prices via one-sided LP. SOL at ATH ~$295, bear = discount prices. Position during bear to maximize SOL holdings for next cycle. (source: 2026-02-18_magicat_2024167257882939590.md)
- "Deep Winter" LP Strategy (MichaelZogot): use SOL-USDC LP fees as engine to lower cost basis of SOL accumulation to near zero during bear. LP with bear market volatility to DCA into SOL for 2028/29 bull market cycle. (source: 2026-02-18_michaelzogot_2024168301350248801.md)
- Strategy: LP majors (SOL, BTC) is the best bear market period approach — higher volume, more durable pools, avoids rug risk of meme tokens. (source: 2026-02-19_mikus_2024378421917147634.md)
- Bear market DCA accumulation strategy (crypto_noob17): use DLMM to DCA into favorite tokens while earning fees. Bear market framing: it's the best time to build token bags via LP, not buy-and-hold. (source: 2026-02-19_crypto_noob17_2024468518583095804.md)
- 4 SOL from 0.92 SOL in bear market (arip13741167): small bankroll, aggressive compounding via DLMM possible even in bear. Signals that small-cap starting capital can be grown significantly in bear via fee compounding. (source: 2026-02-17_arip13741167_2023656899015831854.md)

### Risk & Monitoring
- Bear market bear LP strategy from SwannyNFT: bear market has high probability of lasting through most of 2026 — design positions to accumulate as much liquidity as possible rather than swing for profit. (source: 2026-02-16_swannynft_2023367958014079131.md)
- "Lazy LP Bear Market Strategy" (bengsharksol): treat LP like a business not trading — calm under SOL price drops because position is structured for fee generation not price speculation. (source: 2026-02-20_bengsharksol_2024731655609733595.md)

---
## Batch 10 (files 46-50)

### Entry Criteria
- Bear market LP earning $70-100/day (0xyunss): uses multiple bear strategies with automations. Context: approximately $2.2T crypto market cap wiped from October 2025 through Feb 2026. Even in this environment, providing liquidity on new token pairs produces consistent daily yield. (source: 2026-02-18_0xyunss_2024035487594205522.md)
- Bear market "Lazy LP" article (bengsharksol): treats LP like a business — implies selecting established, durable pools where volume persists through bear phases rather than chasing meme runners. (source: 2026-02-20_bengsharksol_2024731655609733595.md)

### Regime Recognition
- "Bear Season" in DLMM context: macro bear has happened 3-4 times for memecoins in the last 1.5-2 years. When meme volume is absent, the bear season is effectively already here for that token class regardless of BTC price action. (source: 2026-02-19_esseklerledans_2024441963257225630.md)
- Bear market positioning thesis (MichaelZogot "Deep Winter"): entering early stage of bear market in early 2026. LP Army uses this as Positioning Phase not Loss Phase — accumulate SOL, lower cost basis via fees. (source: 2026-02-18_michaelzogot_2024168301350248801.md)
- French LP strategy (chaman_1880): based on BTC-SOL correlation analysis in extreme fear zones — worst case SOL drawdown from $120 entry is -75% (to ~$30). Strategy builds around tolerating that maximum drawdown while farming fees on the way down. SOL $120 corresponds to BTC $89k as extreme fear entry price. (source: 2026-02-21_chaman_1880_2025069076263874728.md)

### Advanced Techniques
- Jajajak "Triangle of DLMM" strategy visualization (eisbedog): video-format breakdown of the Jajajak bear market system, making it accessible for Indonesian-speaking community. The underlying strategy is one of the reference models for structured bear market DLMM positioning. (source: 2026-02-26_eisbedog_2026910389775303069.md)
- Token screening for DLMM video guide (eisbedog): dedicated video on how to screen tokens for DLMM entry in the Indonesian community — signals that token screening is considered a core skill requiring dedicated educational content. (source: 2026-02-27_eisbedog_2027245858966888610.md)

---
## Cross-Batch Summary: Key Tactical Patterns

### Shape Selection Decision Tree
1. **Stable/sideways market, correlated pair (stablecoin or LST)**: Use Curve, 6-8 bins for tight APR or ±20% for safety buffer.
2. **Sideways non-stable pair with predictable range**: Use Curve ±20%, validate via Meteora liquidity distribution chart.
3. **Volatile token, bear market, directional downside expected**: Use SOL one-sided Bid-Ask, wide range (-75% to -90%).
4. **High-volume spike on volatile token**: Add tight Curve (-10% to -15%) as overlay on top of existing BA position; close when volume drops.
5. **Bear market accumulation of majors**: SOL one-sided bid on SOL-USDC or BTC-USDC; tight range = higher fee density, treat as DCA engine.
6. **Anticipating recovery after pump-and-dump**: Dual position — token-sided for upside + SOL-sided BA at -80% for fee capture during dump.

### Exit Triggers Across Strategies
- Fee-based exit: close after accumulating 10-20% fees on position size (Alpacaa); 5-10% profit per trade (molu).
- Indicator-based exit: RSI ~90, Bollinger Band cross, Supertrend bullish flip (LYonChriSt Reverse Flow).
- Event-based exit: close tight Curve spike position when volume slows (Charanko).
- Risk-based exit: never hold through sleep in bear market without a stop plan — one overnight crash = -37% IL.
- Recovery exit: exit dual position at 2nd lower ATH post-pump recovery (gzabrielz).

### Bear Market Consensus (Feb 2026)
- Do not LP memecoins in bear — volume dies, positions bleed.
- LP majors (SOL, BTC, ETH, HYPE) for durable fee generation.
- Use LP as accumulation engine, not speculation — lower SOL cost basis through fees.
- One-sided SOL bid positions are the primary bear market shape: tight range, high fee density, acceptable outcome of accumulating SOL if price drops through.
- Position size per trade: ~2 SOL is a common entry size for degen DLMM plays with active management.
- Expected yield in bear: 0.5-1 SOL/day on 2 SOL entries (Alpacaa); $70-100/day at scale (0xyunss).

