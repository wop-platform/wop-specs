# WOP 商户 SDK 统一规格 Spec

> 版本：v1.0-ratified
> 日期：2026-08-28
> 裁决记录：Q1 传输层=协议核心+可插拔 HTTP 适配层（用户裁决）；Q7 TS/PHP 首版仅 RSA 套件、国密列路线图（用户裁决）；Q2–Q6 按草案默认立场通过（已列明无异议）
> 适用仓库：github.com/wop-platform/wop-{lang}-sdk
> 公开真源：[wop-platform/wop-specs · docs/specs/wop-sdk-spec.md](https://github.com/wop-platform/wop-specs/blob/main/docs/specs/wop-sdk-spec.md)——即本文件（wop-specs 仓唯一维护版）；网关仓不保留工作副本，以指针引用真源，修订仅以本仓为准

---

## 1. 定位与范围

商户侧接入 WOP 网关的官方客户端库：封装协议核心（签名/摘要/数字信封/验签解密），
使商户无需理解 canonicalRequest、套件推导与线上字节格式即可安全对接。

### 1.1 架构（Q1 定稿）

- **协议核心（必做，98% 门禁对象）**：纯函数产出 `(headers, wireBody)` 与校验/解密入口，零网络 IO、零第三方运行时依赖
- **HTTP 适配层（必做，同门禁）**：`Transport` 抽象 + 各语言主流客户端适配器，适配器以独立模块/peer 依赖交付（不污染核心依赖面）；商户自带栈时直接消费 RequestDraft

| 语言 | 适配器交付 |
|------|-----------|
| Java | `wop-sdk-core` + `wop-sdk-okhttp`（okhttp provided）+ `wop-sdk-jdkhttp`（HttpURLConnection，零依赖）+ `wop-sdk-unirest`（Kong Unirest 4.x，provided，运行时 Java 11+） |
| Go | `Transport` 接口 + 默认 `http.Client` 实现 + `RoundTripper` 桥接 |
| TypeScript | fetch 原生适配器 + axios peer 适配器 |
| Python | stdlib urllib 适配器 + httpx/requests peer 适配器 |
| PHP | curl 扩展适配器 + Guzzle peer 适配器 |
| .NET | `HttpClient` 适配器（DelegatingHandler 可插拔） |

> Java 行 2026-09-11 勘误与扩展（附录 H）：jdkhttp 描述修正为 `HttpURLConnection`（原文误记 `java.net.http`，U1）；新增 `wop-sdk-unirest`（U2）。

### 1.2 套件支持矩阵（Q7 定稿）

| 语言 | RSA2048/3072/4096 | SM2-SM3 |
|------|---------------|---------|
| Java / Go / Python / .NET | ✅ | ✅（BC / emmansun / gmssl / BC.Net） |
| TypeScript / PHP | ✅ | ❌ 首版明确抛“暂未支持”错误 + README 路线图（向量 fixture 全量拷贝，SM 段不消费，另有“SM 套件必须拒”的负测试） |

### 1.3 功能面

| # | 功能 | 说明 | 依据 |
|---|------|------|------|
| F1 | 套件配置与解析 | securityReq 四套件（RSA2048/3072/4096、SM2-SM3），跨族/非法拒绝（平台当前默认开通 RSA2048，其余以控制台密钥类型为准） | spec §2 |
| F2 | canonicalRequest 构造 | 5 段 `\n`；header 值 Java-URLEncoder 语义（空格→%20 等）；字节级规则详见附录 G | 附录 G（G1–G3） |
| F3 | 结构化 x-wop-sign | 商户私钥加签（出向）/ 平台公钥验签（响应与回调） | §3.3①、§7.3 |
| F4 | x-wop-content-digest | `alg 小写hex` 恰一空格；算法随套件族；无 body 缺席；有 body 必传必入签 | D2/D3/I1 |
| F5 | L2 数字信封 | AES-256-GCM / SM4-GCM 全文加密；DEK 载荷 `alg$key$iv`；RSA-OAEP（显式双 SHA-256+空 label）/ SM2(C1C3C2) 包装 | §3.3②③、§6 |
| F6 | 响应/回调校验 | 验签→digest 复核→DEK 解包→alg 族比对→bulk 解密，顺序固定 | I2/I3 |
| F7 | 线上字节格式 | base64url 无填充（拒收 `=`）；SM2 签名裸 r‖s 64B；SM2 密文 C1C3C2；RSA 公钥 SPKI/SM2 未压缩点 | §3.3/§3.4/D9/D10 |
| F8 | 向量合规 | 测试消费黄金向量 fixture，**字节级**一致；负向量（tamper/跨族/错格式）必须拒 | D9/B.2 |
| F9 | 防重放辅助 | CSPRNG nonce 生成、毫秒时间戳、expiredSeconds 组装 | §7 |
| F10 | 商户请求标识透传 | `x-wop-request-id` 可选透传头：商户传值或缺省 UUID 自生成；恒不入签；出向日志必打值 | 附录 I |
| F11 | 子商户身份头 | `x-wop-sub-mch-id`（ISV）：请求级 `subMchId`（= 子商户 `plf_co_id`）在签名前写入并自动入签；未设置头缺席、签名字节零回归（AC-20）；值校验见附录 J | 附录 J、ISV D-13 |
| F12 | 请求体输入归一 | body 三态 none/raw/value：`null`/省略/空字节/空串按无 body（D2）；字节与字符串直传，字符串按 UTF-8 原文、不引号包裹；其余对象用本语言标准 JSON 编码为 wire body，编码失败为本地错误 | 附录 O（O1–O5） |
| F13 | 请求体编码保真 | value body 按类型保真：十进制输出原 digits 无指数（JSON number）；二进制浮点保持标准库最短往返表示；日期时间输出 `yyyy-MM-dd HH:mm:ss`（亚秒非零追加 `.SSS`，更细部分截断，+08:00 墙钟）；纯日期输出 `yyyy-MM-dd`；`NaN`/`±Inf` 与无法编码的类型构造期抛配置类错误 | 附录 O（O6） |
| F14 | 指定 API 环境或版本 | 单次请求可选 `apiEnv` 或 `apiVer`，对应请求头在签名完成后追加，不参与签名。两者互斥，省略时沿用原路由 | 附录 R |

## 2. 概念 API（各语言惯用映射）

```
WopClient / WopConfig
  ├─ config: appKey, suite(securityReq), merchantPrivateKey, platformPublicKey, [serverRoot]
  ├─ buildRequest(method, path, body?, level=L0/L2) → RequestDraft{headers, wireBody}   # body 三态 none/raw/value（附录 O）；execute 同
  ├─ verifyResponse(headers, body, requestPath) → VerifyResult{ok, plaintext?, reason?}   # 模糊 reason（I7）；requestPath 用于重建 canonical
  ├─ verifyCallback(headers, body, callbackPath) → VerifyResult              # URI 取回调 path
  └─ errors: 配置/协议类错误明确；验签/解密失败对外模糊（I7 纪律）
```

- 密钥入参：字符串（PEM 或 Base64 单行），SDK 内部解析；RSA=SPKI/PKCS8、SM2=04‖X‖Y/d 标量（D12）
- 确定性要求：同输入同输出——**签名与协议头字节**可重放（幂等测试断言；「重放」= 同输入再次调用 `buildRequest` 做出向字节比对，不含网络发送）。CSPRNG 派生值豁免重放等值：IV、nonce，及附录 I/I3 的**缺省** `x-wop-request-id`（商户显式传值属同输入的一部分，不豁免）
- **分步与一站式共存（U3，2026-09-11 增补）**：`buildRequest` / `verifyResponse` / `verifyCallback` 分步 API 为本规格稳定基座，面向自带 HTTP 栈或需全权控制报文与校验时序的商户（§1.1「直接消费 RequestDraft」）；一站式 `execute` 类入口（[wop-sdk-config-spec](./wop-sdk-config-spec.md) 承接各语言配置层）为分步 API 之上的**组合便利层**——内部仍经 `buildRequest` 产出 RequestDraft、经 `verifyResponse` / `verifyCallback` 执行校验，不取代、不绕过、不另行定义协议语义。两层均为长期公开承诺面。

### 2.1 出向必传 header 契约（必传集合与入签义务，2026-08-31 增补）

`buildRequest` 按下表的发送条件构建 `RequestDraft.headers`。只有满足条件且「参与签名」为 ✅ 的头进入 `signedHeaders`。
标记为 ❌ 的路由头在签名完成后追加，不进入 `canonicalRequest`。
缺失任一必传项视为非法输入，构造即拒（`configuration` 类，见 §2.2），禁止静默补默认值：

| header | 必传条件 | 参与签名 | 值来源 |
|--------|----------|----------|--------|
| `x-wop-appkey` | 恒必传 | ✅ | `config.appKey` 同值序列化；SM2-SM3 套件下 ZA 计算的 userId 即此值（D14） |
| `x-wop-content-digest` | 有 body 必传；无 body（GET）缺席——不定义空摘要中间态（D2） | ✅ | wire body 原始字节摘要，`alg 小写hex`（F4） |
| `x-wop-encrypt` | 仅 L2 加密请求必传；L0 缺席 | ✅ | 加密指令 `L2;dek=<base64url(非对称包装(alg$key$iv))>`（F5；头内是包装后的载荷，裸 `alg$key$iv` 只是包装前明文） |
| `x-wop-nonce` | 恒必传 | ✅ | CSPRNG（F9） |
| `x-wop-timestamp` | 恒必传 | ✅ | 毫秒时间戳（F9） |
| `x-wop-sub-mch-id` | 仅当商户设置请求级 `subMchId`（附录 J）；未设置必须缺席 | ✅ | `subMchId` 的 trim 后值（= 子商户 `plf_co_id`），构造即校验（J2） |
| `x-wop-api-env` | 仅设置 `apiEnv` 时发送，与 `x-wop-api-ver` 互斥 | ❌ | `prod`、`gray`、`draft`（附录 R） |
| `x-wop-api-ver` | 仅设置 `apiVer` 时发送，与 `x-wop-api-env` 互斥 | ❌ | API 版本号的十进制文本，如 `8`（附录 R） |

- `x-wop-sign`（securityReq 声明与签名的载体）不参与自身签名。
- SM2-SM3 下 ZA 的 userId 取**出向请求实际携带的 `x-wop-appkey` 值**（= `config.appKey`
  的同一序列化结果），闭环 D14：签名身份与请求身份恒同源，禁止读库默认值。
- **请求标识透传头（附录 I，2026-09-23 增补）**：`x-wop-request-id` 恒不入签。缺省 UUID 自生成，出向日志必打，契约详见附录 I。
- **条件身份头（附录 J，2026-10-28 增补；2026-11-19 对齐网关口径）**：`x-wop-sub-mch-id` 由 SDK 在签名计算
  **之前**写入头集合并自动入签；未设置（或 trim 后为空）时头缺席，出向字节与旧版
  逐字节一致（AC-20）。网关侧仅对 ISV 应用（`app_type=20`）消费该头；普通应用（`app_type=10`）携带时按未携带忽略。
  它不是透传头：与附录 I 的 `x-wop-request-id`（恒不入签）语义相反。

### 2.2 错误契约（WopError，2026-08-31 增补）

出向可观测错误（构造器 / `buildRequest` 同步 throw、async reject）统一形状
`WopError{category, message}`；`category` 为闭集（小写 ASCII，跨语言恒定），映射与 I7 文案纪律：

| category | 触发类 | I7 文案 |
|----------|--------|---------|
| `configuration` | 配置错误：appKey / 密钥材料缺失或非法、securityReq 非法或跨族（F1） | 明确 |
| `parse` | 协议解析错误：header / 信封 / 线上编码格式（D1/D3） | 明确 |
| `unsupported` | 能力不支持：合法套件但本 SDK 未实现（如 TS/PHP 首版 SM，§1.2） | 明确 |
| `integrity` | 完整性校验：digest 不匹配 | 明确 |
| `consistency` | 一致性校验：dek alg 与套件族不符（I3） | 明确 |
| `signature` | 验签失败 | **模糊**：固定文案「签名验证失败」 |
| `decrypt` | 解密失败（DEK 解包 / GCM tag 两路径同文案，防 oracle 区分） | **模糊**：固定文案「解密失败」 |

- 入向校验（`verifyResponse` / `verifyCallback`）不抛 WopError，吞并为
  `VerifyResult{ok, reason}`（I7）；该路径 category 不可观测（D6 禁伪断言的依据）。
- 错误类目跨域对照（本表七值 ↔ crypto-spec §10.2 网关九类 ↔ interop canonical 五类 ↔ playbook 伪码）见 crypto-strategy-spec §10.3。

## 3. 各语言实现约束

| 语言 | 仓库名 | 密码依赖（唯一指定路径，E5） | 测试/覆盖率工具 |
|------|--------|------------------------------|------------------|
| Java | wop-java-sdk | JCA + BouncyCastle（SM 全覆盖） | JUnit5 + JaCoCo（line+branch） |
| Go | wop-go-sdk | crypto/rsa、crypto/cipher + emmansun/gmsm | go test -covermode=atomic + 强制分支清单 |
| TypeScript | wop-typescript-sdk | WebCrypto（Node ≥18 / 浏览器）+ 纯 TS SM2/SM3/SM4-GCM | vitest + coverage-v8（branch） |
| Python | wop-python-sdk | cryptography（RSA/AES）+ gmssl（SM） | pytest + coverage.py（branch） |
| PHP | wop-php-sdk | phpseclib≥3（RSA/OAEP）+ 纯 PHP SM2/SM3/SM4-GCM | PHPUnit + xdebug `--path-coverage`（branch，唯一驱动） |
| .NET | wop-dotnet-sdk | BouncyCastle.Net（全量，含 SM） | xUnit + coverlet（branch） |

- TS/PHP 的纯实现 SM 系算法：以黄金向量为唯一正确性锚（gateway spec D11：官方 SDK 即 SM 生态答案）
- Go 分支覆盖：语句覆盖 ≥98% + 显式分支矩阵测试（Go 原生不产分支计数，spec 验收按语句+负向量清单）
- PHP 分支覆盖（wop-php-sdk 实证钉死，2026-08-29）：pcov 无分支数据、phpdbg 驱动已被 PHPUnit 10+ 移除，均为死路——行+分支双门禁唯一驱动是 xdebug path coverage（本地 `XDEBUG_MODE=coverage php -d memory_limit=2G vendor/bin/phpunit --path-coverage …`）；CI 用 shivammathur/setup-php 的 `coverage: xdebug` 输入安装，禁止 `pecl install xdebug || true` 吞错（runner php_dir 不可写必失败，CI run 33196709945 教训）；分支门禁解析 `--coverage-php` 快照（XML 报告只有行数据）；PHP ≥8.5 下命名空间内裸全局函数调用会产生 frameless-call 双路径、Xdebug 将 NS 慢路径块记为未覆盖分支，src 全局函数调用一律 `\` 前缀

## 4. 仓库与工程约定

- 组织 `wop-platform`，仓库 `wop-<lang>-sdk`，主分支 `main`，MIT License，版本遵循语义化版本（具体版本以各仓 release 为准）
- 目录：`src/`（或语言习惯）、`tests/`、`vectors/crypto-vectors.json`（fixture 副本，禁止手改；公开真源：[wop-specs · crypto/crypto-vectors.json](https://github.com/wop-platform/wop-specs/blob/main/crypto/crypto-vectors.json)）；或采用钉版拉取——不落副本，构建期按 wop-specs commit SHA 拉取并以钉死的 sha256 校验（2026-09-14 裁决，首个采用仓 wop-java-sdk）
- `README.md`（**中文默认**）+ `README.en.md`（英文），内容含：快速开始、密钥准备、L0/L2 示例、向量自测、错误处理与模糊化说明
- CI（GitHub Actions）：测试 + 覆盖率门禁（≥98%）+ 向量合规必须全绿
- 提交规范沿用 conventional commits（中文 body 允许）

## 5. 验收标准（每仓通用，CI 强制）

| # | 验收项 | 判定 |
|---|--------|------|
| A1 | 黄金向量正向量 | 每条字节级一致（签名/密文/摘要/DEK 组装） |
| A2 | 黄金向量负向量 | tamper/跨族/错长度/带 `=` base64 全部拒绝 |
| A3 | 行覆盖率 | ≥98%（变更/全部源码，以各语言工具为准） |
| A4 | 分支覆盖率 | ≥98%（Go 按 §3 约定替代口径） |
| A5 | 双语 README | 中文默认 + 英文，含四段必备（快速开始/密钥/L0L2/向量自测） |
| A6 | 协议语义 | D2 无 body 缺席、I1 digest 入签、I7 错误模糊、F6 校验顺序 |
| A7 | 构建 | 语言标准构建零警告级错误，CI 绿 |
| A8 | 请求标识透传 | 附录 I 全项：恒不入签（带/不带 `x-wop-request-id` 签名字节同值）、缺省 UUID（去连字符 32 hex）、控制字符拒（trim 前原值扫描）与超长拒（trim 后 UTF-8 字节 > 128，构造即拒 `configuration`）、出向日志含最终头值 |
| A9 | 子商户身份头 | 附录 J 全项：带 `subMchId` 时 `x-wop-sub-mch-id` 入 signedHeaders 且签名可验证；不设置（或空白）时出向头集合与 `x-wop-sign` 与旧版逐字节一致（AC-20）；控制字符/非 ASCII/内部空白/超长（trim 后 > 128）构造即拒 `configuration` |
| A10 | 请求体输入契约 | 附录 O（O1–O5）全项：三态归一正确（none 时 digest 头缺席；字符串不引号包裹；value 经本语言标准 JSON 编码）；既有字节与字符串调用方线上字节与签名不变；value 的 digest 与 L2 覆盖编码后字节；编码失败在签名与网络 IO 之前抛该语言配置类错误（§2.2 `configuration`）；L2 与 none 组合构造即拒 `configuration` |
| A11 | 请求体编码保真 | 附录 O6 全项与验收向量 V1–V14：十进制输出原 digits 无指数；二进制浮点保持最短往返表示；日期时间与纯日期按 O6.4 输出；`NaN`/`±Inf` 与无法编码的类型在签名与网络 IO 之前抛 `configuration`；value 内的 `null`、空对象、空数组保持原样（顶层 `null` body 按 O1 归类 none）；各语言覆盖类型按 O6.7 |
| A12 | API 环境与版本 | 按附录 R3 覆盖三种环境、指定版本、缺省兼容、互斥与非法值校验，验证所选头在线上发送且不参与签名 |

## 6. 决策记录

Q1/Q7 用户裁决，Q2–Q6 默认通过（ratify 无逐条分歧记录，以草案默认立场整体通过），详见文件头。spec 冻结为 v1.0-ratified。

## 附录 D：跨语言实现勘误与补充纪律（2026-08-29 增补，v1.0-ratified 后勘误）

> 背景：wop-dotnet-sdk 交付审查发现 base64url 非规范尾随位在 .NET/JDK/CPython/PHP 标准库中均为宽容实现，
> 已升格为 spec 层测试向量（crypto-vectors.json formatRules 8→12，gateway commit 18836a2），
> 并完成六仓横审与修复。本附录条款与正文同级生效。

### D1. base64url 尾随位严格性（F6/F7 细化）

- 未填充 base64url 的**非规范尾随位必须拒绝**（语义锚：Go `base64.RawURLEncoding.Strict()`，RFC 4648 §3.5）：
  - `len % 4 == 2`（1 字节数据）：末字符 index 低 **4** 位须为零；
  - `len % 4 == 3`（2 字节数据）：末字符 index 低 **2** 位须为零；
  - `len % 4 == 1` 一律拒绝。
- 字符 index：A-Z=0-25、a-z=26-51、0-9=52-61、`-`=62、`_`=63。
- 黄金向量：`aE`/`TWF` → reject；`AA` → accept（0x00）；`TWE` → accept（`"Ma"`）。
- 实现注意：.NET `Convert.FromBase64String`、JDK `Base64.getUrlDecoder()`、CPython `base64.urlsafe_b64decode`、
  PHP `base64_decode($s, true)` 均不校验尾随位，**必须在解码前显式校验**。

### D2. 向量 fixture 同步机制（A1/A2 执行细则）

- 各仓 fixture 是真源（本仓 `crypto/crypto-vectors.json`，wop-specs）的**字节副本**；CI 必须含"真源 vs 本地副本
  字节比对"步骤，**不一致即 fail**（禁止降级为 warning）。钉版拉取仓不持有副本，不适用字节比对——等价且更强的
  防线是每次构建对拉取内容做 sha256 校验（fail-closed），钉值升级走真源 PR 先行流程。
- formatRules 消费**三件套**（缺一即视为未消费）：
  1. 循环全量消费（禁止按 id 点名）；
  2. 未知 id 哨兵（出现未预期条目即失败）；
  3. 条数哨兵（`assertEquals(<真源当前条数>)`，真源条数变更时各仓哨兵必须同步更新）。
- accept 向量必须有正向断言（解码字节级），禁止只测 reject 路径。

### D3. 信封 JSON 解析（F5/L2 细化）

- `{"encrypted":...}` 提取必须容忍未知字段，且解析器必须**字符串感知**（字符串内容中的
  `}` `]` `,` 不得参与深度/边界判定）。
- 手写扫描器必须支持 RFC 8259 完整转义集（含 `\uXXXX`；键名转义与其解码字符语义等价）；
  推荐直接使用语言标准 JSON 解析器。

### D4. 传输层限额（D5 执行细则）

- 响应体上限 11MB（`11 << 20` 字节）级，必须在**读取过程中生效**（流式累计、超限即断流），
  禁止整体缓冲后才检查、禁止依赖运行时默认整体缓冲架空自定义限额。

### D5. 测试构造纪律

- 入向校验测试的"平台响应"构造**不得复用被测 SDK 的出向代码**（防镜像偏差：
  出向/入向共用同一实现时，协议理解错误双向对称而测试全绿——见 wop-php-sdk L2 裸密文事故）。

### D6. 错误断言纪律（A6/I7 执行细则，2026-08-29 wop-typescript-sdk 变异闭环实证后增补）

> 实证背景：SDK 测试四维 100% 且 146 测试全绿时，自研变异运行（263 变异体、12 类算子）
> 首轮击杀率仅 76.01%——最大漏洞是错误文案断言依赖框架子串语义（如 vitest/Jest 的
> `toThrowError(string)` 为 **contains** 匹配），对「错误消息回归」与字符串追加类变异体
> 双重失明；补全等断言后击杀率升至 95.06%。覆盖率门禁测不到这一层。

- **协议类错误**（parse / unsupported / integrity / consistency，即 I7 语义明确类）：
  测试必须断言错误消息**全等**（`expect(e.message).toBe(exact)` 或等价机制），
  禁止以框架 `toThrowError(string)` / `toContain` / 无 `$` 锚正则作为唯一文案断言
  ——子串语义对文案尾部漂移天然放行。
- **密钥参与类错误**（signature / decrypt，I7 模糊类）：只断言**固定模糊文案本身**
  （如「签名验证失败」「解密失败」），且断言不匹配实现细节（padding/tag/密钥不符等）；
  两条失败路径（DEK 解包失败与 GCM tag 失败）必须同文案，防 oracle 区分。
- **category 断言**：错误对象可到达的路径（构造器/出向 API 的同步 throw、async reject）
  必须显式断言 `category` 全等（闭集与映射见 §2.2，不得自造取值）；入向校验把 WopError
  吞并为 `VerifyResult{ok, reason}` 的路径上 category 不可观测，禁止为其编写伪断言
  （应归类为等价变异体，见下条）。
- **变异测试幸存体处置**：每轮变异运行的幸存体必须**逐个归档**——附等价性证明
  （黑盒不可区分的构造性论证）或测试缺口修复，禁止只报击杀率数字；
  环境等价（仅特定运行时可区分）须注明触发环境（范例：wop-typescript-sdk
  `tests/mutation/EQUIVALENT-MUTANTS.md`，13 个幸存体全部举证）。
- 等价变异体中的**死代码信号**（如套件缓存表预注册使支持表对应项黑盒不可达）应回溯
  main 侧简化建议，经 PR 处理；测试侧不得以「测不可达代码」的方式制造假覆盖。

### D7. 变异测试门禁档位（2026-08-31 wop-dotnet-sdk 变异闭环实证后增补，已经 PR #6 评审合入）

> 实证背景：wop-dotnet-sdk 四维覆盖率 100% 后，Stryker.NET 4.16（Advanced 级、1194
> 变异体、24 类算子）首轮击杀率仅 83.17%——行/分支 100% 覆盖对「错误文案漂移、解码
> 索引边界、随机流合同、时间窗上界」类回归完全失明；四轮补测后 96.5%（存活 29 个
> 逐个论证等价）。与 wop-typescript-sdk 自研变异闭环（D6 实证）互为佐证：
> 覆盖率门禁之上的变异档位是必要的第二层防线。

- **门禁档位**：击杀率（killed+timeout / 有效且非等价变异体）**≥ 90%**；编译无效/构建错误、
  无覆盖及其他未执行变异体**不计入分母**（须单独统计并归档，见「分母披露」），与 A3/A4
  覆盖率门禁（≥98%）并列；作为定期/发布前档位运行（变异全量跑进每 PR 的成本由各仓自评），
  结果归档进仓内 `StrykerOutput` 等价物或 `tests/mutation/` 目录。
- **算子多样性**：受测变异体须覆盖 ≥10 类算子，且至少含条件边界、数学、返回值/语句、
  常量（字符串/布尔）四族——单一算子族的高击杀率不构成通过依据。
- **等价清单评审**：从分母剔除等价变异体须满足 D6 幸存体处置条款（逐个举证），
  且排除配置（行级/字符跨度级）与举证文档一并入 PR 评审——排除项是审查重点，
  禁止「先排除后论证」。
- **分母披露**：门禁报告必须同时给出四个计数——生成总数、无效数（编译/构建错误）、
  等价排除数、计分数（= 生成总数 − 无效 − 等价排除）——以及原始得分
  （killed+timeout / 生成总数）与排除后得分（killed+timeout / 计分数）；仅排除后得分
  经 PR 评审（等价清单获批）后方可作为门禁依据。未披露排除规模的得分跨仓不可比，
  禁止以扩充等价清单换取达标。
- **工具口径注记**（Stryker.NET）：行级细粒度过滤语法 `File.cs{start..end}` 的
  start/end 为**字符索引**而非行号（官方文档明确），直接写行号会静默错位；
  须由脚本从行号清单换算（范例：wop-dotnet-sdk `scripts/gen-stryker-excludes.py`）。

## 附录 E：跨语言质量任务统一契约（2026-08-29 增补）

> 背景：六仓质量闭环（覆盖率 100% + 变异 + Gherkin）执行中沉淀的两条契约，供未来跨语言
> 质量任务/子代理分派时统一遵守。本附录条款与正文同级生效。

### E1. Go 覆盖率口径（禁止语句覆盖误报分支覆盖）

- `go test -cover` 仅报告**语句覆盖率**，无分支维度。**任何以"分支覆盖"名义验收 Go 的任务，
  必须使用 gcov（`-b` 分支信息）或等价分支计数工具**；工具不可用时，按 §3 约定采用
  "语句覆盖 ≥98% + 显式分支矩阵测试（负向量清单，`spec:<ID>` 注释索引）"替代口径。
- 报告中必须**显式标注口径**（"语句覆盖 X%"或"分支覆盖 X%（gcov）"），禁止裸报"覆盖 X%"
  使读者误判为分支覆盖。
- 覆盖率未达 100% 时的结构性不可达语句：须逐条论证不可达性（前置条件/类型系统/常量折叠），
  论证写入 docs/ 并附证据，不得以"未覆盖"草草带过。

### E2. 变异测试工具兜底（工具起不来 → 脚本化变异）

- 各语言变异工具（Java: PIT / Go: gremlins / Python: mutmut / TS: StrykerJS / PHP: infection /
  .NET: Stryker.NET）**大概率未预装**。分派前约定：
  1. 优先尝试官方工具（安装失败/环境不兼容即记录并降级，**不得卡在装工具上**）；
  2. 工具不可用时采用**脚本化变异**：对源码施加等价变异算子（条件边界/取反、数学运算、
     返回值、常量、逻辑、空返回等，≥10 类），逐个变异→编译→跑测试→击杀判定；
  3. 击杀率目标 **≥90%**；存活变异体须逐条判定：真实测试缺口（补测试）或行为等价
     （黑盒等价证明，记录到 docs/mutation-report.md）。
- 变异脚本自身须：变异后源码**恢复原样**（内存/文件还原 + 校验）、基线测试先绿、
  超时/崩溃算击杀（行为破坏亦是被捕获的缺陷）。

### E3. Gherkin 场景锚定规格面

- 各语言 Gherkin 框架（godog / pytest-bdd / cucumber-js / behat / SpecFlow）场景 ≥10，
  覆盖 F1-F9 + 概念 API（§2）使用场景；"平台响应"构造遵守 D5（不复用被测出向代码）。

---

## 附录 G：canonicalRequest 拼装规则（F2 执行细则，2026-09-01 增补）

> 背景：crypto-strategy-spec §1.3 将 canonicalRequest 拼装排除在密码学策略范围外、由本 spec 承接（F2），
> 此前仅有 F2 一行摘要，字节级规则真身散落于参考实现（wop-go-sdk `canonical.go`/`encoding.go`）与
> interop/v1 冻结样本——「SDK 承接」为空声明。本附录以参考实现 main（`79a20e6`）与 interop/v1 字节级
> 合同为事实源钉死规则（描述性立法，零行为变更）。编号避让：字母 F 已被 §1.3 功能面 F1–F9 占用，
> 本附录跳用 G（README 条款编号索引同步登记）。

### G1. 五段结构（恒 5 段 4 个 `\n`，空段的分隔空行不可省略）

```
canonicalRequest := authString "\n" httpRequestMethod "\n" canonicalURI
                  "\n" canonicalQueryString "\n" canonicalHeaders
