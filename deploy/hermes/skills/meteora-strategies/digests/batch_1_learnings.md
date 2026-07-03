# Meteora DLMM Strategy Learnings Digest

Synthesized from 59 strategy reference files from lparmy.com.

---
## Batch 1 (files 1-5)

### Shape Selection
- Bid-Ask is preferred over Spot and Curve when the goal is to buy a dip using a one-sided or rebalancing setup — it concentrates more liquidity at lower bins, acting as a DCA into falling prices. When out of range to the downside, Bid-Ask incurs less loss than Spot or Curve. (source: 2025-01-04_windofblade1_1875542418747273380.md)
- Low bin-step pools (e.g., bin step 20) generate fees more frequently than large bin-step pools because price moves through many small bins, triggering more swap events per unit of price movement. A small bin-step pool covering the same range as a large one uses smaller bins (e.g., 8 bins of $25 vs. 2 bins of $100) but captures more dynamic fee events. (source: 2024-07-17_chieph_1813500977116508456.md)
- Low bin-step pools are also preferred by Jupiter routing, meaning they receive more organic volume. Your main competitor is Raydium's pool, not other DLMMs — so entering the same popular pool dilutes Raydium rather than fellow LPs. (source: 2024-07-17_chieph_1813500977116508456.md)
- When a price oscillates in a very narrow range, small bin-step pools generate fees while large-step pools sit idle waiting for the threshold to be crossed. (source: 2024-07-17_chieph_1813500977116508456.md)

### Advanced Techniques
- Bid-Ask Withdraw Strategy: Place a bid-ask at a support level targeting a specific dip (e.g., -23% from local top). As price drops, gradually withdraw the base token (not close the position) — this converts the position into accumulated bought tokens. If price rebounds, you hold tokens bought at the dip rather than selling them back through the bid-ask. Only close/sell after a satisfying rebound. (source: 2024-01-18_satsmonkes_1947407458726777098.md)
- For large-cap tokens, token appreciation from riding a rebound outperforms fee income from flipping bid-ask; therefore, the goal shifts from fee farming to accumulating tokens at the dip and capturing price upside. (source: 2024-01-18_satsmonkes_1947407458726777098.md)

### Entry Criteria
- Wait for price to reach resistance, confirm it is dumping back toward a known support level, then open bid-ask spanning from resistance down to support. The entry signal is price reaching resistance with momentum downward. (source: 2025-01-04_windofblade1_1875542418747273380.md)

---
## Batch 2 (files 6-10)

### Shape Selection
- 20/0.2% pools (bin step 20, fee 0.2%) are built for mid-to-large cap tokens ($30M–$1B market cap) with high-frequency swaps and tight ranging price action. Requires 2–3+ overlapping positions to cover sufficient range. (source: 2025-01-13_narko_1878598295121244536.md)
- 100/2% pools (bin step 100, fee 2%) are built for volatile tokens with big price swings. Need fewer swaps to become profitable due to higher per-swap fee. Suits BidAsk strategies and volatile small-cap tokens. Minimum market cap filter: $2M. (source: 2025-01-13_narko_1878598295121244536.md)
- Smaller bin steps = precision and frequent fee capture; larger bin steps = wider coverage for volatile markets. The pool fee tier is directly correlated: lower base fees pair with smaller bin steps, higher base fees pair with larger bin steps. (source: 2025-01-15_narko_1879592361543786635.md)
- For tight range fee farming, use 20 bin-step pool. For buy-the-dip DCA accumulation, use 100 bin-step pool. For very wide coverage, use 400 bin-step. Choice depends on strategy intent. (source: 2025-01-09_windofblade1_1877337952960815129.md)

### Entry Criteria
- For 20/0.2% pools: require daily trading volume > $5M and market cap > $30M. Token should exhibit ranging (not trending) price behavior. Open 3+ overlapping positions. (source: 2025-01-13_narko_1878598295121244536.md)
- For 100/2% pools: require 5-minute volume > $15k and hourly volume > $120k. Market cap minimum $2M. Token should be highly volatile. (source: 2025-01-13_narko_1878598295121244536.md)
- For 20/0.2% pools: avoid "degen" tokens; focus on tokens with established communities and real use cases to reduce rug/volume-loss risk. (source: 2025-01-13_narko_1878598295121244536.md)
- Pool selection criteria: amount of liquidity in pool (too little = no volume routed to you), fee/TVL ratio, how long token has been live. (source: 2025-01-09_windofblade1_1877337952960815129.md)
- Lower fee pools (e.g., 0.2%) attract much more volume than high fee pools (e.g., 2%), so a 0.2% pool can generate more absolute fee revenue even with lower per-swap take. (source: 2025-01-09_windofblade1_1877337952960815129.md)

