# free-nodes-top10

Nanjing-Unicom-friendly subset of [passionsu-su/free-nodes](https://github.com/passionsu-su/free-nodes):
only GFW-resistant transports (`vless` reality/tls, `vmess` tls, `hysteria2`, `trojan`, near-region `ss` chacha20), near regions first, real-delay tested and refreshed every 8 hours by GitHub Actions (verified with `mihomo -t`).

## Subscriptions

### Clash / Mihomo Full Config (`clash.yaml`) — 含完整策略组与分流规则
Recommended for **Clash Verge Rev / FlClash / Mihomo Party / OpenClash / CMFA**:
- jsDelivr CDN (auto-purged on every update, recommended): `https://cdn.jsdelivr.net/gh/brazhao110/free-nodes-top10@main/clash.yaml`
- Statically CDN (may cache `main` longer): `https://cdn.statically.io/gh/brazhao110/free-nodes-top10/main/clash.yaml`

### Clash Proxy-Provider Only (`proxies.yaml`) — 仅节点列表，不含策略组
For embedding into your own existing Clash/Mihomo config via `proxy-providers`:
- jsDelivr CDN: `https://cdn.jsdelivr.net/gh/brazhao110/free-nodes-top10@main/proxies.yaml`
- Statically CDN: `https://cdn.statically.io/gh/brazhao110/free-nodes-top10/main/proxies.yaml`

### Shadowrocket / Base64 (`sub.txt`)
- jsDelivr CDN: `https://cdn.jsdelivr.net/gh/brazhao110/free-nodes-top10@main/sub.txt`
- Statically CDN: `https://cdn.statically.io/gh/brazhao110/free-nodes-top10/main/sub.txt`

## Strategy Groups (3-Layer Architecture)
1. **Entry & Auto**: `🚀 节点选择`, `♻️ 自动选择`, `🌏 亚太低延迟`, `🛡️ 故障转移`, `🖐️ 手动切换`
2. **Scene / App**: `🤖 AI 服务` (prefers non-HK regions), `📺 YouTube`, `🎬 国外媒体`, `💬 Telegram`, `🔍 谷歌服务`, `🐙 GitHub / 开发`, `Ⓜ️ 微软服务`, `🍎 苹果服务`, `🎮 游戏平台`, `🛑 广告拦截`, `🎯 全球直连`, `🐟 漏网之鱼`
3. **Regional `url-test`** (auto-omitted if empty): `🇭🇰 香港节点`, `🇹🇼 台湾节点`, `🇯🇵 日本节点`, `🇸🇬 新加坡节点`, `🇰🇷 韩国节点`, `🇺🇸 美国节点`, `🇪🇺 欧洲节点`, `🌐 其他节点`

Public nodes only — temporary backup use, not for banking/payment logins.
