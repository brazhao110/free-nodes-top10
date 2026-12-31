#!/usr/bin/env python3
"""Nanjing-Unicom-friendly, server-alive subset of passionsu-su/free-nodes.
Filter: vless reality/tls, vmess tls, hysteria2, trojan, near ss chacha20.
Then mihomo real-delay test (in GitHub Actions, direct egress) keeps only
nodes that actually answer; renamed by region and sorted by real delay.
Outputs:
  - sub.txt      (base64 subscription for Shadowrocket / v2rayN)
  - nodes.txt    (plain URI list)
  - clash.yaml   (full Mihomo / Clash Meta config with 3-layer proxy groups)
  - proxies.yaml (standalone proxy-provider YAML)
"""
import base64
import collections
import copy
import datetime
import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request

BASE = "https://raw.githubusercontent.com/passionsu-su/free-nodes/main/"
POOLS = [
    ("hk", "region/hk.txt", 10),
    ("tw", "region/tw.txt", 10),
    ("jp", "region/jp.txt", 15),
    ("kr", "region/kr.txt", 10),
    ("sg", "region/sg.txt", 15),
    ("cn", "v2ray/cn.txt", 30),
    ("us", "region/us.txt", 15),
    ("other", "region/other.txt", 20),
]
REGION_ORDER = {r: i for i, r in enumerate(["hk", "tw", "jp", "kr", "sg", "us", "cn", "other"])}
REGION_LABEL = {
    "hk": "🇭🇰 HK 香港",
    "tw": "🇹🇼 TW 台湾",
    "jp": "🇯🇵 JP 日本",
    "kr": "🇰🇷 KR 韩国",
    "sg": "🇸🇬 SG 新加坡",
    "us": "🇺🇸 US 美国",
}
# Chinese country name -> (flag, code) for renaming cn/other pool nodes
COUNTRY = {
    "英国": ("🇬🇧", "GB"), "荷兰": ("🇳🇱", "NL"), "德国": ("🇩🇪", "DE"), "法国": ("🇫🇷", "FR"),
    "美国": ("🇺🇸", "US"), "新加坡": ("🇸🇬", "SG"), "日本": ("🇯🇵", "JP"), "韩国": ("🇰🇷", "KR"),
    "香港": ("🇭🇰", "HK"), "台湾": ("🇹🇼", "TW"), "伊朗": ("🇮🇷", "IR"), "印尼": ("🇮🇩", "ID"),
    "爱沙尼亚": ("🇪🇪", "EE"), "立陶宛": ("🇱🇹", "LT"), "波兰": ("🇵🇱", "PL"), "加拿大": ("🇨🇦", "CA"),
    "巴西": ("🇧🇷", "BR"), "俄罗斯": ("🇷🇺", "RU"), "芬兰": ("🇫🇮", "FI"), "瑞典": ("🇸🇪", "SE"),
    "瑞士": ("🇨🇭", "CH"), "奥地利": ("🇦🇹", "AT"), "西班牙": ("🇪🇸", "ES"), "意大利": ("🇮🇹", "IT"),
    "印度": ("🇮🇳", "IN"), "泰国": ("🇹🇭", "TH"), "越南": ("🇻🇳", "VN"), "马来西亚": ("🇲🇾", "MY"),
    "菲律宾": ("🇵🇭", "PH"), "澳大利亚": ("🇦🇺", "AU"), "土耳其": ("🇹🇷", "TR"), "乌克兰": ("🇺🇦", "UA"),
    "智利": ("🇨🇱", "CL"), "爱尔兰": ("🇮🇪", "IE"), "挪威": ("🇳🇴", "NO"), "丹麦": ("🇩🇰", "DK"),
    "捷克": ("🇨🇿", "CZ"), "比利时": ("🇧🇪", "BE"), "葡萄牙": ("🇵🇹", "PT"), "罗马尼亚": ("🇷🇴", "RO"),
    "拉脱维亚": ("🇱🇻", "LV"), "保加利亚": ("🇧🇬", "BG"), "匈牙利": ("🇭🇺", "HU"), "希腊": ("🇬🇷", "GR"),
    "斯洛伐克": ("🇸🇰", "SK"), "卢森堡": ("🇱🇺", "LU"), "冰岛": ("🇮🇸", "IS"), "以色列": ("🇮🇱", "IL"),
    "阿联酋": ("🇦🇪", "AE"), "南非": ("🇿🇦", "ZA"), "墨西哥": ("🇲🇽", "MX"), "阿根廷": ("🇦🇷", "AR"),
}
FLAG_TO_COUNTRY = {flag: (flag, code, cn) for cn, (flag, code) in COUNTRY.items()}
EURO_CODES = {
    "GB", "DE", "FR", "NL", "SE", "FI", "PL", "EE", "IT", "CH", "AT", "ES",
    "IE", "NO", "DK", "CZ", "LT", "LV", "BE", "PT", "RO", "UA", "RU",
    "BG", "HU", "GR", "SK", "LU", "IS",
}
APAC_CODES = {"HK", "TW", "JP", "KR", "SG"}
MRS_BASE = "https://testingcf.jsdelivr.net/gh/MetaCubeX/meta-rules-dat@meta/geo/"
TEST_URL = "https://www.gstatic.com/generate_204"


