#!/usr/bin/env python3
"""Mirror ALL nodes from passionsu-su/free-nodes shadowrocket subscription,
sorted near-region first (HK/TW/JP/KR/SG, then CN-optimal, US, other, EU).
Refreshed every 8 hours by GitHub Actions.
Output: sub.txt (base64 subscription for Shadowrocket), nodes.txt (plain)."""
import urllib.request, urllib.parse, base64, json, re

BASE = "https://raw.githubusercontent.com/passionsu-su/free-nodes/main/"
# order = display priority; first occurrence of a node wins its rank
POOLS = ["region/hk.txt","region/tw.txt","region/jp.txt","region/kr.txt",
         "region/sg.txt","v2ray/cn.txt","region/us.txt","region/other.txt",
         "region/eu.txt","shadowrocket/sub.txt"]

def fetch(p):
    req = urllib.request.Request(BASE+p, headers={"User-Agent":"Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8","ignore")

def parse(txt):
    txt = txt.strip()
    if "://" not in txt[:200]:
        txt = base64.b64decode(txt + "="*(-len(txt)%4)).decode("utf-8","ignore")
    return [l.strip() for l in txt.splitlines() if "://" in l]

seen, out = set(), []
for path in POOLS:
    try: links = parse(fetch(path))
    except Exception as e: print(path, "fetch err", e); continue
    added = 0
    for l in links:
        k = l.split("#")[0]
        if k in seen: continue
        seen.add(k); out.append(l); added += 1
    print(path, len(links), "added", added, "total", len(out))
plain = "\n".join(out) + "\n"
open("nodes.txt","w").write(plain)
open("sub.txt","w").write(base64.b64encode(plain.encode()).decode() + "\n")
print("wrote", len(out), "nodes")
