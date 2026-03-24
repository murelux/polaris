# sing-box 规则工作流

## 目录职责

- `sing-box/`
  只存放最终产物 `.srs` 和本说明文件。
- `sing-box/manual/`
  存放手工维护的规则源。
- `sing-box/aggregate/`
  存放构建脚本、上游自动生成的 JSON，以及最终合成后的 JSON。

## 当前文件说明

### `manual/`

- `curated-cn.json`
  CN 规则的手工补录文件。
- `curated-proxy.json`
  `proxy` 规则的唯一手工入口。当前只维护 `flows`，例如 `us`、`uk`、`jp`。

### `curated-cn.json`

支持两层手工配置：

- `version` / `rules`
  `curated-cn.json` 仍然是标准的 rule-set source format，所以 `rules` 字段必须存在；如果暂时只想使用 `extra_rules`，也请保留 `"rules": []`
- `rules`
  继续沿用当前受脚本管理的基础字段：
  `domain_suffix`、`domain`、`domain_keyword`、`ip_cidr`
- `extra_rules`
  透传层。这里的每一项都会作为完整 headless rule 原样写入最终 `merged-cn.json`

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

每个国家 flow 允许使用这些字段：

- `match_domain_suffix`
  从上游 `proxy-list` 中按后缀筛选自动规则。
- `match_domain`
  从上游 `proxy-list` 中按完整域名筛选自动规则。
- `domain_suffix` / `domain` / `domain_keyword` / `ip_cidr`
  手工追加的规则。
- `exclude_domain_suffix` / `exclude_domain` / `exclude_domain_keyword` / `exclude_ip_cidr`
  从自动结果中剔除误匹配项。
- `extra_rules`
  透传层。这里的每一项都会作为完整 headless rule 原样写入该国家的最终 `merged-proxy.json.flows.<country>`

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

## `extra_rules` 的作用与边界

- 目的：
  给未来新增的 headless rule 字段留透传能力，减少每次升级 sing-box 后都要同步修改生成器字段白名单的成本。
- 当前脚本只校验 `extra_rules` 是“对象数组”，不会继续限制其中具体字段。
- 最终兼容性由当前实际使用的 `sing-box` 编译器版本决定；CI 默认使用 latest release，本地则以你本机实际编译时的版本为准。如果字段不被该版本支持，编译阶段会报错。

注意：

- `extra_rules` 适合放 headless rule 字段，例如 `source_ip_cidr`
- 不适合放 route-only 字段，例如 `ip_is_private`
- route-only 字段应该写在你自己的 `route.rules` 主配置里，而不是这里生成的 rule-set 源文件中

## 白名单维护原则

这个仓库的字段支持分成两层：

- 基础白名单
  由生成器主动理解和处理的字段。当前包括：
  `domain_suffix`、`domain`、`domain_keyword`、`ip_cidr`
- 透传字段
  不进入生成器白名单，统一通过 `extra_rules` 原样写入最终 rule-set

建议的维护方式：

- 新字段默认先放 `extra_rules`
- 只有当某个字段被频繁使用，且希望它参与基础校验或脚本逻辑时，才考虑升级到基础白名单
- 不要为了跟随官方文档，把所有 headless rule 字段一次性全部加入基础白名单

为什么不建议全量加入白名单：

- 字段一旦进入基础白名单，就不仅是“允许使用”，还意味着要考虑它是否需要：
  - 结构校验
  - 去重
  - 自动合成
  - `exclude_*` 之类的处理逻辑
- 对很多低频字段来说，这些额外逻辑并没有必要

推荐实践：

- `domain` 这类常用集合字段，直接走基础白名单
- `domain_regex`、`source_ip_cidr` 这类 headless rule 字段，默认先走 `extra_rules`
- `ip_is_private` 这类 route-only 字段，不放进这个仓库，直接写进你的 `route.rules`

## `aggregate/`

- `merge.py`
  规则生成脚本。负责：
  1. 拉取上游 CN / proxy / GeoIP 数据
  2. 生成 `automated-cn.json` 和 `automated-proxy.json`
  3. 将 `curated-cn.json` 去重后并入 CN 自动规则
  4. 生成最终 `merged-cn.json` 和 `merged-proxy.json`
- `automated-cn.json`
  从上游 CN 直连规则生成的自动文件。
- `automated-proxy.json`
  `proxy` 自动规则的聚合文件。顶层使用 `flows`，每个国家对应一个独立 rule-set。
- `merged-cn.json`
  CN 的最终编译输入。由 `curated-cn.json`、`extra_rules`、`automated-cn.json`、`v2fly/geoip` 的 CN CIDR 合成。
- `merged-proxy.json`
  `proxy` 的最终编译输入。顶层同样使用 `flows`，每个国家对应一个独立 rule-set。每个 flow 会把 `extra_rules` 一并写入最终结果。

