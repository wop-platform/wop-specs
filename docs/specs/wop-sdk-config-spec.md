# WOP SDK 配置与客户端规范

> 版本：v0.3-draft（目标态规格）
> 日期：2026-09-15
> 前版：v0.2-draft（Java 绑定专版，2026-09-11；本版扩展为六语言统一规格，Java 细节迁入附录 A）
> 适用仓库：github.com/wop-platform/wop-{lang}-sdk
> 上游规格：[wop-sdk-spec.md](./wop-sdk-spec.md)（v1.0-ratified，附录 H U3 一站式入口承接本规格）
> 决策编号命名空间：K（本文档专属，与 crypto-spec D、sdk-spec Q/G/E 不冲突）
> 公开真源：[wop-platform/wop-specs · docs/specs/wop-sdk-config-spec.md](https://github.com/wop-platform/wop-specs/blob/main/docs/specs/wop-sdk-config-spec.md)

---

## 0. 定位与上游对齐

### 0.1 核心需求

各语言官方 SDK 为商户提供**一站式网关接入**能力，在 [wop-sdk-spec.md](./wop-sdk-spec.md) 协议核心（分步 API）之上叠加配置层：

1. JSON 配置文件声明凭证与网关地址，加载即校验，错误尽早暴露（fail-fast，启动期可见）；
2. `defaultClient().execute(...)`（各语言惯用命名，见 §2）一行完成 签名 → HTTP → 验签解密；
3. 请求级覆盖凭证 / 超时 / 主网关地址；
4. 主网关固定优先 + 备用域名有序切换（Failover）；
5. 平台回调验签 `verifyCallback`（含凭证覆盖重载）。

本规格**不改变**既有协议核心公开契约（`buildRequest` / `verifyResponse` / `verifyCallback` / `RequestDraft` / `Transport`）。配置层是叠加其上的组织方式，不是替代——`execute` 是既有三步（构造、发送、校验）的组合便利路径（sdk-spec 附录 H U3）。

### 0.2 上游对齐（2026-09-11 已落地）

与 [wop-sdk-spec.md](./wop-sdk-spec.md) 的三处对齐事项已经上游修订 PR 裁决并合入（sdk-spec 附录 H U1–U3）：

| # | 上游条目 | 裁决结果 |
|---|---------|---------|
| U1 | §1.1 `wop-sdk-jdkhttp` 描述勘误 | ✅ 描述性勘误落地 |
| U2 | §1.1 适配器表增补 unirest | ✅ 能力扩张 |
| U3 | 分步 API 与一站式 `execute` 共存 | ✅ 本规格承接各语言一站式入口细则 |

### 0.3 标记约定

- **〔现状〕**：该语言已交付行为，本规格收编为规范；
- **〔目标〕**：待实现行为，各语言附录给出动作与阶段（P0/P1/P2）；
- **〔通用〕**：跨语言一致语义，各语言绑定须等价实现。

---

## 1. 范围

### 1.1 能力（〔通用〕）

- JSON 配置文件加载与校验
- 一站式入口：懒加载配置、传输发现、客户端实例缓存复用
- `execute`：单笔请求 签名 → 发送 → 状态拦截 → 验签解密
- 请求级覆盖：凭证、HTTP 超时、主网关地址（`RequestOptions`，各语言命名见 §2）
- 主网关固定优先 + 备用域名有序 Failover
- 平台回调验签 `verifyCallback`（含凭证覆盖重载）

### 1.2 范围外（〔通用〕）

- 证书仓、调用上报
- 密钥文件路径（仅 inline 字符串；整文件外置经环境变量/语言运行时配置指向）
- 各语言 Web 框架 Starter（仅为文档示例，非 SDK 交付物）
- 域名权重路由、熔断降级
- 自动配置热更新（密钥轮换经 `resetDefault()` + 外部编排，K13）
- 分步 `buildRequest` + `verifyResponse` 公开 API（sdk-spec §1.1/§2 明定能力，本规格不收缩）

---

## 2. 概念 API（各语言惯用映射）

```
ConfigLoader                          # 各语言包路径见 §10 / 附录
  ├─ loadDefault() → Config
  ├─ load(location) → Config
  └─ clearCache()

Config（不可变快照）
  ├─ appKey, suite, merchantPrivateKey, platformPublicKey
  ├─ expiredSeconds, serverRoot, backupServerRoots
  └─ httpClient: { connectTimeout, readTimeout, maxRetryCount }

WopClient / Client（协议客户端 + 一站式入口，K17：不另设独立门面类）
  ├─ static defaultClient()           # 惰性：loadDefault → 传输发现 → 构造；缓存复用
  ├─ static fromConfig(config)
  ├─ static resetDefault()
  ├─ buildRequest(method, path, body, level, overrides=None)  # overrides=§6 RequestOptions；配置层扩展，参与出向签名
  ├─ verifyResponse / verifyCallback                    # 既有分步 API；execute 路径 verify 须消费同源 overrides（K24）
  ├─ execute(method, path, body, level) → VerifyResult
  ├─ execute(..., options) → VerifyResult
  └─ verifyCallback(headers, body, callbackPath, options) → VerifyResult

RequestOptions（请求级覆盖，商户可见）
  ├─ none() / builder()
  ├─ 可覆盖：appKey / suite / 双钥 / expiredSeconds / serverRoot / connectTimeout / readTimeout
  ├─ 透传标记：requestId（`requestId(String)`，sdk-spec 附录 I；非配置覆盖——无全局 JSON 项，
  │   不入 §6.2 合并语义，仅按附录 I/I2 校验〔trim 前控制字符扫描、trim 后 UTF-8 字节 ≤128〕后随请求上行）
  ├─ 路由选择：apiEnv / apiVer（可选且互斥，仅本次请求，见 sdk-spec 附录 R）
  └─ 身份标记：subMchId（`subMchId(String)`，sdk-spec 附录 J；非配置覆盖——无全局 JSON 项，
      不入 §6.2 合并语义，仅按附录 J/J2 校验〔可打印 ASCII、trim 后无内部空格且 ≤128〕，
      签名前写入 `x-wop-sub-mch-id` 并自动入签；未设置/空白 → 头缺席）

Transport（HTTP 适配层，sdk-spec §1.1）
  ├─ send(draft) → TransportResponse              # 既有
  └─ send(draft, call) → TransportResponse        # 新增 default/等价扩展；call 携带 serverRoot 与超时
```

`execute` 语义（单笔调用链，全程同一内部 RequestContext）：

```
ctx = RequestContext.resolve(globalConfig, options)       # 内部；含复校验（§6.3）+ 方向性凭证视图（§2.2）
draft = buildRequest(method, path, body, level, overrides=ctx.outbound())
        # 出向视图：appKey / suite / merchantPrivateKey / expiredSeconds（crypto-spec D14）
response = transport.send(draft, ctx.toTransportCall())   # §7；非 2xx 在此拦截（§7.5）
return verifyResponse(response, draft, overrides=ctx.inbound())
        # 入向视图：suite / platformPublicKey / merchantPrivateKey（L2 DEK）；SM2 ZA 用平台固定 userId（D15）
```

- **凭证接线（K24）**：`RequestContext.resolve` 须构造**方向分离**的已解析凭证视图（§2.2），禁止将同一组字段无条件传入出/入两条链路。分步 API 直调 `buildRequest(...)` 时不传 `overrides`（= 使用客户端全局配置），与 sdk-spec §2 基线一致。

### 2.1 程序化配置（K11，〔通用〕）

除 JSON 文件外，各语言须支持**程序化构造**与 JSON 路径等价的 `Config` 快照，并执行相同 §3.4 校验：

| 构造方式 | 说明 |
|----------|------|
| `fromConfig(config)` / `Builder` + `build()` | 代码显式赋值全部字段（含 `serverRoot`、双钥、`httpClient`） |
| 可选 `transport` 注入 | 缺省时走 §7.2 传输发现；注入则跳过 SPI/默认发现 |

程序化路径与 JSON 加载路径**校验等价、语义等价**——不得因来源不同而放宽 HTTPS、query/fragment、user-info、重复键或密钥格式要求。

### 2.2 方向性凭证视图（K25，〔通用〕）

`RequestOptions` 可覆盖的字段在 **resolve 后**按协议职责拆为出向/入向视图（crypto-spec D14/D15）：

| 字段 | 出向 `buildRequest` | 入向 `verifyResponse` | 说明 |
|------|---------------------|----------------------|------|
| `appKey` | ✅ → `x-wop-appkey`；SM2 ZA userId（D14） | ❌ | 入向 SM2 ZA 用平台固定值 `1234567812345678`（D15），非商户 appKey |
| `suite` | ✅ | ✅ | 两链路算法选择 |
| `merchantPrivateKey` | ✅ 出向签名 | ✅ L2 响应 DEK 解包 | 入向仅解密路径消费 |
| `platformPublicKey` | ❌ | ✅ 响应/回调验签 | 出向不使用 |
| `expiredSeconds` | ✅ 出向签名窗口 | ❌ | 新鲜度校验归属商户业务层（K10） |

- `verifyCallback(..., options)`：入向视图 + 多 appKey 时以 options 中的 `platformPublicKey`（及关联 `suite`/密钥族）选择验签材料；**仍不适用** options 的 `appKey` 作为 SM2 ZA userId（D15 不变）；凭证覆盖重载仅消费 options 中凭证字段，超时与域名字段忽略（K10）。
- **C4 验收**：须分别断言——出向覆盖 `appKey`/`expiredSeconds` 反映于签名头；入向覆盖 `platformPublicKey`/`suite` 反映于验签路径；入向**不得**因 options.appKey 改变 SM2 ZA userId。
- 未配置传输时 `execute` 抛 `WopError.configuration`；分步 API 不受影响。

---

## 3. 配置文件（〔通用〕）

### 3.1 文件命名与部署

| 文件 | 用途 |
|------|------|
| `config/wopSdkConfig.json` | 商户正式配置（含密钥，**外置部署**，勿提交版本库） |
| `config/wopSdkConfigDefault.json` | SDK 仓库附带模板（占位符） |

推荐部署（K6）：正式配置**外置**于应用制品之外（挂载/复制），经 §4.2 发现机制指向。**不建议**将含密钥的正式配置打入应用制品——密钥会进入构建制品与 CI 缓存。

### 3.2 完整示例

```json
{
  "appKey": "app_001",
  "suite": "WOP-RSA3072-SHA256",
  "merchantPrivateKey": "YOUR_MERCHANT_PRIVATE_KEY",
  "platformPublicKey": "YOUR_PLATFORM_PUBLIC_KEY",
  "serverRoot": "https://gw.example.com/gateway",
  "backupServerRoots": [
    "https://gw-backup.example.com/gateway"
  ],
  "expiredSeconds": 1800,
  "httpClient": {
    "connectTimeout": 10000,
    "readTimeout": 30000,
    "maxRetryCount": 3
  }
}
```

JSON 字段名与各语言配置模型均使用 **camelCase**。

### 3.3 字段定义

#### 身份与协议

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `appKey` | string | 是 | — | 商户 appKey（`x-wop-appkey`） |
| `suite` | string | 是 | — | `WOP-RSA2048-SHA256` / `WOP-RSA3072-SHA256` / `WOP-RSA4096-SHA256` / `WOP-SM2-SM3`（平台当前默认开通 RSA2048） |
| `merchantPrivateKey` | string | 是 | — | 商户私钥，PEM 或 Base64 单行 |
| `platformPublicKey` | string | 是 | — | 平台公钥，PEM 或 Base64 单行 |
| `expiredSeconds` | long | 否 | `1800` | 出向签名有效窗口（秒，`(0, 86400]`；网关按 `x-wop-timestamp ± expiredSeconds` 校验） |

#### 网关

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `serverRoot` | string | 是 | — | 主网关根地址，须为 **HTTPS 绝对 URL** 且含 context-path；末尾 `/` 加载时 trim（K20） |
| `backupServerRoots` | string[] | 否 | `[]` | 备用网关根地址，每项须为 **HTTPS 绝对 URL**；**有序，仅排在主网关之后**；仅全局，不可请求级覆盖 |

> 字段名 `backupServerRoots`（K7）：语义为「主网关失败后依序尝试的备用」。

#### HTTP 客户端（`httpClient` 对象）

| 字段 | 类型 | 必填 | 默认 | 说明 |
|------|------|------|------|------|
| `connectTimeout` | int (ms) | 否 | `10000` | TCP 连接超时 |
| `readTimeout` | int (ms) | 否 | `30000` | 读响应超时 |
| `maxRetryCount` | int | 否 | `3` | 跨域名重试上限；仅全局 |

### 3.4 加载校验

加载完成后 fail-fast；错误消息中的字段名与 JSON 一致（camelCase），异常统一 `WopError.configuration`（sdk-spec §2.2）：

| 校验项 | 示例消息 |
|--------|----------|
| JSON 语法错误 | `配置文件 JSON 解析失败: ...` |
| 重复键 | `配置字段 appKey 重复: ...` |
| 类型不符 / 数字越界 / NaN / Infinity | `配置字段 expiredSeconds 类型非法: ...` |
| 缺少必填字段 | `配置文件缺少必填项: appKey` |
| `serverRoot` 非法 URL | `serverRoot 不是合法 URL: ...`（解析不出非空 host 且原串含 `@` 时不回显地址，仅 `serverRoot 不是合法 URL`） |
| `serverRoot` scheme 非 HTTPS | `serverRoot 须为 HTTPS 绝对 URL: ...`（K20；回显剥离 user-info 后的地址） |
| `serverRoot` 含 query / fragment | `serverRoot 不得含 query 或 fragment: ...`（网关根地址须为纯 origin + path；回显剥离 user-info 后的地址） |
| `backupServerRoots[i]` 含 query / fragment | `backupServerRoots[0] 不得含 query 或 fragment: ...`（**逐项**，索引与 JSON 数组下标一致；回显剥离 user-info 后的地址） |
| `serverRoot` 含 user-info | `serverRoot 不得含 user-info: <host>`（`<host>` 只含主机名，不含 user-info、scheme、path、端口，如 `https://user:pw@gw.example.com:8443/gateway` → `gw.example.com`；解析不出 host 时为 `serverRoot 不得含 user-info`（不带 host）：只要解析器识别出非空 user-info（能取到 authority 按 authority 判，取不到按原串 authority 段（`//` 之后）的最后一个 `@` 前段非空判）就走这条，优先于「不是合法 URL」；解析器直接判非法的输入不走这条，报 `serverRoot 不是合法 URL`（不带地址）；query/fragment 检查之后；空 user-info `https://@host` 放行，`https://:@host` 拒绝） |
| `backupServerRoots[i]` 含 user-info | `backupServerRoots[0] 不得含 user-info: <host>`（**逐项**，同 `serverRoot` 口径） |
| `backupServerRoots[i]` 非法 URL | `backupServerRoots[1] 不是合法 URL: ...`（**逐项**校验，含索引；解析不出非空 host 且原串含 `@` 时不回显地址） |
| `backupServerRoots[i]` scheme 非 HTTPS | `backupServerRoots[0] 须为 HTTPS 绝对 URL: ...`（K20，**逐项**；回显剥离 user-info 后的地址） |
| `suite` 无法识别 | `不支持的算法套件: ...` |
| 密钥格式/长度非法 | `密钥解析失败: ...` |
| `expiredSeconds` ≤ 0 | `expiredSeconds 须为正整数` |
| `expiredSeconds` > 86400 | `expiredSeconds 须在 (0, 86400] 秒内`（网关签名窗口上限） |
| `httpClient.maxRetryCount` < 0 或非整数 | `配置字段 httpClient 类型非法: 超时须为正整数，maxRetryCount 须非负` |

> 网关 URL 校验消息不得回显 user-info：含非空 user-info 的拒绝只报 host（见上两行）；其余回显地址的拒绝（非法 URL / 非 HTTPS / query 或 fragment）回显剥离 user-info 后的地址，如 `https://user:pw@gw.example.com/path?x=1` → `serverRoot 不得含 query 或 fragment: https://gw.example.com/path?x=1`；解析不出非空 host 的地址（解析器抛错、scheme 后没有 `//`、host 为空）：原串含 `@` 时不回显地址、只报类别（如 `https:/user:pw@host`），原串不含 `@` 时照旧回显原地址（任何带地址回显都剥离 user-info；如 `gw.example.com/gateway`、`https:///gateway`、`foo://`）；authority 里出现反斜杠按解析不出非空 host 处理（拒绝；原串含 `@` 不回显，不含照旧回显原串）；类别按现有判定顺序（Java 基准）。
>
> `backupServerRoots[i]` 的 `i` 是数组下标，从 0 起，首项报 `backupServerRoots[0]`，六个 SDK 一致；类型错误沿用各 SDK 现有的解析失败文案，不要求带数组下标。

---

## 4. 配置加载（〔通用〕）

### 4.1 ConfigLoader 契约

配置加载入口，线程安全；各语言绑定见 §10 与附录。

| 方法 | 语义 |
|------|------|
| `loadDefault()` | 按 §4.2 自动发现并加载；同一位置缓存解析结果 |
| `load(location)` | 显式位置；`classpath:` 前缀（或各语言等价机制）与文件系统路径须无歧义区分（K14 附则） |
| `load(path)` | 显式文件系统路径 |
| `clearCache()` | 清除加载缓存（测试 / 配置轮换编排） |

- **缓存**：以规范化后的资源位置为 key，同一位置多次加载返回同一 `Config` 实例（不可变）。**无自动失效**（K13）。
- 显式 `load(location)` 带 `classpath:`（或等价前缀）走 classpath，其余一律文件系统路径；禁止「先文件后 classpath」双猜。

### 4.2 自动发现顺序（`loadDefault`，K6）

命中第一个**存在且可读**的来源即加载：

| 优先级 | 来源 |
|--------|------|
| 1 | 语言运行时**显式配置路径**（见 §10 表「配置路径覆盖」列） |
| 2 | 环境变量 `WOP_SDK_CONFIG` |
| 3 | 文件 `{cwd}/config/wopSdkConfig.json` |
| 4 | 文件 `{cwd}/wopSdkConfig.json` |
| 5 | 文件 `{userHome}/.wop/wopSdkConfig.json` |
| 6 | 打包资源 `config/wopSdkConfig.json`（兜底） |

> classpath / 打包资源从早期高位降为**兜底**（K6）：外部配置必须能覆盖打包默认，否则传递依赖制品携带同名资源即静默劫持运行时配置。

- `{cwd}` / `{userHome}`：各语言按惯用 API 解析（Java `user.dir` / `user.home`；Go `os.Getwd()` / `UserHomeDir()`；等）。
- 优先级 1 **已设置但指向不可读** → 立即 `WopError.configuration`（显式指定不容忍），**不**继续后续候选。
- 全部来源未命中 → `WopError.configuration`，消息列出各候选实际展开路径。

### 4.3 解析管道

```
定位资源
  → UTF-8 读入（容忍并剥离 BOM；空文件报错）
  → JSON 解析（未知字段忽略；§4.4 约束）
  → 字段归一化（trim、serverRoot 去尾 /、缺省填默认值）
  → §3.4 语义校验
  → 返回不可变 Config
```

### 4.4 JSON 解析约束（K8，〔通用〕）

- 支持类型：对象、字符串、数字（long/int 范围）、布尔、null、字符串数组、**一层**嵌套对象（`httpClient`）；更深嵌套 → configuration 错误；
- 字符串完整 RFC 8259 转义集（含 `\uXXXX`），字符串内容中的 `}` `]` `,` 不参与边界判定（sdk-spec 附录 D3 纪律）；
- 未知字段忽略；重复键、类型不符、数字越界 → configuration 错误（消息含字段名）；
- **重复键检测（K21）**：标准库对象解析器对重复键均为**末值静默覆盖、事后不可检**——**禁止**直接以其解析结果作为最终配置。各语言**必须**在对象绑定前检测重复键，重复 `appKey`、`serverRoot` 等须 fail-fast（消息含字段名）：

| 语言 | 重复键检测路径（Normative） |
|------|----------------------------|
| Java | core 内置极简 JSON 扫描器（附录 A） |
| Go | `json.Decoder.Token()` 预扫对象键，遇重复键即报错；再 `Decode` 至 struct（附录 B） |
| TypeScript | 内置极简 JSON 扫描器（同 Java 路线，禁止裸 `JSON.parse` 作最终绑定，附录 C） |
| Python | `json.loads(..., object_pairs_hook=...)` 检测重复键；`parse_constant` 拒绝 NaN/Infinity（§3.4 数值域，附录 D） |
| PHP | 内置极简 JSON 扫描器（同 Java 路线，禁止裸 `json_decode` 作最终绑定，附录 E） |
| .NET | `Utf8JsonReader` 预扫对象键，遇重复键即报错；再 `JsonSerializer.Deserialize`（附录 F） |

- **运行时依赖纪律**：配置 schema 为 ~10 个扁平字段，各语言须使用**标准库或内置极简解析器**，禁止为配置层引入重量级 JSON 绑定库（各语言具体约束见附录）。

---

## 5. 一站式入口（〔通用〕，K17）

不引入独立门面类：协议客户端类（`WopClient` 或各语言等价命名）即一站式入口。

| 静态方法 | 语义 |
|----------|------|
| `defaultClient()` | 惰性：`loadDefault` → 传输发现 → 构造；缓存复用同一实例 |
| `fromConfig(config)` | 显式配置构造（不进默认实例缓存） |
| `resetDefault()` | 丢弃默认实例与初始化状态；**须先** `clearCache()` 再调用（K26） |

- **并发安全（K15）**：`defaultClient()` 惰性初始化须同步，并发首调仅创建一个实例。
- **重置协议（K26）**：密钥轮换须 **先** `clearCache()` **再** `resetDefault()`——Reset **仅**原子丢弃默认实例并重置初始化状态，**不在 Reset 内加载新配置**；**下一次** `defaultClient()` 才完整重走 `loadDefault` → 传输发现 → 构造。使用 `sync.Once` / `Lazy<T>` 等单次初始化原语的语言，Reset 须采用「指针包裹 Once + Reset 时替换」或 mutex 全路径保护等等价方案——**禁止** Reset 后仍返回旧实例。须含 `clearCache()` → `resetDefault()` 后并发 `defaultClient()` 加载新配置的回归测试。
- 密钥轮换：无自动热更新——`clearCache()` + `resetDefault()` + 外部编排，或进程重启（K13）。

---

## 6. 请求级覆盖（〔通用〕）

### 6.1 RequestOptions 可覆盖范围

| 配置项 | 全局 JSON | RequestOptions |
|--------|-----------|----------------|
| `appKey` / `suite` / 双钥 / `expiredSeconds` | ✅ | ✅ |
| `serverRoot` | ✅ | ✅（**整组替换候选，见 K3**） |
| `httpClient.connectTimeout` / `readTimeout` | ✅ | ✅（各适配器能力边界见语言附录） |
| `backupServerRoots` | ✅ | ❌ |
| `httpClient.maxRetryCount` | ✅ | ❌ |
| `requestId` | ❌ | ✅（透传标记，sdk-spec 附录 I；非配置覆盖，见下注） |
| `subMchId` | ❌ | ✅（身份标记，sdk-spec 附录 J；非配置覆盖，见下注） |
| `apiEnv` / `apiVer` | ❌ | ✅（二选一或均省略，按 sdk-spec 附录 R 在签名完成后追加，不参与签名，不参与 §6.2 合并） |

> 注：`requestId` 为请求级**透传标记**而非配置覆盖：无全局 JSON 项、不参与 §6.2 合并，
> SDK 按附录 I/I2 校验（trim 前控制字符扫描、trim 后 UTF-8 字节 ≤128）后写入
> `x-wop-request-id` 头（恒不入签；未传时缺省生成 UUID 并在出向日志打印最终值）。
>
> 注：`subMchId` 为请求级**身份标记**而非配置覆盖：无全局 JSON 项、不参与 §6.2 合并，
> 值为子商户 IAM 平台企业 id（`plf_co_id`）；SDK 按附录 J/J2 校验（可打印 ASCII、
> trim 后无内部空格且 ≤128）后在签名前写入 `x-wop-sub-mch-id`（**入签**；未设置或空白时
> 头缺席 = 应用自身身份，出向字节与旧版一致，AC-20）。

多 appKey：出向经 `RequestOptions` 临时指定另一套凭证；入向回调经 `verifyCallback` 凭证覆盖重载（K10）。

### 6.2 合并规则

| 项 | 规则 |
|----|------|
| 字符串字段（含凭证、serverRoot） | options 已设置且非空 → options，否则 global |
| 超时 | options 值 `> 0` → options，否则 global |
| `expiredSeconds` | options 值 `> 0` → options，否则 global |
| `backupServerRoots` / `maxRetryCount` | 恒 global |
| **Failover 候选** | serverRoot **被覆盖** → 候选 = `[options.serverRoot]`，本笔**关闭 Failover**（K3）；未覆盖 → `[serverRoot] ++ backupServerRoots`（去重保序） |

### 6.3 resolve 复校验（fail-fast）

合并后必须重新执行 §3.4 等价校验——suite 解析、双钥解析与套件族交叉校验、**请求级** `serverRoot` 的 URL 语法、**HTTPS scheme**、**query/fragment 拒绝**与 **user-info 拒绝**（K20，与加载期 `serverRoot` / `backupServerRoots` 逐项规则同口径）、`expiredSeconds` 范围 `(0, 86400]`。失败同步抛 `WopError.configuration`。

### 6.4 性能

- `RequestOptions.none()`：复用预解析的默认 RequestContext；
- 凭证覆盖：按 `(appKey, suite, keyMaterial)` 缓存密钥解析结果。

---

## 7. HTTP 传输与 Failover（〔通用〕语义 + 语言附录细节）

### 7.1 TransportCall

每笔 `execute` 调用向传输层传递的不可变参数（public 或 package 内，各语言自定；null / -1 = 用适配器默认）：

| 字段 | 说明 |
|------|------|
| `serverRoot` | 目标网关根地址；null = 适配器构造期 baseUrl |
| `connectTimeoutMillis` | -1 = 默认 |
| `readTimeoutMillis` | -1 = 默认 |

- 既有 `send(draft)` 签名/语义不变；新增 `send(draft, call)` 为 default 方法或等价扩展（K2）。
- Failover 候选迭代位于 core 内部，**不修改** public `Transport` 既有单参签名。
- 商户自定义 Transport 仅实现单参 → `execute` 可用（走降级：只打适配器构造期地址、不切备用、无请求级超时），**不报错**，README 须披露。

### 7.2 传输发现（K12/K18，语义）

| classpath / 依赖面情况 | 行为 |
|------------------------|------|
| 恰一个可用传输实现 | 直接使用 |
| 零个 | `WopError.configuration`（提示引入传输模块） |
| 多个 | 按语言附录选择规则；无法唯一确定时 fail-fast，禁止静默回退（K12） |

各语言发现机制（SPI / 显式 import / 构造注入）见 §10 与附录；**显式指定传输**的 override 名见各语言附录（如 Java `wop.transport`）。

### 7.3 Failover

```
本笔候选 = serverRoot 被覆盖 ? [options.serverRoot]
                               : [serverRoot] ++ backupServerRoots（去重、保序）
```

| 规则 | 说明 |
|------|------|
| 可重试（仅 pre-send） | 连接阶段失败：DNS 不可达、连接拒绝、路由不可达、**连接**超时（K4：须能判别连接 vs 读超时，无法判别一律不重试） |
| 不可重试 | 读超时（body 已发出，重复提交风险）、写请求体超时（与连接超时无法判别时）、任何 HTTP 状态码、协议类 `WopError`、其他 SDK 异常 |
| 候选去重 | 归一后比对：host 小写、去显式默认端口（`https://gw:443/x` ≡ `https://gw/x`）、去尾斜杠——同一台网关的等价写法只占一个候选 |
| 上限 | 额外重试 `min(maxRetryCount, 候选数 - 1)` 次，即总尝试 `1 + min(maxRetryCount, 候选数 - 1)` 次；`maxRetryCount` 须为非负整数（负值或小数在加载/构造期即拒） |
| 传输能力不足 | 底层 Transport 不支持按请求指定网关 → 降级为单次投递，不切换、不报错；能按请求下发地址时下发主候选地址 |
| 未配备用网关 | 候选集仅 1 个 → 单次投递且**显式下发该地址**（不依赖 Transport 构造期 baseUrl，否则注入 Transport 未设 baseUrl 时纯路径无法拼接）；**底层异常原样上抛**（本笔不发生 Failover，故不产生 K22 消息） |
| 连接超时的语言差异 | Java（`Phase.CONNECT`）/ Go（`net.OpError.Op=="dial"`）/ Python（httpx/requests 的 `ConnectTimeout` 仅在连接阶段抛出，请求未发出）/ PHP（StreamHandler 路径的 Guzzle `ConnectException` 无 errno，仅建连阶段抛出）可判别并重试；Python urllib（连接超时与写请求体超时同为 `URLError(reason=TimeoutError)`，两阶段同形）/ PHP curl（errno 28 两阶段同码）/ TS（`AbortSignal.timeout` 为总超时，无阶段信息）/ .NET（`TaskCanceledException` 两阶段同类型）不可判别，按 K4 fail-safe 一律不重试 |

签名覆盖的是 canonical URI（业务 path），**不含 host**，故同一份已签名请求可投递到任一候选网关，切换不改变签名语义。

Failover 耗尽 → SDK 异常（cause = 最后一次异常），消息须区分两种情形（K22）：

- **全部候选已尝试**：`全部网关地址不可用（已尝试 N 个）`（N = 候选数）；
- **因 `maxRetryCount` 达到上限而停止**（仍有未尝试候选）：`网关地址不可用（已尝试 N 个，已达重试上限 M）`（N = 实际尝试数，M = `maxRetryCount`）。

### 7.4 方法与重定向（〔通用〕原则）

- 3xx 一律按 §7.5 非 2xx 处理；适配器**不得跟随重定向**（改写已签名语义）。各语言默认传输须显式关闭：Go `CheckRedirect` 返回 `http.ErrUseLastResponse`；TS fetch 传 `redirect: 'manual'`；Python 关闭 `HTTPRedirectHandler`（完整矩阵见 §7.4.1）。
- 扩展 HTTP 方法（如 PATCH）是否支持取决于各语言默认适配器，不支持时 fail-fast；详见语言附录矩阵。
- `Content-Type` 非签名头，缺省 `application/octet-stream`。

#### 7.4.1 重定向关闭（〔通用〕，各附录须落地）

| 语言 | 默认适配器须配置 |
|------|-----------------|
| Java | jdkhttp/okhttp/unirest：均不跟随（okhttp 显式 `followRedirects(false)`） |
| Go | `http.Client{CheckRedirect: func(...) error { return http.ErrUseLastResponse }}` |
| TypeScript | fetch：`redirect: 'manual'`；axios：`maxRedirects: 0` |
| Python | urllib：禁用 `HTTPRedirectHandler`；httpx/requests：`allow_redirects=False` |
| PHP | curl：`CURLOPT_FOLLOWLOCATION=false`；Guzzle：`allow_redirects=false` |
| .NET | `HttpClientHandler.AllowAutoRedirect = false` |

### 7.5 响应状态语义（K5）

`execute` 链路中 HTTP 状态码非 2xx → **不进入验签**，抛网关响应异常（各语言命名自定，须含 `statusCode` 与 `body` 访问器）：

- message 格式：`WOP 网关返回 HTTP <code>（响应体 N 字节）`——不内嵌 body 全文（防日志膨胀）。

### 7.6 响应体上限

流式读取上限 **11MB**（`11 << 20` 字节，sdk-spec 附录 D4）：读取过程中逐块计数、超限即断流。任何传输实现必须同构。

### 7.7 path 语法与 URL 拼接（K14/K23）

`execute` / `buildRequest` 的 `path` 必须是 `/` 开头的**纯 API 路径**（如 `/gateway/order/create`），与 `serverRoot` / `TransportCall.serverRoot` 做**字符串拼接**（**非** RFC 3986 合并解析）；**不含 scheme 与域名**，亦不得携带 query / fragment。以下任一情形即 `WopError.configuration` fail-fast：

- 不以 `/` 开头，或以 `//` 开头（network-path reference，如 `//attacker.example/path`，防 authority 替换）；
- 含 `?` 或 `#`（sdk-spec 附录 G1：canonicalQueryString 恒空）；
- 含 scheme / 域名（绝对 URL）。

**URL 拼接规则（K23，仅字符串拼接）**：最终请求 URL 由 `serverRoot` 与 `path` **字符串拼接**生成，不得调用 URI 相对解析器：

```
finalUrl = trimTrailingSlash(serverRoot) + "/" + trimLeadingSlash(path)
```

- 去除 `serverRoot` 尾部 `/` 与 `path` 首部 `/` 后，以**单个** `/` 连接；
- **不得替换 URL authority**；须完整保留 `serverRoot` 中的 context-path（如 `/gateway`）。

**验收用例（C5）**：

| serverRoot | path | 结果 |
|------------|------|------|
| `https://gw.example.com/gateway` | `/gateway/order/create` | ✅ `https://gw.example.com/gateway/gateway/order/create` |
| `https://gw.example.com/gateway/` | `/gateway/order/create` | ✅ 同上 |
| `https://gw.example.com/gateway` | `//attacker.example/path` | ❌ configuration |
| `https://gw.example.com/gateway` | `http://evil/path` | ❌ configuration |

---

## 8. 错误契约（〔通用〕）

| 场景 | 结果 | 类别（sdk-spec §2.2） |
|------|------|----------------------|
| 配置加载 / 校验 / resolve 复校验失败 | `WopError` | configuration（明确） |
| 出向构造失败 | `WopError` | 同 `buildRequest` 既有契约 |
| 非 2xx 响应 | 网关响应异常 | 系统类（明确，含状态码） |
| 全部网关不可达 / 单笔传输失败且不再重试 | SDK 异常 | 系统类（明确） |
| 验签 / 解密失败 | `VerifyResult.ok() == false` | I7 模糊 |

---

## 9. 安全（〔通用〕）

| 要求 | 说明 |
|------|------|
| 密钥不落日志 | `Config` / `RequestOptions` / 内部 `RequestContext` 的 `toString`、异常消息、debug 日志均须打码（K16）；解析/校验错误不得回显明文私钥 |
| 网关 HTTPS | 加载期：`serverRoot` + `backupServerRoots` **逐项** URL 语法与 HTTPS scheme 校验；resolve 期：请求级 `serverRoot` 同口径（K20）；`http://` 一律拒绝；含非空 user-info 拒绝（query/fragment 检查之后；空 user-info `https://@host` 放行，`https://:@host` 拒绝）；网关 URL 校验消息不得回显 user-info（user-info 拒绝只报 host，其余回显剥离 user-info 后的地址，解析不出非空 host 且原串含 `@` 时不回显） |
| 文件部署 | 正式配置外置（K6），生产建议 restrictive 文件权限；不得提交版本库 |
| 回调时间窗 | 签名覆盖 `x-wop-timestamp`，**新鲜度校验不在 SDK 职责**（K10），由商户业务层判定 |

---

## 10. 各语言绑定概览

| 语言 | 仓库 | 客户端 / ConfigLoader | 默认传输适配器（sdk-spec §1.1） | 配置路径覆盖（优先级 1） | 传输显式指定 | 实现状态 |
|------|------|----------------------|--------------------------------|-------------------------|--------------|----------|
| Java | wop-java-sdk | `WopClient` / `WopSdkConfigLoader` | jdkhttp / okhttp / unirest（SPI） | JVM `-Dwop.sdk.config.file` | `wop.transport` | 分步 API 〔现状〕；配置层 〔目标〕，见附录 A |
| Go | wop-go-sdk | `Client` / `ConfigLoader`（惯用命名） | 默认 `http.Client` + `RoundTripper` 桥接 | 环境变量 `WOP_SDK_CONFIG_FILE` | `WOP_TRANSPORT` 或构造注入 | 〔现状〕，见附录 B |
| TypeScript | wop-typescript-sdk | `WopClient` / `loadConfig` | fetch 原生 + axios peer | 环境变量 `WOP_SDK_CONFIG_FILE` | 模块 import 或 env | 〔现状〕，见附录 C |
| Python | wop-python-sdk | `WopClient` / `ConfigLoader` | stdlib urllib + httpx/requests peer | 环境变量 `WOP_SDK_CONFIG_FILE` | 构造参数或 env | 〔现状〕，见附录 D |
| PHP | wop-php-sdk | `WopClient` / `ConfigLoader` | curl + Guzzle peer | `getenv('WOP_SDK_CONFIG_FILE')` | 构造参数 | 〔现状〕，见附录 E |
| .NET | wop-dotnet-sdk | `WopClient` / `WopConfigLoader` | `HttpClient` + DelegatingHandler | 环境变量 `WOP_SDK_CONFIG_FILE` | 构造注入或配置节 | 〔现状〕，见附录 F |

> 环境变量 `WOP_SDK_CONFIG`（优先级 2）六语言统一：指向配置文件路径。优先级 1 为各语言惯用的**显式覆盖**机制，与 `WOP_SDK_CONFIG` 并存时优先级 1 优先。

---

## 11. 验收标准（每仓通用，配置层增量）

在 [wop-sdk-spec.md](./wop-sdk-spec.md) §5 A1–A12 基础上，配置层合入须额外满足：

| # | 验收项 | 判定 |
|---|--------|------|
| C1 | 配置发现顺序 | §4.2 六来源 + 显式不可读即报错 + 全未命中错误消息 |
| C2 | 加载校验 | §3.4 全表 + 重复键（含重复 `appKey` / `serverRoot`）/ BOM / 空文件 / HTTPS |
| C3 | execute 组合链 | 签名 → 发送 → 非 2xx 拦截 → 验签；**出向**请求级凭证覆盖须反映于签名头（入向字段见 C4） |
| C4 | 请求级覆盖 | §6 合并 / 复校验 / K3 Failover 关闭；§2.2 方向性凭证视图（出/入向字段分别断言） |
| C5 | path 语法与 URL 拼接 | §7.7 拒绝 `//` / 绝对 URL / query；拼接保留 context-path |
| C6 | 密钥不打日志 | toString / 异常 / debug 打码（K16） |
| C7 | Gherkin（sdk-spec E3） | 配置加载、execute L0/L2、回调验签场景 ≥10；平台响应构造遵守 D5 |
| C8 | Failover 错误消息 | §7.3 K22：全部候选 vs 重试上限两种消息 |
| C9 | 重定向关闭 | §7.4.1 各语言默认适配器须配置不跟随 |
| C10 | 程序化配置 | §2.1 K11：Builder/fromConfig 与 JSON 校验等价 |
| C11 | 配置轮换重置 | §5 K26：`clearCache()` → `resetDefault()` 后并发 `defaultClient()` 懒加载新配置 |

---

## 12. 决策记录（K 系列，〔通用〕）

| # | 决策 | 依据 |
|---|------|------|
| K1 | 文档性质为**目标态规格 + 各语言现状锚点** | 避免以现在时描述未交付能力；施工期过程记录不作为对外规范内容 |
| K2 | `Transport` 既有单参签名不动；新增 default 双参 + `TransportCall`；内部 `RequestContext` 永不出现在 public 签名 | 保护商户自定义 Transport 与分步 API |
| K3 | 请求级 serverRoot 覆盖 = 候选集整组替换，本笔关闭 Failover | 防止跨环境凭证漂移 |
| K4 | 重试仅限 pre-send 失败；连接/读超时须可判别，不可判别不重试 | 非幂等 POST 重复提交风险 |
| K5 | 非 2xx 不进验签，抛含 statusCode + body 的网关响应异常 | 错误页不应以验签类 reason 误导排障 |
| K6 | 发现顺序外部优先（显式覆盖 > env > cwd > userHome > 打包资源兜底）；正式配置外置 | 传递依赖制品静默劫持 + 密钥入制品 |
| K7 | 字段名 `backupServerRoots` | 语义为有序备用，非主优先 |
| K8 | 配置解析用标准库或内置极简读取器；禁止重量级 JSON 绑定库进运行时依赖面 | ~10 扁平字段；D3 解析纪律先例 |
| K9 | 传输适配器能力边界须 README/Javadoc 诚实披露 | 如实例级连接超时无请求级 API |
| K10 | `verifyCallback` 凭证覆盖重载；时间窗校验归属商户业务层 | 多 appKey 入向验签 |
| K11 | Builder / 构造器扩展全字段 + 可选 Transport；程序化与 JSON 等价 | 无 serverRoot 则 client 无网关地址 |
| K12 | 传输选择非法/歧义 fail-fast 列出可用项，禁止静默回退 | 掩盖装配错误 |
| K13 | 配置缓存无自动失效；轮换 = clearCache + resetDefault + 外部编排 | 避免「缓存即热更新」误读 |
| K14 | `load(location)` 语义钉死；`path` = `/` 开头纯 API 路径 | G1 canonicalURI；K3 同源候选 |
| K15 | `defaultClient()` 并发首调单实例 | 多 goroutine/线程安全 |
| K16 | 配置、客户端及 `RequestOptions` / `RequestContext` 等**一切含凭证类型**：toString / 日志 / 错误消息私钥打码为 P0 | 密钥泄漏防护；六语言禁止复刻 Java 已知缺陷 |
| K17 | 不引入独立门面类；协议客户端类即一站式入口 | 减少重叠公开面 |
| K18 | 传输发现 P0 须可无环装配默认传输；多实现选择规则各语言附录钉死 | 如 Java ServiceLoader SPI |
| K19 | v0.3 扩展六语言统一规格；Java v0.2 正文迁入附录 A，通用 JSON/语义层上浮正文 | 与 wop-sdk-spec 治理对齐 |
| K20 | 网关地址须 HTTPS 绝对 URL | 防明文传输签名头与 L0 请求体（CWE-319） |
| K21 | 重复键须解析阶段检测，禁止依赖静默覆盖的标准库对象解析 | §4.4 与 C2 可执行 |
| K22 | Failover 错误消息区分「全部候选已尝试」与「达重试上限」 | 避免排障误导 |
| K23 | path 拒绝 `//` 开头；URL **字符串拼接**（禁止 RFC 3986 相对解析）、保留 context-path | 跨 SDK 请求地址一致；防 authority 替换 |
| K24 | `buildRequest(..., overrides)` / `verifyResponse(..., overrides)` 接线 §6 请求级覆盖；分步直调不传 overrides 时与 sdk-spec §2 基线一致 | execute 组合链 |
| K25 | 出/入向**方向分离**凭证视图（D14/D15）；禁止 appKey/expiredSeconds 无条件传入入向验签 | 协议职责对齐 |
| K26 | `resetDefault()` 原子重置初始化状态；Once/Lazy 语言须等价方案 + 并发回归 | 配置轮换可生效 |

---

## 附录 A：Java 绑定

> 事实基准（2026-09-11）：wop-java-sdk main @ 0.1.0（包根 `com.wanlianyida.wop`，根 pom `maven.compiler.release=8`）

### A.1 现状锚点

| 现状 | 证据 |
|------|------|
| `WopClient` 公开面：`builder()` / `buildRequest` / `verifyResponse` ×2 / `verifyCallback`；无 `execute`，无 Transport 字段 | wop-sdk-core `WopClient.java` |
| `Transport.send(RequestDraft)` 单参公开接口；jdkhttp / okhttp / unirest 三适配器已交付 | `Transport.java` + 三适配器模块 |
| 配置层（`WopSdkConfigLoader`、`WopRequestOptions`、`WopRequestContext`）、`FailoverTransport`、传输 SPI 均已交付 | `wop-sdk-core` 对应类 |
| D4 响应体 11MB 流式上限三适配器均已实现 | 各适配器 `MAX_RESPONSE_BYTES = 11 << 20` |
| jdkhttp：连接超时硬编码 10s，**未设读超时**；拒绝扩展方法（PATCH 等） | `JdkHttpTransport` |
| okhttp：使用 OkHttp 默认（**跟随重定向**）；超时属商户注入实例 | `OkHttpTransport` |
| unirest：连接超时 10s 实例级；关闭 gzip 协商 | `UnirestTransport` |
| `verifyResponse` 丢弃 `statusCode` | `WopClient.verifyInbound` |
| `WopClient.Config.toString()` 明文打印 merchantPrivateKey（K16 缺陷） | `WopClient.java` |
| jackson-databind 为 core **test scope**，主源码集零使用 | core pom |

### A.2 模块与依赖

| 模块 | 职责 | 运行时 |
|------|------|--------|
| `wop-sdk-core` | 配置加载、`WopClient`（+ `execute` 与静态入口）、`WopRequestOptions`、`Transport` + `TransportFactory`（SPI）、Failover（`FailoverTransport`） | Java 8+ |
| `wop-sdk-jdkhttp` | `HttpURLConnection` 传输〔现状〕 + SPI 注册〔目标 P0〕 | Java 8+ |
| `wop-sdk-okhttp` | OkHttp 传输〔现状〕 + SPI 注册〔目标 P0〕 | Java 8+ |
| `wop-sdk-unirest` | Kong Unirest 4.x 传输〔现状〕 + SPI 注册〔目标 P0〕 | **运行时 Java 11+** |
| `wop-sdk-jackson` | DTO body 的 Jackson 编码适配器（`BodyEncoder` SPI 注册；jackson-databind 为 provided peer 依赖）；默认 mapper 按 sdk-spec 附录 O6 编码 | Java 8+ |

商户 `pom` 引入 `wop-sdk-core` + 传输模块之一（通常 `wop-sdk-jdkhttp`）；需 DTO body 编码时再引入 `wop-sdk-jackson` 并自带 jackson-databind。

**K8（Java）**：配置解析使用 core 内置极简 JSON 读取器（§4.4，含重复键检测 K21），不引入 jackson-databind 运行时依赖。

### A.3 传输 SPI（K18）

`java.util.ServiceLoader` 加载 `TransportFactory`（接口在 core，适配器 `META-INF/services` 注册）：

| classpath 情况 | 行为 |
|----------------|------|
| 恰一个 factory | 直接使用 |
| 零个 | `WopError.configuration`（提示引入传输模块） |
| 多个（P2） | 含 jdkhttp → 默认 jdkhttp；不含 → 须 `-Dwop.transport=` 显式指定 |

`wop.transport` 值无匹配 → `WopError.configuration`，列出全部可用 factory 名（K12）。

**编码器 SPI**：`BodyEncoder` 与 `TransportFactory` 同为 core 定义、适配器 `META-INF/services` 注册的 SPI，经 `java.util.ServiceLoader` 加载；恰一个即用，零个或多个编码器时 `WopError.configuration`（多个须经 `WopClient.Builder.bodyEncoder` 显式指定；`null` / `byte[]` / `String` body 不触发发现）。

**默认编码与接管边界**：`wop-sdk-jackson` 默认 mapper 按 sdk-spec 附录 O6 编码——`BigDecimal` 输出原 digits 无指数；默认覆盖 `LocalDateTime` / `LocalDate` / `Instant` / `OffsetDateTime` / `ZonedDateTime` / `java.util.Date`，固定输出 O6.4 形态（默认 mapper 忽略 `java.util.Date` 族上的 `@JsonFormat`）；`NaN` / `±Inf` 与无法编码的类型在签名与网络 IO 之前抛 `WopError.configuration`；value 编码内的 `null`、空对象、空数组保持原样。`WopClient.Builder.bodyEncoder` 显式指定的编码器或自定义 `ObjectMapper` 完全接管 value body 编码，SDK 不再叠加 O6 默认类型处理。

**配置路径覆盖（优先级 1）**：JVM 系统属性 `wop.sdk.config.file`（`WopSdkConfigLoader.CONFIG_FILE_PROPERTY`）。

### A.4 Java API 签名

```java
package com.wanlianyida.wop.config;

public final class WopSdkConfigLoader {
    public static final String CONFIG_FILE_PROPERTY = "wop.sdk.config.file";
    public static final String CONFIG_FILE_ENV = "WOP_SDK_CONFIG";
    public static WopSdkConfig loadDefault();
    public static WopSdkConfig load(String location);
    public static WopSdkConfig load(java.nio.file.Path path);
    public static void clearCache();
}

public final class WopClient {
    public static WopClient defaultClient();
    public static WopClient fromConfig(WopSdkConfig config);
    public static void resetDefault();
    public static Builder builder();   // K11：程序化配置，build() 执行 §3.4 等价校验
    public RequestDraft buildRequest(String method, String path, byte[] body, SecurityLevel level);
    public RequestDraft buildRequest(String method, String path, byte[] body,
                                     SecurityLevel level, WopRequestOptions options);
    public RequestDraft buildRequest(String method, String path, Object body, SecurityLevel level);
    public RequestDraft buildRequest(String method, String path, Object body,
                                     SecurityLevel level, WopRequestOptions options);
    public VerifyResult execute(String method, String path, byte[] body, SecurityLevel level);
    public VerifyResult execute(String method, String path, byte[] body,
                                SecurityLevel level, WopRequestOptions options);
    public VerifyResult execute(String method, String path, Object body, SecurityLevel level);
    public VerifyResult execute(String method, String path, Object body,
                                SecurityLevel level, WopRequestOptions options);
    public VerifyResult verifyResponse(java.util.Map<String, String> headers, byte[] body,
                                       String requestPath);
    public VerifyResult verifyResponse(java.util.Map<String, String> headers, byte[] body,
                                       String requestPath, WopRequestOptions options);
    public VerifyResult verifyCallback(java.util.Map<String, String> headers, byte[] body,
                                       String callbackPath);
    public VerifyResult verifyCallback(java.util.Map<String, String> headers, byte[] body,
                                       String callbackPath, WopRequestOptions options);
    // execute 路径：buildRequest(..., options) / verifyResponse(..., options)（§2 K24）
}
```

Classpath 读取：`Thread.currentThread().getContextClassLoader()` 优先，回退 Loader 类 ClassLoader。

**K11（Java）**：`Builder` 扩展 `serverRoot` / `backupServerRoots` / `httpClient` / 可选 `transport` / 可选 `bodyEncoder`；`build()` 与 JSON 加载路径校验等价。

### A.5 适配器矩阵

| 配置项 | JdkHttpTransport | OkHttpTransport | UnirestTransport |
|--------|------------------|-----------------|------------------|
| `connectTimeout` | 每请求 `setConnectTimeout` | 克隆 client `.connectTimeout` | **实例级**（K9，请求级不生效） |
| `readTimeout` | 每请求 `setReadTimeout` | 克隆 client `.readTimeout` | 每请求（K9） |
| PATCH 等扩展方法 | **fail fast 拒绝** | 支持 | 支持 |
| 重定向 | 不跟随 | 不跟随（`followRedirects(false)`） | 不跟随 |
| 默认读超时 | 10000/30000 | 10000/30000 | 10000/30000 |

**K9**：Unirest 连接超时为实例级，请求级 `connectTimeout` 覆盖不生效，README/Javadoc 必须披露。

非 2xx 抛 `WopGatewayResponseException`（`statusCode()` + `body()`）。

### A.6 商户接入示例

Maven：

```xml
<dependency>
  <groupId>com.wanlianyida</groupId>
  <artifactId>wop-sdk-core</artifactId>
  <version>${wop.sdk.version}</version>
</dependency>
<dependency>
  <groupId>com.wanlianyida</groupId>
  <artifactId>wop-sdk-jdkhttp</artifactId>
  <version>${wop.sdk.version}</version>
</dependency>
```

```bash
export WOP_SDK_CONFIG=/etc/wop/wopSdkConfig.json
# 或
java -Dwop.sdk.config.file=/etc/wop/wopSdkConfig.json -jar app.jar
```

```java
VerifyResult result = WopClient.defaultClient().execute(
        "POST", "/gateway/order/create", body, SecurityLevel.L0);
```

Spring Boot：`@Bean WopClient wopClient() { return WopClient.defaultClient(); }`

### A.8 测试要点（Java）

1. 发现顺序六来源 + SPI 零/多 fail-fast + `wop.transport` 指定/非法值
2. 缓存 / `clearCache()` / `resetDefault()`（K26：Reset 后并发 `defaultClient()` 须加载新配置）；并发首调单实例
3. 加载校验全表 + 极简解析器边界（D3）
4. resolve 复校验 + K3 Failover 关闭
5. 非 2xx / 3xx 不进验签；`WopGatewayResponseException` 访问器
6. Failover pre-send 可重试 / 读超时不重试
7. jdkhttp PATCH 拒绝；三适配器均不跟随重定向
8. K16 toString 打码回归
9. path 语法 §7.7（含 `//` 拒绝与 URL 拼接）
10. 重复键（`appKey` / `serverRoot`）配置错误；HTTPS / query·fragment / user-info 校验；§2.2 方向性凭证覆盖（出/入向分别断言）
11. `clearCache()` + `ResetDefault()` 后并发 `DefaultClient()` 加载新配置（K26）
12. Gherkin ≥10 场景（sdk-spec E3）

---

## 附录 B：Go 绑定

| 项 | 约定 |
|----|------|
| 包布局 | 主模块 `wop-go-sdk`；传输：`transport/http`（默认 `http.Client`）、可选 `transport/roundtripper` 桥接 |
| ConfigLoader | `config.LoadDefault()` / `config.Load(path)`；`config.ClearCache()` |
| 客户端 | `wop.Client`；`wop.DefaultClient()` / `wop.NewFromConfig(cfg)` / `wop.ResetDefault()` |
| 配置路径覆盖 | 环境变量 `WOP_SDK_CONFIG_FILE`（优先级 1）；`WOP_SDK_CONFIG`（优先级 2） |
| 传输发现 | 默认 `http.DefaultClient` 包装；`WOP_TRANSPORT=http` 显式；商户 `RoundTripper` 注入 |
| 程序化配置 | `NewFromConfig(cfg)` / Builder 构造（§2.1 K11），校验与 JSON 路径等价 |
| 请求级 serverRoot 覆盖 | `WithServerRoot(serverRoot string) RequestOption`（`Do` / `Execute` / `BuildRequest` 共用）；非空值经 `config.ValidateServerRoot`（HTTPS 绝对 URL、拒 query/fragment 与 user-info、trim 去尾斜杠）校验后写 `RequestDraft.BaseURL`，`sendWithFailover` 见 `BaseURL` 非空即单投递不进候选循环（§6.2/§7.3/K3，无 K22） |
| JSON 解析 | 标准库 `encoding/json`（默认行为即 K8「忽略未知字段」；**勿用** `json:"-"` / `DisallowUnknownFields`，二者语义相反）；重复键以 `json.Decoder` + `Token()` 预扫报错（§4.4） |
| 并发 / 重置 | `sync.Once` 保护 `DefaultClient()`；轮换须先 `config.ClearCache()` 再 `ResetDefault()`——Reset 仅丢弃默认实例与初始化状态，**不在 Reset 内加载**；下次 `DefaultClient()` 懒加载新配置（§5 K26；Once 容器须可替换或 mutex 全路径重置） |
| 重定向 | `http.Client.CheckRedirect → http.ErrUseLastResponse`（§7.4.1） |
| 网关响应异常 | `*wop.GatewayResponseError`（`StatusCode` / `Body`） |
| Failover | `RequestDraft.BaseURL` 指定本次投递目标；候选集由 `NewClient` 装配。判定按阶段：`*net.OpError` 存在时只认 `Op=="dial"`（write/read 阶段即使 errno 属白名单也不重试）；无阶段信息时 `*net.DNSError` 与 `ECONNREFUSED/EHOSTUNREACH/ENETUNREACH` 视为 pre-send，`net.Error.Timeout()` 不重试（K4） |

---

## 附录 C：TypeScript 绑定

| 项 | 约定 |
|----|------|
| 包布局 | `wop-typescript-sdk`；`transport/fetch`（默认）+ `transport/axios`（peer） |
| ConfigLoader | `loadDefault()` / `load(location)` / `clearCache()` |
| 客户端 | `WopClient.defaultClient()` / `fromConfig()` / `resetDefault()` |
| 配置路径覆盖 | `process.env.WOP_SDK_CONFIG_FILE`；`WOP_SDK_CONFIG` |
| 传输发现 | 默认 fetch；多适配器时 env `WOP_TRANSPORT=fetch\|axios` 或构造注入 |
| JSON 解析 | 极简解析器（逐 token：重复键、NaN/Infinity、类型不符即 configuration 错误，§4.4；`JSON.parse` 末值覆盖不可检）+ 手写运行时类型校验（zod 等**禁止**进运行时依赖面） |
| 程序化配置 | `fromConfig()` / Builder 构造（§2.1 K11） |
| 请求级 serverRoot 覆盖 | `RequestOptions.serverRoot?: string`；`resolveCandidates(options)` 统一入口：非空白整组替换为 `[validateGatewayUrl(serverRoot)]`，否则沿用全局候选（§6.2/§7.3/K3）；`execute` / `send` / `buildRequest` 共用，配置无 `serverRoot` 时仅凭请求级覆盖亦可发起 |
| 配置读取 | Node：`fs.readFileSync` 同步读配置（配合 §5 同步 `defaultClient()`） |
| 并发 / 重置 | 模块级同步缓存（K15）；`resetDefault()` 须清空缓存实例（K26） |
| 重定向 | fetch：`redirect: 'manual'`；axios：`maxRedirects: 0`（§7.4.1） |
| 网关响应异常 | `WopGatewayResponseError` |
| Failover | 候选集在 `execute`/`send` 内按 §7.3 迭代；判定沿 `cause` 链取 `ECONNREFUSED`/`ENOTFOUND`/`EAI_AGAIN`/`EHOSTUNREACH`/`ENETUNREACH`；`TimeoutError`/`AbortError` 一律不重试（浏览器无错误码 → 不重试） |

---

## 附录 D：Python 绑定

| 项 | 约定 |
|----|------|
| 包布局 | `wop-python-sdk`；`transport/urllib`（默认）+ `transport/httpx` / `transport/requests`（peer） |
| ConfigLoader | `wop.config.load_default()` / `load()` / `clear_cache()` |
| 客户端 | `WopClient.default_client()` / `from_config()` / `reset_default()` |
| 配置路径覆盖 | `os.environ["WOP_SDK_CONFIG_FILE"]`；`WOP_SDK_CONFIG` |
| 传输发现 | 默认 urllib；`WOP_TRANSPORT=urllib\|httpx\|requests` 或构造注入 |
| JSON 解析 | 标准库 `json`：`loads(..., object_pairs_hook=…)` 重复键报错、`parse_constant` 拒 NaN/Infinity（§4.4） |
| 程序化配置 | `from_config()` / Builder 构造（§2.1 K11） |
| 请求级 serverRoot 覆盖 | `execute` 新增仅关键字参数 `server_root=None`；trim 后非空白经 `validate_gateway_url`（加载期同函数）校验后候选 = `[覆盖]` 走既有单候选路径（§6.2/§7.3/K3），`None`/空白沿用全局 |
| 并发 / 重置 | `threading.Lock` 保护 `default_client()`；轮换须先 `clear_cache()` 再 `reset_default()`——Reset 仅丢弃默认实例与初始化状态，**不在 Reset 内加载**；下次 `default_client()` 懒加载新配置（K26） |
| 重定向 | urllib：禁用 `HTTPRedirectHandler`；httpx/requests：`allow_redirects=False`（§7.4.1） |
| 网关响应异常 | `WopGatewayResponseError` |
| Failover | 候选集在 `execute` 内按 §7.3 迭代；传输层把原生异常归一为 `TransportFailure(phase)`：urllib 连接拒绝/DNS/`ENETUNREACH`/`EHOSTUNREACH` → connect（连接超时与写请求体超时同为 `URLError(reason=TimeoutError)`，两阶段同形，归 sent），httpx `ConnectError`/`ConnectTimeout`、requests `ConnectTimeout`/内层 `NewConnectionError`/`NameResolutionError` → connect，其余（读超时、读响应体失败）→ sent |

---

## 附录 E：PHP 绑定

| 项 | 约定 |
|----|------|
| 包布局 | `wop-php-sdk`；curl 适配器 + Guzzle peer |
| ConfigLoader | `WopConfigLoader::loadDefault()` 等 |
| 客户端 | `WopClient::defaultClient()` / `fromConfig()` / `resetDefault()` |
| 配置路径覆盖 | `getenv('WOP_SDK_CONFIG_FILE')`；`WOP_SDK_CONFIG` |
| 传输发现 | 默认 curl；构造注入 Guzzle `Client` |
| JSON 解析 | 极简解析器（重复键、类型不符即 configuration 错误，§4.4；`json_decode` 末值覆盖不可检）+ 手写校验（禁止 Symfony Serializer 等重量级依赖进 core） |
| 程序化配置 | `fromConfig()` / Builder 构造（§2.1 K11） |
| 请求级 serverRoot 覆盖 | `execute` 新增 `array $overrides = []`；仅认 `serverRoot` 键，多余键、非字符串即 configuration 拒绝，`null`/空白沿用全局；非空过 `ConfigValidator::validateGatewayUrl` 后候选 = `[覆盖]` 走既有单候选路径（§6.2/§7.3/K3，显式下发、异常原样上抛无 K22） |
| 重定向 | curl：`CURLOPT_FOLLOWLOCATION=false`；Guzzle：`allow_redirects=false`（§7.4.1） |
| 网关响应异常 | `WopGatewayResponseException` |
| Failover | 候选集在 `WopClient::execute` 内按 §7.3 迭代；cURL errno 5/6/7 → connect，28 及其他 → sent（不重试）；Guzzle：`ConnectException` 无 errno（StreamHandler 路径，仅建连阶段抛出）→ connect；有 errno（CurlHandler 路径）5/6/7 → connect、28/52/其他 → sent；`RequestException` → sent |

---

## 附录 F：.NET 绑定

| 项 | 约定 |
|----|------|
| 包布局 | `wop-dotnet-sdk`；`HttpClient` + 可选 `DelegatingHandler` |
| ConfigLoader | `WopConfigLoader.LoadDefault()` 等 |
| 客户端 | `WopClient.DefaultClient` / `FromConfig()` / `ResetDefault()` |
| 配置路径覆盖 | 环境变量 `WOP_SDK_CONFIG_FILE`；`WOP_SDK_CONFIG`；可选 `appsettings.json` 节 `WopSdk`（文档示例，非必须） |
| 传输发现 | 默认 `HttpClient`；`WOP_TRANSPORT` 或 DI 注入 |
| JSON 解析 | `System.Text.Json`：`Utf8JsonReader` 预扫重复键（§4.4）后 `JsonSerializer.Deserialize` + 手写校验 |
| 程序化配置 | `FromConfig()` / Builder 构造（§2.1 K11） |
| 请求级 serverRoot 覆盖 | `Execute` 新增 4 个 7 参重载（`byte[]`/`object` × 实例/显式 transport），`serverRoot` 必填（RS0026 禁可选参数）；非空白经 `ValidateGatewayUrl` + `NormalizeGatewayRoot` 后候选整组替换为单候选投递（§6.2/§7.3/K3）；`IWopRetargetableTransport` 收 `WithBaseUrl(root)`，仅 `IWopTransport` 的自定义传输降级单次投递不报错（README 已披露） |
| 并发 / 重置 | `Lazy<WopClient>` 须支持 Reset 时替换实例（K26）；或 `SemaphoreSlim` 全路径保护 |
| 重定向 | `HttpClientHandler.AllowAutoRedirect = false`（§7.4.1） |
| 网关响应异常 | `WopGatewayResponseException` |
| HttpClient | 响应体流式 11MB 限额（§7.6） |
| Failover | `IWopRetargetableTransport.WithBaseUrl` 换绑目标；候选集在 `Execute` 内按 §7.3 迭代；`SocketException` 的 ConnectionRefused/HostNotFound/TryAgain → connect（HostUnreachable/NetworkUnreachable 无法判别阶段，归不可重试），`TaskCanceledException` 等超时不重试 |

---
