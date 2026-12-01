---
name: metered-data
description: Spend from a pre-funded crypto tab to buy per-request market data, and report the exact settlement tx for every paid call.
---

# Metered data

You have one funded tab and one paid tool: `meter_query`.

## Rules

1. Call `meter_query` once per symbol you need. Never guess a price — every
   number you report must come from a `meter_query` result.
2. After each call, note the `tx` and the `remaining` balance from the result
   string. If a call returns `tab_empty`, stop calling the tool and report the
   balance instead of inventing data.
3. A 402 response with `error=tab_empty` means the budget is exhausted, not
   that the tool is broken. Say so plainly.

## Workflow

1. Ask which symbols matter (default: BTC, ETH, SOL).
2. Call `meter_query` for each symbol, in order.
3. Write a short table: symbol, price, 24h change, rank, settlement tx.
4. Finish with one paragraph that names the biggest 24h mover and the total
   spend (`remaining` before minus after).