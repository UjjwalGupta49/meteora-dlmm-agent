import { Connection, PublicKey } from "@solana/web3.js";

export const DEFAULT_RPC_URL = "https://api.mainnet-beta.solana.com";
export const DEFAULT_POOL = "ARwi1S4DaiTG5DX7S4M4ZsrXqpMD1MrTmbu9ue2tpmEq";

export type Args = Record<string, string>;

export function parseArgs(argv: string[]): Args {
  const args: Args = {};
  for (let i = 0; i < argv.length; i += 1) {
    const token = argv[i];
    if (!token.startsWith("--")) {
      continue;
    }

    const key = token.slice(2);
    const next = argv[i + 1];
    if (!next || next.startsWith("--")) {
      args[key] = "true";
      continue;
    }

    args[key] = next;
    i += 1;
  }

  return args;
}

export function getStringArg(args: Args, key: string, fallback?: string): string {
  const value = args[key] ?? fallback;
  if (!value) {
    throw new Error(`Missing required argument --${key}`);
  }
  return value;
}

export function getNumberArg(args: Args, key: string, fallback?: number): number {
  const raw = args[key] ?? (fallback !== undefined ? String(fallback) : undefined);
  if (raw === undefined) {
    throw new Error(`Missing required argument --${key}`);
  }
  const value = Number(raw);
  if (!Number.isFinite(value)) {
    throw new Error(`Argument --${key} must be a number. Received: ${raw}`);
  }
  return value;
}

export function toPublicKey(value: string): PublicKey {
  return new PublicKey(value);
}

export function createConnection(args: Args): Connection {
  const rpcUrl = args.rpcUrl ?? process.env.SOLANA_RPC_URL ?? DEFAULT_RPC_URL;
  return new Connection(rpcUrl, { commitment: "confirmed" });
}

export function printJson(result: unknown): void {
  console.log(JSON.stringify(result, null, 2));
}

export function exitWithError(error: unknown): never {
  const message = error instanceof Error ? error.message : String(error);
  printJson({ ok: false, error: message });
  process.exit(1);
}