def fetch(p):
    req = urllib.request.Request(BASE + p, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30).read().decode("utf-8", "ignore")


def parse(txt):
    txt = txt.strip()
    if "://" not in txt[:200]:
        txt = base64.b64decode(txt + "=" * (-len(txt) % 4)).decode("utf-8", "ignore")
    return [l.strip() for l in txt.splitlines() if "://" in l]


def info(link):
    proto = link.split("://")[0]
    name = urllib.parse.unquote(link.split("#")[-1]) if "#" in link else ""
    if proto == "vmess":
        try:
            j = json.loads(base64.b64decode(link[8:] + "=" * (-len(link[8:]) % 4)))
            return proto, j.get("add"), int(j.get("port", 0)), j.get("net"), j.get("tls"), name or j.get("ps", "")
        except Exception:
            return proto, None, 0, None, None, name
    u = urllib.parse.urlparse(link)
    q = urllib.parse.parse_qs(u.query)
    return proto, u.hostname, u.port, q.get("type", [""])[0], q.get("security", [""])[0], name


def ss_cipher(link):
    try:
        u = urllib.parse.urlparse(link)
        user = urllib.parse.unquote(u.username or "")
        if ":" not in user:
            user = base64.b64decode(user + "=" * (-len(user) % 4)).decode()
        return user.split(":")[0]
    except Exception:
        return "?"


NEAR = {"hk", "tw", "jp", "kr", "sg"}


def friendly(region, link):
    proto, host, port, typ, sec, name = info(link)
    if proto == "vless" and sec in ("reality", "tls"):
        return True
    if proto == "vmess" and sec == "tls":
        return True
    if proto == "hysteria2":
        return True
    if proto == "trojan":
        return True
    if (
        proto == "ss"
        and region in NEAR
        and port not in (19999, 5555)
        and ss_cipher(link) == "chacha20-ietf-poly1305"
    ):
        return True
    return False


def delay_of(link):
    m = re.search(r"\|\s*(\d+)ms", info(link)[5])
    return int(m.group(1)) if m else 9999


def region_label(region, link):
    if region in REGION_LABEL:
        return REGION_LABEL[region]
    name = info(link)[5]
    for cn, (flag, code) in COUNTRY.items():
        if cn in name:
            return f"{flag} {code} {cn}"
    m = re.search(r"([\U0001F1E6-\U0001F1FF]{2})", name)
    if m:
        flag = m.group(1)
        if flag in FLAG_TO_COUNTRY:
            f, code, cn = FLAG_TO_COUNTRY[flag]
            return f"{f} {code} {cn}"
        return f"{flag} 其他"
    return "🌐 其他"


def code_of_label(label):
    parts = label.split()
    if len(parts) >= 2 and re.fullmatch(r"[A-Z]{2}", parts[1]):
        return parts[1]
    return ""


def region_group_of(code):
    if code == "HK":
        return "🇭🇰 香港节点"
    if code == "TW":
        return "🇹🇼 台湾节点"
    if code == "JP":
        return "🇯🇵 日本节点"
    if code == "SG":
        return "🇸🇬 新加坡节点"
    if code == "KR":
        return "🇰🇷 韩国节点"
    if code == "US":
        return "🇺🇸 美国节点"
    if code in EURO_CODES:
        return "🇪🇺 欧洲节点"
    return "🌐 其他节点"


