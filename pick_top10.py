#!/usr/bin/env python3
"""Nanjing-Unicom-friendly subset of passionsu-su/free-nodes.
Evidence 2026-12-29: plain SS cluster nodes (ports 19999/5555, aes-256-gcm)
and vless-ws-no-tls all timed out on Nanjing Unicom; KR ss chacha worked.
Keep only GFW-resistant transports: vless reality/tls, vmess tls,
hysteria2, trojan, near-region ss chacha20. Near regions first, EU excluded.
Refreshed every 8 hours by GitHub Actions.
Output: sub.txt (base64 subscription for Shadowrocket), nodes.txt (plain)."""
import urllib.request, urllib.parse, base64, json, re, collections

BASE = "https://raw.githubusercontent.com/passionsu-su/free-nodes/main/"
# (region, path, cap)
POOLS = [("hk","region/hk.txt",10),("tw","region/tw.txt",10),
         ("jp","region/jp.txt",15),("kr","region/kr.txt",10),
         ("sg","region/sg.txt",15),("cn","v2ray/cn.txt",30),
         ("us","region/us.txt",15),("other","region/other.txt",20)]

def fetch(p):
    req = urllib.request.Request(BASE+p, headers={"User-Agent":"Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8","ignore")

def parse(txt):
    txt = txt.strip()
    if "://" not in txt[:200]:
        txt = base64.b64decode(txt + "="*(-len(txt)%4)).decode("utf-8","ignore")
    return [l.strip() for l in txt.splitlines() if "://" in l]

def info(link):
    proto = link.split("://")[0]
    name = urllib.parse.unquote(link.split("#")[-1]) if "#" in link else ""
    if proto == "vmess":
        try:
            j = json.loads(base64.b64decode(link[8:] + "="*(-len(link[8:])%4)))
            return proto, j.get("add"), int(j.get("port",0)), j.get("net"), j.get("tls"), name or j.get("ps","")
        except Exception:
            return proto, None, 0, None, None, name
    u = urllib.parse.urlparse(link); q = urllib.parse.parse_qs(u.query)
    return proto, u.hostname, u.port, q.get("type",[""])[0], q.get("security",[""])[0], name

def ss_cipher(link):
    try:
        u = urllib.parse.urlparse(link)
        user = urllib.parse.unquote(u.username or "")
        if ":" not in user:
            user = base64.b64decode(user + "="*(-len(user)%4)).decode()
        return user.split(":")[0]
    except Exception:
        return "?"

NEAR = {"hk","tw","jp","kr","sg"}
def friendly(region, link):
    proto, host, port, typ, sec, name = info(link)
    if proto == "vless" and sec in ("reality","tls"): return True
    if proto == "vmess" and sec == "tls": return True
    if proto == "hysteria2": return True
    if proto == "trojan": return True
    if proto == "ss" and region in NEAR and port not in (19999,5555) \
       and ss_cipher(link) == "chacha20-ietf-poly1305": return True
    return False

def delay_of(link):
    m = re.search(r"\|\s*(\d+)ms", info(link)[5])
    return int(m.group(1)) if m else 9999

seen, out = set(), []
for region, path, cap in POOLS:
    try: links = parse(fetch(path))
    except Exception as e: print(path, "fetch err", e); continue
    kept = []
    for l in links:
        k = l.split("#")[0]
        if k in seen: continue
        seen.add(k)
        if friendly(region, l): kept.append(l)
    kept.sort(key=delay_of)
    kept = kept[:cap]
    out += kept
    print(region, "kept", len(kept), dict(collections.Counter(info(l)[0] for l in kept)), "total", len(out))
plain = "\n".join(out) + "\n"
open("nodes.txt","w").write(plain)
open("sub.txt","w").write(base64.b64encode(plain.encode()).decode() + "\n")
print("wrote", len(out), "nodes")
