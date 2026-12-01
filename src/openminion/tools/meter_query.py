"""meter_query — a metered tool for OpenMinion agents.

The tool talks to an AgentMeter (HTTP 402) service and pays per request from a
pre-funded on-chain "tab".  It is intentionally dependency-free (stdlib only) so
an agent can call it inside a sandboxed runtime.

Environment:
    METER_API_URL   base URL of the meter402 service (default http://127.0.0.1:8787)
    METER_TAB_ID    the tab id the agent is allowed to spend from
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from typing import Any, Mapping

from openminion.modules.tool import (
    Tool,
    ToolExecutionContext,
    ToolExecutionPolicy,
    ToolExecutionResult,
)


class MeterQueryTool(Tool):
    name = "meter_query"
    description = (
        "Fetch a paid market snapshot (price, 1h/24h/7d change, market cap, "
        "volume, rank) for one crypto symbol. Each call settles on-chain from "
        "the pre-funded tab and returns the tx hash; when the tab is empty the "
        "call fails with tab_empty instead of silently spending more."
    )
    policy = ToolExecutionPolicy(
        required_scopes_all=("tool.execute",),
        risk="low",
        budget_cost=1,
    )
    parameters = {
        "type": "object",
        "properties": {
            "symbol": {
                "type": "string",
                "description": "Ticker symbol, e.g. BTC, ETH, SOL.",
            }
        },
        "required": ["symbol"],
    }

    def execute(
        self,
        arguments: Mapping[str, Any],
        context: ToolExecutionContext,
    ) -> ToolExecutionResult:
        del context
        symbol = str(arguments.get("symbol", "")).strip().upper()
        if not symbol:
            return ToolExecutionResult(
                tool_name=self.name,
                ok=False,
                content="symbol is required",
                verified=False,
                data={"error": "symbol_required"},
            )

        base = os.environ.get("METER_API_URL", "http://127.0.0.1:8787").rstrip("/")
        tab = os.environ.get("METER_TAB_ID", "").strip()
        if not tab:
            return ToolExecutionResult(
                tool_name=self.name,
                ok=False,
                content="METER_TAB_ID is not set; the agent has no funded tab",
                verified=False,
                data={"error": "no_tab"},
            )

        body = json.dumps({"symbol": symbol}).encode("utf-8")
        req = urllib.request.Request(
            f"{base}/api/market",
            data=body,
            method="POST",
            headers={"content-type": "application/json", "x-tab": tab},
        )
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", "replace")[:400]
            try:
                parsed = json.loads(detail)
            except ValueError:
                parsed = {"raw": detail}
            settled = parsed.get("settlement") or {}
            return ToolExecutionResult(
                tool_name=self.name,
                ok=False,
                content=f"{exc.code} {parsed.get('error') or 'payment_failed'}: {detail}",
                verified=True,
                data={
                    "status": exc.code,
                    "error": parsed.get("error"),
                    "remaining": settled.get("remaining"),
                },
            )
        except OSError as exc:
            return ToolExecutionResult(
                tool_name=self.name,
                ok=False,
                content=f"meter unreachable: {exc}",
                verified=False,
                data={"error": "unreachable"},
            )

        result = payload.get("result") or {}
        settlement = payload.get("settlement") or {}
        return ToolExecutionResult(
            tool_name=self.name,
            ok=True,
            content=(
                f"{result.get('symbol')} ${result.get('priceUsd')} "
                f"24h {result.get('change24h')}% | rank {result.get('rank')} "
                f"| tx {settlement.get('txHash')} "
                f"| remaining {settlement.get('remaining')}"
            ),
            verified=True,
            data={"result": result, "settlement": settlement},
        )