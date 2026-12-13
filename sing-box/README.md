# sing-box 规则工作流

## 目录职责

- `sing-box/`
  只存放最终产物 `.srs` 和本说明文件。
- `sing-box/manual/`
  手工维护的规则源。
- `sing-box/aggregate/`
  生成脚本、上游自动生成的 JSON，以及最终用于编译 `.srs` 的 merged JSON。

## 当前文件说明

### `manual/`

- `curated-cn.json`
  CN 规则的手工补录文件。
- `curated-proxy.json`
  `proxy` 规则的唯一手工入口，按国家维护 `flows`。
- `flow-direct.json`
  服务器媒体直连规则的手工入口，不依赖上游列表。

### `curated-cn.json`

支持两层配置：

- `version` / `rules`
  仍然是标准的 sing-box rule-set source format，所以 `rules` 必须存在；如果暂时只想写 `extra_rules`，也要保留 `"rules": []`。
- `exclude_domain_suffix` / `exclude_domain` / `exclude_domain_keyword` / `exclude_ip_cidr`
  可选排除层，用于从上游 CN 规则或 GeoIP 中剔除误匹配项。
- `extra_rules`
  透传层。这里的每个对象都会原样写入最终的 `aggregate/merged-cn.json`。

当前脚本主动管理的基础字段只有：

- `domain_suffix`
- `domain`
- `domain_keyword`
- `ip_cidr`

示例：

```json
{
  "version": 4,
  "rules": [
    {
      "domain_suffix": ["example.cn"]
    }
  ],
  "extra_rules": [
    {
      "source_ip_cidr": ["10.0.0.0/8"],
      "domain_suffix": ["example.cn"]
    }
  ]
}
```

### `curated-proxy.json`

顶层只允许：

- `flows`

每个 `flows.<country>` 目前允许这些字段：

- `match_domain_suffix`
  从上游 `proxy-list` 按后缀筛选自动规则。
- `match_domain`
  从上游 `proxy-list` 按完整域名筛选自动规则。
- `domain_suffix` / `domain` / `domain_keyword` / `ip_cidr`
  手工追加规则。
- `exclude_domain_suffix` / `exclude_domain` / `exclude_domain_keyword` / `exclude_ip_cidr`
  从自动结果里剔除误匹配项。
- `extra_rules`
  透传层。这里的每个对象都会原样写入最终的 `aggregate/merged-proxy.json.flows.<country>`。

国家名会直接参与生成文件名，所以只允许：

- 小写字母
- 数字
- 连字符 `-`

例如：`us`、`uk`、`jp`、`sg`、`eu-west`

示例：

```json
{
  "flows": {
    "us": {
      "match_domain_suffix": ["google.com"],
      "extra_rules": [
        {
          "source_ip_cidr": ["192.168.0.0/16"],
          "domain_suffix": ["google.com"]
        }
      ]
    }
  }
}
```

### `flow-direct.json`

纯手工维护的媒体直连规则，格式与 `curated-cn.json` 相同：

- `version` / `rules`
  标准 sing-box rule-set source format；`rules` 必须存在且非空。
- `extra_rules`
  可选透传层，原样写入 `aggregate/merged-direct.json`。

基础字段同样只有：`domain_suffix`、`domain`、`domain_keyword`、`ip_cidr`。

不拉取上游、不做 GeoIP、不与 CN 规则做减法；脚本只负责校验、去重排序后写出 `merged-direct.json`。

## `extra_rules` 的作用与边界

- 目的：
  给未来新增的 headless rule 字段保留透传能力，减少每次升级 `sing-box` 后都要同步修改生成器字段白名单的成本。
- 当前脚本只校验 `extra_rules` 是对象数组，不会继续限制其中的具体字段。
- 最终兼容性由实际使用的 `sing-box` 编译器版本决定；字段不被支持时，会在编译阶段报错。

建议：

- `source_ip_cidr`、`domain_regex` 这类 headless rule 字段，默认先走 `extra_rules`
- `ip_is_private` 这类 route-only 字段，不放进这个仓库，直接写到你的主配置 `route.rules`

## 白名单维护原则

这个仓库把字段分成两层：

- 基础白名单
  由生成器主动理解和处理的字段。当前只有：
  `domain_suffix`、`domain`、`domain_keyword`、`ip_cidr`
- 透传字段
  不进入基础白名单，统一通过 `extra_rules` 原样写入最终 rule-set

推荐的维护方式：

- 新字段默认先放 `extra_rules`
- 只有在某个字段被频繁使用，而且希望它参与基础校验、去重或自动逻辑时，再考虑升级到基础白名单

## `aggregate/`

- `merge.py`
  规则生成脚本，负责：
  1. 拉取上游 CN / proxy / GeoIP 数据
  2. 生成 `automated-cn.json` 和 `automated-proxy.json`
  3. 将 `curated-cn.json`、`extra_rules` 与自动规则合并为 `merged-cn.json`
  4. 将 `curated-proxy.json` 的各国家 flow 与自动规则合并为 `merged-proxy.json`
  5. 校验并写出 `flow-direct.json` 为 `merged-direct.json`
