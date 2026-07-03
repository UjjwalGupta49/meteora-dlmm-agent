import DLMM from "@meteora-ag/dlmm";
import { DEFAULT_POOL, createConnection, exitWithError, getStringArg, parseArgs, printJson, toPublicKey } from "./_common";

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  const poolAddress = getStringArg(args, "pool", DEFAULT_POOL);
  const user = getStringArg(args, "user", "11111111111111111111111111111111");

  const connection = createConnection(args);
  const pool = await DLMM.create(connection, toPublicKey(poolAddress));
  const result = await pool.getPositionsByUserAndLbPair(toPublicKey(user));

  const simplified = result.userPositions.map((position: any) => ({
    publicKey: position.publicKey?.toBase58?.() ?? null,
    lowerBinId: position.positionData?.lowerBinId ?? null,
    upperBinId: position.positionData?.upperBinId ?? null,
    totalXAmount: position.totalXAmount?.toString?.() ?? null,
    totalYAmount: position.totalYAmount?.toString?.() ?? null,
  }));

  printJson({
    ok: true,
    action: "user-positions",
    pool: poolAddress,
    user,
    activeBinId: result.activeBin?.binId ?? null,
    positionCount: simplified.length,
    positions: simplified,
  });
}

main().catch(exitWithError);
