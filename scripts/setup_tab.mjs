// create a funded tab for an external agent (MCP server) to spend from
import 'dotenv/config';
import {
  createPublicClient, createWalletClient, http, parseAbi, keccak256, toHex, formatUnits,
} from 'viem';
import { privateKeyToAccount } from 'viem/accounts';
import fs from 'node:fs';

const RPC = process.env.RPC_URL || 'http://127.0.0.1:8546';
const CHAIN_ID = Number(process.env.CHAIN_ID || 44005);
const METER = process.env.METER;
const TOKEN = process.env.TOKEN;
const FUNDER_KEY = process.env.FUNDER_KEY
  || '0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80'; // anvil #0
const PROVIDER_KEY = process.env.PROVIDER_KEY
  || '0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d'; // anvil #1

const meterAbi = parseAbi([
  'function openTab(bytes32 tabId, address provider, uint128 cap, uint128 pricePerCall, uint64 validUntil)',
  'function getTab(bytes32 tabId) view returns (address payer, address provider, uint128 cap, uint128 pricePerCall, uint128 spent, uint64 validUntil, bool closed)',
]);
const tokenAbi = parseAbi([
  'function mint(address,uint256)',
  'function approve(address,uint256) returns (bool)',
  'function balanceOf(address) view returns (uint256)',
]);

const chain = {
  id: CHAIN_ID,
  name: 'aevum-local',
  nativeCurrency: { name: 'tQDAY', symbol: 'tQDAY', decimals: 18 },
  rpcUrls: { default: { http: [RPC] } },
};

const pub = createPublicClient({ chain, transport: http(RPC) });
const funder = privateKeyToAccount(FUNDER_KEY);
const provider = privateKeyToAccount(PROVIDER_KEY);
const funderWallet = createWalletClient({ account: funder, chain, transport: http(RPC) });

// agent identity is created once and reused
const agentFile = 'D:\\ai\\projects\\openminion-meter\\agent_key.json';
let agentKey;
if (fs.existsSync(agentFile)) {
  agentKey = JSON.parse(fs.readFileSync(agentFile, 'utf8')).privateKey;
} else {
  const { generatePrivateKey } = await import('viem/accounts');
  agentKey = generatePrivateKey();
  fs.writeFileSync(agentFile, JSON.stringify({ privateKey: agentKey }, null, 2));
}
const agent = privateKeyToAccount(agentKey);
const agentWallet = createWalletClient({ account: agent, chain, transport: http(RPC) });

const MINT = 10_000_000n; // 10 tUSD8
const CAP = 100_000n; // 0.1 tUSD8
const PRICE = 25_000n; // 0.025 tUSD8 per call -> 4 calls

const mintHash = await funderWallet.writeContract({
  address: TOKEN, abi: tokenAbi, functionName: 'mint', args: [agent.address, MINT],
});
await pub.waitForTransactionReceipt({ hash: mintHash });

const approveHash = await agentWallet.writeContract({
  address: TOKEN, abi: tokenAbi, functionName: 'approve', args: [METER, CAP],
});
await pub.waitForTransactionReceipt({ hash: approveHash });

const tabId = keccak256(toHex(`openminion:${agent.address}:${Date.now()}`));
const validUntil = BigInt(Math.floor(Date.now() / 1000) + 86400);
const openHash = await agentWallet.writeContract({
  address: METER, abi: meterAbi, functionName: 'openTab',
  args: [tabId, provider.address, CAP, PRICE, validUntil],
});
await pub.waitForTransactionReceipt({ hash: openHash });

const tab = await pub.readContract({
  address: METER, abi: meterAbi, functionName: 'getTab', args: [tabId],
});
const bal = await pub.readContract({
  address: TOKEN, abi: tokenAbi, functionName: 'balanceOf', args: [agent.address],
});

console.log(JSON.stringify({
  agent: agent.address,
  provider: provider.address,
  tabId,
  cap: formatUnits(tab[2], 6),
  pricePerCall: formatUnits(tab[3], 6),
  validUntil: String(tab[5]),
  agentBalance: formatUnits(bal, 6),
  openTx: openHash,
}, null, 2));