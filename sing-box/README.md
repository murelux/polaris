# vpn-rule


## 匹配逻辑总览

同一规则内多类字段之间是 AND 关系，同类字段内部多个值之间是 OR 关系。

## 域名匹配

domain : 精确匹配完整域名
> `"google.com"` 仅匹配该域名本身，不含子域

domain_suffix : 匹配域名后缀（含本身及所有子域）
> `"google.com"` → 命中 `mail.google.com`、`www.google.com`

domain_keyword : 匹配域名中含有某关键词
> `"google"` → 命中 `google.com`、`googleapis.com`
> 匹配范围最宽泛，容易误伤，如 `"cn"` 会误命中 `techcrunch.com`

domain_regex : 用正则表达式匹配域名
> `"^stun\\..+"` → 命中所有 `stun.*`

## IP 匹配

ip_cidr : 匹配目标 IP 的 CIDR 段
> `"1.1.1.0/24"`，支持 IPv4 / IPv6
> 在路由规则里开启 `rule_set_ipcidr_match_source` 后，会变成匹配来源 IP

source_ip_cidr : 匹配来源 IP 的 CIDR 段
> 用于限制特定客户端 IP，比 `auth_user` 更灵活

## 端口匹配

port : 精确匹配目标端口
> `[80, 443]`

port_range : 匹配目标端口范围
> `"1000:2000"` 表示 1000-2000，`":3000"` 表示 ≤3000，`"4000:"` 表示 ≥4000

source_port : 精确匹配来源端口
> `[12345]`

source_port_range : 匹配来源端口范围
> 语法同 `port_range`

## 协议与网络

network : 匹配传输层协议
> `"tcp"` / `"udp"`

query_type : 匹配 DNS 查询类型（仅用于 DNS 规则集）
> `"A"` / `"AAAA"` / `"HTTPS"` 或整数类型值

## 进程匹配（Linux / Windows / macOS）

process_name : 匹配进程名
> `"curl"`、`"chrome.exe"`

process_path : 匹配进程完整路径
> `"/usr/bin/curl"`

process_path_regex : 用正则匹配进程路径（sing-box ≥ 1.10.0）
> `"^/usr/bin/.+"`

## 移动端专用（Android / Apple 图形客户端）

package_name : 匹配 Android 应用包名
> `"com.android.chrome"`

wifi_ssid : 匹配 Wi-Fi 网络名称
> `"MyHome"`

wifi_bssid : 匹配 Wi-Fi 接入点 MAC 地址
> `"00:11:22:33:44:55"`

## 网络状态

network_type : 按网络类型匹配
> `"wifi"` / `"cellular"` / `"ethernet"` / `"other"`

network_is_expensive : 匹配计费网络
> Android 移动数据 / iOS 热点蜂窝时为 `true`

network_is_constrained : 匹配低流量模式
> 仅 Apple 平台，开启「低数据模式」时为 `true`

## 接口地址

network_interface_address : 按接口类型匹配该接口的 IP CIDR（移动客户端）
> 与 `network_type` 对应，匹配该类型网络接口的地址段

default_interface_address : 匹配系统默认路由接口的 IP CIDR（Linux / Windows / macOS）
> 多网卡 / 多出口 VPS 可按出口 IP 段分流

## 逻辑控制

invert : 取反，将整条规则的匹配结果反转
> `true` 表示「不匹配时才命中」

type: "logical" : 创建逻辑组合规则
> 配合 `mode: "and"/"or"` 与嵌套 `rules` 实现复杂条件
> 示例：仅对 UDP 且目标 443 端口生效
> ```json
> {
>   "type": "logical",
>   "mode": "and",
>   "rules": [
>     { "network": ["udp"] },
>     { "port":  }
>   ]
> }
