# 版本记录

## 未发布（仅文档，2026-12-25）

- 新增 `KNOWN_ISSUES.md`：T2 条件轮次界的定理陈述已机检，但当前接口下前提不相容，结论仅为空泛成立。
- 同步更新 `claims/README.md`、`claims/claim_evidence_matrix.json` 的 T2 状态，README“已知边界”加入口。验证器代码与冻结工件未改动。

## v0.1.1（2026-12-19）

定点修复小李对 v0.1.0 的 FAIL 复核：

- 将直接 `sorryAx` 纳入 admitted-proof 拒绝策略；新增 `sorryAx False true` 真实构建与 `#print axioms` 回归。
- Lean 预检、构建 PATH 探针、22 声明探针的超时改为 `inconclusive`；不完整的版本输出不再冒称明确版本不匹配。
- 增加三个模拟超时分支测试；模拟就是模拟，不冒称真实等待超时。
- 修正 README 的“从无不旧 `.olean`”笔误为“从不含旧 `.olean`”。

旧包不继承签发；新版本必须通过全部旧回归、新增反例和小李定点复核后才可首发。

## v0.1.0（2026-12-19）

- 首个最小复验器实现。
- 实现方本地测试通过，但小李独立复核发现直接 `sorryAx` 可绕过，以及声明探针超时被误记为 `contradicts`。
- **独立发布门：FAIL；不得首发。**
