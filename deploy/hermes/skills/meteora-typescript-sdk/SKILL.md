---
name: meteora-typescript-sdk-actions
description: Meteora DLMM TypeScript SDK execution guide for selecting correct SDK methods, generating and running TypeScript scripts, and returning structured outputs back to the agent. Use when requests mention Meteora, DLMM, @meteora-ag/dlmm, Solana pool/position/swap actions, or ask for executable TypeScript code that performs SDK actions.
---

# Meteora TypeScript SDK Actions

Use this skill to map user intent to Meteora DLMM TypeScript SDK methods, run scripts, and return structured JSON outputs.

## Use Local Sources First (Primary Truth)

Use these local files as source of truth before external browsing:
- `references/source/OVERVIEW.md`
- `references/source/typescript-sdk/getting-started.md`
- `references/source/typescript-sdk/sdk-functions.md`

Load only the minimal sections needed for the current task.

## Additional References (Load On Demand)

Use these for domain-specific context after checking core SDK docs:
- `references/method-routing.md`: intent-to-method mapping.
- `references/typescript-action-templates.md`: starter snippets for new scripts.
- `references/dlmm-api-reference.md`: broader DLMM API endpoints and data context.
- `references/strategy-guide.md`: positioning/strategy selection context.
- `references/trading-bot.md`: bot-oriented automation and execution patterns.
- `references/troubleshooting.md`: common failure modes and fixes.
- `references/fee-strcuture.md`: fee model notes and interpretation.

## Examples Index

Prefer these examples before creating new ad-hoc code:
- `examples/add-liquidity.md`: practical liquidity add flow and parameterization.
- `examples/claim-fees.md`: claim fee/reward workflow patterns.

## Route Intent To Methods

- Use `references/method-routing.md` to map user actions to SDK methods.
- Use `references/typescript-action-templates.md` when creating one-off scripts.
- Use `examples/*.md` when the user asks for concrete implementation flows.
- Prefer examples in this file for common DLMM patterns.

## Execution Workflow

1. Classify the request as `read-only`, `quote/simulation`, `build-transaction`, or `send-transaction`.
2. Pick methods from `references/method-routing.md`.
3. Prefer an existing tested script from `scripts/`.
4. If no script fits, create a focused script in `scripts/` from templates and adapt parameters.
5. Run the script and capture JSON output.
6. For write actions, build transactions by default and only send when explicitly requested.
7. Return validated output plus short interpretation.

## Run Tested Scripts

Run from `scripts/`:

```bash
npm install
npm run create-multiple -- --copies 2
npm run pool-snapshot -- --pool ARwi1S4DaiTG5DX7S4M4ZsrXqpMD1MrTmbu9ue2tpmEq --leftBins 3 --rightBins 3
npm run swap-quote -- --pool ARwi1S4DaiTG5DX7S4M4ZsrXqpMD1MrTmbu9ue2tpmEq --inAmount 1000000 --swapForY true --slippageBps 100
npm run user-positions -- --pool ARwi1S4DaiTG5DX7S4M4ZsrXqpMD1MrTmbu9ue2tpmEq --user 11111111111111111111111111111111
```

## Script Output Contract (Required)

Return machine-friendly JSON from scripts using this pattern:
- `ok`: boolean
- `action`: short action id
- `request`: normalized request fields
- `data` or domain fields (for successful responses)
- `error` (for failures)

Use this output directly as agent context.

## Safety Rules

- Build transactions by default for write actions; do not send unless the user explicitly asks.
- Require explicit wallet/signer context before any send.
- Keep slippage, amounts, and pool addresses explicit in command arguments.
- Re-run scripts after editing and report command + result.

## DLMM SDK Examples (Copy And Adapt)

These examples are aligned with local `sdk-functions.md` signatures and use a Solana Kit-first style.

Important interop rule:
- Use `@solana/kit` for RPC, addresses, and signer generation.
- Use `@solana/compat` only at the DLMM boundary because current DLMM signatures accept legacy key/address/connection types.

### 1) Basic Setup