```

- **authString** := `"v1/" + expiredSeconds`（签名协议版本常量 `v1` 斜杠连接 x-wop-sign 声明的
  有效期秒数，十进制无填充）；
- **httpRequestMethod**：先去首尾空白，再统一 ASCII 大写（`"post"` → `"POST"`）；
- **canonicalURI**：调用方（商户 / HTTP 适配层）传入的原始路径**原样使用**，SDK 不做再编码；
- **canonicalQueryString**：**恒空串**——网关签名面仅 POST（网关 SignFilter 钉死），SDK 对齐；
  GET 等带 query 场景留待协议 v2 立法；
- 空段实例：无已签名头时 canonicalHeaders 为空串，canonicalRequest 尾部仍保留第 4 个 `\n`
  （如 `"v1/1800\nGET\n/p\n\n"`）。

### G2. canonicalHeaders（signedHeaders 规范化）

参与签名的 header 集合 = §2.1 表中本次请求实际满足发送条件的全部签名头（I1「digest 必入签」为其子集不变式）。
逐头变换：

- **名称**：ASCII lowercase → TrimAll → URLEncode；**值**：TrimAll → URLEncode；
- **TrimAll**：去首尾空白，且连续空白折叠为单个空格；空白类 = 空格、`\t`、`\n`、`\x0B`、`\f`、`\r`
  （对齐 Java `Character.isWhitespace` 常见子集）；
- **URLEncode**（java.net.URLEncoder(UTF-8) 语义 + RFC 3986 钉子）：保留 `[A-Za-z0-9.-*_]`，
  其余字符按 UTF-8 字节逐一 `%XX`（十六进制**大写**）；空格 → `%20`（非表单 `+`）；`+` → `%2B`；
- **行格式** `name:value`（冒号后无空格；名称/值中出现的冒号已被 URLEncode 转义为 `%3A`，
  与分隔符无歧义）；
- **排序**：按规范化后名称 ASCII 升序；行间 `\n` 连接，**尾行不加 `\n`**；
- **大小写折叠**：名称仅大小写不同的多个 header 合并为单行、值取其一——取值选择**不定义**
  （协议未定义行为）；调用方应保证 signedHeaders 名称经 lowercase 后唯一；
- **空集合** → 空串（G1 尾部空行规则仍适用）。

### G3. 一致性锚与漂移拦截

- **字节级合同**：interop/v1 样本集（条数以 `interop-cases.json` 的 `_meta.caseCount` 为真源，清单以该文件的 `cases` 数组为真源；build 方向按 `input` 复现 canonical 与签名；verify 方向
  消费冻结平台签名），各仓 CI 消费同一字节副本（禁手改、真源在 wop-specs）；
- **真源优先级**：本附录（wop-specs）> 参考实现 > 样本隐含行为；实现与本附录分歧时以本仓为准
  （治理第 1 条），漂移由 interop CI 拦截；
- 新语言接入按本附录实现拼装，禁止以「参考实现即规则」替代条文（自指等价教训见 D6/D7）。

---

## 附录 H：HTTP 适配器勘误与共存增补（2026-09-11，v1.0-ratified 后增补）

> 背景：wop-sdk-config-spec（各语言 SDK 配置与客户端规范，同仓 `docs/specs/wop-sdk-config-spec.md`）评审提出三项上游对齐事项（U1–U3），经修订 PR 裁决落地。三项均为描述性勘误、能力扩张与范围声明，零协议行为变更。本附录条款与正文同级生效；§1.1 适配器表与 §2 概念 API 注已同步修正。

### U1. jdkhttp 适配器实现描述勘误

- §1.1 原文「wop-sdk-jdkhttp（java.net.http，零依赖）」与实现不符：wop-java-sdk 根 pom `maven.compiler.release=8`，`java.net.http`（JDK 11+ API）在该基线不可用；实际实现 `JdkHttpTransport` 基于 `HttpURLConnection`（JDK 8 内置）。零依赖结论不变，表内描述已就地修正。

### U2. unirest 适配器入表（能力扩张）

- Java 适配器家族增加第四模块 `wop-sdk-unirest`（Kong Unirest 4.x，provided 作用域；协议核心零第三方运行时依赖的承诺不变）。Unirest 4.x 要求 Java 11+ 运行时，由引入该模块的商户自行承担；§1.1 Java 行已同步入表。

### U3. 一站式入口与分步 API 共存声明

- 分步 API（`buildRequest` / `verifyResponse` / `verifyCallback` + RequestDraft 直消费）是协议核心的公开承诺面；一站式 `execute` 类入口为其上的组合便利层，不取代、不绕过、不另行定义协议语义（正文 §2 注已同步）。
- 各语言一站式入口的配置加载、传输装配与生命周期细则由 [wop-sdk-config-spec](./wop-sdk-config-spec.md) 承接（§10 概览 + 附录 A–F 各语言绑定）；其裁决不修改本规格正文语义。

---

## 附录 I：可选透传头 x-wop-request-id（商户请求标识，2026-09-23 增补）

> 背景：网关 AccessLogFilter 已在消费 `x-wop-request-id` 做访问日志关联，但三端（网关/SDK/商户文档）实现先于规范（wop-java-sdk PR #42 评审裁决）。本附录将透传头纳入统一规格：可选、恒不入签、缺省自生成、出向日志必打，六仓同等生效。本附录条款与正文同级生效；§1.3 功能面（F10）与 §5 验收（A8）已同步。零协议行为变更：验签/解密/信封语义均不依赖该头。

### I1. 头语义与签名义务（不变更 §2.1 冻结清单）

- `x-wop-request-id` 为**出向请求标识透传头**：商户按请求级选项（概念名 `requestId`，各语言惯用映射承接）提供，SDK 将其 trim 后值写入 `RequestDraft.headers`。
- **恒不入 signedHeaders**：网关按 §2.1 冻结清单 + 附录 G 重算 canonical 验签，签名集合多一头即签名不匹配；实现必须在签名计算完成**之后**写入该头（工序性防误入签），禁止以任何配置项扩容签名白名单。验收锚：带/不带透传头的 `x-wop-sign` 字节同值（A8）。
- 网关侧仅作日志关联消费（AccessLog），协议行为零依赖：头缺席/重复不构成协议错误，入向（响应/回调校验）不存在对应头。

### I2. 值校验（构造即拒，`configuration` 类）

- 商户传入值先按**原值**（trim 前）逐字符扫描控制字符（`c < 0x20 || c == 0x7f`，含 CR/LF/NUL/DEL），命中即拒（`configuration`，§2.2，I7 文案明确）——防头注入（CR/LF 头走私/响应分割）；扫描必须在 trim 之前，首尾控制字符同拦（trim 会静默剥离它们而脏值仍落头）。
- **trim**（I1/I3 同义语）＝去除首尾空白字符，空白类与附录 G2 TrimAll 同集（空格、`\t`、`\n`、`\x0B`、`\f`、`\r`，以可见转义序列书写）；控制字符已在上一步原值扫描中全部拒绝，故 trim 不会静默剥离空白类以外的 `≤0x20` 字符。trim 后为空 → 视为未设置，走缺省生成（I3）。
- trim 后 **UTF-8 编码字节长度** > 128 → 拒（计量单位为线上字节数——Nginx/ingress `large_client_header_buffers` 按 UTF-8 字节缓冲；ASCII 标识场景等价于 128 字符。以 UTF-16 code unit 计长的语言〔如 Java `String.length`〕须显式按 UTF-8 编码后计量，见 I4）。防超长头被缓冲策略拒绝表现为莫名 400/断连。
- **值语义约束（CWE-532）**：`requestId` 必须为不含个人数据的**不透明关联标识**（opaque correlation id，如 UUID/trace-id）；商户不得在值中携带邮箱、账号、手机号、证件号等个人信息——该值按 I3 全量出向日志打印并被网关访问日志留存，携带个人信息即构成日志泄露面。SDK 不做 PII 语义识别（不越权解释商户标识），该义务由本条款与商户接入评审约束。
- 校验时机为请求级选项构造/装配时（fail-fast），不得延迟到网络发送前。

### I3. 缺省自生成与日志义务

- 商户未设置（或 trim 后为空）→ SDK **每次构造请求时**生成缺省值：UUID 去连字符（小写 32 位 hex，v4 语义），即线上头字节值；最终头**恒存在**（商户值或缺省值二选一）。
- 缺省生成属 CSPRNG 派生（与 nonce/IV 同源语义，F9）：§2 确定性要求的豁免项由「IV/nonce」扩为「IV/nonce/缺省 requestId」；生成器必须可注入/可替换（测试确定性锚，与 clock/nonce 注入同级）。商户显式传值时以 I2 的 **trim 后值**上行（与 I1「trim 后值写入」同口径），除 trim 外禁止任何改写（大小写、编码、截断均禁止）。
- **日志义务**：SDK 在出向请求构造点以 INFO 级（或各语言惯用对应级）打印最终 `x-wop-request-id` 值，用于商户侧与网关 AccessLog 关联排查。该值为非敏感标识，**豁免凭证脱敏纪律**（对照 Java K16 仅约束密钥材料）——禁止打码、禁止吞并该日志行；日志缺字段视为实现缺陷（A8 可测）。

### I4. 跨语言落地义务（六仓同等）

- Java / Go / TypeScript / Python / PHP / .NET 六仓全部实现本附录；分步 `buildRequest` 与一站式 `execute` 两层入口同等生效（一站式经 `buildRequest` 组装，不另行注入、不双写）。
- 请求级选项由各语言惯用 API 承接（多语言绑定见 [wop-sdk-config-spec](./wop-sdk-config-spec.md) §2/§6；Java 已落地：`WopRequestOptions.requestId`，wop-java-sdk 分支 `feature_20260922_fix`）；先行实现的仓以本附录为准回溯对齐，**缺省生成（I3）、日志义务与长度单位（I2，UTF-8 字节计）为对齐重点**——仅透传商户值而不自生成、不打日志、以字符计长的实现均视为未完成。
- 传输适配层零改动：透传头是 `RequestDraft.headers` 的普通成员，随现有传输路径上行；§1.1 适配器家族（含 U2 unirest）自动继承。

## 附录 J：子商户身份头 x-wop-sub-mch-id（ISV 一期 D-13，2026-10-28 增补）

> 背景：ISV 模式下网关按 `x-wop-sub-mch-id` 识别子商户身份，并要求该头**条件强制入签**（网关侧真源：gtsp-wop-service 仓 `docs/specs/isv-mode/requirements-v2.md` FR-7 / D2）。六语言 SDK 已完成「请求级 `subMchId` → 签名前写入头 → signedHeaders 自动包含」（wop-java-sdk `984d307`、wop-go-sdk `cffc399`、wop-typescript-sdk `a68dfc9`、wop-python-sdk `0b8b807`、wop-php-sdk `0d931d2`、wop-dotnet-sdk `b9d7aad`，2026-10-27）。本附录把该能力纳入统一规格；§1.3 功能面（F11）与 §5 验收（A9）已同步，§2.1 表按条件项扩容。零协议行为变更：未设置 `subMchId` 时出向字节与旧版完全一致。
>
> **2026-11-19 口径对齐**（网关 2026-11-11 变更 ⑳）：`app_type=10` 携带该头按未携带忽略；仅 `app_type=20` 适用入签与 1102/1104/1106 判定；`app_type` 缺失/未知且携带 → `OP_GW_1101`；LEGACY 链携带 → `OP_GW_1101`。J1/J4 已按此修订。

### J1. 头语义与签名义务（§2.1 条件扩容）

- `x-wop-sub-mch-id` 是**子商户身份头**：值为子商户 IAM 平台企业 id（`plf_co_id`），由商户按请求级选项（概念名 `subMchId`）提供；SDK 在**签名计算之前**写入 `RequestDraft.headers`，由 signedHeaders 组装自动纳入签名（禁止签名后再补头）。
- **仅 ISV 应用（`app_type=20`）出现即必签**：携带该头却未入 signedHeaders 的请求被网关拒绝（`OP_GW_1017`）；普通应用（`app_type=10`）携带该头按未携带忽略（不要求入签、不返回 1017/1101）。
- **缺席零回归（AC-20）**：未设置、或 trim 后为空 → 头缺席（= 应用自身身份调用），头集合与 `x-wop-sign` 字节与旧版逐字节一致；禁止为空值补占位、禁止自生成默认值——与附录 I/I3 的「缺省恒生成」相反。
- 该头**不是透传头**：附录 I 的 `x-wop-request-id` 恒不入签；本头恒入签。两者不可互相类推。

### J2. 值校验（构造即拒，`configuration` 类）

- trim 前按**原值**逐字符扫描：仅允许可打印 ASCII `0x20..0x7E`；控制字符（含 CR/LF/NUL/DEL）与非 ASCII 一律拒（防头注入与签名/身份歧义）。
- **trim** 语义与空白集同附录 I/I2；trim 后为空 → 视为未设置（J1 缺席口径）；trim 后含内部空格 → 拒（网关 canonical trimall 折叠与身份查询不一致）；trim 后长度 > 128 → 拒（值已限定 ASCII，字符数 = 字节数）。
- 校验时机为请求级选项构造/装配时（fail-fast），违规抛 `configuration` 类 WopError（§2.2，I7 文案明确）。

### J3. 跨语言落地义务（六仓同等）

- 六仓全部实现本附录；分步 `buildRequest` 与一站式 `execute` 两层入口同等生效（一站式经 `buildRequest` 组装，不另行注入、不双写）。
- 请求级选项由各语言惯用 API 承接（配置层登记见 [wop-sdk-config-spec](./wop-sdk-config-spec.md) §6.1；已落地形状：Java `WopRequestOptions.builder().subMchId(..)`、Go `WithSubMchID`、TypeScript `RequestOptions.subMchId`，Python/.NET/PHP 同名参数或属性）。
- 入向（`verifyResponse` / `verifyCallback`）不消费该头；「请求只带出向选项」不得被误判为入向凭证覆盖（实现细节可用独立标志区分，但不得把该头纳入响应验签白名单）。

### J4. 网关侧契约（引用，不在本仓维护）

- 仅 `app_type=20`：声明却未携带 / 携带却未入签 → `OP_GW_1017`；值被篡改 → 签名不匹配 `OP_GW_1022`。
- `app_type=10` 携带该头：按未携带忽略（不返回 1101/1017，不查询子商户）。
- `app_type` 缺失/未知且携带该头 → `OP_GW_1101`。
- LEGACY 固定密钥链携带该头 → `OP_GW_1101`。
- `app_type=20` 继续判定：未归属 → `OP_GW_1102`；已停用 → `OP_GW_1104`；未授权 API → `OP_GW_1106`。

---

## 附录 O：请求体输入契约（body 三态 none/raw/value，2026-12-15 增补）

> 背景：六语言 SDK 的请求体入参目前只收原始字节或字符串；商户直传 DTO/Map/record 时须自行序列化再取字节。本附录把「body 可传对象」确立为统一契约：SDK 在本地归一为 wire 字节，之后进入既有签名/摘要/加密链路。§1.3 功能面（F12、F13）与 §5 验收（A10、A11）已同步；零协议行为变更——canonicalRequest、digest、签名与 L2 信封语义均不变。

### O1. 三类输入与本地归一（F12 执行细则）

请求 body 参数接受三类输入。SDK 在本地归一为 wire 字节，然后进入既有签名/摘要/加密链路：

- **none（无 body）**：`null` / `nil` / `None` / `undefined` / 省略；空字节与空字符串 `""` 也按无 body 处理（与现状一致：`x-wop-content-digest` 头缺席，D2）。
- **raw（原文）**：字节数组与字符串直接作为 wire body。字符串按 UTF-8 原文发送，绝不做 JSON 引号包裹（不得改变现有调用方的线上字节）。
- **value（DTO/对象）**：其余对象（DTO、Map/dict、List/数组、record 等）用本语言的标准 JSON 编码器序列化为 UTF-8 JSON，序列化结果作为 wire body。digest 覆盖编码后的字节；L2 加密的是编码后的字节。之后与 raw 走完全相同的链路。各语言只接受本语言惯用对象集合（以 O4 为准），不在其列的输入类型按 O2 以本地错误拒绝。

### O2. 编码失败是本地错误

编码失败（循环引用、不可序列化类型等）是本地错误：在签名与任何网络 IO 之前，用该 SDK 既有的本地配置/参数错误类型抛出；错误消息点名失败原因。

### O3. 兼容边界

- 不承诺跨语言 JSON 字节一致（字段顺序、浮点格式、Unicode 转义因编码器而异）；不新增跨语言黄金向量。
- 响应方向（`verifyResponse` / `verifyCallback`）签名与行为不变，仍只接收原始字节/字符串。
- 既有字节与字符串调用方的线上字节、头、签名结果保持不变。

### O4. 各语言交付形态

- **Java**：`wop-sdk-core` 新增 `BodyEncoder` SPI（ServiceLoader 发现 + `WopClient.Builder` 显式覆盖），`WopClient.execute` / `buildRequest` 增加 `Object` 重载；新增适配器模块 `wop-sdk-jackson`（jackson-databind 为 provided peer 依赖），核心模块保持零第三方运行时依赖。
- **Go**：`BuildRequest` / `Do` / `Execute` 的 body 参数由 `[]byte` 放宽为 `any`，标准库 `encoding/json` 编码。
- **Python**：`_normalize_body` 接受 `bytes` / `str` / dataclass / `dict` / `list` 等，标准库 `json` 紧凑编码。
- **PHP**：`buildRequest` / `execute` 的 body 参数放宽为 `string|array|object|null`，ext-json 编码。
- **TypeScript**：body 参数放宽为 `string | object`，平台 `JSON.stringify` 编码。
- **.NET**：新增 `object?` body 重载，`System.Text.Json` 编码。

### O5. L2 与 none 的组合

- L2 请求必须携带非空 body。body 归一为 none 时（`null` / 省略 / 空字节 / 空串），构造即拒，抛该语言配置类错误（§2.2 `configuration`）。
- 依据：L2 是商户显式要求的加密级别。降级为明文直传会让商户以为自己发了密文而实际发了明文，属于不可观测的静默降级；加密空明文则产生一个语义上不存在的请求体。两种都不可接受。
- O4 各语言交付形态不变；本条是既有实现向契约收敛（PHP 与 Go 各需一处实现变更，另仓处理，本仓只落文字）。

### O6. 编码保真（2026-12-15 增补）

> 对齐依据：平台既有契约——`gtsp-wop-service` 的 `FlexibleLocalDateTimeDeserializer`（契约 v2.23 冻结主形态 `yyyy-MM-dd HH:mm:ss`，空格分隔、秒级、+08:00 墙钟；兼容 `yyyy-MM-dd HH:mm:ss.SSS` 与 ISO-8601 带偏移）与 `DateUtils`（`DASH_DATETIME_MS` = `yyyy-MM-dd HH:mm:ss.SSS`，网关请求时间格式）；`gtsp-wop-gateway` 的 `DownstreamResponseNormalizer`（`USE_BIG_DECIMAL_FOR_FLOATS` + `withExactBigDecimals(true)`，响应侧要求精确十进制）。§1.3 功能面（F13）与 §5 验收（A11）已同步。

O6 覆盖的类型在 O4 的标准 JSON 编码器之上按本节输出；其余类型保持 O4 的标准编码器行为。

#### O6.1 十进制类型

十进制类型输出原 digits，不带指数，作为 JSON number（不引号包裹）：Java `BigDecimal`、Go `json.Number`、Python `Decimal`、.NET `decimal`；PHP 与 TypeScript 无十进制类型，字符串保持字符串。

任意精度十进制与整数的展开设上限，超限抛配置类错误（§2.2 `configuration`）：

- Java `BigDecimal`：Jackson 序列化要求结果 scale 在 [-9999, 9999]（Jackson 2.16+：`1E+9999` 可编码，`1E+10000` 报错）。
- Python `Decimal`：指数绝对值不超过 9999；`int` 超过 4300 位在所有 Python 版本都抛配置类错误（不随 3.11+ 的 `sys.set_int_max_str_digits` 默认值变化）。
- Go `json.Number`：指数不超过 6 位数字，且展开后不超过 4096 字符。
- .NET `decimal`、TypeScript、PHP 无此上限问题。

十进制负零：Java 与 .NET 输出 `0.00`，Go 与 Python 输出 `-0.00`；两种都是允许的表示。

#### O6.2 二进制浮点

二进制浮点（`float` / `double`，.NET 含 `Half`）保持语言标准库最短往返表示，SDK 不改写，可以带指数；单精度在字段类型处已失真。各语言表示允许不同（`-0.0`、最小次正规数、最大值、`1e-7` 等按各自标准库输出）。

#### O6.3 非有限值

`NaN`、`+Inf`、`-Inf`（含嵌套字段与数组元素）在构造期抛配置类错误（§2.2 `configuration`），发生在签名与网络 IO 之前。规则不限于 `float` / `double` 原始类型：任意 `Number` 派生或等价类型（如 Java `Number` 子类、.NET `Half`、Python `Decimal` 非有限值）与字典键位置的非有限值同样抛配置类错误；绝不输出非法 JSON。

#### O6.4 日期时间

日期时间输出 `yyyy-MM-dd HH:mm:ss`（JSON 字符串）。亚秒非零时追加 `.SSS`（毫秒，更细部分截断）。带时区的值换算到 +08:00 墙钟。不带时区的值按 +08:00 墙钟原样输出。纯日期输出 `yyyy-MM-dd`。

年份取 0001–9999；日期时间与纯日期都适用。带时区的值换算到 +08:00 之后年份不在 0001–9999 内，抛配置类错误（§2.2 `configuration`）；输出纯日期的带时区值（如 `java.sql.Date`）换算后同样判定。Python 与 .NET 的日期类型本身限定 0001–9999；Java、Go、PHP、TypeScript 显式判定。

#### O6.5 无法编码的类型

无法编码的类型（含任意嵌套字段与数组元素）在构造期抛配置类错误（§2.2 `configuration`）。禁止静默输出 `null`、`{}` 或变形对象。

「无法编码」指没有忠实的 JSON 表示：`NaN` / `±Inf`、闭包与资源、循环引用、编码器表示不了的类型。value 编码内的 `null`、空对象、空数组是合法的忠实表示，保持原样；顶层 body 为 `null` 时按 O1 归类为 none。

字典键必须能编码为 JSON 字符串：字符串、整数、有限浮点、枚举名、`Guid` 与常见可转文本类型按各语言清单转成字符串；无法编码为键的类型抛配置类错误（§2.2 `configuration`）。键强转后重名输出重复键，由调用方负责（如 Python、.NET）。各语言键规则见 O6.7。

没有任何属性（无实例字段、无公开属性、无属性声明）的对象输出 `{}`，不报错，六语言通用。有实例状态但没有任何可见属性的对象抛配置类错误（§2.2 `configuration`）；该句只约束能在语言层看到实例状态的语言：Java、PHP 报错，Python 更严（非 dataclass 的类实例一律报错）。Go、.NET、TypeScript 保持各自标准编码器的行为，无可序列化成员的对象输出 `{}`。

嵌套超过该语言编码器上限抛配置类错误（§2.2 `configuration`）；各语言上限见 O6.7。

#### O6.6 TypeScript 整数边界

仅 TypeScript：`bigint`（原始值与装箱值，任意嵌套位置，含跨 realm 与 `toJSON` 返回值）抛配置类错误（§2.2 `configuration`）；JS `Number` 精确表示整数的范围为 ±(2^53−1)，该范围外不能精确表示的整数在进入 SDK 前已失真。

#### O6.7 各语言覆盖类型与逃生口

各语言边界按「覆盖类型 → 输出」「报错」「逃生口/有损」列出。报错均为配置类错误（§2.2 `configuration`），发生在签名与网络 IO 之前。「有损」项是该语言编码器的既有行为，记录为语言边界。

- **Java**
  - **覆盖类型 → 输出**：`LocalDateTime` / `Instant` / `OffsetDateTime` / `ZonedDateTime` / `java.util.Date`（含 `java.sql.Timestamp`）与 `Calendar` 按 O6.4 输出日期时间。`LocalDate` 与 `java.sql.Date` 输出纯日期 `yyyy-MM-dd`，其中 `java.sql.Date` 先按带时区的值换算到 +08:00。默认 mapper 忽略 `java.util.Date` 族上的 `@JsonFormat`。`BigDecimal` 按 O6.1 输出，`BigInteger` 输出 JSON number。float / double 按 JDK 最短往返，`-0.0` 保留。Map 键按文本编码，`BigDecimal` 与日期时间类型输出同一文本。其余沿用 Jackson 默认行为：`UUID`、`Locale` 等为字符串，`byte[]` 为 Base64，`JsonNode` 按树输出。
  - **报错**：`java.sql.Time`；`NaN` / `±Inf`（double、float、装箱值、POJO 字段、Map、List、数组元素、根值、`JsonNode` 等非可见嵌套对象内，以及 `DoubleAdder` 等 `Number` 子类与 Map 键的非有限值）；lambda、方法引用、动态代理；实现 `AutoCloseable` / `Closeable` 的 bean；循环引用；`LocalTime` / `Duration` / `Period` / `Year` / `YearMonth` / `MonthDay` / `ZoneId` / `ZoneOffset` / `Optional` / `OptionalInt` / `OptionalLong` / `OptionalDouble`（值位置默认即报错，作 Map 键同样报错）；`BigDecimal` 的 scale 超出 ±9999（值位置与 Map 键位置同样报错）；换算到 +08:00 后年份不在 0001–9999；嵌套超过 Jackson 写约束上限（2.16+ `StreamWriteConstraints` 默认 1000）；继承链上存在非 static 非 synthetic 实例字段但没有任何可见属性的对象（如只有 private 字段且无 getter 的类）。
  - **逃生口/有损**：零实例字段的类输出 `{}`，不报错；即使声明了 `@JsonIgnore` 方法、按名 `@JsonIgnoreProperties`（属性不存在）或有 `@JsonIgnore` getter，也输出 `{}`。Jackson 2.16 及以上满足完整契约（写约束默认 1000 层）；2.12–2.15 自引用数组 / List / Map 与超出 JVM 栈深的嵌套抛 `StackOverflowError`（不是配置类错误），没有 1000 层写约束；2.11 及以下不支持。自定义 `ObjectMapper` 完全接管，放行与报错由该 mapper 决定。
- **Go**
  - **覆盖类型 → 输出**：`time.Time` 按 O6.4 输出，作 map 键输出同一文本。`json.Number` 按 O6.1 输出无指数十进制，`1.10` 与 `-0.00` 原样保留，空 `json.Number("")` 按标准库零值语义输出 `0`。float32 / float64 按标准库最短往返（`float32(0.1)` → `0.1`，`-0.0` → `-0`），`uint64` 最大值原样输出数字。`nil` 指针、`nil` map、`nil` slice 输出 `null`，无可序列化成员的对象（如空 struct）输出 `{}`。map 键按 `encoding/json` 语义转成字符串：string、整数、有限浮点类键转成字符串，指针键解引用后转文本（`map[*int]` → `"0"`），`time.Time` 按 O6.4，`time.Duration` 键为整数纳秒文本。
  - **报错**：值位置与 map 键位置的 `NaN` / `±Inf`；`json.Number` 的非法非空字面量（`NaN`、`+1`、`01`、`1.`、`.5`、`1e` 等）、指数数字位数超过 6 位（含前导零，如 `1e0000001`）、展开后超过 4096 字符；`complex128`、`chan`、`func`；循环引用；`time.Time` 换算到 +08:00 后年份不在 0001–9999；时间键格式化后与另一键的 JSON 名称重复（两个不同 `time.Time` 可格式化成同一文本）；JSON 容器层（struct、slice、array、map）超过 1000 层（指针与接口不计层）；`bool` 键、结构体键。
  - **逃生口/有损**：实现 `json.Marshaler` / `TextMarshaler` 的类型不进入 SDK 编码，由类型自身的编码方法接管：`*big.Int` 输出 JSON number，`*big.Float` 输出 JSON 字符串，`time.Duration` 输出整数纳秒。自定义 `MarshalJSON` 与 `json.RawMessage` 的输出必须是合法 JSON，否则抛配置类错误；`TextMarshaler` 的输出是 JSON 字符串；两者输出的文本不经 O6 改写，含其中的时间文本。`encoding/json` 的 struct tag、`omitempty`、匿名字段提升语义原样沿用。未导出且非匿名的 struct 字段不编码。
- **Python**
  - **覆盖类型 → 输出**：顶层只接受 `bytes` / `str` / dataclass / `dict` / `list` / `tuple` / `Decimal` / `datetime` / `date`，其中 `bytes` / `str` 按 O1 原样直发。`None` 输出 `null`，`bool` 输出 JSON 布尔，`int` 输出十进制 digits，有限 float 输出 `repr` 最短往返（可带指数，`-0.0` 保留），`Decimal` 按 O6.1 输出并保留尾零与负号。`datetime` 按 O6.4 输出，`date` 输出 `yyyy-MM-dd`。`dict` 保持插入顺序，键只接受 `str` / `bool` / `None` / `int` / 有限 `float`，依次输出原文本、`true` / `false`、`null`、digits、`repr` 文本。`list` / `tuple`（含 namedtuple）输出数组，顶层 dataclass 输出 `asdict` 后的对象。
  - **报错**：顶层 `int`、`float`、`bool`、普通类实例、`set` 等白名单之外的输入；值位置的非有限 float 与非有限 `Decimal`；dict 键类型不在上述集合内或键为非有限值；不支持的值类型：`bytes`、`set`、`complex`、`time`、`timedelta`、Enum 成员、普通类实例、函数、generator、锁、流，含 `dict` / `list` / `tuple` 内嵌的 dataclass 实例；循环引用；含孤立代理项的 `str`；带时区 `datetime` 换算到 +08:00 后超出 `datetime` 可表示范围；字段不可 deepcopy 或自引用的 dataclass；`int` 超过 4300 位或 `Decimal` 指数绝对值超过 9999（O6.1）；嵌套超过解释器栈上限；非 dataclass 的类实例一律报错，比 O6.5 的通用空对象规则更严。
  - **逃生口/有损**：顶层 `bytes` / `str` 原样直发，不经 O6 规则。不带时区的 `datetime` 由调用方按 +08:00 墙钟负责。float 是最短往返，不是精确十进制。键强转后重名输出重复键（`{1: "a", "1": "b"}` 输出 `{"1":"a","1":"b"}`），由调用方负责。
- **PHP**
  - **覆盖类型 → 输出**：`DateTime` / `DateTimeImmutable` 及其子类按 O6.4 输出。PHP 没有不带时区的日期时间类型，未显式给时区的 `DateTime` 附着 `date.timezone`，按带时区的值换算到 +08:00。零属性对象输出 `{}`：空 `stdClass` 及其子类、空匿名类、没有属性的类、只有未初始化 typed 属性的对象、空 `ArrayObject`、空 `ArrayIterator`、空的 `SplStack` 与 `WeakMap`。`ArrayObject(['a' => 1])` 输出 `{"a":1}`。private 与 public 属性并存时只输出 public。`JsonSerializable` 的返回值同样归一后输出，返回值里的 `DateTimeInterface` 按 O6.4 输出。backed 枚举输出 backing 值。`DateTimeZone`、`DateInterval` 输出 `json_encode` 的专用形态，不归一。
  - **报错**：闭包；有 private 或 protected 属性且没有任何公开属性的对象（公开属性全是未初始化 typed 属性、或只有 private 属性的 `stdClass` 子类同样报错）；没有任何公开属性且持有内容的对象（实现了 `Countable` 且 `count() > 0`，或是 `Generator`）；`JsonSerializable` 返回自身或含自身的结构，或返回值里有无法编码的值；对象环；数组引用环；嵌套超过 512 层（对象属性表、数组与 `JsonSerializable` 各计一层；`JsonSerializable` 返回的容器或标量沿用当前层，不额外计层；加载 xdebug 且 develop 模式开启时，实际上限受 `xdebug.max_nesting_level` 限制，低于 512）；纯枚举、`NAN`、`INF`、`-INF`、资源；value 编码内的非法 UTF-8 字节串；`DateTime` 换算到 +08:00 后年份不在 0001–9999。
  - **逃生口/有损**：数组键受 PHP 语言层限定为 int / string，不属于 SDK 判定。顶层 `string` body 原样直发，不做 UTF-8 校验。`jsonSerialize()` 抛出的异常原样抛出。
- **TypeScript**
  - **覆盖类型 → 输出**：`Date` 与 `Date` 子类（含跨 realm）按 O6.4 输出，与进程时区无关；`toJSON` 不是函数的 `Date` 与 `toJSON` 返回的 `Date` 按内部槽输出；改写 `toJSON` 的 `Date` 以 `toJSON` 为准。null、boolean、string 与有限 number 按 `JSON.stringify` 输出，number 为最短往返（可带指数，`-0` 输出 `0`）。普通对象、class 实例、null 原型对象与自有 `__proto__` 键的对象取自有可枚举字符串键。`toJSON` 按返回值编码，返回 `Date` 时按 O6.4 输出。嵌套位置的 `toJSON` 返回 `undefined` 时，对象属性省略，数组元素输出 `null`。重建容器为 null 原型，`Array.prototype.toJSON` 与 `Object.prototype.toJSON` 每个属性位只调用一次，输出与 `JSON.stringify` 相同。装箱 Number / String / Boolean 拆箱输出。TypedArray 按自有可枚举属性输出，`Buffer` 按其 `toJSON` 返回值输出（`{"type":"Buffer","data":[...]}`）。`undefined` 保持 `JSON.stringify` 既有行为：对象成员省略，数组元素与空洞输出 `null`。无可序列化成员的对象输出 `{}`，空的 `Map`、`Set`、零字节的 `ArrayBuffer` / `SharedArrayBuffer` / `DataView`、已分离的 `ArrayBuffer` 同样输出 `{}`，空数组输出 `[]`。
  - **报错**：`NaN` / `+Infinity` / `-Infinity`（任意位置，含装箱值与 `toJSON` 返回值）；`bigint`（含装箱，O6.6）；函数与 `symbol` 的值出现在任意嵌套位置（对象属性值、数组元素、`toJSON` 返回值、装箱值）。原始值不读 `toJSON`：`Number` / `String` / `Boolean` / `Symbol` / `BigInt` 原型上挂的 `toJSON` 不生效；与 `JSON.stringify` 的唯一差异是原始 `bigint` 仍报错（O6.6）。装箱对象带 `toJSON` 时按 `toJSON` 返回值编码。有内容却会被编成 `{}` 的内置类型：非空 `Map`、非空 `Set`、`WeakMap`、`WeakSet`、`RegExp`、`Error` 及其子类、`DOMException`、`Promise`、装箱 symbol、字节数非零的 `ArrayBuffer` / `SharedArrayBuffer` / `DataView`。带自有可枚举属性、原型链上没有标签且不属于 `Error` / `Promise` 原型后代的对象按自有属性编码（见「逃生口/有损」）；其余对象按内部槽判定，不读实例的公共属性：实例自有的 `size` / `byteLength` 影子与 `Symbol.toStringTag` 影子不改变判定。回退标签只从原型链读，实例与 Proxy 目标自有的 `Symbol.toStringTag` 不参与；只谎报单个 `get` / `has` / `getOwnPropertyDescriptor` / `ownKeys` / `getPrototypeOf` 陷阱的 Proxy 包装 `Map` / `Set` / `ArrayBuffer` 仍报错（多个陷阱一起伪造见「逃生口/有损」）。内部槽读不到而标签为 `Map` / `Set` / `ArrayBuffer` / `SharedArrayBuffer` / `DataView` / `RegExp` / `WeakMap` / `WeakSet` / `Error` / `DOMException` / `Promise` 的对象一律报错，含空容器：Proxy 包装的 `Map` / `Set` / `ArrayBuffer` / `SharedArrayBuffer` / `DataView` / `WeakMap` / `WeakSet` / `DOMException` / `Promise`、只挂上述内置原型的对象（`RegExp.prototype` 本身与只挂 `RegExp.prototype` 的对象输出 `{}`）、原型链上带上述标签的普通对象、已分离缓冲区上的 `DataView`。`Error` 与 `Promise` 原型的后代按原型链逐环判定：某一环的自有 `constructor` 是函数、其 `Function.prototype.toString` 文本等于原生 `Error` / `Promise` 构造器源码文本、`name` 为 `Error` / `Promise` 且 `constructor.prototype` 就是这一环，则按 `Error` / `Promise` 报错；不看 realm，不看 `Symbol.toStringTag`，`prototype` 不指向这一环的伪造 `constructor` 不算；有内部槽的 `Error` 实例与带 `Promise` 标签的实例仍照常报错。原生源码文本在模块加载时取一次，判定在调用时读当时的 `Function.prototype.toString`：加载前把它改写成恒返同一段文本时，`name` 与 `prototype` 两条仍保住对真实 `Error.prototype` / `Promise.prototype` 后代与伪造 `constructor` 的判定，但同名用户类（如 `class Error {}` 的实例）被误判报错，`Date` 实例改写的 `toJSON` 不生效；加载后改写且返回文本与原生源码不同、改写原生构造器的 `name`、或加载前全局 `Error` / `Promise` 被异名 JS 类替换时，无内部槽也无标签的 `Error.prototype` / `Promise.prototype` 后代按自有属性编码；循环引用（对象、数组、经 `toJSON` 构成的环；共享引用不是环）；无效 `Date`（`getTime()` 为 `NaN`）；换算到 +08:00 后年份不在 0001–9999；getter 或 `toJSON` 抛出任意值（含不是 Error 的值），或返回值不可编码；嵌套超过运行时栈上限；顶层 body 的 `toJSON` 返回 `undefined`。
  - **逃生口/有损**：自定义 `toJSON` 接管该对象的编码。symbol 键按 `JSON.stringify` 省略，不报错。不可枚举属性、继承属性、数组非下标属性丢弃。`Number` 精确表示整数的范围为 ±(2^53−1)，该范围外不能精确表示的整数在进入 SDK 前已失真；固定小数位与尾零失真（`1.10` → `1.1`），须以 string 传入。`Date` 只有毫秒精度，没有纯日期类型与不带时区的类型。Proxy 主动谎报时识别不了，属语言边界：`Proxy` 包装的 `RegExp`、`getPrototypeOf` 陷阱隐藏内置原型的 `Proxy` 包装的 `RegExp` 或 `Error`、`get` 与 `getPrototypeOf` 陷阱一起谎报的 `Proxy` 输出 `{}`；`has`、`get`（对 `Symbol.toStringTag`）、`ownKeys` 与 `getOwnPropertyDescriptor` 一起伪造的 `Proxy` 输出伪造的自有属性（如包装 `Map` 输出 `{"leak":"data"}`）；只谎报单个陷阱的 `Proxy` 仍报错。自带 `Symbol.toStringTag` 影子的普通对象不读标签，按普通对象编码。`Date` 实例改写的 `valueOf` / `toISOString` 不生效，时间点取内部槽。没有原生 `Date` 的 realm（如装了 polyfill 的 `vm` 上下文）产出的 Date 对象按其 `toJSON` 输出，不经 O6.4 改写。带自有可枚举属性且原型链上没有标签的内置实例（原型被换成普通原型或 `null`、内置原型上的标签被删、原型被换掉的装箱 `BigInt` / `Symbol`）按普通对象编码，只输出这些属性（如原型换成 `{}` 的 `Map` 另带一个属性；装箱 `BigInt` 此时不报错，是 O6.6 的例外）；不带自有可枚举属性的仍报错。原型被换掉的 `Promise` 输出 `{}`。
- **.NET**
  - **覆盖类型 → 输出**：`DateTime` / `DateTimeOffset` 按 O6.4 输出，`DateOnly` 输出 `yyyy-MM-dd`。`decimal` 输出十进制数字串，无指数，尾零保留，最多 29 位。整数类型、`Int128`、`UInt128`、`BigInteger` 输出 JSON number。double / float / `Half` 按最短往返输出，可带指数，`-0.0` 保留。公开字段与公开属性同样参与编码（`IncludeFields = true`），含匿名类型、`[JsonPropertyName]`、各容器、`KeyValuePair`、`Tuple`、`Nullable<T>`。`JsonDocument`、`JsonElement`、`JsonObject` 原始文本逐字保留。字典键为枚举名、`Guid`、整数时转成字符串。
  - **报错**：非有限 double / float / `Half`（任意位置，含字典键）；`TimeSpan`、`TimeOnly`（net8.0 与 netstandard2.0，后者经反射判定）；委托、`System.Type`、反射对象、`IntPtr` / `UIntPtr`、多维数组；引用环与嵌套超过 64 层（`System.Text.Json` 默认上限），`XElement`、`FileInfo`、`CultureInfo`、`HttpClient`、`Stopwatch`、`Regex` 因此被拒绝；时间换算到 +08:00 后越界；属性 getter 或自定义转换器抛错；字典键为 `Func`、`Type`、`BigInteger` 等不支持的类型；原生异常一律包装成配置类错误。
  - **逃生口/有损**：非公开成员、static 成员、`[JsonIgnore]` 成员丢弃。声明类型多态时运行时类型的额外成员丢弃。枚举输出整数。`Kind=Local` 按主机时区换算。`decimal` 负零丢失（`-0.00` → `0.00`）。字典键转字符串后碰撞输出重复键（`1.0` 与 `"1"`、`0.1m` 与 `"0.1"`），由调用方负责。`StringBuilder`、`Task`、`Lazy<T>`、`Exception`、`HttpRequestMessage`、`UriBuilder`（含 `Password`）等框架类型拆成属性包。嵌套 `byte[]` 输出 Base64。无可序列化成员的对象（零字段结构体、`new object()`、空 class 与 record）输出 `{}`，空字典、空数组输出 `[]`，不报错，保持 `System.Text.Json` 行为。netstandard2.0 目标没有 `Int128` / `UInt128` 类型，经 `object` 字典键传入时键名不经 SDK 处理，由调用方转成字符串键；net7.0 及以上 `Int128` / `UInt128` 的值与字典键均按十进制数字串输出。

字符串非 ASCII 是否转义属于 O4 既有行为（.NET 输出 `\uXXXX` 转义，Python 原样），不归 O6。

#### 验收向量（V1–V14）

| 编号 | 输入 | 期望线上字节 | 适用语言 |
|------|------|--------------|----------|
| V1 | `2026-12-15 17:00:00.000 +08:00` | `"2026-12-15 17:00:00"` | 六语言 |
| V2 | `2026-12-15 17:00:00.123 +08:00` | `"2026-12-15 17:00:00.123"` | 六语言 |
| V3 | `2026-12-15 17:00:00.123456789 +08:00` | `"2026-12-15 17:00:00.123"` | Java / Go |
| V4 | `2026-12-15 09:00:00Z` | `"2026-12-15 17:00:00"` | 六语言 |
| V5 | `2026-12-15 04:00:00-05:00` | `"2026-12-15 17:00:00"` | 六语言 |
| V6 | `2026-12-15 20:00:00Z` | `"2026-12-16 04:00:00"` | 六语言 |
| V7 | 纯日期 `2026-12-15` | `"2026-12-15"` | Java / Python / .NET |
| V8 | 十进制 `1.10` | `1.10` | Java / Go / Python / .NET |
| V9 | 十进制 `0.0000001` | `0.0000001` | Java / Go / Python / .NET |
| V10 | 十进制 `1E+21` | `1000000000000000000000` | Java / Go / Python / .NET |
| V11 | 整数 `1234567890123456789` | `1234567890123456789` | Java / Go / Python / PHP / .NET |
| V12 | `NaN` / `+Inf` / `-Inf` | 配置类错误（§2.2 `configuration`） | 六语言 |
| V13 | 二进制浮点 `0.1` | 往返相等（不断言字节） | 六语言 |
| V14 | 无法编码的类型（O6.5） | 配置类错误（§2.2 `configuration`） | 六语言 |

向量断言对应类型值的编码字节；标量值可位于 O4 允许的 value body 字段内，O4 请求体入参类型不变。V11 的 PHP 适用性以 64 位运行时为准（32 位 `int` 放不下该值）。

适用语言按该语言是否具备对应类型判定：TypeScript 无十进制类型（V8–V10 不适用）且 `Number` 无法精确表示 V11 的整数（V11 不适用，O6.6）；Go / PHP / TypeScript 无纯日期类型（V7 不适用，O6.7）；V3 的 9 位亚秒输入仅 Java（纳秒精度）与 Go（纳秒精度）可承载，Python / PHP（微秒）与 TypeScript（毫秒）精度不足，.NET（100ns tick）不能承载 9 位亚秒（毫秒截断由 V2 覆盖）。

## 附录 R：请求级 API 环境与版本

### R1. 路由选择

Java、Go、Python、PHP、.NET 和 TypeScript SDK 在单次请求中提供以下可选参数。各语言按自身命名惯例映射，线上头名和值保持一致。

| 请求选项 | 发送的路由头 | 语义 |
|---|---|---|
| 均未设置 | 两个头均省略 | 沿用网关原有路由，SDK 不补默认值 |
| `apiEnv = "prod"` | `x-wop-api-env: prod` | 指定已生效环境 |
| `apiEnv = "gray"` | `x-wop-api-env: gray` | 指定灰度环境 |
| `apiEnv = "draft"` | `x-wop-api-env: draft` | 指定草稿环境 |
| `apiVer = 8` | `x-wop-api-ver: 8` | 指定当前 API 的第 8 版 |

`apiEnv` 只接受表中三个小写值。`apiVer` 取 API 业务版本号（`versionNumber`），范围为 1 至 2147483647。
线上值使用十进制 ASCII 数字，不带符号、前导零或 `v` 前缀。禁止用版本记录 ID（`apiVersionId`）代替版本号。

每次请求最多选择一项。两项同时设置、空串、含空白的环境名、未知环境或无效版本号均在签名和网络 I/O 前返回 §2.2 的 `configuration` 错误。
不得静默忽略错误或优先选择其中一项。

### R2. 请求构建

- SDK 在签名前校验选项，在生成 `x-wop-sign` 后追加所选路由头。`x-wop-api-env` 和 `x-wop-api-ver` 均不参与签名，不得出现在 `signedHeaders`、`canonicalHeaders` 或 `canonicalRequest` 中。
- 已获对应 API 授权的商户可自行指定 `prod`、`gray`、`draft` 或具体版本号，无需平台测试标识、专用凭证或专用路径。网关仍须执行原有应用鉴权、请求验签和 API 授权校验。路由头仅用于选择目标，不能作为授权依据。
- 保持 API 路径和请求体不变。`apiEnv` 不切换 `serverRoot`。SDK 一次调用只构建一个逻辑请求，不枚举环境下的版本。网关故障重试时保留原选择，不移除路由头重试。
- 两项均只影响本次出向请求，不写入客户端默认配置，不参与响应或回调验签。浏览器跨域调用需在 CORS 允许列表中包含实际使用的头。

### R3. 六语言验收

1. 逐行验证 R1，覆盖请求构建和 HTTP 发送。对每个有效选择，检查线上头值、另一头缺席、两个路由头均不在签名列表中且原请求签名可验证。覆盖版本号两个边界。
2. 固定时间、随机数及其余输入，逐一比较指定环境、指定版本和均省略三种请求。除路由头外，签名输入和请求体必须一致。对确定性签名还须断言 `x-wop-sign` 逐字节一致。两项均省略时保持旧版行为。使用同一客户端先指定环境再省略，两次请求互不影响。
3. 双传（包括 `prod` 与版本号同时出现）、环境值 `GRAY`、`test`、空串、版本号 `0`、`-1`、`1.5`、`2147483648` 或 `v8` 应由类型系统或构造期校验拒绝，不发送请求。
