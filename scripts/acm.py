#!/usr/bin/env python3
"""Agent Capability Manager: safe local inventory and semantic-ish keyword discovery."""
from __future__ import annotations
import argparse, json, os, re, sys, tomllib
from pathlib import Path
from datetime import datetime, timezone

HOME = Path.home()
ROOT = HOME / "Development/Tools/agent-capability-manager"
REG = ROOT / "registry"
AGENTS = {
    "codex": [HOME / ".agents/skills", HOME / ".codex/skills"],
    "cos": [HOME / ".config/chat-on-steroids/skills"],
    "antigravity": [HOME / ".gemini/antigravity/skills"],
}
def frontmatter(path: Path):
    try: raw = path.read_text(errors="replace")
    except OSError: return {}
    if not raw.startswith("---"): return {}
    parts = raw.split("---", 2)
    if len(parts) < 3: return {}
    out = {}
    for line in parts[1].splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if m:
            value = m.group(2).strip().strip('"').strip("'")
            out[m.group(1)] = value
    return out
def skill_inventory():
    found = {}
    for agent, roots in AGENTS.items():
        for root in roots:
            if not root.is_dir(): continue
            for p in sorted(root.iterdir()):
                if not (p.is_dir() or p.is_symlink()): continue
                skillfile = next((p / n for n in ("SKILL.md","skill.md") if (p/n).is_file()), None)
                if not skillfile: continue
                meta = frontmatter(skillfile)
                name = meta.get("name", p.name)
                key = name.lower()
                rec = found.setdefault(key, {"name":name,"description":meta.get("description",""),"agents":[],"locations":[]})
                if agent not in rec["agents"]: rec["agents"].append(agent)
                rec["locations"].append({"path":str(p),"root":str(root),"is_symlink":p.is_symlink(),"target":os.path.realpath(p) if p.is_symlink() else str(p)})
    return sorted(found.values(), key=lambda x:x["name"].lower())
def mcp_inventory():
    out = {"codex": [], "antigravity": [], "cos": []}
    p=HOME/".codex/config.toml"
    if p.exists():
        try:
            cfg=tomllib.loads(p.read_text())
            for name,v in cfg.get("mcp_servers",{}).items():
                out["codex"].append({"name":name,"transport":"http" if v.get("url") else "stdio","command":v.get("command"),"enabled":v.get("enabled",True),"source":str(p)})
        except Exception as e: out["codex_error"]=str(e)
    p=HOME/".gemini/antigravity/mcp_config.json"
    if p.exists():
        try:
            cfg=json.loads(p.read_text())
            for name,v in cfg.get("mcpServers",{}).items():
                out["antigravity"].append({"name":name,"transport":"http" if v.get("url") else "stdio","command":v.get("command"),"enabled":not v.get("disabled",False),"source":str(p)})
        except Exception as e: out["antigravity_error"]=str(e)
    # COS uses its own plugin/tool surface; its local config has no MCP server list.
    cosfile=REG/"cos-tool-surface.json"
    if cosfile.exists():
        try: out["cos"]=[{"name":x["name"],"description":x.get("description",""),"transport":"COS plugin/tool surface","enabled":"observed in connected tool catalog"} for x in json.loads(cosfile.read_text())]
        except Exception: pass
    return out
def write_json(name, data):
    REG.mkdir(parents=True,exist_ok=True)
    (REG/name).write_text(json.dumps(data,ensure_ascii=False,indent=2)+"\n")
def refresh():
    skills=skill_inventory(); mcps=mcp_inventory()
    now=datetime.now(timezone.utc).isoformat()
    write_json("skills.json",{"generated_at":now,"unique_skill_count":len(skills),"skills":skills})
    write_json("mcp_servers.json",{"generated_at":now,"servers":mcps})
    agents={}
    for agent,roots in AGENTS.items():
        agents[agent]={"skill_roots":[str(x) for x in roots],"skill_count":sum(1 for s in skills if agent in s["agents"])}
    write_json("agents.json",{"generated_at":now,"agents":agents})
    print(f"Refreshed: {len(skills)} unique skills; MCP/tool entries: "+", ".join(f"{k}={len(v)}" for k,v in mcps.items() if isinstance(v,list)))
def tokenize(s): return set(re.findall(r"[a-z0-9]{2,}",s.lower()))
def search(query, agent=None, limit=20):
    q=tokenize(query)
    if not q: print("Enter a search phrase.",file=sys.stderr); return 2
    data=json.loads((REG/"skills.json").read_text())
    scored=[]
    for s in data["skills"]:
        if agent and agent not in s["agents"]: continue
        text=s["name"]+" "+s.get("description","")
        terms=tokenize(text)
        score=len(q & terms)/max(1,len(q))
        if score: scored.append((score,s))
    scored.sort(key=lambda x:(-x[0],x[1]["name"].lower()))
    for score,s in scored[:limit]:
        print(f'{score:.2f}  {s["name"]}  [{",".join(s["agents"])}]')
        if s.get("description"): print("      "+s["description"][:320])
    if not scored: print("No keyword match. Try broader terms or inspect registry/skills.json.")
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
    a=ap.parse_args()
    if a.cmd=="refresh": refresh(); return 0
    if a.cmd=="search": return search(a.query,a.agent,a.limit)
    if a.cmd=="search-tools":
        q=tokenize(a.query)
        data=json.loads((REG/"mcp_servers.json").read_text())
        rows=[]
        for agent,items in data["servers"].items():
            if a.agent and agent!=a.agent: continue
            for item in items:
                hay=" ".join(str(v) for v in item.values())
                terms=tokenize(hay); score=len(q & terms)/max(1,len(q))
                if score: rows.append((score,agent,item))
        rows.sort(key=lambda x:(-x[0],x[1],x[2]["name"]))
        for score,agent,item in rows[:a.limit]: print(f'{score:.2f}  [{agent}] {item["name"]} — {item.get("transport", "unknown")}')
        if not rows: print("No tool/server keyword match in current registry.")
        return 0
    if a.cmd=="status":
        s=json.loads((REG/"skills.json").read_text()); m=json.loads((REG/"mcp_servers.json").read_text())
        print("Unique skills:",s["unique_skill_count"])
        for agent in AGENTS: print(f'{agent}:',sum(agent in x["agents"] for x in s["skills"]),"skills;",len(m["servers"].get(agent,[])),"MCP/tool entries")
        return 0
if __name__=="__main__": raise SystemExit(main())