```ts
import DLMM from "@meteora-ag/dlmm";
import { createSolanaRpc, createSolanaRpcSubscriptions, address } from "@solana/kit";
import { toLegacyPublicKey } from "@solana/compat";

const rpcUrl = "https://api.mainnet-beta.solana.com";
const wsUrl = "wss://api.mainnet-beta.solana.com";
const rpc = createSolanaRpc(rpcUrl);
const rpcSubscriptions = createSolanaRpcSubscriptions(wsUrl);
await rpc.getSlot().send(); // quick health check

const poolAddress = address("ARwi1S4DaiTG5DX7S4M4ZsrXqpMD1MrTmbu9ue2tpmEq");
const legacyPoolAddress = toLegacyPublicKey(poolAddress);

// Provide this from your runtime boundary.
// Keep legacy conversion in one adapter module.
const legacyConnection = dlmmLegacyConnection;

// Create DLMM instance for one pool
const dlmmPool = await DLMM.create(legacyConnection, legacyPoolAddress);

// Create multiple pool instances
const dlmmPools = await DLMM.createMultiple(legacyConnection, [
  legacyPoolAddress,
  toLegacyPublicKey(address("EERyaauxDScQVU7VCXX4eLMmSQvz2wdpHA4JtrMRw1w9")),
]);
```

### 2) Core Pool Reads

```ts
const activeBin = await dlmmPool.getActiveBin();
console.log("Active Bin ID:", activeBin.binId);
console.log("Price:", activeBin.pricePerToken);
console.log("X Amount:", activeBin.xAmount.toString());
console.log("Y Amount:", activeBin.yAmount.toString());

const { activeBin: aroundActiveId, bins: surroundingBins } = await dlmmPool.getBinsAroundActiveBin(10, 10);
console.log("Around active bin:", aroundActiveId, "bins:", surroundingBins.length);

const bounded = await dlmmPool.getBinsBetweenLowerAndUpperBound(activeBin.binId - 10, activeBin.binId + 10);
console.log("Bounded bins:", bounded.bins.length);
```

### 3) Price Conversion Helpers

```ts
const lamportPrice = dlmmPool.toPricePerLamport(21.23);
const realPrice = dlmmPool.fromPricePerLamport(Number(lamportPrice));
console.log({ lamportPrice, realPrice });
```

Version note:
- Some SDK versions may expose additional bin/price helpers (for example `getPriceOfBinByBinId`, `getBinIdFromPrice`). If present in your installed package, they can be used the same way as read-only conversions.

```ts
// Version-dependent helpers (only if your installed SDK exports them)
const maybePrice = (dlmmPool as any).getPriceOfBinByBinId?.(activeBin.binId);
const maybeBinId = (dlmmPool as any).getBinIdFromPrice?.(21.23, true); // true = round down
console.log({ maybePrice, maybeBinId });
```

### 4) Swap Quote And Swap Transaction

```ts
import BN from "bn.js";
import { address } from "@solana/kit";
import { toLegacyPublicKey } from "@solana/compat";

const swapAmount = new BN("1000000"); // 1 token at 6 decimals
const swapForY = true;
const slippageBps = new BN("100"); // 1%

const binArrays = await dlmmPool.getBinArrayForSwap(swapForY, 5);
const quote = dlmmPool.swapQuote(swapAmount, swapForY, slippageBps, binArrays, false, 2);

console.log("Amount In:", quote.consumedInAmount.toString());
console.log("Amount Out:", quote.outAmount.toString());
console.log("Min Out:", quote.minOutAmount.toString());
console.log("Price Impact:", quote.priceImpact.toString());
console.log("Fee:", quote.fee.toString());

const tokenXMint = dlmmPool.lbPair.tokenXMint;
const tokenYMint = dlmmPool.lbPair.tokenYMint;
const userAddress = address("REPLACE_WITH_USER");
const userPublicKey = toLegacyPublicKey(userAddress);

// Build swap tx (do not send by default)
const swapTx = await dlmmPool.swap({
  inToken: tokenXMint,
  outToken: tokenYMint,
  inAmount: swapAmount,
  minOutAmount: quote.minOutAmount,
  lbPair: dlmmPool.pubkey,
  user: userPublicKey,
  binArraysPubkey: quote.binArraysPubkey,
});
```

### 5) Liquidity Management

