# 主张—证据—未完成矩阵（人读版）

固定对象：论文一 v1.22＋r10；ZIP SHA-256 为 `a77da8bfaae2e3e020e5918803ec0ff2a284d8a9cff1dca51736bdd2f4f8f2b1`。机器可读原文见 `claim_evidence_matrix.json`。

| 主张 | 当前状态 | 直接锚点 | 明确未覆盖 |
| --- | --- | --- | --- |
| T1 transcript form | 已机检 | `Clocking.T1_imaging` | T1 timing clause；一般 group-membership 形式归约 |
| Figure 6 uniform agreement | 已机检 | `Clocking.figure6_uniform_agreement` | termination；unrestricted T2 |
| T2 conditional round bound | 定理陈述已机检；**当前接口下前提不相容，结论仅为空泛成立**（见 `KNOWN_ISSUES.md`） | `Clocking.ct_t2_conditional_conclusion_roundRobin` | 前提的可满足性；修正后的接口与非空泛模型（未发布） |
| CtJudge structural archivability | 已机检 | `Clocking.ct_bounded_archivable_with_ctJudge` | 完整协议有效性、签名验证、制度最终性 |
| T3-Core 条件结论 | 已机检 | `Clocking.T3Core.t3_conditional_conclusion` | unrestricted T3 |
| Minimal External Input | 已机检 | `Clocking.T3Core.minimal_external_input_necessity` | 通信复杂度下界、最小比特、充分构造 |
| 崩溃语义下的存活 recorder 口径 | 已机检 | `Clocking.T3Core.t3_core_impossible_of_views_live` | 永久崩溃 recorder 的实际响应义务 |
| E4 局部性与 cut 不可恢复 | 已机检 | `Clocking.T3Core.stepper_locality_is_vacuous` 等 | 跨执行共享 stepper、具体公平调度器 |
| E5 固定外生执行 | 已机检 | `Clocking.T3Consensus.no_online_twoParty_consensus` | 经典 FLP valency 全证；标准可靠 FIFO 解释 |
| E6 结构化局部担保不可能性 | 已机检 | `Clocking.LExt.no_local_underwriting_of_externalViolation` | L-EXT 的证明或 discharge；所有局部担保定义 |
| L-EXT | 开放公理猜想 | `Clocking.L_EXT` | 真值证明、完整生态形式化 |
| unrestricted T1／T2／T3 | 未覆盖 | 无 | 不由绿构建或复现成功推出 |
| 部署例证 | 有限例证／规范讨论 | 论文相应章节 | 所有 agent fleets、所有协议、商业成熟度 |

## 复验器能证明到哪一步

- `artifact.integrity=supports`：输入 ZIP 与外部发布哈希一致。
- `lean.build=supports`：固定源码在指定工具链中真实构建完成，且模块数符合冻结口径。
- `lean.audits=supports`：10 项审计真实执行并出现完成标记。
- `paper.identifiers=supports`：22 个实际声明的 `#check` 探针通过；`Clocking.LExt` 是命名空间前缀，不是第 23 个定理。

这些结果共同支持“该冻结工件可按声明复现”。它们**不代替人工核对非形式命题与 Lean 语句的对应关系，也不把开放猜想变成定理**。
