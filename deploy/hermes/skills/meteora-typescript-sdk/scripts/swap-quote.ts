import DLMM from "@meteora-ag/dlmm";
import BN from "bn.js";
import { DEFAULT_POOL, createConnection, exitWithError, getNumberArg, getStringArg, parseArgs, printJson, toPublicKey } from "./_common";

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  const poolAddress = getStringArg(args, "pool", DEFAULT_POOL);
  const inAmount = getStringArg(args, "inAmount", "1000000");
  const swapForY = (args.swapForY ?? "true").toLowerCase() === "true";
  const slippageBps = getStringArg(args, "slippageBps", "100");
  const binArrayCount = getNumberArg(args, "binArrayCount", 5);
  const maxExtraBinArrays = getNumberArg(args, "maxExtraBinArrays", 2);

  const connection = createConnection(args);
  const pool = await DLMM.create(connection, toPublicKey(poolAddress));
  const binArrays = await pool.getBinArrayForSwap(swapForY, binArrayCount);
  const quote = pool.swapQuote(
    new BN(inAmount),
    swapForY,
    new BN(slippageBps),
    binArrays,
    false,
    maxExtraBinArrays,
  );

  const quoteAny = quote as any;
  printJson({
    ok: true,
    action: "swap-quote",
    pool: poolAddress,
    request: {
      inAmount,
      swapForY,
      slippageBps,
      binArrayCount,
      maxExtraBinArrays,
    },
    quote: {
      consumedInAmount: quoteAny.consumedInAmount?.toString?.() ?? null,
      outAmount: quoteAny.outAmount?.toString?.() ?? null,
      minOutAmount: quoteAny.minOutAmount?.toString?.() ?? null,
      fee: quoteAny.fee?.toString?.() ?? null,
      protocolFee: quoteAny.protocolFee?.toString?.() ?? null,
      priceImpact: quoteAny.priceImpact?.toString?.() ?? null,
      binArraysPubkeyCount: Array.isArray(quoteAny.binArraysPubkey) ? quoteAny.binArraysPubkey.length : null,
    },
  });
}

main().catch(exitWithError);
