# 工具③ v0.1.1｜sorryAx 与超时语义定点修复验收

日期：2026-12-19  
执行：豆包侧  
状态：**实现方定点回归通过；等待小李新的独立发布门。v0.1.0 的 FAIL 不被继承或掩盖。**

## 一、修复对象

小李对 v0.1.0 的独立复核确认正常冻结包可以复现，但发现：

1. HIGH：直接使用 `sorryAx False true` 能形成依赖 `[sorryAx]` 的 admitted proof，而旧工具总体仍错误返回 `supports`。
2. MEDIUM：22 声明探针超时被误记为 `contradicts`；Lean 预检和构建 PATH 探针存在同类状态问题。
3. 非阻断文档笔误：“从无不旧 `.olean`”应为“从不含旧 `.olean`”。

原始 FAIL 摘要收入 `reviews/v0.1.0_independent_FAIL.md`。本轮不修改论文一，不引入外部内核、Comparator、SLSA／in-toto 或签名系统。

## 二、实际修复

### 1. admitted-proof 策略

源码扫描现在覆盖注释和字符串之外的 `sorry`、`admit`、`sorryAx`。命中详情记录实际 token、文件和行号；`source.no_sorry_admit` 为兼容既有证据接口而保留原检查名，但原因字段明确列出三类 token。

新增 `tests/run_direct_sorry_ax_probe.py`：

- 使用小李给出的有效 Lean 形式：`exact sorryAx False true`；
- 先独立运行 `#print axioms`，真实输出为 `depends on axioms: [sorryAx]`；
- 再把同一定理加入冻结包副本、刷新内部清单并真实构建；
- 检查命中记录、构建状态和总体裁决，而不是只测正则表达式。

本轮重新打包的变体 SHA-256 为 `34b528907576df944f4dd1d2976903cb3cd15aadb00ce1f26573557a72c9e30c`。它与小李原变体不要求 ZIP 字节相同，阻断依据是同一个有效 Lean 构造及其独立公理审计。

### 2. 超时与部分输出

- Lean 预检超时：`environment.toolchain=inconclusive`，构建与审计 `not_run`。
- 构建 PATH 探针超时：`environment.build_path_toolchain=inconclusive`，构建与审计 `not_run`。
- 22 声明探针超时：`paper.identifiers=inconclusive`；总体 `inconclusive`，退出 3。
- 无明确版本或输出不完整时，也不再冒称已观察到明确错误版本。

三项测试均为**模拟过程结果**，没有冒称真实等待 30 或 120 秒。

## 三、直接 sorryAx 回归结果

| 检查 | v0.1.1 实际结果 |
|---|---|
| 独立 `#print axioms` | 明确报告 `[sorryAx]` |
| 直接 token 命中 | 1 条，记录为 `sorryAx` |
| `source.no_sorry_admit` | `contradicts` |
| 主构建 | 50／50，`supports` |
| 审计 | 10／10，`supports` |
| 22 声明探针 | `supports` |
| 总体 | **`contradicts`** |
| 退出码 | **2** |

这正是本修复要区分的边界：Lean 可以完成构建，但复验器不能把 admitted proof 包装成通过。

## 四、旧回归全部重跑

- **9 项单元测试通过**：原有 6 项，加 Lean 预检、构建 PATH、22 声明探针三个超时分支。
- **V0—V6 的 11 条断言全部通过**。
- 原源码策略探针继续通过：`sorry` 与额外公理为 `contradicts`，绿构建不能覆盖总体失败。
- 新直接 `sorryAx` 探针 5 条断言全部通过。
- 9 份本轮新 `evidence.json` 全部通过 `claims/evidence_schema.json` 验证。
- CLI 可编辑安装与入口烟测通过，安装元数据版本为 `0.1.1`。

正常 V0 仍独立观察到：76 个包内清单项匹配、0 个旧 `.olean`、85 条本地导入、50／50 模块、10／10 审计、22 个声明、Lean 预检和构建 PATH 均为 4.36.0、stderr 0 字节、总体 `supports`／退出 0。三个生态边界继续保持 `not_run`。

原始证据位于：

- `evidence/v0_1_1_vectors/`
- `evidence/v0_1_1_source_policy/`
- `evidence/v0_1_1_direct_sorry_ax/`
- `evidence/v0_1_1_unit_tests.txt`
- `evidence/v0_1_1_schema_validation.txt`
- `evidence/v0_1_1_cli_install.txt`、`v0_1_1_cli_help.txt`、`v0_1_1_cli_version.txt`

## 五、冻结与分阀

论文一 v1.22 PDF、`main.tex` 和 r10＋v1.22 快照的签发哈希均未改变。工具③的 v0.1.0  FAIL 只影响工具③，不影响论文一既有签发。

当前仍为：

- 工具③ v0.1.1：`LOCAL_PASS_PENDING_NEW_INDEPENDENT_REVIEW`；
- GitHub Actions 在线运行：`not_run`；
- 论文二、工具①②：`NOT_SUBMITTED`；
- 工具④⑤：OUT；
- 公开上传、建仓、许可证、署名和权属：未执行，待教授裁决。

## 六、源码指纹

- `clocking_verify/verifier.py`：`c8556d7b363670b674746726938a3cb0ad7fcc3778492e9945c6efec350c2271`
- `clocking_verify/__init__.py`：`074f23dde957c392d306cd80a0e20bfc66527f3c4534c6e06113b85c0e200cf2`
- `clocking_verify/__main__.py`：`5df6562f4c7fb771be42af349473ebc7436e2feec23a3addbb9228d5c637d45e`
- `tests/run_direct_sorry_ax_probe.py`：`4420123ea17e31bffabc69b6c6cc738ec165e8386631cfda5133cd3bf85cdad0`
- `tests/test_timeout_branches.py`：`4743c9d778cc575e2b892844175e39248dca286edbf27faf6a58287ee33a0afa`

本轮证据中的复验器源码哈希应与上述值一致；小李复核时仍需自行重算，不直接采信本报告。
