---
name: capability-router
description: Route non-trivial tasks to the smallest set of relevant installed skills and tools in Codex, Chat on Steroids, or Antigravity. Use before planning execution when routing is required by the workspace.
---

# Capability Router

1. Identify the intended outcome, artifact, named product, and operation. For a compound request, search each distinct operation with a short phrase. Use the current host as `<agent>` (`codex`, `cos`, or `antigravity`).
2. From the task workspace, refresh and search the local inventory. Use the same registry directory for refresh and search. If the registry is read-only, add `--live` to the search commands to scan current local metadata without writing a snapshot.
   ```sh
   python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py refresh
   python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search "<product and task terms>" --agent <agent> --limit 5
   python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search-tools "<service or operation>" --agent <agent> --limit 5
   ```
3. Cross-check the shortlist against the host's current skill and tool catalogs. A workspace or cached skill can appear on disk even when the host has not loaded it. Prefer an explicit user choice or the narrowest skill covering the actual deliverable. Inspect the returned `SKILL.md` path for the best match and add another skill only if it covers a separate requirement. Search by the exact product or skill name if the first pass is ambiguous.
4. Verify the exact operation against the current session's tool list or discovery interface. In Codex, search the callable tool catalog by service and action. In COS, check the connected tool catalog and the Plugins panel. The local plugin inventory reflects the app's reported status and disabled-tool settings. COS can expose multiple plugins under one namespace. Match the operation's connector, description, and schema. A ready plugin can have tools blocked by duplicate names or publication limits. Search with `--include-disabled` for recorded blockers. Registry session observations describe a previous test and can age as the connector or session changes. If COS rejects automatic selection because the skill changed after routing, explicitly invoke `/capability-router` to load the current revision. In Antigravity, use `search-tools --profile cli`, `--profile desktop`, or `--profile ide` when the host is known. Read the session's MCP server metadata as well as its direct function declarations. A lazy tool may be available through `call_mcp_tool`. Configured servers, cached definitions, and historical snapshots require a current session check. For an operation that depends on connectivity, use a safe metadata or read-only check when available. Read the selected operation's schema before relying on it. You can rank a session-provided JSON array containing tool names and descriptions with `search-tools --agent <agent> --catalog <file>`.
5. Use the smallest set of verified capabilities. Prefer a purpose-built tool that can finish the operation. If the tool is unavailable, choose an authorized fallback and continue. Local discovery never changes agent settings or grants permission for an external action. Keep credentials and raw MCP configuration out of search results and reports.