### Advanced Techniques
- 20-bin strat: Open multiple (3–4) separate 20-bin positions at staggered price levels below current price to DCA into a declining asset while continuously earning fees. When a lower position goes OOR, open another position below it. With 4 positions open and token down ~36%, position can still net +7% due to accumulated fees. (source: 2025-01-08_naoj_1876814326662603149.md)
- 20-bin strat works with one-sided SOL entries (confirmed in replies). The strategy is designed for ranging markets but can continue earning even as price dips, provided new positions are opened lower. (source: 2025-01-08_naoj_1876814326662603149.md)
- For rug detection before entry: use trench.bot, rugcheck.xyz, bubblemaps.io/sol. Check for bundled launches and concentrated wallet ownership. (source: 2025-01-13_narko_1878598295121244536.md)
- Technical indicators used for pool/entry selection: RSI, MACD, Volume patterns. (source: 2025-01-13_narko_1878598295121244536.md)
- Bid-Ask Flip: DCA in with one-sided position using BidAsk, then flip — this is cited as the primary technique for 100/2% volatile pools. (source: 2025-01-13_narko_1878598295121244536.md)

---
## Batch 3 (files 11-15)

### Shape Selection
- Wide + Narrow Range Combination: When target range is very wide and uncertain if high bins will generate fees, split into two positions — cover the inner core with a narrow bin-step pool (e.g., 100 bin-step for the blue zone) and the outer wide range with a different step. This hybrid captures precise inner fees while still providing coverage further out. (source: 2025-01-19_snoop_1881056501671825668.md)
- For degen/volatile tokens (4 days old), use 200 bin-step with a bid-ask curve. A wide bin step covers the large swing range while bid-ask earns from both price directions regardless of whether price goes up or down. Example pool stats that justified entry: TVL $86k, base fee 2%, max fee 10%, daily fees $42k (daily fee/TVL ratio ~50%). (source: 2025-01-23_naoj_1882338898086613106.md)

### Risk & Monitoring
- For degen token plays, use maximum 1% of portfolio per position (e.g., 0.2 SOL from a 20 SOL portfolio). This limits damage if token rugs or volume evaporates. Discipline on position sizing is what keeps you alive in volatile plays. (source: 2025-01-23_naoj_1882338898086613106.md)
- Degen strategies require hour-by-hour monitoring — not set-and-forget. Conventional 20-bin stablecoin or established-token strategies are set-and-check. (source: 2025-01-23_naoj_1882338898086613106.md)
- Common mistake: Not continuously checking other pools for your token. Even if your current pool is generating fees, another pool may have better fee/TVL ratio or higher volume routing. Regularly audit competing pools. (source: 2025-01-21_snoop_1881786036491042823.md)

### Entry Criteria
- Entry criteria for degen tokens: token age (4 days still viable), number of holders (5k+), top-10 holders concentration (under 20–25%), liquidity burned, no mint authority, no blacklist. Volume spike that drove price up fast is the trigger. (source: 2025-01-23_naoj_1882338898086613106.md)
- Anti-Sawtooth Strategy (AST) was designed for markets where new coins tend to drop -72% within hours — a strategy built to minimize loss while still earning fees in rapidly declining markets. (source: 2025-01-27_souei_nft_1883899954189758704.md)

### Exit & Profit-Taking
- Two-path exit plan for degen bid-ask positions: (1) If token ranges long enough, target +30% profit then close position, sell accumulated tokens, take safe gains. (2) If buy momentum appears, withdraw liquidity, reenter with all tokens + fees, and flip bid-ask (now positioned to sell tokens into price recovery). (source: 2025-01-23_naoj_1882338898086613106.md)
- A bid-ask position on AAA-SOL earned 4.99% ROI in 16 hours with minimal impermanent loss even while token price dropped 60% — demonstrating that bid-ask with volume captures fees independent of price direction. (source: 2025-01-23_naoj_1882338898086613106.md)

---
## Batch 4 (files 16-20)

