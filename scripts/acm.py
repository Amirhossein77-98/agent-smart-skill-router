#!/usr/bin/env python3
"""Agent Capability Manager: safe local inventory and semantic-ish keyword discovery."""
from __future__ import annotations
import argparse, hashlib, json, os, re, sys, tempfile, tomllib, unicodedata
from pathlib import Path
from datetime import datetime, timezone

HOME = Path.home()
ROOT = HOME / "Development/Tools/agent-capability-manager"
REG = Path(os.environ.get("ACM_REGISTRY_DIR", ROOT / "registry")).expanduser()
AGENTS = {
    "codex": [HOME / ".agents/skills", HOME / ".codex/skills"],
    "cos": [HOME / ".config/chat-on-steroids/skills"],
    "antigravity": [HOME / ".gemini/antigravity/skills", HOME / ".gemini/antigravity-ide/skills"],
}
def frontmatter(path: Path):
    try: raw = path.read_text(errors="replace")
    except OSError: return {}
    lines = raw.lstrip("\ufeff").splitlines()
    if not lines or lines[0].strip() != "---":
        return {}
    out = {}
    field = None
    for line in lines[1:]:
        if line.strip() == "---":
            return out
        match = re.match(r"^(name|description):\s*(.*)$", line)
        if match:
            field, value = match.groups()
            out[field] = "" if re.fullmatch(r"[|>][+-]?", value) else value.strip().strip('"').strip("'")
        elif field == "description" and line.startswith((" ", "\t")):
            out[field] = (out[field] + " " + line.strip()).strip()
        elif line and not line[0].isspace():
            field = None
    return {}


def skill_files(root, nested=False):
    if not root.is_dir():
        return
    if nested:
        for directory, subdirs, files in os.walk(root):
            subdirs[:] = sorted(d for d in subdirs if not d.startswith("."))
            for name in ("SKILL.md", "skill.md"):
                if name in files:
                    yield Path(directory) / name
                    subdirs.clear()
                    break
        return
    for directory in sorted(root.iterdir()):
        if directory.is_dir():
            for name in ("SKILL.md", "skill.md"):
                if (directory / name).is_file():
                    yield directory / name
                    break


def skill_inventory():
    found = {}
    cwd = Path.cwd()
    for agent, roots in AGENTS.items():
        sources = [(root, False, "installed") for root in roots]
        project_dirs = {
            "codex": (".agents/skills",),
            "cos": (),
            "antigravity": (".agents/skills", ".agent/skills"),
        }[agent]
        sources += [(base / folder, False, "workspace") for base in (cwd, *cwd.parents)
                    if base != HOME for folder in project_dirs]
        if agent == "codex":
            sources += [(HOME / ".codex/skills/.system", True, "bundled"),
                        (HOME / ".codex/plugins/cache", True, "cached")]
        for root, nested, state in sources:
            for skillfile in skill_files(root, nested):
                target = skillfile.resolve()
                meta = frontmatter(skillfile)
                name = meta.get("name") or skillfile.parent.name
                rec = found.setdefault((name.casefold(), target), {
                    "name": name, "description": meta.get("description", ""),
                    "agents": [], "locations": [], "skill_file": str(target),
                })
                if agent not in rec["agents"]:
                    rec["agents"].append(agent)
                directory = skillfile.parent
                rec["locations"].append({
                    "agent": agent, "state": state, "path": str(directory),
                    "root": str(root), "is_symlink": directory.is_symlink(), "target": str(target.parent),
                })
    return sorted(found.values(), key=lambda row: (row["name"].casefold(), row["skill_file"]))


def read_metadata(path):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        print(f"Could not read tool metadata from {path}", file=sys.stderr)
        return None


def tool_record(tool, server, source, state, transport, enabled=True, profile=None):
    if not isinstance(tool, dict) or not isinstance(tool.get("name"), str):
        return None
    description = tool.get("description")
    return {
        "name": tool["name"], "description": description if isinstance(description, str) else "",
        "server": server, "source": str(source), "state": state, "transport": transport,
        "enabled": enabled, "profile": profile,
    }


