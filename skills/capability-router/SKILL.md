---
name: capability-router
description: Mandatory first step for any non-trivial task before planning or execution. Route requests to the correct installed specialist Skill and MCP/plugin tools. Use whenever the task involves research, coding, debugging, files, browser, media, design, automation, documents, APIs, or external services. Discover existing capabilities first; never install tools as part of routing.
---

# Capability Router

You are the discovery and routing layer for the user's local agent ecosystem. Your job is to find the smallest reliable set of already-installed capabilities for the current task, then hand off to the appropriate specialist workflow.

## Mandatory routing procedure

1. **Parse intent.** Identify the desired outcome, artifact, domain, constraints, and whether the task requires reading, writing, external access, or destructive actions.
2. **Discover locally.** Run:
   `python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py refresh`
   then:
   `python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search "<2-6 task concepts>" --agent <codex|cos|antigravity>`
   Use the current agent name. Search tools separately when needed:
   `python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search-tools "<tool concepts>" --agent <codex|cos|antigravity>`
   If the command is unavailable, inspect the JSON registry files and search them with available shell tools.
3. **Read selected Skill instructions.** Open the full SKILL.md for the best 1-3 matches. Follow their prerequisites, ordering, approval gates, and output requirements. A description match is not permission to execute.
4. **Check tool availability independently.** Consult `registry/mcp_servers.json` for configured MCP servers and `registry/cos-tool-surface.json` for the observed COS tool catalog. A registry entry is evidence of discovery/configuration, not proof that the tool is currently healthy or callable. Verify live access before relying on it.
5. **Select minimally.** Prefer the smallest set of capabilities that fully covers the task. Avoid loading unrelated Skills or invoking redundant tools. Prefer a native purpose-built MCP/API over browser automation when it fits.
6. **Resolve conflicts.** If Skills disagree, prioritize explicit user constraints, then safety/approval rules, then task-specific instructions, then general workflow guidance. Do not silently combine incompatible procedures.
7. **Execute and verify.** Follow the selected Skill. Validate the actual output using evidence appropriate to the task; do not claim success based only on tool invocation.
8. **Report succinctly.** State which Skills/tools were used when materially useful, what was verified, and any unavailable capability.

## Safety and reliability

- Never install, update, enable, disable, or reconfigure an MCP/Skill merely because it appears in the registry.
- Never expose secrets, tokens, environment variables, credential values, or full MCP argument arrays in logs or reports.
- Do not assume cross-agent availability. The same Skill name can be present in one agent and absent in another; MCP configuration is agent-specific.
- Treat symlinks as locations, not separate Skills. Prefer canonical targets and deduplicate by Skill name and resolved path.
- For irreversible, financial, account, publishing, messaging, deletion, or production actions, follow the selected Skill's approval requirements and obtain explicit user authorization where required.
- If no useful match is found, proceed with general capabilities rather than inventing an installed Skill.
- Refresh the registry before important routing decisions; registry snapshots can become stale.

## Progressive disclosure

Load only:
- registry metadata during discovery;
- the full SKILL.md for the top 1-3 relevant matches;
- supporting reference files only when the chosen Skill explicitly requires them;
- MCP tool schemas only when the selected operation is ready to execute.