### Shape Selection
- Single-sided SOL 20-bin strategy: enter with only SOL (no base token), position below current price to capture price drop as DCA. A 20-bin pool covers only ~12.6% of price range per position; to cover a 50% drop, open 4 side-by-side positions and distribute SOL across them. This creates a stacked range. (source: 2025-02-05_satsmonkes_1887020242616115227.md)
- Why not use an 80-bin instead of four 20-bin positions? The bin sizes are not equivalent. A 20-bin captures far more small swaps and micro price movements, generating more fees. 20-bins also undercut Raydium pools, capturing more Jupiter routed volume. (source: 2025-02-05_satsmonkes_1887020242616115227.md)
- 20-bin strat thrives in sideways/less-volatile markets. Meteora itself promotes this as the go-to strategy for ranging conditions. (source: 2025-03-17_mikus_1901509298515324943.md)

### Risk & Monitoring
- Single-sided SOL gives much better risk-reward than 50/50 entry. Example: entered at top with single-sided SOL, took a -50% drawdown and still remained at +10% PNL due to accumulated fees. It's easier to time a top than a bottom; entering single-sided SOL avoids selling base token into a drop. (source: 2025-02-05_satsmonkes_1887020242616115227.md)
- Single-sided SOL 20-bin entry threshold: pool TVL > 100k and token market cap > 50M with good volume. If a project quickly deploys a 20-bin pool, it signals strong LP participation — this is itself a bullish signal. (source: 2025-02-05_satsmonkes_1887020242616115227.md)
- Impermanent loss management: single-sided SOL entry significantly reduces IL compared to 50/50, because you aren't holding the token that declines. (source: 2025-03-03_satsmonkes_1896660853975552125.md)

### Advanced Techniques
- RSI-based fee management for 20-bin strat: When RSI exceeds 70 on the 5-min or 15-min timeframe (depending on whether playing intraday or intraweek), swap accumulated fees back into SOL. This removes token exposure from earned fees and locks in SOL value, improving Risk-Reward. Even with -50% drawdowns, this keeps overall PNL positive. (source: 2025-02-08_satsmonkes_1888118184630464818.md)
- Combination strategy to cover massive IL from -75% pump-and-dump tokens: a specific optimization trick (referenced by Tiagogo) to stay profitable even when token drops 75%. Details are in a video; the approach covers IL while still finishing in profits. (source: 2025-02-05_tiagogo_1887257205046689803.md)
- Pool finding tip (Turkish community): 24h fee/TVL shown in Meteora UI can be misleading for newly launched tokens — use alternative methods to assess real fee velocity before committing liquidity. (source: 2025-02-16_snoop_1891137955823055183.md)
- Alpha Vault (FCFS mode): deposits lock immediately, no withdrawals — early depositors get guaranteed full allocation. Pro-rata mode: deposits can be withdrawn before deadline; if oversubscribed, only a proportional portion is used and remainder refunded. For LP entry into new launches, Pro-rata offers lower commitment risk. (source: 2025-03-24_narko_1904264900496826854.md)

### Regime Recognition
- DLMM bid-ask is designed to "take advantage of all market movements — even the harshest ones." On a Black Monday style crash, DLMM earns fees from high volume while position automatically accumulates discounted tokens via bid-ask shape. (source: 2025-04-07_tuuxx_1909318792863228267.md)
- In dry/low-volume markets where meme coins drop -72% within hours, focus on Anti-Sawtooth-type strategies designed to minimize downside while still capturing whatever fees exist. (source: 2025-01-27_souei_nft_1883899954189758704.md)

---
## Batch 5 (files 21-25)

### Entry Criteria
- Token sanity check for low-volume markets: verify token isn't a scam before deploying liquidity — look beyond price action at holder distribution, liquidity lock status, contract permissions, and community fundamentals. (source: 2025-03-06_naoj_1897708760027566562.md)
- Recommended toolset for position management: JupTrenches + MeteoraAG UI for entry/exit; GMGN for charting; UseUltraLP and Starseed for position closing; lp4fun.vercel.app for position analytics. (source: 2025-03-04_mythicalpotato_1896738642233844066.md)

---
## Batch 6 (files 26-30)

