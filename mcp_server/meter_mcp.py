"""MCP stdio server exposing AgentMeter's pay-per-call market data.

Each `meter_query` call spends from a pre-funded on-chain tab and returns the
settlement tx hash, so an OpenMinion agent can buy data without holding gas or
a subscription.

Env:
    METER_API_URL   meter402 base URL (default http://127.0.0.1:8787)
    METER_TAB_ID    tab the agent may spend from
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request

from mcp.server.mcpserver import MCPServer

BASE = os.environ.get("METER_API_URL", "http://127.0.0.1:8787").rstrip("/")
TAB = os.environ.get("METER_TAB_ID", "").strip()

server = MCPServer("agentmeter", version="0.1.0")


def _call(path: str, payload: dict | None = None, paid: bool = False) -> dict:
    body = json.dumps(payload).encode("utf-8") if payload is not None else None
    headers = {"content-type": "application/json"}
    if paid:
        if not TAB:
            raise RuntimeError("METER_TAB_ID is not set; no funded tab available")
        headers["x-tab"] = TAB
    req = urllib.request.Request(
        f"{BASE}{path}", data=body, method="POST" if body else "GET", headers=headers
    )
    try:
        with urllib.request.urlopen(req, timeout=60) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode("utf-8", "replace")
        try:
            parsed = json.loads(detail)
        except ValueError:
            parsed = {"raw": detail}
        parsed["httpStatus"] = exc.code
        return parsed


@server.tool()
def meter_quote() -> dict:
    """Return the current price per paid request and the meter contract fields."""
    return _call("/api/quote")


@server.tool()
def meter_balance() -> dict:
    """Return the remaining balance of the agent's tab (in token units)."""
    if not TAB:
        return {"error": "no_tab", "detail": "METER_TAB_ID is not set"}
    return _call(f"/api/tabs/{TAB}")


@server.tool()
def meter_query(symbol: str) -> dict:
    """Buy one market snapshot for `symbol` (e.g. BTC) and settle it on-chain.

    Returns price, 1h/24h/7d change, market cap, volume, rank, plus the
    settlement tx hash and the remaining tab balance. When the tab is empty the
    response carries error="tab_empty" and nothing is charged.
    """
    return _call("/api/market", {"symbol": symbol}, paid=True)


if __name__ == "__main__":
    import sys

    transport = "streamable-http" if "--http" in sys.argv else "stdio"
    port = 8788
    for i, arg in enumerate(sys.argv):
        if arg == "--port" and i + 1 < len(sys.argv):
            port = int(sys.argv[i + 1])
    if transport == "streamable-http":
        server.run(transport, host="127.0.0.1", port=port)
    else:
        server.run(transport)