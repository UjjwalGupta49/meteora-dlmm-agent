import DLMM from "@meteora-ag/dlmm";
import { DEFAULT_POOL, createConnection, exitWithError, getNumberArg, getStringArg, parseArgs, printJson, toPublicKey } from "./_common";

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  const poolAddress = getStringArg(args, "pool", DEFAULT_POOL);
  const leftBins = getNumberArg(args, "leftBins", 5);
  const rightBins = getNumberArg(args, "rightBins", 5);

  const connection = createConnection(args);
  const pool = await DLMM.create(connection, toPublicKey(poolAddress));

  const [activeBin, feeInfo, around, binArrays] = await Promise.all([
    pool.getActiveBin(),
    Promise.resolve(pool.getFeeInfo()),
    pool.getBinsAroundActiveBin(leftBins, rightBins),
    pool.getBinArrays(),
  ]);

  printJson({
    ok: true,
    action: "pool-snapshot",
    pool: poolAddress,
    activeBin: {
      binId: activeBin.binId,
      pricePerToken: activeBin.pricePerToken,
      xAmount: activeBin.xAmount,
      yAmount: activeBin.yAmount,
    },
    feeInfo: {
      baseFeeRatePercentage: feeInfo.baseFeeRatePercentage?.toString?.() ?? null,
      maxFeeRatePercentage: feeInfo.maxFeeRatePercentage?.toString?.() ?? null,
      protocolFeePercentage: feeInfo.protocolFeePercentage?.toString?.() ?? null,
    },
    binsAroundActive: {
      activeBin: around.activeBin,
      totalBins: around.bins.length,
      sample: around.bins.slice(0, 3),
    },
    totalBinArrays: binArrays.length,
  });
}

main().catch(exitWithError);
