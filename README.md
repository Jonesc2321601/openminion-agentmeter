# AgentMeter on OpenMinion

An OpenMinion agent that **buys its own data**: every market number in its answer
comes from a paid HTTP 402 call that settles on-chain first, and the agent is
never given gas money or an API key.

Built for the Cortensor Mainnet Full Alpha builder round (OpenMinion 0.1 SDK).

## What the agent can do

| tool | what it does |
|---|---|
| `meter_query(symbol)` | buys one market snapshot (price, 1h/24h/7d change, market cap, volume, rank) and returns the settlement tx hash |
| `meter_balance()` | reads the remaining budget of the tab |
| `meter_quote()` | reads the price per call before spending |

The spend limit is enforced **on-chain**, not by the agent: the payer opens a tab
with a hard `cap`, the provider charges `pricePerCall` per request, and the meter
contract rejects the 5th call once `cap` is exhausted. The agent literally cannot
overspend, even if the model hallucinates "just one more query".

## Architecture

```
OpenMinion agent (qwen2.5-0.5b, local llama.cpp)
   │  MCP (streamable HTTP)
   ▼
AgentMeter MCP server  ──HTTP 402──▶  meter402 service  ──charge()──▶  Meter.sol
   meter_query / meter_balance           (Node, viem)                  (EIP-3009 tabs)
```

* `mcp_server/meter_mcp.py` — MCP server (Python, `mcp` 2.x `MCPServer`).
* `src/openminion/tools/meter_query.py` — the same tool written as a native
  OpenMinion `Tool` subclass (see "What broke" below for why MCP is the path
  that actually worked).
* `skills/metered-data/SKILL.md` — the operating rules handed to the agent.
* `scripts/setup_tab.mjs` — creates a fresh agent key, funds it, opens a tab.

## Run it

```bash
# 1. chain + contract (anvil, chain id 44005 like Aevum testnet)
anvil --chain-id 44005 --hardfork shanghai --port 8546
forge script script/DeployLocal.s.sol --rpc-url http://127.0.0.1:8546 \
      --private-key $ANVIL_KEY --broadcast

# 2. create the agent + funded tab (writes agent_key.json)
node service/setup-tab-openminion.mjs

# 3. the paid API
PORT=8787 node service/meter402.mjs

# 4. the MCP surface
METER_API_URL=http://127.0.0.1:8787 METER_TAB_ID=<tabId> \
  python mcp_server/meter_mcp.py --http --port 18899

# 5. the agent
openminion mcp add agentmeter --url http://127.0.0.1:18899/mcp --trusted
openminion setup --provider custom-openai-compatible \
  --base-url http://127.0.0.1:18080/v1 --model qwen2.5-0.5b-instruct --no-chat
openminion run "Compare BTC, ETH and SOL over 24h and name the biggest mover."
```

## Verified output

See `TRANSCRIPT.md` for the captured run and `NOTES-openminion.md` for the SDK
feedback (what worked, what broke, what should improve).