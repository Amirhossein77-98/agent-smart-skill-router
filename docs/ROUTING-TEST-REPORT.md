# Routing smoke-test report

Date: 2026-11-20

## Antigravity CLI

- CLI found: `agy` 1.5.6.
- Initial read-only prompt: the router Skill was visible in the catalog but was not auto-loaded; the agent selected `security-audit` as the specialist for a Python codebase security review.
- Added a supported global rule at `~/.gemini/AGENTS.md` and a global Skill link at `~/.gemini/config/skills/capability-router`.
- Follow-up read-only prompt confirmed `global_rule_seen=true`, `router_skill_visible=true`, `routing_required=true`, and specialist match `security-audit`.
- Attempting to force a full registry read through the headless CLI exceeded the 90-second print timeout. An earlier attempt to run shell commands was auto-denied by headless command permissions. No permission bypass was used.

Official Antigravity documentation:
- Global rules: https://antigravity.google/docs/rules/
- Skill locations and autonomous invocation: https://antigravity.google/docs/skills

## Codex

- `~/.codex/AGENTS.md` contains the routing instruction.
- `codex` executable was not found on PATH in this environment, so a live Codex CLI test could not be run.
- Skill inventory and shared Skill path were verified locally.

## Chat On Steroids (COS)

- COS Skill symlink exists and resolves to the central router Skill.
- `ui.autoSelectSkills` is enabled in the local COS configuration.
- Connected COS tool catalog exposed 237 tools at bootstrap and was indexed in the registry.
- An isolated COS worker probe was requested; its outcome is not included until it reports.

## Conclusion

Antigravity's global routing instruction is now confirmed visible, but automatic loading and actual execution of the router Skill still need an interactive/permission-enabled run to prove end-to-end execution. Codex requires its runtime to be available for a live test. COS requires the worker probe result and, ideally, a fresh in-app turn after the Skill catalog reloads.