## 根目录 `.srs`

- `flow-cn.srs`
  最终给 sing-box 使用的 CN 规则。
- `flow-proxy-<country>.srs`
  最终给 sing-box 使用的国家代理规则，例如 `flow-proxy-us.srs`、`flow-proxy-uk.srs`、`flow-proxy-jp.srs`。

## 生成关系

- `manual/curated-cn.json`
  + `aggregate/automated-cn.json`
  + `v2fly/geoip` 的 CN CIDR
  => `aggregate/merged-cn.json`
  => `flow-cn.srs`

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
  `https://raw.githubusercontent.com/Loyalsoldier/v2ray-rules-dat/release/direct-list.txt`
- `geoip_cn_dat`
  `https://github.com/v2fly/geoip/releases/latest/download/cn.dat`

`geoip_cn_dat` 的处理方式：

- 项目不会直接消费 `.dat` 文件。
- `merge.py` 会按 `v2fly/geoip` 的 protobuf 结构直接解析 `cn.dat`，提取出 CIDR。
- 因此本地和 CI 都不需要额外安装 Go，也不需要单独运行格式转换工具。

## CI / 编译

GitHub Actions 工作流在 `.github/workflows/singbox-srs.yaml`。

- 触发方式：`av` 分支变更、每天定时、手动触发。
- 工作流会安装 `sing-box` 的最新 release 再编译。
- 构建顺序：
  1. 运行 `python sing-box/aggregate/merge.py`
  2. 编译 `aggregate/merged-cn.json -> flow-cn.srs`
  3. 从 `aggregate/merged-proxy.json` 的 `flows` 中按国家拆出 rule-set
  4. 循环编译为 `flow-proxy-*.srs`
- 如果生成结果有变化，工作流会自动提交 `sing-box/` 下的变更。

注意：

- `sing-box` 编译器版本和上游 `Loyalsoldier` / `v2fly/geoip` 数据源都属于实时输入。
- 因此即使仓库本身没有改动，定时任务仍可能因为编译器升级或上游更新而产出新的规则文件。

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

- 手工规则只改 `manual/` 下的文件。
- 不要手改 `aggregate/automated-*.json` 和 `aggregate/merged-*.json`。
- `proxy` 规则现在统一维护在 `manual/curated-proxy.json`，不再使用 `curated-us.json`、`curated-uk.json`、`curated-jp.json` 这类单独国家文件。
- `merge.py` 会校验 `manual/` 下规则文件的基础结构是否合法，并拒绝遗留的旧国家 override 文件。

## 命名规则

- `curated-*.json`
  手工维护文件
- `automated-*.json`
  从上游规则自动生成的文件
- `merged-*.json`
  最终用于编译 `.srs` 的 JSON
- `flow-*.srs`
  最终给 sing-box 消费的规则产物




# 需要填 GitHub Actions 的 SSH secrets。最少这几个：

HYSTERIA_SSH_HOST
服务器 IP 或域名，比如 1.2.3.4
HYSTERIA_SSH_PORT
SSH 端口，通常 22
不填也会默认走 22
HYSTERIA_SSH_USER
登录用户，推荐 root，或者一个有免密 sudo 权限的部署用户
HYSTERIA_SSH_PRIVATE_KEY
部署私钥全文，建议专门生成一把 ed25519 key
HYSTERIA_SSH_KNOWN_HOSTS
服务器 host key，来自 ssh-keyscan
你还需要在服务器上做两件事：

把公钥加到目标用户的 ~/.ssh/authorized_keys
如果不是 root，这个用户要能免密执行：
写 /etc/hysteria/hy2-acl.acl
systemctl restart hysteria-server.service
systemctl is-active hysteria-server.service
最简单的准备方式是：

ssh-keygen -t ed25519 -f hy2-acl-deploy -C "github-actions-hysteria-acl"
然后：

hy2-acl-deploy 的内容填到 HYSTERIA_SSH_PRIVATE_KEY
hy2-acl-deploy.pub 追加到服务器用户的 authorized_keys
HYSTERIA_SSH_KNOWN_HOSTS 这样取：

ssh-keyscan -p 22 your-server.example.com
把输出整段填进去。

一套示例：

HYSTERIA_SSH_HOST = your-server.example.com
HYSTERIA_SSH_PORT = 22
HYSTERIA_SSH_USER = root
HYSTERIA_SSH_PRIVATE_KEY = -----BEGIN OPENSSH PRIVATE KEY----- ...
HYSTERIA_SSH_KNOWN_HOSTS = your-server.example.com ssh-ed25519 AAAAC3...
补一句：这把私钥最好不要加 passphrase，不然当前 workflow 无法交互解锁。