# Polaris

个人维护的 **sing-box 规则集（`.srs`）** 与 **Hysteria2 ACL（`rule.acl`）** 自动化构建仓库。

- **sing-box 规则集**：聚合上游 `Loyalsoldier/v2ray-rules-dat`、`v2fly/geoip` 与手工分流规则，自动去重、互斥剔除并编译为 `.srs` 产物。
- **Hysteria2 ACL**：从结构化 `rules.yaml` 自动生成服务端 `rule.acl`。
- **GitHub Actions**：支持变更触发、每日定时同步上游并自动编译回推至 `av` 分支。

## 目录结构

```text
polaris/
├── sing-box/
│   ├── manual/                  # 手工维护的规则源（唯一需要编辑的目录）
│   │   ├── curated-cn.json      # CN 补录与排除规则
│   │   ├── curated-proxy.json   # 按国家维护的代理分流规则 (flows)
│   │   └── flow-direct.json     # 纯手工媒体直连规则
│   ├── aggregate/               # 聚合脚本及生成的中间 JSON（请勿手改）
│   │   └── merge.py
│   ├── flow-cn.srs              # 编译产物：中国大陆直连规则（域名 + GeoIP）
│   ├── flow-direct.srs          # 编译产物：媒体直连规则
│   ├── flow-proxy-us.srs        # 编译产物：美国分流规则
│   ├── flow-proxy-uk.srs        # 编译产物：英国分流规则
│   ├── flow-proxy-jp.srs        # 编译产物：日本分流规则
│   └── README.md                # sing-box 规则格式与维护细则
├── hysteria/
│   ├── rules.yaml               # Hysteria2 ACL 规则源（唯一需要编辑的文件）
│   ├── hy-acl.py                # ACL 生成脚本
│   ├── rule.acl                 # 自动生成的最终 ACL
│   └── README.md                # Hysteria2 服务端部署说明
└── .github/workflows/
    ├── singbox-srs.yaml         # sing-box 规则聚合与 .srs 编译工作流
    └── hysteria-acl.yaml        # Hysteria2 ACL 生成工作流
```

## sing-box 规则集

### 产物地址（`av` 分支）

| 文件 | 用途 | Raw 地址 |
|---|---|---|
| `flow-cn.srs` | 中国大陆域名 + GeoIP（已自动剔除 `google-cn` 与全部 `flow-proxy-*` 域名） | `https://raw.githubusercontent.com/murelux/polaris/av/sing-box/flow-cn.srs` |
| `flow-direct.srs` | 服务器媒体直连域名 | `https://raw.githubusercontent.com/murelux/polaris/av/sing-box/flow-direct.srs` |
| `flow-proxy-us.srs` | 美国分流规则（含 Google / Play / Apple / Microsoft / 美区金融等） | `https://raw.githubusercontent.com/murelux/polaris/av/sing-box/flow-proxy-us.srs` |
| `flow-proxy-uk.srs` | 英国分流规则 | `https://raw.githubusercontent.com/murelux/polaris/av/sing-box/flow-proxy-uk.srs` |
| `flow-proxy-jp.srs` | 日本分流规则 | `https://raw.githubusercontent.com/murelux/polaris/av/sing-box/flow-proxy-jp.srs` |

### 路由与 DNS 配置建议

1. **`flow-cn.srs` 与 `flow-proxy-*.srs` 已在构建阶段保证域名互斥**：`merge.py` 会从上游 `direct-list.txt` 自动剔除 `google-cn.txt` 及所有 `curated-proxy.json` 声明的域名，避免 Google Play / 海外 CDN 误入直连。
2. **推荐客户端直接使用本仓库的 `flow-cn.srs`**（或在 `dns.rules`、`route.rules` 中将 `flow-proxy-*.srs` 排在 CN 规则之前），防止客户端用国内 DNS 解析出大陆 Google 缓存 IP 后发往海外服务端造成 `direct` 超时。
3. **服务端 `route.rules`** 同样建议将 `flow-proxy-*.srs` 置于 `flow-cn.srs` 之前。

详细字段规范见 [`sing-box/README.md`](sing-box/README.md)。

## Hysteria2 ACL

- 编辑 `hysteria/rules.yaml` 后推送至 `av` 分支，GitHub Actions 会自动运行 `hysteria/hy-acl.py` 更新 `hysteria/rule.acl`。
- Raw 地址：`https://raw.githubusercontent.com/murelux/polaris/av/hysteria/rule.acl`

服务端拉取与部署方式见 [`hysteria/README.md`](hysteria/README.md)。

## 本地构建

```bash
# 重新生成 sing-box 聚合 JSON（Python 3.10+，仅标准库）
python sing-box/aggregate/merge.py

# 重新生成 Hysteria2 ACL（需要 pyyaml）
python hysteria/hy-acl.py
```

## 自动化工作流

- **`.github/workflows/singbox-srs.yaml`**：`sing-box/**` 变动、每日 `22:00 UTC` 定时或手动触发，自动拉取上游、构建 JSON、使用最新 `sing-box` 编译 `.srs` 并提交到 `av` 分支。
- **`.github/workflows/hysteria-acl.yaml`**：`hysteria/rules.yaml` 或 `hy-acl.py` 变动或手动触发，自动重新生成并提交 `hysteria/rule.acl`。
- 两个工作流共享 `concurrency` 互斥组，避免并发推送冲突。
