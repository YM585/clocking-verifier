# 近邻工具、重叠与定位

目的：避免把已有 Lean 内核检查、供应链证明或构建器能力包装成工具③的原创功能。

## Lean 官方检查与外部内核

Lean 官方文档已经提供 `lean4checker`，用于读取构建产生的 `.olean` 并把声明与证明重新送入内核；官方也明确提醒，它信任 `.olean` 的结构正确性，而且 Lean 元程序和不可信导入可能产生安全风险。

- 来源：https://lean-lang.org/doc/reference/latest/ValidatingProofs/

Lean 4.35 起，官方发布说明包含 `lake check` 与 `lake comparator`：前者构建、导出并重放内核检查，后者对照 challenge／solution 的定理语句与允许的公理；发布说明还列出多种外部检查器和 Linux 沙箱。

- 来源：https://lean-lang.org/doc/reference/latest/releases/v4.35.0/
- Lake 文档：https://lean-lang.org/doc/reference/latest/Build-Tools-and-Distribution/Lake/

Lean4Lean 是独立外部类型检查器研究，不应与工具③的证据编排混为一谈。

- 来源：https://arxiv.org/html/2403.14064

**差异定位：**工具③不实现新内核，不替代 `lean4checker`／`lake check`／Comparator，也不声称提供比外部内核更强的 Lean 正确性保证。当前价值限于：外部发布哈希、r10 特定布局、安全解包、干净构建、审计、论文声明探针、四种状态和可转交证据。

**首发限制：**r10 当前没有采用 Lake 工程验收路径，工具③沿用已签发的直接 `lean` 构建脚本。接入外部内核或 Comparator 属于后续独立验收议题，不能在未实际运行时写成已支持。

## SLSA／in-toto 供应链证明

SLSA provenance 描述构建平台、输入、构建定义与产物；验证规范强调签名、可信根、构建者身份和外部参数匹配。SLSA 也区分“可复现”与“经独立平台验证的可复现”。

- 来源：https://slsa.dev/spec/v1.0/provenance
- 来源：https://slsa.dev/spec/draft/verifying-artifacts
- 来源：https://slsa.dev/spec/v1.2/faq

**差异定位：**工具③的 `evidence.json` 不是 SLSA／in-toto 合规证明，也没有数字签名或可信构建者身份。它可以保存本轮重跑证据，但不能代替签名发布、供应链策略或独立构建者认证。

## 必须保留的表述纪律

1. “独立复验”指未参与实现的一方在独立环境重跑，不指实现了独立 Lean 内核。
2. “绿构建”只说明 Lean 接受所写语句，不自动说明语句与论文非形式主张完全对应。
3. 负面对照证明复验器能识别本轮设计的故障，不证明它能识别所有恶意工件。
4. 在真正运行近邻工具前，其状态均为 `not_run`，不得写入已完成能力。
