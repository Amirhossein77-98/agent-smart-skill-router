# Agent Capability Manager (ACM)

A local, read-only-first inventory and discovery layer for Skills and MCP/tool surfaces across Codex, Chat On Steroids (COS), and Antigravity.

## Quick start

```bash
python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py refresh
python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py status
python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search "video editing voiceover" --agent cos
```

## Design principles

- One canonical registry; per-agent skill roots and MCP configuration remain independent.
- Skill metadata is discovered from SKILL.md frontmatter.
- Codex and Antigravity MCP server names/transport/commands are parsed without copying environment variables, headers, arguments, or credentials.
- COS tool names are a snapshot of the connected COS plugin/tool surface observed at bootstrap. They are not a health check.
- Discovery is progressive: search metadata first, read only selected Skills, then inspect the needed tool schema.
- No automatic installation, enabling, or destructive execution.

## Registry files

- `registry/skills.json`: unique installed Skills, descriptions, agent presence, paths and symlink targets.
- `registry/mcp_servers.json`: agent-specific MCP/tool entries.
- `registry/agents.json`: roots and counts.
- `registry/cos-tool-surface.json`: COS tool names and short descriptions observed during bootstrap.

Run `acm.py refresh` after installing/removing Skills or changing MCP configuration.

Search tool surfaces as well as Skills:

\`\`\`bash
python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search-tools "browser navigate" --agent cos
python3 ~/Development/Tools/agent-capability-manager/scripts/acm.py search-tools "context-mode" --agent codex
\`\`\`