def cos_catalog_fingerprint(plugins):
    fields = ("name", "enabled", "status", "catalog", "disabledTools")
    records = [{key: plugin.get(key) for key in fields} for plugin in plugins if isinstance(plugin, dict)]
    encoded = json.dumps(records, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(encoded).hexdigest()


def cos_plugins(observation):
    path = HOME / ".config/chat-on-steroids/state/plugins.json"
    if not path.is_file():
        return
    plugins = read_metadata(path)
    if not isinstance(plugins, list):
        return
    blocked = observation.get("blocked", {}) if observation.get("catalog_fingerprint") == cos_catalog_fingerprint(plugins) else {}
    for plugin in plugins:
        if not isinstance(plugin, dict) or not isinstance(plugin.get("name"), str):
            continue
        server = plugin["name"]
        enabled = plugin.get("enabled") is True
        status = plugin.get("status")
        state = "app-ready" if enabled and status == "ready" else "app-listed" if enabled else "disabled"
        yield {"name": server, "source": str(path), "state": state, "transport": "COS plugin",
               "enabled": enabled}
        blocked_tools = blocked.get(server, {})
        disabled = plugin.get("disabledTools")
        disabled = {item for item in disabled if isinstance(item, str)} if isinstance(disabled, list) else set()
        catalog = plugin.get("catalog")
        if isinstance(catalog, list):
            for tool in catalog:
                if not isinstance(tool, dict) or not isinstance(tool.get("name"), str):
                    continue
                available = enabled and tool["name"] not in disabled
                record = tool_record(tool, server, path, state if available else "disabled",
                                     "COS plugin tool", available)
                if record:
                    if available and tool["name"] in blocked_tools:
                        record.update(state="connector-blocked", enabled=False, exposure="blocked",
                                      reason=blocked_tools[tool["name"]])
                    yield record


ANTIGRAVITY_CACHE = {"cli": "antigravity-cli", "desktop": "antigravity", "ide": "antigravity-ide"}


def antigravity_cached_tools(cache, server, profile, enabled):
    for path in sorted(cache.glob("*.json")):
        record = tool_record(read_metadata(path), server, path, "disabled" if enabled is False else "cached" if enabled is True else "cache-only",
                             "Antigravity tool cache", enabled, profile)
        if record:
            yield record


def mcp_inventory():
    out = {"codex": [], "antigravity": [], "cos": []}
    sources = {
        "codex": [(Path(os.environ.get("CODEX_HOME", HOME / ".codex")) / "config.toml", "mcp_servers", None)],
        "antigravity": [(HOME / ".gemini" / folder / "mcp_config.json", "mcpServers", profile)
                        for folder, profile in (("antigravity", "desktop"), ("antigravity-ide", "ide"),
                                                ("config", "cli"))],
        "cos": [(HOME / ".config/chat-on-steroids" / filename, "mcpServers", None)
                for filename in ("mcp_config.json", "mcp.json")],
    }
    for agent, configs in sources.items():
        for path, key, profile in configs:
            if not path.is_file():
                continue
            try:
                read = tomllib.loads if path.suffix == ".toml" else json.loads
                config = read(path.read_text())
            except (OSError, ValueError):
                print(f"Could not read MCP metadata from {path}", file=sys.stderr)
                continue
            servers = config.get(key, {}) if isinstance(config, dict) else {}
            if not isinstance(servers, dict):
                continue
            for name, spec in servers.items():
                if not isinstance(spec, dict):
                    continue
                enabled = spec.get("enabled") is not False and spec.get("disabled") is not True
                remote = any(spec.get(field) for field in ("url", "serverUrl", "httpUrl"))
                out[agent].append({
                    "name": name, "transport": "http" if remote else "stdio" if spec.get("command") else "unknown",
                    "enabled": enabled, "state": "configured" if enabled else "disabled",
                    "source": str(path), "profile": profile,
                })
    for profile, directory in ANTIGRAVITY_CACHE.items():
        root = HOME / ".gemini" / directory / "mcp"
        enabled_by_server = {item["name"]: item["enabled"] for item in out["antigravity"]
                             if item.get("profile") == profile}
        if root.is_dir():
            for cache in sorted(root.iterdir()):
                if cache.is_dir():
                    out["antigravity"].extend(
                        antigravity_cached_tools(cache, cache.name, profile, enabled_by_server.get(cache.name)))
    observations_path = REG / "runtime-observations.json"
    if not observations_path.is_file():
        observations_path = ROOT / "registry/runtime-observations.json"
    observations = read_metadata(observations_path) if observations_path.is_file() else {}
    observations = observations if isinstance(observations, dict) else {}
    cos = observations.get("cos", {})
    out["cos"].extend(cos_plugins(cos))
    for item in out["cos"]:
        if item.get("state") == "connector-blocked":
            item["observed_at"] = observations.get("observed_at")
    for profile, observation in observations.get("antigravity", {}).items():
        listed = set(observation.get("session_listed_servers", []))
        unseen = set(observation.get("session_unseen_servers", []))
        for item in out["antigravity"]:
            if item.get("profile") == profile and item["name"] in unseen and item["state"] == "configured":
                item.update(state="configured, absent in tested session", observed_at=observations.get("observed_at"))
        for name in sorted(listed):
            out["antigravity"].append({
                "name": name, "profile": profile, "state": "session-observed", "transport": "Antigravity MCP bridge",
                "source": str(observations_path), "observed_at": observations.get("observed_at"),
            })
    cosfile = ROOT / "registry/cos-tool-surface.json"
    if cosfile.is_file():
        current_tools = {(item["name"], item.get("description", "")) for item in out["cos"] if item.get("server")}
        try:
            snapshot = json.loads(cosfile.read_text())
            for item in snapshot:
                if (item["name"], item.get("description", "")) in current_tools:
                    continue
                out["cos"].append({
                    "name": item["name"], "description": item.get("description", ""),
                    "transport": "COS tool catalog", "state": "snapshot", "source": str(cosfile),
                })
        except (OSError, ValueError, TypeError, KeyError):
            print("Could not read COS tool snapshot", file=sys.stderr)
    return out


def write_json(name, data):
    REG.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=REG, delete=False) as temp:
        path = Path(temp.name)
        try:
            json.dump(data, temp, ensure_ascii=False, indent=2)
            temp.write("\n")
            temp.close()
            path.replace(REG / name)
        finally:
            path.unlink(missing_ok=True)