```ts
import BN from "bn.js";
import { StrategyType } from "@meteora-ag/dlmm";
import { address, generateKeyPairSigner } from "@solana/kit";
import { toLegacyKeypair, toLegacyPublicKey } from "@solana/compat";

const userAddress = address("REPLACE_WITH_USER");
const userPublicKey = toLegacyPublicKey(userAddress);
const positionSigner = await generateKeyPairSigner();
const positionKeypair = await toLegacyKeypair(positionSigner);
const activeBin = await dlmmPool.getActiveBin();

// Get user positions in this pool
const positionResult = await dlmmPool.getPositionsByUserAndLbPair(userPublicKey);
const firstPosition = positionResult.userPositions[0];

// Initialize new position + add liquidity
const initTx = await dlmmPool.initializePositionAndAddLiquidityByStrategy({
  positionPubKey: positionKeypair.publicKey,
  totalXAmount: new BN("100000000"),
  totalYAmount: new BN("100000000"),
  strategy: {
    minBinId: activeBin.binId - 10,
    maxBinId: activeBin.binId + 10,
    strategyType: StrategyType.SpotBalanced,
  },
  user: userPublicKey,
  slippage: 1,
});

// Add liquidity to existing position
const addTx = await dlmmPool.addLiquidityByStrategy({
  positionPubKey: firstPosition.publicKey,
  totalXAmount: new BN("50000000"),
  totalYAmount: new BN("50000000"),
  strategy: {
    minBinId: activeBin.binId - 5,
    maxBinId: activeBin.binId + 5,
    strategyType: StrategyType.SpotBalanced,
  },
  user: userPublicKey,
  slippage: 1,
});

// Remove 100% in position range
const removeTx = await dlmmPool.removeLiquidity({
  user: userPublicKey,
  position: firstPosition.publicKey,
  fromBinId: firstPosition.positionData.lowerBinId,
  toBinId: firstPosition.positionData.upperBinId,
  bps: new BN("10000"),
  shouldClaimAndClose: true,
});
```

### 6) Claim Fees And Rewards

```ts
import { address } from "@solana/kit";
import { toLegacyPublicKey } from "@solana/compat";

const userPublicKey = toLegacyPublicKey(address("REPLACE_WITH_USER"));
const positionResult = await dlmmPool.getPositionsByUserAndLbPair(userPublicKey);
const firstPosition = positionResult.userPositions[0];

// Claim fee for one position
const claimFeeTx = await dlmmPool.claimSwapFee({
  owner: userPublicKey,
  position: firstPosition,
});

// Claim all swap fees
const claimAllFeeTxs = await dlmmPool.claimAllSwapFee({
  owner: userPublicKey,
  positions: positionResult.userPositions,
});

// Claim LM reward for one position
const claimLmTx = await dlmmPool.claimLMReward({
  owner: userPublicKey,
  position: firstPosition,
});

// Claim all rewards (fees + LM)
const claimAllRewardsTxs = await dlmmPool.claimAllRewards({
  owner: userPublicKey,
  positions: positionResult.userPositions,
});
```

Version note:
- Some SDK versions expose static claimable helpers (for example `DLMM.getClaimableSwapFee`, `DLMM.getClaimableLMReward`). Use them only when present in your installed package typings.

```ts
import DLMM from "@meteora-ag/dlmm";

// Version-dependent static helpers
const positionPubkey = firstPosition.publicKey;
const claimableSwapFee = await (DLMM as any).getClaimableSwapFee?.(connection, positionPubkey);
const claimableLmReward = await (DLMM as any).getClaimableLMReward?.(connection, positionPubkey);
console.log({ claimableSwapFee, claimableLmReward });
```

### 7) StrategyType Reference

Common strategy variants used in DLMM examples:

```ts
StrategyType.SpotOneSide
StrategyType.CurveOneSide
StrategyType.BidAskOneSide
StrategyType.SpotBalanced
StrategyType.CurveBalanced
StrategyType.BidAskBalanced
StrategyType.SpotImBalanced
StrategyType.CurveImBalanced
StrategyType.BidAskImBalanced
```

If your installed package exports a different set, trust the local package typings.

## Adding New Scripts

When adding any script under `scripts/`:
1. Keep arguments explicit (`--pool`, `--user`, `--inAmount`, etc.).
2. Return structured JSON.
3. Run the script at least once with real parameters.
4. Keep method usage aligned to `references/source/typescript-sdk/sdk-functions.md`.