def sanitize_proxy(p, final_name, source_link=""):
    q = copy.deepcopy(p)
    q.pop("dialer-proxy", None)
    for k in [k for k in list(q.keys()) if str(k).startswith("x-")]:
        q.pop(k, None)
    q["name"] = final_name
    for int_key in ("port", "alterId"):
        if int_key in q:
            try:
                q[int_key] = int(q[int_key])
            except (ValueError, TypeError):
                pass
    if q.get("type") == "hysteria2":
        q.pop("tls", None)
    if source_link and "://" in source_link and not source_link.startswith("vmess://"):
        try:
            u = urllib.parse.urlparse(source_link)
            qs = {k.lower(): v for k, v in urllib.parse.parse_qs(u.query).items()}
            if qs.get("insecure", [""])[0] == "1" or qs.get("allowinsecure", [""])[0] == "1":
                q["skip-cert-verify"] = True
        except Exception:
            pass
    if q.get("type") not in ("http", "socks5") and "udp" not in q:
        q["udp"] = True
    return q


def alive_filter(cand):
    """Return list of (region, link, proxy_dict_or_none, delay_ms)."""
    try:
        import yaml
    except ImportError:
        print("no yaml, skip alive test")
        return [(r, l, None, 9999) for r, l in cand]

    by_name = {}
    for path in ["clash/all.yaml", "clash/cn.yaml"]:
        try:
            y = yaml.safe_load(fetch(path))
        except Exception as e:
            print(path, "fetch err", e)
            continue
        for p in (y or {}).get("proxies", []):
            pname = str(p.get("name", "")).strip()
            if pname:
                by_name.setdefault(pname, p)

    proxies, meta = [], []
    egress_url = os.environ.get("MIHOMO_EGRESS_PROXY", "")
    if egress_url:
        ep = urllib.parse.urlparse(egress_url)
        eg = {"name": "EGRESS", "type": "http", "server": ep.hostname, "port": ep.port}
        if ep.username:
            eg["username"] = urllib.parse.unquote(ep.username)
        if ep.password:
            eg["password"] = urllib.parse.unquote(ep.password)
        proxies.append(eg)

    for region, link in cand:
        p = by_name.get(info(link)[5].strip())
        if not p:
            continue
        q = sanitize_proxy(p, f"N{len(meta):03d}", link)
        if egress_url and q.get("type") != "hysteria2":
            q["dialer-proxy"] = "EGRESS"
        proxies.append(q)
        meta.append((region, link, p))

    if not meta:
        print("no clash proxy matched by_name")
        return [(r, l, None, 9999) for r, l in cand]

    binary = os.environ.get("MIHOMO_BIN", "./mihomo")
    if not os.path.exists(binary):
        print("no mihomo binary, skip alive test")
        return [(r, l, p, 9999) for r, l, p in meta]

    cfg = {
        "mixed-port": 17892,
        "external-controller": "127.0.0.1:19092",
        "mode": "rule",
        "log-level": "warning",
        "dns": {
            "enable": True,
            "enhanced-mode": "fake-ip",
            "fake-ip-range": "198.18.0.1/16",
            "nameserver": ["1.1.1.1", "8.8.8.8"],
            "proxy-server-nameserver": ["1.1.1.1"],
        },
        "proxies": proxies,
        "proxy-groups": [
            {
                "name": "TEST",
                "type": "select",
                "proxies": [f"N{i:03d}" for i in range(len(meta))],
            }
        ],
        "rules": ["MATCH,TEST"],
    }
    open("/tmp/mihomo-cfg.yaml", "w").write(yaml.safe_dump(cfg, allow_unicode=True))
    env = {k: v for k, v in os.environ.items() if "proxy" not in k.lower()}
    proc = subprocess.Popen(
        [binary, "-d", "/tmp", "-f", "/tmp/mihomo-cfg.yaml"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        env=env,
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def delay_one(i):
        for _ in range(2):
            q = urllib.parse.urlencode({"url": "https://www.gstatic.com/generate_204", "timeout": 6000})
            try:
                req = urllib.request.Request(f"http://127.0.0.1:19092/proxies/N{i:03d}/delay?" + q)
                r = json.load(opener.open(req, timeout=15))
                d = r.get("delay")
                if d:
                    return int(d)
            except Exception:
                pass
        return None

    try:
        time.sleep(2)
        from concurrent.futures import ThreadPoolExecutor

        with ThreadPoolExecutor(max_workers=16) as ex:
            delays = list(ex.map(delay_one, range(len(meta))))
    finally:
        proc.terminate()

    alive = [
        (meta[i][0], meta[i][1], meta[i][2], d)
        for i, d in enumerate(delays)
        if d is not None
    ]
    print(f"alive {len(alive)}/{len(meta)}")
    # Safety: if test environment is broken, do not publish a near-empty sub
    if len(alive) >= 5:
        return alive
    return [(r, l, p, 9999) for r, l, p in meta]


def build_clash_config(clash_proxies, proxy_meta):
    """Build full Mihomo / Clash Meta config with 3-layer dynamic proxy-groups."""
    all_names = [p["name"] for p in clash_proxies]
    apac_names = [m["name"] for m in proxy_meta if m["code"] in APAC_CODES]
    other_from_apac = [n for n in all_names if n not in set(apac_names)]

    region_buckets = collections.defaultdict(list)
    for m in proxy_meta:
        region_buckets[region_group_of(m["code"])].append(m["name"])

    region_order = [
        "🇭🇰 香港节点",
        "🇹🇼 台湾节点",
        "🇯🇵 日本节点",
        "🇸🇬 新加坡节点",
        "🇰🇷 韩国节点",
        "🇺🇸 美国节点",
        "🇪🇺 欧洲节点",
        "🌐 其他节点",
    ]
    present_regions = [rg for rg in region_order if region_buckets.get(rg)]

    builtins = {"DIRECT", "REJECT", "REJECT-DROP"}
    existing_groups = {
        "🚀 节点选择",
        "♻️ 自动选择",
        "🛡️ 故障转移",
        "🖐️ 手动切换",
        "🤖 AI 服务",
        "📺 YouTube",
        "🎬 国外媒体",
        "💬 Telegram",
        "🔍 谷歌服务",
        "🐙 GitHub / 开发",
        "Ⓜ️ 微软服务",
        "🍎 苹果服务",
        "🎮 游戏平台",
        "🛑 广告拦截",
        "🎯 全球直连",
        "🐟 漏网之鱼",
        *present_regions,
    }
    if apac_names:
        existing_groups.add("🌏 亚太低延迟")

    def pick_existing(items):
        out, seen_i = [], set()
        for item in items:
            if item in seen_i:
                continue
            if item in builtins or item in existing_groups:
                out.append(item)
                seen_i.add(item)
        return out

    groups = []
    # Layer 1: Entry & Auto
    groups.append({
        "name": "🚀 节点选择",
        "type": "select",
        "proxies": pick_existing([
            "♻️ 自动选择",
            "🌏 亚太低延迟",
            "🛡️ 故障转移",
            *present_regions,
            "🖐️ 手动切换",
            "DIRECT",
        ]),
    })
    groups.append({
        "name": "♻️ 自动选择",
        "type": "url-test",
        "url": TEST_URL,
        "interval": 180,
        "tolerance": 50,
        "lazy": False,
        "proxies": list(all_names),
    })
    if apac_names:
        groups.append({
            "name": "🌏 亚太低延迟",
            "type": "url-test",
            "url": TEST_URL,
            "interval": 180,
            "tolerance": 50,
            "lazy": False,
            "proxies": list(apac_names),
        })
    groups.append({
        "name": "🛡️ 故障转移",
        "type": "fallback",
        "url": TEST_URL,
        "interval": 120,
        "lazy": False,
        "proxies": list(apac_names) + list(other_from_apac),
    })
    groups.append({
        "name": "🖐️ 手动切换",
        "type": "select",
        "proxies": list(all_names),
    })

    # Layer 2: Scene / App groups
    groups.append({
        "name": "🤖 AI 服务",
        "type": "select",
        "proxies": pick_existing([
            "🇺🇸 美国节点",
            "🇯🇵 日本节点",
            "🇸🇬 新加坡节点",
            "🇹🇼 台湾节点",
            "🇪🇺 欧洲节点",
            "🇰🇷 韩国节点",
            "🚀 节点选择",
            "♻️ 自动选择",
            "🛡️ 故障转移",
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "📺 YouTube",
        "type": "select",
        "proxies": pick_existing([
            "🚀 节点选择",
            "🌏 亚太低延迟",
            "♻️ 自动选择",
            "🛡️ 故障转移",
            *present_regions,
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "🎬 国外媒体",
        "type": "select",
        "proxies": pick_existing([
            "🚀 节点选择",
            "🇺🇸 美国节点",
            "🇯🇵 日本节点",
            "🇸🇬 新加坡节点",
            "🇹🇼 台湾节点",
            "🇭🇰 香港节点",
            "🇪🇺 欧洲节点",
            "♻️ 自动选择",
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "💬 Telegram",
        "type": "select",
        "proxies": pick_existing([
            "🚀 节点选择",
            "🌏 亚太低延迟",
            "🇸🇬 新加坡节点",
            "🇭🇰 香港节点",
            "🇯🇵 日本节点",
            "🇺🇸 美国节点",
            "🛡️ 故障转移",
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "🔍 谷歌服务",
        "type": "select",
        "proxies": pick_existing([
            "🚀 节点选择",
            "🌏 亚太低延迟",
            "♻️ 自动选择",
            "🛡️ 故障转移",
            *present_regions,
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "🐙 GitHub / 开发",
        "type": "select",
        "proxies": pick_existing([
            "🚀 节点选择",
            "🌏 亚太低延迟",
            "♻️ 自动选择",
            "DIRECT",
            *present_regions,
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "Ⓜ️ 微软服务",
        "type": "select",
        "proxies": pick_existing([
            "DIRECT",
            "🚀 节点选择",
            "🌏 亚太低延迟",
            "🇺🇸 美国节点",
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "🍎 苹果服务",
        "type": "select",
        "proxies": pick_existing([
            "DIRECT",
            "🚀 节点选择",
            "🌏 亚太低延迟",
            "🇺🇸 美国节点",
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "🎮 游戏平台",
        "type": "select",
        "proxies": pick_existing([
            "DIRECT",
            "🚀 节点选择",
            "🇭🇰 香港节点",
            "🇯🇵 日本节点",
            "🇸🇬 新加坡节点",
            "🇺🇸 美国节点",
            "🖐️ 手动切换",
        ]),
    })
    groups.append({
        "name": "🛑 广告拦截",
        "type": "select",
        "proxies": ["REJECT", "REJECT-DROP", "DIRECT"],
    })
    groups.append({
        "name": "🎯 全球直连",
        "type": "select",
        "proxies": ["DIRECT", "🚀 节点选择"],
    })
    groups.append({
        "name": "🐟 漏网之鱼",
        "type": "select",
        "proxies": pick_existing([
            "🚀 节点选择",
            "🎯 全球直连",
            "♻️ 自动选择",
            "🛡️ 故障转移",
            "🖐️ 手动切换",
        ]),
    })

    # Layer 3: Regional url-test groups
    for rg in present_regions:
        groups.append({
            "name": rg,
            "type": "url-test",
            "url": TEST_URL,
            "interval": 180,
            "tolerance": 50,
            "lazy": False,
            "proxies": region_buckets[rg],
        })

    def mrs_domain(name, rel):
        return name, {
            "type": "http",
            "behavior": "domain",
            "format": "mrs",
            "url": MRS_BASE + rel,
            "path": f"./ruleset/{name}.mrs",
            "interval": 86400,
        }

    def mrs_ip(name, rel):
        return name, {
            "type": "http",
            "behavior": "ipcidr",
            "format": "mrs",
            "url": MRS_BASE + rel,
            "path": f"./ruleset/{name}.mrs",
            "interval": 86400,
        }

    rule_providers = dict([
        mrs_domain("private", "geosite/private.mrs"),
        mrs_domain("ads", "geosite/category-ads-all.mrs"),
        mrs_domain("ai", "geosite/category-ai-!cn.mrs"),
        mrs_domain("google-gemini", "geosite/google-gemini.mrs"),
        mrs_domain("youtube", "geosite/youtube.mrs"),
        mrs_domain("netflix", "geosite/netflix.mrs"),
        mrs_domain("disney", "geosite/disney.mrs"),
        mrs_domain("spotify", "geosite/spotify.mrs"),
        mrs_domain("tiktok", "geosite/tiktok.mrs"),
        mrs_domain("twitch", "geosite/twitch.mrs"),
        mrs_domain("telegram", "geosite/telegram.mrs"),
        mrs_domain("github", "geosite/github.mrs"),
        mrs_domain("dev", "geosite/category-dev.mrs"),
        mrs_domain("google", "geosite/google.mrs"),
        mrs_domain("twitter", "geosite/twitter.mrs"),
        mrs_domain("apple-cn", "geosite/apple-cn.mrs"),
        mrs_domain("apple", "geosite/apple.mrs"),
        mrs_domain("microsoft-cn", "geosite/microsoft@cn.mrs"),
        mrs_domain("microsoft", "geosite/microsoft.mrs"),
        mrs_domain("steam-cn", "geosite/steam@cn.mrs"),
        mrs_domain("steam", "geosite/steam.mrs"),
        mrs_domain("games-cn", "geosite/category-games@cn.mrs"),
        mrs_domain("games", "geosite/category-games.mrs"),
        mrs_domain("cn", "geosite/cn.mrs"),
        mrs_domain("geolocation-not-cn", "geosite/geolocation-!cn.mrs"),
        mrs_ip("private-ip", "geoip/private.mrs"),
        mrs_ip("telegram-ip", "geoip/telegram.mrs"),
        mrs_ip("google-ip", "geoip/google.mrs"),
        mrs_ip("netflix-ip", "geoip/netflix.mrs"),
        mrs_ip("twitter-ip", "geoip/twitter.mrs"),
        mrs_ip("cn-ip", "geoip/cn.mrs"),
    ])

    rules = [
        "RULE-SET,private,🎯 全球直连",
        "RULE-SET,private-ip,🎯 全球直连,no-resolve",
        "RULE-SET,ads,🛑 广告拦截",
        "RULE-SET,google-gemini,🤖 AI 服务",
        "RULE-SET,ai,🤖 AI 服务",
        "RULE-SET,youtube,📺 YouTube",
        "RULE-SET,netflix,🎬 国外媒体",
        "RULE-SET,netflix-ip,🎬 国外媒体,no-resolve",
        "RULE-SET,disney,🎬 国外媒体",
        "RULE-SET,spotify,🎬 国外媒体",
        "RULE-SET,tiktok,🎬 国外媒体",
        "RULE-SET,twitch,🎬 国外媒体",
        "RULE-SET,telegram,💬 Telegram",
        "RULE-SET,telegram-ip,💬 Telegram,no-resolve",
        "RULE-SET,github,🐙 GitHub / 开发",
        "RULE-SET,dev,🐙 GitHub / 开发",
        "RULE-SET,google,🔍 谷歌服务",
        "RULE-SET,google-ip,🔍 谷歌服务,no-resolve",
        "RULE-SET,twitter,🚀 节点选择",
        "RULE-SET,twitter-ip,🚀 节点选择,no-resolve",
        "RULE-SET,apple-cn,🎯 全球直连",
        "RULE-SET,apple,🍎 苹果服务",
        "RULE-SET,microsoft-cn,🎯 全球直连",
        "RULE-SET,microsoft,Ⓜ️ 微软服务",
        "RULE-SET,steam-cn,🎯 全球直连",
        "RULE-SET,games-cn,🎯 全球直连",
        "RULE-SET,steam,🎮 游戏平台",
        "RULE-SET,games,🎮 游戏平台",
        "RULE-SET,cn,🎯 全球直连",
        "RULE-SET,geolocation-not-cn,🚀 节点选择",
        "RULE-SET,cn-ip,🎯 全球直连",
        "MATCH,🐟 漏网之鱼",
    ]

    return {
        "mixed-port": 7890,
        "allow-lan": True,
        "bind-address": "*",
        "mode": "rule",
        "log-level": "warning",
        "ipv6": False,
        "unified-delay": True,
        "tcp-concurrent": True,
        "find-process-mode": "strict",
        "keep-alive-interval": 30,
        "profile": {
            "store-selected": True,
            "store-fake-ip": True,
        },
        "dns": {
            "enable": True,
            "ipv6": False,
            "listen": "0.0.0.0:1053",
            "enhanced-mode": "fake-ip",
            "fake-ip-range": "198.18.0.1/16",
            "fake-ip-filter": [
                "*.lan",
                "*.local",
                "+.arpa",
                "time.*.com",
                "ntp.*.com",
                "+.msftconnecttest.com",
                "+.msftncsi.com",
                "localhost.ptlogin2.qq.com",
                "localhost.sec.qq.com",
                "+.weixin.qq.com",
                "dns.weixin.qq.com",
                "+.stun.*.*",
                "+.stun.*.*.*",
            ],
            "default-nameserver": ["223.5.5.5", "119.29.29.29"],
            "proxy-server-nameserver": [
                "https://dns.alidns.com/dns-query",
                "https://doh.pub/dns-query",
            ],
            "nameserver": [
                "https://dns.alidns.com/dns-query",
                "https://doh.pub/dns-query",
            ],
        },
        "proxies": clash_proxies,
        "proxy-groups": groups,
        "rule-providers": rule_providers,
        "rules": rules,
    }


def main():
    # ---- collect friendly candidates ----
    seen, cand = set(), []  # (region, link)
    for region, path, cap in POOLS:
        try:
            links = parse(fetch(path))
        except Exception as e:
            print(path, "fetch err", e)
            continue
        kept = []
        for l in links:
            k = l.split("#")[0]
            if k in seen:
                continue
            seen.add(k)
            if friendly(region, l):
                kept.append(l)
        kept.sort(key=delay_of)
        cand += [(region, l) for l in kept[:cap]]
        print(region, "candidates", len(kept[:cap]))
    print("total candidates", len(cand))

    results = alive_filter(cand)
    results.sort(key=lambda x: (REGION_ORDER.get(x[0], 99), x[3]))

    # ---- rename by region, numbered per region ----
    counts = collections.Counter()
    out_links = []
    clash_proxies = []
    proxy_meta = []
    for region, link, pdict, delay_ms in results:
        label = region_label(region, link)
        counts[label] += 1
        final_name = f"{label}{counts[label]:02d}"
        out_links.append(link.split("#")[0] + "#" + urllib.parse.quote(final_name))
        if pdict is not None:
            clash_proxies.append(sanitize_proxy(pdict, final_name, link))
            proxy_meta.append({
                "name": final_name,
                "label": label,
                "code": code_of_label(label),
                "delay": delay_ms,
            })

    plain = "\n".join(out_links) + "\n"
    open("nodes.txt", "w", encoding="utf-8").write(plain)
    open("sub.txt", "w", encoding="utf-8").write(base64.b64encode(plain.encode()).decode() + "\n")
    print("wrote", len(out_links), "uri nodes", dict(counts))

    if clash_proxies:
        import yaml

        class NoAliasDumper(yaml.SafeDumper):
            def ignore_aliases(self, data):
                return True

        now_cn = (
            datetime.datetime.now(datetime.timezone.utc)
            + datetime.timedelta(hours=8)
        ).strftime("%Y-%m-%d %H:%M:%S +08:00")
        cfg = build_clash_config(clash_proxies, proxy_meta)
        header = (
            "# free-nodes-top10 — Mihomo / Clash Meta 完整配置\n"
            f"# 更新时间: {now_cn} | 在线节点: {len(clash_proxies)}\n"
            "# 订阅地址 (jsDelivr, 自动清缓存推荐): https://cdn.jsdelivr.net/gh/brazhao110/free-nodes-top10@main/clash.yaml\n"
            "# 订阅地址 (Statically):               https://cdn.statically.io/gh/brazhao110/free-nodes-top10/main/clash.yaml\n"
            "# 仅限临时备用，勿用于网银/支付登录。\n\n"
        )
        open("clash.yaml", "w", encoding="utf-8").write(
            header + yaml.dump(cfg, Dumper=NoAliasDumper, allow_unicode=True, sort_keys=False, width=1000)
        )
        open("proxies.yaml", "w", encoding="utf-8").write(
            header + yaml.dump({"proxies": clash_proxies}, Dumper=NoAliasDumper, allow_unicode=True, sort_keys=False, width=1000)
        )
        print("wrote clash.yaml & proxies.yaml with", len(clash_proxies), "proxies and", len(cfg["proxy-groups"]), "groups")


if __name__ == "__main__":
    main()