### Shape Selection
- For quick in/out on a newly launched token during the first leg up: use single-sided SOL Spot shape and keep grinding until a top presents itself. Spot is preferred here because it captures both sides of price movement symmetrically. (source: 2025-04-23_satsmonkes_1914963071908393030.md)
- For a token that has already cleared its initial launch phase and shows no nasty retracements: use Bid-Ask over a few hours to earn from both sides of price with managed risk. The distinction is: early launch = Spot; stable post-launch = Bid-Ask. (source: 2025-04-23_satsmonkes_1914963071908393030.md)
- Pool configurations across the 1–400 bin-step range all exist; the most practiced LPs find that certain configurations are far more common than others for specific token types. (source: 2025-04-15_gosha_1912251732043960557.md)

### Entry Criteria
- Opportunity scouting signal: Meteor Score 1000+ on lp4fun or metlex equivalent. At that score, immediately check chart, 5-minute volume, and number of holders. Then evaluate price action pattern recognition. (source: 2025-04-23_satsmonkes_1914963071908393030.md)
- For small-cap memes: token must have at least 100 SOL in liquidity (TVL floor). Token security check is mandatory before entry. Use the Foxtrot ETH Dashboard or LP ARMY Discord for candidate discovery. (source: 2025-04-20_michaelzogot_1913948350732177635.md)
- Profitable to enter a rug-suspected token IF you have a specific strategy to extract fees before the rug occurs. High-risk but the approach involves entry at token launch, fast fee extraction, and aggressive exit. (source: 2025-04-21_kkelebek_1914439317126308137.md)
- Copy DLMM is available as a strategy — copy established LPs' positions without managing ranges yourself. Valid passive approach. (source: 2025-05-02_tiagogo_1918325276011831463.md)

### Risk & Monitoring
- Position sizing by market cap tiers: under $1M MC = 1–2% of SOL stack; $2M–$5M MC = 5% of SOL stack; over $5M MC = 10%+ of SOL stack. Maximum single token exposure: 35% of total SOL stack. (source: 2025-04-23_satsmonkes_1914963071908393030.md)
- Current meta (2025) requires cat-like agility — move fast, rely heavily on price action for quick in/out trades. Experience compounds: 4,000+ positions opened before fully internalizing pattern recognition. (source: 2025-04-23_satsmonkes_1914963071908393030.md)

---
## Batch 7 (files 31-35)

### Shape Selection
- DAMM v2 (Dynamic Pools Beta): requires token + SOL deposited together (two-sided entry, unlike one-sided DLMM). No pool creation fee. No range to manage — fee decays exponentially over time. Fees collected in SOL only (quote token). Best setup: fee tier 6%, Dynamic Fee ON, Fee Scheduler Exponential, Collection: Quote only. (source: 2025-05-15_satsmonkes_1922859365356147008.md, 2025-05-22_razzaer_1925646306027941951.md)
- DAMM v2 vs DLMM tradeoff: DAMM v2 generates highest fees in the first 10–15 minutes of token launch (fees decay quickly after). After ~15–20 minutes post-launch, switching to DLMM becomes more profitable. DLMM suits sustained ranging; DAMM v2 suits instant launch capture. (source: 2025-05-21_narnia_1924992250724893079.md)

### Advanced Techniques
- DAMM v2 "Crackhead Strategy": Entry on Axiom for spicy tokens with real 1-min and 5-min volume (not looking for safety, looking for instability with volume). Buy 0.1 SOL of target, check if DAMM v2 pool exists — enter if yes, create if no. Refresh every 30–60 seconds. Target: MEV hit (a large MEV bot trade into your pool that generates massive fees in one transaction). Result: 1 SOL to 8 SOL in 5 days. Requires constant screen time. (source: 2025-05-22_naoj_1925383822327288048.md)
- DAMM v2 risk management: use 0.05–0.5 SOL per pool. Be prepared to open hundreds of positions. Cut aggressively on non-performing pools. Out of 25 launches: 15 failed, 13 broke even/minor profit, 2 were massive wins. Expected value skewed by the rare massive winners. (source: 2025-05-22_razzaer_1925646306027941951.md)
- DAMM v2 pool discovery benefit: scanning the trenches for early-entry DAMM v2 pools also surfaces tokens that later become good DLMM candidates, providing a two-stage advantage. (source: 2025-05-22_razzaer_1925646306027941951.md)
- Token early-entry tools for DAMM v2: Axiom Exchange (shows snipers and bundles — major edge), Solflare burner wallet for zero transaction delay. Speed is everything for DAMM v2 entry. (source: 2025-05-22_razzaer_1925646306027941951.md, 2025-05-15_satsmonkes_1922859365356147008.md)