def refresh():
    skills=skill_inventory(); mcps=mcp_inventory()
    now=datetime.now(timezone.utc).isoformat()
    write_json("skills.json",{"generated_at":now,"unique_skill_count":len({skill["name"].casefold() for skill in skills}),"skills":skills})
    write_json("mcp_servers.json",{"generated_at":now,"servers":mcps})
    agents={}
    for agent,roots in AGENTS.items():
        agents[agent]={"skill_roots":[str(x) for x in roots],"skill_count":sum(1 for s in skills if agent in s["agents"])}
    write_json("agents.json",{"generated_at":now,"agents":agents})
    print(f"Refreshed: {len(skills)} skill records; MCP/tool entries: "+", ".join(f"{k}={len(v)}" for k,v in mcps.items() if isinstance(v,list)))
STOP_WORDS = set("a an and are as at be by can for from how i in is it me my of on or our please that the this to use using want with you skill tool".split())


def words(value):
    return re.findall(r"[^\W_]+", unicodedata.normalize("NFKC", value).casefold())


def rank(query, rows):
    phrase = " ".join(words(query))
    terms = set(words(query)) - STOP_WORDS or set(words(query))
    indexed = [(row, words(row["name"]), words(row.get("description", ""))) for row in rows]
    frequency = {term: sum(term in name or term in desc for _, name, desc in indexed) for term in terms}
    scored = []
    for row, name, desc in indexed:
        matched = terms & (set(name) | set(desc))
        context = set(words(row.get("server", "")))
        if not matched and not terms & context:
            continue
        score = sum((4 if term in name else 1) / (1 + frequency[term]) ** 0.5 for term in matched)
        score += len(terms & context) / (1 + len(terms))
        if phrase == " ".join(name):
            score += 10
        elif f" {phrase} " in f" {' '.join(name)} ":
            score += 3
        score *= len(matched | (terms & context)) / len(terms)
        scored.append((score, row))
    return sorted(scored, key=lambda item: (-item[0], item[1]["name"].casefold()))