- `automated-cn.json`
  从上游 CN 直连规则生成的自动文件。
- `automated-proxy.json`
  `proxy` 自动规则聚合文件，顶层使用 `flows`。
- `merged-cn.json`
  CN 的最终编译输入。
- `merged-proxy.json`
  `proxy` 的最终编译输入，顶层同样使用 `flows`。
- `merged-direct.json`
  媒体直连规则的最终编译输入。

## 根目录 `.srs`

- `flow-cn.srs`
  最终给 sing-box 使用的 CN 规则。
- `flow-direct.srs`
  最终给 sing-box 使用的服务器媒体直连规则。
- `flow-proxy-<country>.srs`
  最终给 sing-box 使用的国家代理规则，例如 `flow-proxy-us.srs`、`flow-proxy-uk.srs`、`flow-proxy-jp.srs`。

## 生成关系

- `manual/curated-cn.json`
  + `aggregate/automated-cn.json`
  + `v2fly/geoip` 的 CN CIDR
  => `aggregate/merged-cn.json`
  => `flow-cn.srs`

- `manual/flow-direct.json`
  => `aggregate/merged-direct.json`
  => `flow-direct.srs`

- `manual/curated-proxy.json`
  + 上游 `proxy-list`
  => `aggregate/automated-proxy.json`
  => `aggregate/merged-proxy.json`
  => `flow-proxy-<country>.srs`

## 上游来源

当前实际接入的上游：

- `proxy`
  `https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/proxy-list.txt`
- `cn`
  `https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/direct-list.txt`（自动剔除上游 `google-cn.txt` 及 `curated-proxy.json` 各 flow 声明的域名，避免 Google Play / 海外服务误入 CN 直连）
- `google_cn`
  `https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/google-cn.txt`（仅用于从 CN 规则中剔除）
- `geoip_cn_dat`
  `https://github.com/v2fly/geoip/releases/latest/download/cn.dat`

`geoip_cn_dat` 的处理方式：

- 项目不会直接消费 `.dat`
- `merge.py` 会按 `v2fly/geoip` 的 protobuf 结构直接解析 `cn.dat`，提取出 CIDR
- 本地和 CI 都不需要额外安装 Go，也不需要单独跑格式转换工具

## CI / 编译

GitHub Actions 工作流在 `.github/workflows/singbox-srs.yaml`。

- 触发方式：
  `av` 分支变更、每天定时、手动触发
- 工作流会显式 checkout `av`，并把生成结果推回 `av`
- 工作流使用 `sing-box` 的 latest release 编译
- 构建顺序：
  1. 运行 `python sing-box/aggregate/merge.py`
  2. 编译 `aggregate/merged-cn.json -> flow-cn.srs`
  3. 编译 `aggregate/merged-direct.json -> flow-direct.srs`
  4. 从 `aggregate/merged-proxy.json` 的 `flows` 中按国家拆出 rule-set
  5. 循环编译 `flow-proxy-*.srs`
- 如果生成结果有变化，工作流会自动提交 `sing-box/` 下的变更

注意：

- `sing-box` 编译器版本和上游 `Loyalsoldier` / `v2fly/geoip` 都是实时输入
- 即使仓库本身没有改动，定时任务仍可能因为编译器升级或上游更新而产生新产物

## 新增国家规则

`proxy` 国家规则不再通过新增 `manual/curated-<country>.json` 维护。

新增国家时，只需要：

1. 在 `manual/curated-proxy.json` 的 `flows` 中增加新的国家条目，例如 `sg`、`de`
2. 重新运行 `python sing-box/aggregate/merge.py`
3. 脚本会自动把新国家写入：
   - `aggregate/automated-proxy.json`
   - `aggregate/merged-proxy.json`
4. 本地或 CI 编译后会自动产出：
   - `flow-proxy-<country>.srs`

## 维护约束

- 手工规则只改 `manual/` 下的文件
- 不要手改 `aggregate/automated-*.json` 和 `aggregate/merged-*.json`
- `proxy` 规则统一维护在 `manual/curated-proxy.json`
- 媒体直连规则只改 `manual/flow-direct.json`
- `merge.py` 会校验：
  - `manual/` 里的基础结构是否合法
  - `curated-proxy.json` 里是否残留旧的 `curated-<country>.json`
  - `flow` 名称是否适合直接生成文件名
  - 顶层是否出现了当前模型不支持的旧字段

## 命名规则

- `curated-*.json`
  手工维护文件
- `automated-*.json`
  从上游规则自动生成的文件
- `merged-*.json`
  最终用于编译 `.srs` 的 JSON
- `flow-*.srs`
  最终给 sing-box 消费的规则产物