### Entry Criteria
- DAMM v2 entry criteria: token must not rug immediately (select tokens with at least marginal survival time), enough volume (even moderate volume qualifies), and MEV activity present. Timing: the first 10–15 minutes of a launch are peak fee generation. (source: 2025-05-21_narnia_1924992250724893079.md)

### Risk & Monitoring
- mythicalpotato strategy: the "in/out" approach — fast entry and exit based on reading the market in real time. JupTrenches used for opportunity spotting, MeteoraAG for execution, Starseed for closing positions remotely. (source: 2025-05-09_seb_1920856298666475720.md)

---
## Batch 8 (files 36-40)

### Advanced Techniques
- DAMM v2 "Banana Setup" filter: look for tokens with a progressive, organic price curve after migration — called a "banana setup." Minimum volume threshold: 100k in first 5 minutes. Watch for recently migrated tokens and sort by volume/age. (source: 2025-05-22_satsmonkes_1925696178248618472.md)
- DAMM v2 rug-play opportunity: When a token rugs to near-zero with high volume, sometimes MEV bots continue trading against the near-zero pool. Entering as the sole LP at this point can be highly profitable since you're the only pool left and bots execute at high slippage into your position. (source: 2025-05-22_satsmonkes_1925696178248618472.md)
- DAMM v2 core mechanic: DAMM v2 turns MEV bots from enemies into income sources. MEV bots manipulate order books by exploiting slippage — as an LP in a DAMM v2 pool, those same slippage exploits generate fee income for you. (source: 2025-05-22_satsmonkes_1925696178248618472.md)
- Lurker Strategy for DAMM v2: Find a token that already pumped, go to Solscan, find the contract address, open DeFi Activities tab, filter by "Add Liquidity" and "Meteora DAMMv2 Program" to see which wallets added LP. Analyze their DeFi Value Distribution: $100–$1k positions = clean x5 to x20 result; $10–$100 = breakeven; < $10 = bad losses. Track high-performing wallets via Axiom watchlist alerts. (source: 2025-05-25_naoj_1926552053792252076.md)
- Wide BidAsk Strategy for volatile tokens: set a large range with BidAsk shape. Uses MeteorAI (solmeteor.ai/trending) for opportunity finding, GMGN for charting, UltraLP for position management. (source: 2025-06-11_naoj_1932688184007327753.md)

### Shape Selection
- DLMM Surf Strategy: a strategy where coins meeting specific criteria get traded in a particular pattern. Details limited in scraped text (requires images). Core concept: ride a wave pattern on the token price. (source: 2025-06-19_kkelebek_1935640211272110296.md)
- 20-bin vs 100-bin decision framework: 20-bin = tight range, more frequent fee events, better for ranging mid/large caps; 100-bin = wider coverage, better for more volatile tokens and DCA accumulation. Detailed comparison available in images. (source: 2025-06-20_kkelebek_1936005042248511610.md)
- Two-sided DLMM: both token and SOL deposited together. Each side can be independently customized. One-sided SOL positions are particularly suited for meme coins (easier to manage, avoids holding declining token). Two-sided remains the standard for stable pairs. (source: 2025-06-22_michaelzogot_1936875265659150810.md)

### Risk & Monitoring
- Before opening any position, calculate the maximum possible loss if the position goes entirely wrong. Calculate the average cost of your entry including fees paid. Mechanical engineer approach: define loss limits before entry. (source: 2025-06-21_kkelebek_1936371188848058730.md)
- Top 4 LP setups used by MichaelZogot for 90% of activity, all designed for long-term success and risk protection: repeatable, consistency-focused, loss-minimizing. Details in video. (source: 2025-06-19_michaelzogot_1935796348076302520.md)

---
## Batch 9 (files 41-45, featuring skolmbeagh's comprehensive DAMM v2 guide)

