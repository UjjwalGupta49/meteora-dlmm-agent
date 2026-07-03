# Method Routing

Use this file to map user intent to Meteora DLMM TypeScript SDK methods.
Primary source: `references/source/typescript-sdk/sdk-functions.md`.

## Read-Only Pool Inspection

- Pool instance: `create`
- Multiple pool instances: `createMultiple`
- Active state: `getActiveBin`, `getFeeInfo`, `getBinArrays`, `refetchStates`
- Bin views: `getBinsAroundActiveBin`, `getBinsBetweenMinAndMaxPrice`, `getBinsBetweenLowerAndUpperBound`

Use script: `scripts/pool-snapshot.ts` and `scripts/create-multiple-pools.ts`.

## Quote And Simulation

- Swap prep: `getBinArrayForSwap`
- Quote exact in: `swapQuote`
- Quote exact out: `swapQuoteExactOut`
- Price conversion helpers: `toPricePerLamport`, `fromPricePerLamport`

Use script: `scripts/swap-quote.ts`.

## User/Position Queries

- User positions in current pool: `getPositionsByUserAndLbPair`
- Specific position: `getPosition`
- All user positions across pools: `getAllLbPairPositionsByUser`

Use script: `scripts/user-positions.ts`.

## Transaction Building (Do Not Send By Default)

- Pool creation: `createCustomizablePermissionlessLbPair`, `createCustomizablePermissionlessLbPair2`, `createLbPair`, `createLbPair2`
- Liquidity actions: `initializePositionAndAddLiquidityByStrategy`, `addLiquidityByStrategy`, `removeLiquidity`, `seedLiquidity`, `seedLiquiditySingleBin`
- Trading actions: `swap`, `swapWithPriceImpact`, `swapExactOut`
- Reward/fee claims: `claimLMReward`, `claimAllLMRewards`, `claimSwapFee`, `claimAllSwapFee`, `claimAllRewards`, `claimAllRewardsByPosition`
- Position close: `closePosition`, `closePositionIfEmpty`
- Admin/status actions: `setPairStatus`, `setPairStatusPermissionless`, `setActivationPoint`, `syncWithMarketPrice`

Start from `references/typescript-action-templates.md` and adapt parameters to the user request.

## Pair Discovery And Existence Checks

- Find customizable pair: `getCustomizablePermissionlessLbPairIfExists`
- Find pair with full params: `getPairPubkeyIfExists`
- Read lock info: `getLbPairLockInfo`
- Read preset params: `getAllPresetParameters`
