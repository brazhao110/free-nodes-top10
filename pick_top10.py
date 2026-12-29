#!/usr/bin/env python3
"""Nanjing-Unicom-friendly, server-alive subset of passionsu-su/free-nodes.
Filter: vless reality/tls, vmess tls, hysteria2, trojan, near ss chacha20.
Then mihomo real-delay test (in GitHub Actions, direct egress) keeps only
nodes that actually answer; renamed by region. Refreshed every 8 hours.
Output: sub.txt (base64 subscription), nodes.txt (plain)."""
import urllib.request, urllib.parse, base64, json, re, collections, os, subprocess, time

BASE = "https://raw.githubusercontent.com/passionsu-su/free-nodes/main/"
POOLS = [("hk","region/hk.txt",10),("tw","region/tw.txt",10),
         ("jp","region/jp.txt",15),("kr","region/kr.txt",10),
         ("sg","region/sg.txt",15),("cn","v2ray/cn.txt",30),
         ("us","region/us.txt",15),("other","region/other.txt",20)]
REGION_LABEL = {"hk":"🇭🇰 HK 香港","tw":"🇹🇼 TW 台湾","jp":"🇯🇵 JP 日本",
                "kr":"🇰🇷 KR 韩国","sg":"🇸🇬 SG 新加坡","us":"🇺🇸 US 美国"}
# chinese country name -> (flag, code) for renaming cn/other pool nodes
COUNTRY = {"英国":("🇬🇧","GB"),"荷兰":("🇳🇱","NL"),"德国":("🇩🇪","DE"),"法国":("🇫🇷","FR"),
 "美国":("🇺🇸","US"),"新加坡":("🇸🇬","SG"),"日本":("🇯🇵","JP"),"韩国":("🇰🇷","KR"),
 "香港":("🇭🇰","HK"),"台湾":("🇹🇼","TW"),"伊朗":("🇮🇷","IR"),"印尼":("🇮🇩","ID"),
 "爱沙尼亚":("🇪🇪","EE"),"立陶宛":("🇱🇹","LT"),"波兰":("🇵🇱","PL"),"加拿大":("🇨🇦","CA"),
 "巴西":("🇧🇷","BR"),"俄罗斯":("🇷🇺","RU"),"芬兰":("🇫🇮","FI"),"瑞典":("🇸🇪","SE"),
 "瑞士":("🇨🇭","CH"),"奥地利":("🇦🇹","AT"),"西班牙":("🇪🇸","ES"),"意大利":("🇮🇹","IT"),
 "印度":("🇮🇳","IN"),"泰国":("🇹🇭","TH"),"越南":("🇻🇳","VN"),"马来西亚":("🇲🇾","MY"),
 "菲律宾":("🇵🇭","PH"),"澳大利亚":("🇦🇺","AU"),"土耳其":("🇹🇷","TR"),"乌克兰":("🇺🇦","UA")}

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

def region_label(region, link):
    if region in REGION_LABEL: return REGION_LABEL[region]
    name = info(link)[5]
    for cn,(flag,code) in COUNTRY.items():
        if cn in name: return f"{flag} {code} {cn}"
    m = re.search(r"([\U0001F1E6-\U0001F1FF]{2})", name)
    if m: return f"{m.group(1)} 其他"
    return "🌐 其他"

# ---- collect friendly candidates ----
seen, cand = set(), []   # (region, link)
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
    cand += [(region, l) for l in kept[:cap]]
    print(region, "candidates", len(kept[:cap]))
print("total candidates", len(cand))

# ---- mihomo alive test (skip gracefully if unavailable) ----
def alive_filter(cand):
    try:
        import yaml
    except ImportError:
        print("no yaml, skip alive test"); return cand
    binary = os.environ.get("MIHOMO_BIN", "./mihomo")
    if not os.path.exists(binary):
        print("no mihomo binary, skip alive test"); return cand
    by_name = {}
    for path in ["clash/all.yaml","clash/cn.yaml"]:
        try: y = yaml.safe_load(fetch(path))
        except Exception: continue
        for p in y.get("proxies", []): by_name.setdefault(p["name"], p)
    proxies, meta = [], []
    # local VM test needs egress CONNECT; GitHub Actions dials directly
    egress_url = os.environ.get("MIHOMO_EGRESS_PROXY","")
    if egress_url:
        ep = urllib.parse.urlparse(egress_url)
        eg = {"name":"EGRESS","type":"http","server":ep.hostname,"port":ep.port}
        if ep.username: eg["username"] = urllib.parse.unquote(ep.username)
        if ep.password: eg["password"] = urllib.parse.unquote(ep.password)
        proxies.append(eg)
    for region, link in cand:
        p = by_name.get(info(link)[5])
        if not p: continue
        q = dict(p); q["name"] = f"N{len(meta):03d}"
        if egress_url and q.get("type") != "hysteria2": q["dialer-proxy"] = "EGRESS"
        proxies.append(q); meta.append((region, link))
    if not meta: return cand
    cfg = {"mixed-port":17892,"external-controller":"127.0.0.1:19092","mode":"rule",
           "log-level":"warning",
           "dns":{"enable":True,"enhanced-mode":"fake-ip","fake-ip-range":"198.18.0.1/16",
                  "nameserver":["1.1.1.1","8.8.8.8"],"proxy-server-nameserver":["1.1.1.1"]},
           "proxies":proxies,
           "proxy-groups":[{"name":"TEST","type":"select",
                            "proxies":[f"N{i:03d}" for i in range(len(meta))]}],
           "rules":["MATCH,TEST"]}
    open("/tmp/mihomo-cfg.yaml","w").write(yaml.safe_dump(cfg, allow_unicode=True))
    env = {k:v for k,v in os.environ.items() if "proxy" not in k.lower()}
    proc = subprocess.Popen([binary,"-d","/tmp","-f","/tmp/mihomo-cfg.yaml"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, env=env)
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    def delay_one(i):
        for _ in range(2):
            q = urllib.parse.urlencode({"url":"http://www.gstatic.com/generate_204","timeout":6000})
            try:
                req = urllib.request.Request(f"http://127.0.0.1:19092/proxies/N{i:03d}/delay?"+q)
                r = json.load(opener.open(req, timeout=15))
                if r.get("delay"): return True
            except Exception: pass
        return False
    try:
        time.sleep(2)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=16) as ex:
            oks = list(ex.map(delay_one, range(len(meta))))
    finally:
        proc.terminate()
    alive = [meta[i] for i,ok in enumerate(oks) if ok]
    print(f"alive {len(alive)}/{len(meta)}")
    # safety: if test environment is broken, do not publish a near-empty sub
    return alive if len(alive) >= 5 else cand

cand = alive_filter(cand)

# ---- rename by region, numbered per region ----
counts, out = collections.Counter(), []
for region, link in cand:
    label = region_label(region, link)
    counts[label] += 1
    out.append(link.split("#")[0] + "#" + urllib.parse.quote(f"{label}{counts[label]:02d}"))
plain = "\n".join(out) + "\n"
open("nodes.txt","w").write(plain)
open("sub.txt","w").write(base64.b64encode(plain.encode()).decode() + "\n")
print("wrote", len(out), "nodes", dict(counts))