### Advanced Techniques — DAMM v2 (Detailed Guide)
- DAMM v2 fee structure: starts at 50% swap fee on launch (anti-sniper mechanism), decays exponentially over time. After 1 hour → ~20%; after 2 hours → permanently drops to minimum 6%. The most profitable window is the first 20–25 minutes. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 pool creation cost: 0.012 SOL to create + 0.01 SOL per position. Significantly lower than DLMM. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 each position is an NFT — transferable, enabling flexible liquidity ownership and remote closing. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 fee collection: can be SOL, USDC, or jointly token+SOL. Fees claimable at any time without touching the position. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 profit mechanism: fees are earned when buyers trade at much worse price than market due to high fee pool (MEV wick), or when sellers accept far below market price. Snipers at launch are the primary source — they get caught by pricing inefficiencies and the LP captures those fees. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 exit timing: exit position ~45 minutes after pool creation (when fee drops to ~20%). Also exit when DLMM pools start forming for the same token (volume migrates away from DAMM v2). Close position when market cap drops below $50k to minimize losses. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 position sizing tiers: good distribution+name only → 0.05 SOL token + ~0.07 SOL SOL (total risk ~0.12 SOL); current meta + active Twitter → 0.1–0.15 SOL; strong backing/known team → 0.2–0.3 SOL. If pool generates good fees and price hasn't pumped much, scale up to 2x. +118 SOL PnL in 45 days with average 0.4 SOL per position. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)

### Entry Criteria — DAMM v2
- DAMM v2 token filter (from skolmbeagh): token migrated within last 30 minutes (after 1 hour fees drop from ~50% to ~20%); market cap under $200k (above this, DLMM pools form and fees decrease); top-10 holders 10–35%; dev should hold no tokens; snipers < 15%; insiders < 15%; bundle wallets < 15%. Token should have active Twitter/community. Price should appear to move organically. Make entry decision within 20–30 seconds. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- DAMM v2 opportunity finding tools: Axiom Exchange pulse tab (newly migrated tokens filtered by age < 30 min, market cap 50k–300k, migrated only); separate TVL+fee dashboard for open pools at link from @gm365; @WillFoxOnline site for token activity; PnL checker using position close transaction hash; DAMMv2 wallet performance leaderboard from @jayowtrades. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)
- If a DAMM v2 pool already exists for a token with correct settings (6% fee tier, dynamic fee on, exponential scheduler), join that pool rather than creating a new one — multiple pools for same token is suboptimal. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)

### Regime Recognition
- DAMM v2 profitability is cyclical — pools can go quiet for a week then pick up again. Track the "degen-damm" channel in LP ARMY Discord for real-time alpha on which tokens are generating fees and what the current meta is. (source: 2025-06-26_skolmbeagh_1938239593964339471.md)

---
## Batch 10 (files 46-50)

### Advanced Techniques
- Passive/Autopilot DLMM: Copy DLMM bot approach — use a bot to automatically mirror positions of top LP performers, removing the need to monitor constantly. Tiagogo's updated guide covers the complete A–Z process for passive farming. (source: 2025-07-01_tiagogo_1940128565346902025.md)
- Double Martingale Bid-Ask Strategy (Chinese community): use two bid-ask pools simultaneously — one positioned to buy SOL (as token price drops) and one positioned to sell SOL (as token price rises). Earn from SOL price oscillation + fees + Meteora points. This dual-sided bid-ask structure profits from both upward and downward moves. (source: 2025-07-01_westbro04829652_1952301995672658369.md)
- mythicalpotato's DLMM philosophy: put liquidity tight (concentrated in a very narrow range). A strategy is only proven to work if it is repeatable. When closing a DLMM position, use specific technique to avoid being dumped on by bots (shown in video). (source: 2025-07-03_mythicalpotato_1940776819734774098.md, 2025-07-07_mythicalpotato_1942224897528504375.md)
- Major token launch preparation (e.g., $PUMP ICO): close all standard memecoin-SOL LP positions by the day before the launch, to avoid being caught in a large IL event from sudden capital rotation. After Trump launch, SOL spiked — if similar volume occurs, set up a SOL/USDC DLMM position to capture that volatility. Post-launch bid-ask setup is a potential play on the new token. (source: 2025-07-09_meteorafr_1943021245324214466.md)
- Alpha Vaults explained by gosha: pre-launch mechanism that buys tokens before public sale at average pooled price. Not directly related to day-to-day LP but relevant for token launches that LPs participate in pre-launch. (source: 2025-07-06_gosha_1941943359238463823.md)