def search(query, agent, limit, live, tools=False, include_disabled=False, catalog=None, profile=None):
    if not words(query):
        print("Enter a search phrase.", file=sys.stderr)
        return 2
    if tools:
        data = mcp_inventory() if live else json.loads((REG / "mcp_servers.json").read_text())["servers"]
        rows = [{**item, "agent": owner} for owner, items in data.items()
                if isinstance(items, list) and (not agent or owner == agent)
                for item in items if isinstance(item, dict) and (include_disabled or item.get("enabled") is not False)
                and (not profile or item.get("profile") == profile)]
        if catalog:
            try:
                items = json.loads(catalog.read_text())
                if not isinstance(items, list):
                    raise ValueError
                for item in items:
                    if isinstance(item, dict) and isinstance(item.get("name"), str):
                        description = item.get("description")
                        rows.append({"name": item["name"], "description": description if isinstance(description, str) else "",
                                     "agent": agent, "profile": profile, "state": "session-listed", "transport": "session tool catalog"})
            except (OSError, ValueError):
                print("Expected a session catalog JSON array of tool names and descriptions.", file=sys.stderr)
                return 2
    else:
        data = skill_inventory() if live else json.loads((REG / "skills.json").read_text())["skills"]
        rows = [item for item in data if not agent or agent in item["agents"]]
    matches = rank(query, rows)[:limit]
    for score, row in matches:
        if tools:
            state = row.get("state", "configured" if row.get("enabled") is True else "registry entry")
            scope = "/".join(part for part in (row["agent"], row.get("profile")) if part)
            name = " / ".join(part for part in (row.get("server"), row["name"]) if part)
            print(f'{score:.2f}  [{scope}] {name} — {state}, {row.get("transport", "unknown")}')
            if row.get("reason"):
                print(f'      {row["reason"]}')
        else:
            locations = [location for location in row["locations"] if not agent or location.get("agent", agent) == agent]
            if not locations:
                continue
            states = ", ".join(sorted({location.get("state", "registry entry") for location in locations}))
            path = row.get("skill_file") or str(Path(locations[0]["path"]) / "SKILL.md")
            print(f'{score:.2f}  {row["name"]}  [{",".join(row["agents"])}; {states}]')
            print(f"      {path}")
        if row.get("description"):
            print("      " + row["description"][:320])
    if not matches:
        print("No match. Try a product name or narrower task terms and inspect the current session catalog.")
    return 0


def main():
    ap=argparse.ArgumentParser(prog="acm",description="Discover installed agent skills and MCP tools.")
    sub=ap.add_subparsers(dest="cmd",required=True)
    sub.add_parser("refresh",help="Refresh local skill and MCP inventories")
    sp=sub.add_parser("search",help="Find relevant installed skills")
    sp.add_argument("query"); sp.add_argument("--agent",choices=AGENTS); sp.add_argument("--limit",type=int,default=20)
    tp=sub.add_parser("search-tools",help="Find configured MCP servers and observed plugin tools")
    tp.add_argument("query"); tp.add_argument("--agent",choices=AGENTS); tp.add_argument("--limit",type=int,default=25)
    sub.add_parser("status",help="Show registry summary")
    for parser in (sp, tp):
        parser.add_argument("--live", action="store_true", help="Scan local metadata without writing a snapshot")
    tp.add_argument("--include-disabled", action="store_true")
    tp.add_argument("--profile", choices=("desktop", "ide", "cli"), help="Filter to one Antigravity profile")
    tp.add_argument("--catalog", type=Path, help="Rank a session-provided JSON array of tool names and descriptions")
    a=ap.parse_args()
    if getattr(a, "limit", 1) < 1:
        ap.error("--limit must be positive")
    if getattr(a, "catalog", None) and not a.agent:
        ap.error("--catalog requires --agent")
    if a.cmd=="refresh": refresh(); return 0
    if a.cmd in ("search", "search-tools"):
        return search(a.query, a.agent, a.limit, a.live, a.cmd == "search-tools",
                      getattr(a, "include_disabled", False), getattr(a, "catalog", None),
                      getattr(a, "profile", None))
    if a.cmd=="status":
        s=json.loads((REG/"skills.json").read_text()); m=json.loads((REG/"mcp_servers.json").read_text())
        print("Unique skills:",s["unique_skill_count"])
        for agent in AGENTS: print(f'{agent}:',sum(agent in x["agents"] for x in s["skills"]),"skills;",len(m["servers"].get(agent,[])),"MCP/tool entries")
        return 0
if __name__=="__main__": raise SystemExit(main())
