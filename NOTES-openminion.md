# OpenMinion 0.1.24 — builder feedback

Written from a real integration: an agent that buys market data per request over
HTTP 402 and settles each call on-chain. Everything below was hit in the process.

## What worked

- **Install and first run are frictionless.** `pip install openminion` on Python
  3.12 pulled clean, and `openminion run "..."` produced a turn without any
  config file. The CLI vocabulary (`run`, `tools`, `mcp`, `skill`, `config`) is
  self-explanatory once you read `--help`.
- **MCP integration is the smoothest tool path.** `openminion mcp add <name>
  --url http://127.0.0.1:PORT/mcp --trusted` discovered the tools immediately;
  `openminion tools list` then showed `mcp.agentmeter.meter_query`,
  `meter_balance`, `meter_quote`, and `openminion tools run <tool> --json ...`
  executed a real paid call end-to-end (`ok: true, verified: true`, with the
  settlement tx hash returned in `content`).
- **Bring-your-own model works.** `openminion setup --provider
  custom-openai-compatible --base-url http://127.0.0.1:18080/v1 --model ...` plus
  `--check-provider` verified a local llama.cpp server in 0.8 s. No cloud key
  needed (`OPENAI_COMPATIBLE_API_KEY=local-no-key` is accepted).
- **Skills are cheap to add.** `openminion skill ingest --file SKILL.md --scope
  global --trust local` returned a `skill_id` and a `version_hash`
  (`metered_data`), with parse warnings that were actually informative.
- **`--runtime-source inproc` is the escape hatch that made the session usable**
  (see the first breaking item).

## What broke

1. **Session ownership mismatch blocks every default `openminion run`.**
   `openminion run "..."` fails with
   `ValueError: Session 'cli-run' belongs to target 'api-user', not 'cli-user'`.
   `--session <new-id>` and `--reset-session` do not help; only
   `--runtime-source inproc` works. A fresh install with a freshly generated
   `agents.json` should not already be in this state — the daemon path and the
   CLI path disagree about who owns the session namespace.
2. **`openminion mcp test` crashes on Windows**:
   `internal error: OSError: [WinError 10038] 在一个非套接字上尝试了一个操作`
   (asyncio selector trying to use a closed socket for the stdio subprocess).
   Same failure for a stdio server that `mcp add --command python script.py`
   registered fine. Streamable-HTTP transport works, so the workaround is to run
   the MCP server yourself in HTTP mode — but nothing in the error suggests that.
3. **`openminion mcp add` argument order for stdio commands is undocumented.**
   `mcp add name --command python script.py --trusted` is parsed with
   `script.py` swallowed by `--trusted`; `--` is rejected as an unknown argument.
   The only working shape found was
   `mcp add name --command "python" "C:\path\server.py" --env ... --trusted`.
4. **Custom OpenAI-compatible setup demands a credential even for localhost.**
   `setup --provider custom-openai-compatible --base-url http://127.0.0.1:...`
   refuses to save until `OPENAI_COMPATIBLE_API_KEY` is exported; a dummy value
   is required. Local endpoints should be allowed to be keyless (the provider
   table itself already treats `echo`, `ollama`, `cortensor` as keyless).
5. **The native `Tool` scaffold has no discoverable load path.**
   `openminion scaffold tool meter_query` writes
   `src/openminion/tools/meter_query.py` (a `Tool` subclass with
   `ToolExecutionPolicy`, parameters JSON schema, `execute()`), which is exactly
   the right shape — but there is no documented way to make the runtime see a
   project-local tool module. `toolctl` only lists/promotes authored tools, and
   module loading expects a `REGISTRAR: ToolModuleRegistrar` inside a package
   named in framework config. We ended up shipping the same logic as an MCP
   server instead, then kept the `Tool` subclass as a reference implementation.
6. **`MCPServer` port/host settings are not on `settings`.**
   `from mcp.server.mcpserver import MCPServer` (mcp 2.x renamed FastMCP);
   `server.settings.port = N` raises
   `ValueError: "Settings" object has no field "port"`. The working call is
   `server.run("streamable-http", host=..., port=...)`. The v1→v2 rename is
   documented, the settings surface is not.
7. **`--json` on `setup` requires `--list-providers`** (`Setup failed: --json
   requires --list-providers`), so machine-readable setup output is unavailable
   in the flow where you most want it (CI).

## What should improve

- **Tool-surface subsetting.** With the full registry exposed (~200 schemas,
  ~11k tokens) a small model cannot emit a valid envelope. Two fixes: a per-agent
  tool allowlist in `agents.json` (there is none today), and grammar-constrained
  tool calls (llama.cpp GBNF / JSON-schema) so an under-powered model can still
  produce a well-formed call.
- **A token budget guard before the provider call.** The first in-process run
  died with `maximum context length is 4096 tokens ... you requested 11260`. The
  runtime knew the schema cost; it should trim, warn, or refuse before spending a
  round trip.
- **Surface the real failure to the model, not just the terminal.**
  `UNEXECUTABLE_TOOL_ENVELOPE` blocks the raw markup (good) but drops the parse
  reason (`Target: unknown, Reason: unknown`), so the agent cannot self-correct.
- **Windows as a first-class target.** Items 2 and 3 are both Windows/stdio
  specific and both hit within the first ten minutes.
- **Document the local-model path end-to-end** (setup → base-url → context size).
  It works well once you know the four flags; the docs assume a hosted provider.

## What we shipped

`meter_query` / `meter_balance` / `meter_quote` over MCP, a `metered-data`
skill, an EIP-3009 tab contract, and the run transcript in `TRANSCRIPT.md`.