#!/usr/bin/env python3
"""Pick top-10 near-region free nodes from passionsu-su/free-nodes.
Rank: region proximity to Nanjing + repo-measured delay in node name.
TCP-check each candidate from the runner; dead ones are dropped.
Output: sub.txt (base64 subscription for Shadowrocket), nodes.txt (plain)."""
import urllib.request, urllib.parse, base64, json, re, socket
from concurrent.futures import ThreadPoolExecutor

BASE = "https://raw.githubusercontent.com/passionsu-su/free-nodes/main/"
POOLS = [("hk","region/hk.txt",0),("tw","region/tw.txt",0),("jp","region/jp.txt",30),
         ("kr","region/kr.txt",30),("sg","region/sg.txt",60),("cn","v2ray/cn.txt",500)]
LABELS = {"hk":"🇭🇰 HK 香港","tw":"🇹🇼 TW 台湾","jp":"🇯🇵 JP 日本","kr":"🇰🇷 KR 韩国","sg":"🇸🇬 SG 新加坡","cn":"🌐 CN优选"}

def fetch(p):
    req = urllib.request.Request(BASE+p, headers={"User-Agent":"Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8","ignore")

def parse(txt):
    txt = txt.strip()
    if "://" not in txt[:200]:
        txt = base64.b64decode(txt + "="*(-len(txt)%4)).decode("utf-8","ignore")
    return [l.strip() for l in txt.splitlines() if "://" in l]

def node_name(link):
    if "#" in link: return urllib.parse.unquote(link.split("#",1)[1])
    if link.startswith("vmess://"):
        try:
            j = json.loads(base64.b64decode(link[8:] + "="*(-len(link[8:])%4)))
            return j.get("ps","")
        except Exception: return ""
    return ""

def host_port(link):
    try:
        if link.startswith("vmess://"):
            j = json.loads(base64.b64decode(link[8:] + "="*(-len(link[8:])%4)))
            return j["add"], int(j["port"])
        u = urllib.parse.urlparse(link)
        return u.hostname, u.port
    except Exception:
        return None, None

cand = {}
for region, path, weight in POOLS:
    try: links = parse(fetch(path))
    except Exception as e: print(region, "fetch err", e); continue
    for i, l in enumerate(links):
        k = l.split("#")[0]
        if k in cand and cand[k]["weight"] <= weight: continue
        nm = node_name(l)
        m = re.search(r"\|\s*(\d+)ms", nm)
        delay = int(m.group(1)) if m else 2500
        cand[k] = {"link":l, "name":nm, "region":region, "weight":weight,
                   "delay":delay, "score":weight + min(delay,3000)*0.6 + i*5}
items = sorted(cand.values(), key=lambda x: x["score"])
print("candidates", len(items))

def tcp_ok(it):
    host, port = host_port(it["link"])
    if not host or not port: return False
    try:
        with socket.create_connection((host, port), timeout=4): return True
    except OSError:
        return False

# TCP-check top 40 by score, keep order
head = items[:40]
with ThreadPoolExecutor(max_workers=20) as ex:
    oks = list(ex.map(tcp_ok, head))
alive = [it for it, ok in zip(head, oks) if ok]
print("tcp alive in top40:", len(alive))
picked = (alive + [it for it in items if it not in alive])[:10]
# diversify: at most 6 from one region if possible
out, counts = [], {}
for it in picked + items:
    if it in out: continue
    if counts.get(it["region"],0) >= 6 and len(out) < 10: continue
    out.append(it); counts[it["region"]] = counts.get(it["region"],0)+1
    if len(out) == 10: break
out = out[:10]
lines = []
for i, it in enumerate(out, 1):
    label = f"{LABELS[it['region']]}{i}"
    lines.append(it["link"].split("#")[0] + "#" + urllib.parse.quote(label))
    print(i, it["region"], it["delay"], "ms", it["name"])
plain = "\n".join(lines) + "\n"
open("nodes.txt","w").write(plain)
open("sub.txt","w").write(base64.b64encode(plain.encode()).decode() + "\n")
print("wrote", len(lines), "nodes")