### Shape Selection
- Dynamic pool configuration switching based on price phase (xxq's $TRUMP strategy): Phase 1 (launch/high volatility) — use 100 bin-step, 1% fee pool (highest TVL = most volume routing); Phase 2 (price stabilizes) — switch to 50 bin-step, 0.1% fee pool to capture fee income quickly from ranging action. Adapt pool selection to match the current price phase, not just static conditions. (source: 2025-07-10_xxq_jup_1880971880909480061.md)

---
## Batch 11 (files 51-59)

### Risk & Monitoring — Security
- Security routine for avoiding scam pools: always copy the contract address from the chart directly. Then open the DLMM pool page and verify the chart shown there matches the expected organic pattern. Never skip this cross-check. (source: 2025-07-10_satsmonkes_1943138849162739938.md)
- Token filtering checklist before DLMM entry (GMGN filters): Blacklist check, Top 10 holders visible, NoMint, Burnt liquidity, Insiders 0–5%. This eliminates duplicate tokens and wrong contract addresses before deeper analysis. (source: 2025-07-10_satsmonkes_1943138849162739938.md)
- LP Army's 5 steps to avoid rug pools: permissionless pools can be created by bad actors. Know where to look to identify manipulated/rug pools. Details in video. (source: 2025-07-09_lparmy_1942882162631704579.md)
- Token launch LP risk: one mistake during a major launch event can lead to total wipeout. Prepare specific safety measures before any high-volatility launch (e.g., $PUMP). Token launches are high opportunity but also highest risk moments. (source: 2025-07-14_lparmy_1944742191320142027.md)

### Exit & Profit-Taking
- Meteora DLMM is not only a fee-generation tool — it is also a systematic profit-taking tool. Use bid-ask or single-sided positions specifically structured to take profits on SOL or memecoins while simultaneously generating fees. This reframes DLMM from passive income to active profit crystallization. (source: 2025-07-11_tiagogo_1943681855691071619.md)
- LP Army's molu strategy — "Pros/Psychos" two-strategy approach: Everyday Strategy uses LP Army Discord (degen-dlmm channel) for caller-based entries. Two-strategy result: ~$700 profit in 13 minutes. Token discovery through community calls, not solo scanning. (source: 2025-07-10_molu_1943341102196539628.md)

### Regime Recognition
- Post-pump play framework (UnifAI community guide): The DLMM model allows structured strategies to survive post-pump volatility — not chasing pumps but using LP positions to earn from the chaos after the hype. Applicable when a token has already pumped and now shows high volume with price oscillating. (source: 2025-07-17_unifai_1945949689200931070.md)
- Chinese LP community consensus (szu_jason): Every LPer is a "retail merchant" in the market. If your win rate cannot reach 90%+, consider whether DLMM LP is the right vehicle for you — if not, simply buy/sell your preferred tokens instead. Know when to defer to specialists. (source: 2025-07-16_szu_jason_1945476989982495154.md)

---
## Cross-Batch Key Patterns Summary

### Shape Selection Decision Tree
1. **Ranging mid/large cap (MC > $30M, daily vol > $5M, 20-bin pool TVL > 100k)**: 20-bin spot/bid-ask, single-sided SOL, multiple stacked positions
2. **Volatile small-cap (MC $2M–$30M, 5-min vol > $15k)**: 100-bin or 200-bin, bid-ask, one-sided entry
3. **New token launch (< 30 min post-migration, MC < $200k)**: DAMM v2 with 6%/exponential/dynamic fee settings
4. **High-volatility degen play with wide price range**: Bid-Ask on 200-bin; position sizing 0.1–1% of stack
5. **Major token launch stabilization phase**: 100-bin 1% fee (launch) → 50-bin 0.1% fee (stabilization)
6. **Sideways/low-volatility market**: 20-bin strat with stacked positions is optimal; DAMM v2 may be quiet

### Exit Signal Framework
1. RSI > 70 on 5-min or 15-min → swap fees back to SOL (lock in gains, reduce token exposure)
2. DAMM v2 position: exit 45 minutes post-creation (fee drops to ~20%) or when MC drops below $50k
3. Bid-ask degen play: exit at +30% profit OR flip to buy-side on confirmed buy momentum
4. Token going OOR down: reopen position lower if fees cover downside; otherwise close if token fundamentals deteriorated
5. Major launch event approaching: close all standard memecoin-SOL positions to avoid IL from capital rotation

### OOR Recovery Decision
1. Price dropped below range: open new 20-bin position below; continue earning fees on lower positions
2. Price dropped significantly (-36%): with 3–4 stacked positions open, still net positive due to fees — wait patiently
3. Bid-ask OOR (price above range): position has fully converted to token — decide whether to ride price upside or exit
4. Bid-ask OOR (price below range): position has fully converted to SOL — close and redeploy lower

