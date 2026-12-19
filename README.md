# WOP Specs
![CodeRabbit Pull Request Reviews](https://img.shields.io/coderabbit/prs/github/wop-platform/wop-specs?utm_source=oss&utm_medium=github&utm_campaign=wop-platform%2Fwop-specs&labelColor=171717&color=FF570A&link=https%3A%2F%2Fcoderabbit.ai&label=CodeRabbit+Reviews)

万联易达开放平台（WOP）**对外公开规格文档集**：协议契约、SDK 统一规格与跨语言测试向量的唯一真源。商户与第三方开发者据此集成。

## 📚 文档目录

| 文档 | 版本 | 状态 | 说明 |
|------|------|------|------|
| [crypto/crypto-strategy-spec.md](crypto/crypto-strategy-spec.md) | v0.4-draft | 已评审冻结（D1–D15，2026-09-01） | 加密协议契约：`securityReq` 算法套件、四维算法策略、线上字节格式、密钥分发编码、协议不变式 I1–I7、错误分类 |
| [docs/specs/wop-sdk-spec.md](docs/specs/wop-sdk-spec.md) | v1.0-ratified | 已批准 | 各语言官方 SDK 统一规格：功能面 F1–F14、概念 API、§2.1 出向必传 header 契约、§2.2 WopError 七值闭集、每语言密码依赖白名单、附录 D 跨语言勘误纪律（D1–D7）、附录 E 质量任务契约（E1–E3）、附录 G canonicalRequest 拼装规则（G1–G3）、附录 H 适配器勘误与共存增补（U1–U3）、附录 I 可选透传头 x-wop-request-id（I1–I4）、附录 J 子商户身份头 x-wop-sub-mch-id（J1–J4，ISV D-13）、附录 O 请求体输入契约（O1–O6，body 三态 none/raw/value、L2 与 none 组合、编码保真）、附录 R 请求级 API 环境与版本（R1–R3）、验收标准 A1–A12 |
| [docs/specs/wop-sdk-config-spec.md](docs/specs/wop-sdk-config-spec.md) | v0.3-draft | 已评审（K1–K26，2026-09-15） | 各语言 SDK 配置与客户端规范（目标态）：方向性凭证视图（config-spec K25，crypto-spec D14/D15）、resetDefault 并发重置（config-spec K26）、HTTPS 与 query·fragment 校验（K20）、六语言重复键路径（K21）、重定向矩阵（§7.4.1）、附录 A–F 语言细则 |
| [crypto/crypto-vectors.json](crypto/crypto-vectors.json) | 2026-08-28 | 稳定 | 黄金测试向量（TEST-ONLY 密钥）：跨语言**字节级**断言基准，防实现漂移的验收载体（D9） |
| [interop/v1/](interop/v1/) | wop-interop-1 | 冻结 | 协议编排互操作样本集（30 条：6 build + 7 positive + 17 negative）：canonicalRequest、signedHeaders、L2 信封与 canonical 错误分类的跨仓一致性合同 |
| [docs/fault-injection-playbook.md](docs/fault-injection-playbook.md) | 1.0 | 稳定 | 故障注入测试手册：协议层 P1–P7 + 网络层 N1–N6 注入矩阵，I7 明确/模糊分界的测试锚 |
| [docs/mutation-survivors-wop-go-sdk.md](docs/mutation-survivors-wop-go-sdk.md) | 2026-08-31 | 归档 | wop-go-sdk 变异测试存活清单：265 幸存体逐条等价性论证（diag/hexdead/unreach/math/invariant/prob/chain/review 八组） |

**阅读顺序**：加密协议 spec（协议真源）→ SDK 规格（协议的客户端封装契约）→ 黄金向量（正确性锚）→ interop 样本集（编排一致性锚）。各文档版本互相引用，升级须同步（联动清单见「规格治理」第 4 条）。

## 🛠️ 官方 SDK 实现矩阵

协议与 SDK 规格的参考实现，全部通过黄金向量字节级合规 + 负向量拒绝矩阵 + 覆盖率门禁（≥98%）：

| 语言 | 仓库 | 套件支持 | 覆盖率（行/分支） |
|------|------|----------|-------------------|
| Java | [wop-java-sdk](https://github.com/wop-platform/wop-java-sdk) | RSA2048/3072/4096 + SM2-SM3 | 100% / 98.4% |
| Go | [wop-go-sdk](https://github.com/wop-platform/wop-go-sdk) | RSA2048/3072/4096 + SM2-SM3 | 98.6%（语句）+ 显式分支矩阵 |
| TypeScript | [wop-typescript-sdk](https://github.com/wop-platform/wop-typescript-sdk) | RSA2048/3072/4096（SM2-SM3 列路线图） | 100% / 100% |
| Python | [wop-python-sdk](https://github.com/wop-platform/wop-python-sdk) | RSA2048/3072/4096 + SM2-SM3 | 100% / 100% |
| PHP | [wop-php-sdk](https://github.com/wop-platform/wop-php-sdk) | RSA2048/3072/4096（SM2-SM3 列路线图） | 门禁达标（PHPUnit） |
| .NET | [wop-dotnet-sdk](https://github.com/wop-platform/wop-dotnet-sdk) | RSA2048/3072/4096 + SM2-SM3 | 99.4% / 99.1% |

> TypeScript / PHP 首版仅 RSA 套件为国密生态库成熟度所限（spec 裁决 Q7）：SM2/SM3/SM4-GCM 在两语言生态无主流库支持，官方 SDK 将以纯实现补齐（D11：官方 SDK 即 SM 生态答案），以黄金向量为唯一正确性锚。

## 🔐 协议一页速览

- **套件声明**：`x-wop-sign` 中的 `securityReq` 三段式 `WOP-<密钥族>-<摘要族>`，合法组合为 `WOP-RSA2048-SHA256`、`WOP-RSA3072-SHA256`、`WOP-RSA4096-SHA256`、`WOP-SM2-SM3`，跨族拒绝（平台当前对外开放的套件以开发者中心密钥类型为准）
- **四维算法**：签名 / 报文加密（L2 数字信封 bulk）/ DEK 包装 / 内容摘要，由套件一次性原子推导
- **线上编码**：Base64URL 无填充（拒收 `=`）；hex 一律小写；SM2 签名裸 r‖s 64B、密文 C1C3C2，线上禁 ASN.1/DER
- **安全时序**：先验签后解密；DEK alg 族比对先于 bulk 解密；digest 必入签名头（I1）
- **报文安全等级**：L0 明文 + 摘要 / L2 全文数字信封（AES-256-GCM 或 SM4-GCM）
- **错误纪律**：公开协议知识报错明确，密钥参与判定的失败一律模糊（防 oracle，I7）

## 🔢 条款编号索引

多系列编号在各 spec 内是**独立空间**（D / E / Q 三组存在同号不同义），跨文档引用必须带文档前缀（如「crypto-spec D14」「sdk-spec D6」），避免同号歧义：

| 前缀 | 系列 | 定义处 |
|------|------|--------|
| crypto-spec R1–R5 | 需求条目 | crypto-strategy-spec §1.2 |
| crypto-spec D1–D15 | 协议评审决策 | crypto-strategy-spec 附录 C |
| crypto-spec E1–E5 | 扩展性需求 | crypto-strategy-spec §8 |
| crypto-spec I1–I7 | 协议不变式 | crypto-strategy-spec §10.1 |
| crypto-spec Q1–Q5 | 已关闭五问 | crypto-strategy-spec §9（决策已并入附录 C） |
| sdk-spec Q1–Q7 | SDK 裁决记录 | wop-sdk-spec 文件头 + §6 |
| sdk-spec F1–F14 | SDK 功能面 | wop-sdk-spec §1.3 |
| sdk-spec D1–D7 | 跨语言实现勘误纪律 | wop-sdk-spec 附录 D |
| sdk-spec E1–E3 | 跨语言质量任务契约 | wop-sdk-spec 附录 E |
| sdk-spec G1–G3 | canonicalRequest 拼装规则 | wop-sdk-spec 附录 G |
| sdk-spec U1–U3 | Java 适配器勘误与共存增补 | wop-sdk-spec 附录 H |
| sdk-spec I1–I4 | 可选透传头 x-wop-request-id | wop-sdk-spec 附录 I |
| sdk-spec J1–J4 | 子商户身份头 x-wop-sub-mch-id（ISV D-13） | wop-sdk-spec 附录 J |
| sdk-spec O1–O6 | 请求体输入契约（body 三态 none/raw/value；L2 与 none 组合；编码保真） | wop-sdk-spec 附录 O |
| sdk-spec R1–R3 | 请求级 API 环境与版本（`x-wop-api-env`、`x-wop-api-ver`） | wop-sdk-spec 附录 R |
| config-spec K1–K26 | SDK 配置层裁决记录 | wop-sdk-config-spec §12 |
| sdk-spec A1–A12 | 每仓验收标准 | wop-sdk-spec §5 |
| playbook P1–P7 / N1–N6 | 故障注入场景 | fault-injection-playbook §1/§2 |

## 📐 版本与变更策略

- spec 采用**冻结版本 + 决策记录**制：每条关键裁决有唯一编号（协议 D1–D15、SDK Q1–Q7、配置 K1–K26），正文与决策记录同步演进，不悄悄改
- 黄金向量变更 = 破坏性变更：须 bump 向量版本并同步六个 SDK 仓 fixture，CI 全红即拦截漂移
- 本仓库不含任何内部实现细节；网关实现侧文档不在公开范围

## 📄 License

[MIT](LICENSE)

## 规格治理（2026-08-29 起）

1. **单一来源**：`docs/specs/wop-sdk-spec.md`、`docs/specs/wop-sdk-config-spec.md`、`crypto/crypto-strategy-spec.md`、`crypto/crypto-vectors.json`、`interop/v1/interop-cases.json`
   以本仓（wop-specs）为唯一维护版；副本出现分歧时以本仓为准。消费形态（2026-09-03 裁决；2026-09-14 增补第三种）：
   - **spec 文档**（sdk-spec / config-spec / crypto-spec）：六 SDK 仓内为字节副本；网关仓不保留副本，以指针文件引用真源
   - **vectors 与 interop 样本集**：各实现仓（含网关）内为字节副本；或采用**钉版拉取引用**——实现仓不保留副本，
     构建期按本仓 commit SHA 从 raw.githubusercontent.com 拉取，以钉死的 sha256 逐字节校验，不匹配即构建失败
     （fail-closed；2026-09-14 裁决，首个采用仓：wop-java-sdk）。interop 样本集钉版拉取时 sha256 必须钉
     冻结字节（与冻结合同哨兵同值），不构成第 4 条例外中的"再生成"或单仓改字节
2. **向量变更走 PR**：修改 `crypto/crypto-vectors.json` 或 `interop/v1/interop-cases.json` 的 commit
   **必须通过 PR 合并进本仓后**，各实现仓才能做对应的代码/测试/钉值变更（先合 PR、后改码；
   钉版拉取仓同步更新钉死的 commit SHA 与 sha256）。
3. **副本同步**：持有字节副本的仓（六 SDK 仓的 spec 文档——含 sdk-spec / **config-spec** / crypto-spec——+ 各实现仓的 **vectors 与 interop 样本集**）CI 必须含"本仓真源 vs 本地副本"字节比对，不一致即 fail（禁止降级为 warning）；网关仓 spec 文档为指针引用，不适用字节比对；钉版拉取仓不持有副本，同样不适用字节比对——其等价且更强的防线是每次构建对拉取内容做 sha256 校验（比对频率从 CI 期提升到每次构建），钉值升级同第 2 条流程（先合本仓 PR、后改实现仓钉值）。
4. **spec 版本事件联动清单**：任何决策钉死 / 版本 bump / 状态变更合入后，必须逐项核对下列索引面并同 PR（或紧随 PR）刷新（全仓 `grep 'v0\.'` 自查）：
   - 本 README 文档目录表的「版本 / 状态」列；
   - `docs/fault-injection-playbook.md` 头注「协议依据」；
   - `interop/v1/interop-cases.json` 的 `_meta.specVersion`——**例外：禁手改、不随 spec 事件直接刷新**，仅随样本集六仓协同**再生成**刷新（单仓改字节会分叉冻结合同）；spec 版本事件时只核对 interop/v1/README.md 现状注记是否仍成立（样本字节语义是否受影响），语义未变则维持冻结；
   - 各实现仓 README 及其他引用旧版本号的文档。
   - 决策编号范围引用面（spec 头注状态行与本 README 三处索引面）——按第 5 条 grep 自查归零。

5. **决策范围引用联动核查**：决策编号范围上界变更（如 D14→D15、Q6→Q7）的 PR，合并前必须以旧上界
   为模式（D15 例：`grep -rn 'D1[–-]D14' .`，全角 `–` 与半角 `-` 都查）全仓自查，旧范围引用归零方可合并。
   已知引用面：spec 头注状态行、本 README 文档目录「状态」列、条款编号索引表、版本与变更策略节。
   教训来源：D15 留档（PR #10）仅更新索引表，漏目录与策略两处致 README 内部矛盾，由评审评论捕获。

6. **interop 样本集增删联动核查**：样本集增删（`_meta.caseCount` 变更）的 PR，合并前必须以**变更前**
   的计数 N（增删同式）为模式（N 自 PR 基准派生：`N=$(git show origin/main:interop/v1/interop-cases.json | jq -r '._meta.caseCount')`；
   `grep -rn "${N} 条" .`）全仓自查，旧引用归零方可合并——示例参数化以规避规则文本自命中（机制同规则 5
   `[–-]` 字符类的正则自匹配免疫）。引用面纪律：样本条数硬编码仅限本
   README 文档目录（索引进，总计数）与 `interop/v1/` 真源自述（分项计数）；分项自述须与
   `cases` 按 kind 派生一致（`jq -r '.cases | group_by(.kind) | map({key: .[0].kind, value: length})' interop/v1/interop-cases.json`），随样本集同 PR 变更，非漂移面；
   spec 正文指针式引用——条数以 `interop/v1/interop-cases.json` 的 `_meta.caseCount` 为唯一真源，
   清单以同文件 `cases` 数组为唯一真源，不镜像样本 id 枚举（2026-09-02 指针化落地）。
   教训来源：n17 入集（PR #12）漏三处顶层引用（根 README 计数、sdk-spec §G3 条数、crypto-spec §10.3
   枚举），评审评论兜底而非规则拦截——与规则 5 教训同构（同类第二次）。

---

## 🧩 WOP 生态导航 | Ecosystem

| 类别 | 组件 |
|------|------|
| 官方 SDK（六语言） | [Java](https://github.com/wop-platform/wop-java-sdk) · [Go](https://github.com/wop-platform/wop-go-sdk) · [Python](https://github.com/wop-platform/wop-python-sdk) · [PHP](https://github.com/wop-platform/wop-php-sdk) · [.NET](https://github.com/wop-platform/wop-dotnet-sdk) · [TypeScript](https://github.com/wop-platform/wop-typescript-sdk) |
| 浏览器工作台 | [wop-web-tools](https://github.com/wop-platform/wop-web-tools) —— 密钥生成 · 报文联调 · 国密 · 六语言代码片段 |
| Agent 技能包 | [wop-skills](https://github.com/wop-platform/wop-skills) —— 零代码调用 · 联调对拍 · 错误码排错 |
| 平台服务（企业内部） | 统一接入网关 · 核心逻辑服务 · 回调服务 · 开发者门户 · 文档中心 |
