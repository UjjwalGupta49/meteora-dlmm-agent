import DLMM from "@meteora-ag/dlmm";
import { PublicKey } from "@solana/web3.js";
import { DEFAULT_POOL, createConnection, exitWithError, getNumberArg, parseArgs, printJson } from "./_common";

const SECOND_POOL = "EERyaauxDScQVU7VCXX4eLMmSQvz2wdpHA4JtrMRw1w9";

async function main(): Promise<void> {
  const args = parseArgs(process.argv.slice(2));
  const copies = getNumberArg(args, "copies", 2);
  const providedPools = args.pools
    ? args.pools.split(",").map((value) => value.trim()).filter(Boolean)
    : [DEFAULT_POOL, SECOND_POOL];
  const fallbackPools = [DEFAULT_POOL, SECOND_POOL];
  const resolvedPools = Array.from({ length: copies }, (_, index) => {
    const candidate = providedPools[index] ?? fallbackPools[index % fallbackPools.length];
    return new PublicKey(candidate);
  });

  const connection = createConnection(args);
  const pools = await DLMM.createMultiple(connection, resolvedPools);

  printJson({
    ok: true,
    action: "create-multiple",
    requested: copies,
    returned: pools.length,
    pools: pools.map((pool: any) => ({
      address: pool.pubkey?.toBase58?.() ?? pool.lbPair?.publicKey?.toBase58?.() ?? DEFAULT_POOL,
      activeId: pool.lbPair?.activeId?.toString?.() ?? null,
      tokenXMint: pool.lbPair?.tokenXMint?.toBase58?.() ?? null,
      tokenYMint: pool.lbPair?.tokenYMint?.toBase58?.() ?? null,
    })),
  });
}

main().catch(exitWithError);
