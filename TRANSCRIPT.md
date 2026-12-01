# Run transcript (2026-12-01, local chain + local model)

Three layers were exercised, in this order. Every number below is copied from a
real run; nothing is illustrative.

## 1. Tool layer — paid call executed by the OpenMinion runtime

```
$ openminion tools run mcp.agentmeter.meter_query --json '{"symbol":"SOL"}' --confirm
{
  "ok": true,
  "verified": true,
  "content": "{
     \"result\": {
       \"symbol\": \"SOL\", \"priceUsd\": 73.34699069189861,
       \"change1h\": -0.176395831605, \"change24h\": 2.613195603202,
       \"change7d\": 3.93188601179, \"marketCapUsd\": 43465094934.1022,
       \"volume24hUsd\": 2295779529.4619994, \"rank\": 7,
       \"source\": \"coinmarketcap keyless data-api\",
       \"fetchedAt\": \"2026-12-01T10:37:03.760Z\"
     },
     \"settlement\": {
       \"requestId\": \"0x4946072588a0adf04db65509c8b8a8e1585d714c17d59c66a52bfbba353050c6\",
       \"txHash\": \"0x56ea2d49eaf2d8edee5e3616636b099a72a53cf60f4bad9d49c724f631e3dca8\",
       \"settled\": true, \"remaining\": \"25000\"
     }
  }"
}
```

The `txHash` is a real charge transaction on the local Aevum-shaped chain
(chain id 44005). `settled: true` means the provider's `charge()` landed before
the response was returned.

## 2. Budget layer — the meter contract, not the model, enforces the limit

```
$ openminion tools run mcp.agentmeter.meter_balance
{ "tabId": "0xf3026b16...d10449", "payer": "0x0c32139E...8DE65",
  "provider": "0x70997970...79C8", "cap": "100000", "pricePerCall": "25000",
  "charged": "75000", "remaining": "25000", "callsLeft": 1, "closed": false }
```

Calling `meter_query` a fifth time returns `402 tab_empty` and charges nothing —
the contract refuses, so a hallucinating agent cannot overrun the budget.

## 3. Model layer — 0.5B local model (honest failure)

```
$ openminion run --runtime-source inproc --session inproc-2 \
    "Call the meter_query tool three times: BTC, then ETH, then SOL..."
openminion: [system: UNEXECUTABLE_TOOL_ENVELOPE]
The model generated a tool envelope that could not be executed.
Target: unknown   Reason: unknown
```

```
$ openminion run ... 'You must call the tool "mcp.agentmeter.meter_query" with
    arguments {"symbol":"BTC"}. Reply with the priceUsd value. Do not invent numbers.'
openminion: The priceUsd for BTC is 1.30 USD.        # no call happened, no charge
```

With ~200 tool schemas in context, a 0.5B Q2 model either emits a malformed
envelope or answers from priors and skips the tool. Balance stayed at
`charged: 75000` during that turn — the hallucinated price cost nothing, which is
exactly why the meter has to live on-chain instead of in the prompt.

A larger model is the obvious fix; the schema surface is the cheaper one
(see `NOTES-openminion.md`).