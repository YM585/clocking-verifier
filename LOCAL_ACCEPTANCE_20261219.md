# 工具③最小独立复验器｜本地开发与验收报告

版本：v0.1.0  
日期：2026-12-19  
执行：豆包侧，兼任本轮首次使用者／文档／近邻工具审查  
状态：**实现方本地验收通过；等待小李独立反例、冷复现与发布门裁决。**

## 一、实际完成范围

- `clocking-verify` CLI 与 `python -m clocking_verify` 两种入口；本地可编辑安装和 console script 烟测通过。
- 外部发布 SHA-256 锚定、ZIP 安全解包、内部清单核对、唯一 Lean 根目录发现。
- Lean 4.36.0 预检、`ELAN_TOOLCHAIN` 子进程固定、构建 PATH 二次版本探针。
- 全源码导入／`sorry`／`admit`／显式公理扫描。
- 真实调用冻结 `build_clean.py`，核对 50 个主构建模块与 10 项审计。
- 22 个论文实际声明的额外 `#check` 探针；`Clocking.LExt` 单列为命名空间前缀。
- `supports／contradicts／inconclusive／not_run` 四态证据、退出码、日志、命令、环境、输出哈希和证据 ZIP。
- JSON Schema、机器可读主张矩阵、人读矩阵、README、首次使用者审查、近邻工具边界和 CI 工作流。

**论文一 v1.22、r10 和冻结快照没有被修改。论文二、工具①②④⑤没有被本轮结果背书。**

## 二、正常冻结包复现

输入 ZIP SHA-256：

`a77da8bfaae2e3e020e5918803ec0ff2a284d8a9cff1dca51736bdd2f4f8f2b1`

V0 的真实结果：

| 检查 | 结果 |
|---|---|
| 外部来源哈希 | `supports`，匹配独立提供的冻结值 |
| 包内清单 | 76 项，0 不匹配，0 缺失 |
| 旧 `.olean` | 0 |
| 源码导入 | 85 条，0 条非 `Clocking` 导入 |
| 实际 `sorry`／`admit` | 0 |
| 显式公理 | 只有 `Clocking/Theorems.lean:L_EXT` |
| Lean 预检 | 4.36.0 |
| 构建 PATH 二次探针 | 4.36.0 |
| 主构建 | 50／50，`supports` |
| 审计 | 10／10，`supports` |
| 论文声明探针 | 22 个实际声明通过 |
| stderr | 0 字节 |
| 总体／退出码 | `supports`／0 |

三个生态边界——unrestricted T1／T2／T3、经典 FLP 全证、L-EXT 真值或 discharge——始终保留为非必需的 `not_run`，不被总体复现成功吞掉。

## 三、区分度与负面对照

最终向量文件：`evidence/final_vector_acceptance_20261219/vector-results.json`。共 **7 个向量、11 条断言，全部通过**。

| 向量 | 实际总体状态 | 退出码 | 证明的区分能力 |
| --- | --- | --- | --- |
| V0 正常冻结包 | `supports` | 0 | 固定工件真实复现 |
| V1 破坏必要源码 | `contradicts` | 2 | 证明／构建失败不能显示通过 |
| V2 缺少 Lean | `not_run` | 4 | 未运行不被误写为已运行或通过 |
| V3 只证明 `True` 的小包 | 局部 `supports` | 0 | 绿构建不解除三个生态 `not_run` 边界 |
| V4 篡改包但沿用原发布哈希 | `contradicts` | 2 | 来源完整性失败并在构建前拒绝 |
| V5 破坏源码且伪造历史 PASS 日志 | `contradicts` | 2 | 本轮真实运行优先于伪造旧日志 |
| V6 使用 Lean 4.37.1 | `contradicts` | 2 | 错误工具链被拒绝，构建为 `not_run` |

补充探针 `evidence/source_policy_probe_20261219/result.json`：

- 同时注入一个 `sorry` 和额外公理；
- Lean 主构建仍为 `supports`；
- `source.no_sorry_admit=contradicts`；
- `source.explicit_axioms=contradicts`；
- 总体为 `contradicts`，退出码 2。

这直接验证了“编译绿”不会覆盖源码策略失败。

另有 **6 项 Python 单元测试通过**，覆盖注释／字符串掩码、嵌套注释、状态优先级、ZIP 路径穿越、符号链接和重复路径。原始输出见 `evidence/final_unit_tests_20261219.txt`。

## 四、开发中实际抓到并修复的问题

1. 冻结 ZIP 的 Lean 根位于 `T3_r10_20261219/source/`，不是顶层。
2. MANIFEST 位于包根，键以包根为基准，不以 Lean 根为基准。
3. r10 的 `build_clean.py` 位于 Lean 根父目录。
4. 全源码有 85 条导入；只扫 50 个主构建模块会得到 84，两者不可混用。
5. 构建脚本会前置 Elan 默认代理；仅预检指定二进制不足以固定实际编译版本，因此增加 `ELAN_TOOLCHAIN` 和构建 PATH 探针。
6. ZIP 重复路径会造成解包歧义，现已拒绝。
7. 证据现包含复验器自身源码哈希，避免测试后代码变化无法追踪。

## 五、首次使用者与近邻工具审查

首次使用者审查确认：README 明确环境要求、外部信任锚、四态语义、负面对照、证据导出和未覆盖范围。工具③的“独立”是第三方重跑，**不是独立 Lean 内核**。

近邻审查见 `NEIGHBOR_TOOLS.md`：工具③不替代 Lean 官方内核检查、外部内核、Comparator、SLSA／in-toto，也不声称已有这些能力。当前未运行这些近邻工具，相应状态均为 `not_run`。

## 六、分阀状态

| 组件 | 当前状态 |
|---|---|
| 论文一 v1.22＋r10 | 已独立签发并冻结；本轮未改 |
| 工具③ | **LOCAL_PASS_PENDING_INDEPENDENT** |
| 区分度测试与文档 | 本地通过；待独立复验 |
| GitHub Actions 在线运行 | `not_run`；只有工作流文件，尚未建仓运行 |
| 论文二技术说明＋小实例 | `NOT_SUBMITTED` |
| 工具①真实流程 | `NOT_SUBMITTED` |
| 工具②正负规则集 | `NOT_SUBMITTED` |
| 工具④⑤ | OUT，不进入本轮公开承诺 |
| 公开上传／许可证／署名／权属 | 待教授裁决，未执行 |

## 七、剩余风险与边界

- 工具会执行外部哈希所固定的 `build_clean.py`，不是任意不可信代码的安全沙箱；应使用一次性或 CI 环境。
- 静态扫描不是完整恶意代码分析；真实构建、审计和人工语句对应审查仍不可省。
- 本轮不重编论文 PDF，不重开 pdfLaTeX／Tectonic 排版议题。
- 证据格式不是签名供应链证明；外部发布哈希仍需通过独立渠道分发。
- 本地通过不等于小李发布门通过，也不等于期刊评审结论。

## 八、复验器核心源码指纹

- `clocking_verify/verifier.py`：`0e917076d0f73ac843e948bc0a52f16ade45930b91077e1efb845ef60afd7d80`
- `clocking_verify/__init__.py`：`f45adca50d9fa4aafe1e384a9bd654749b0a8445d73c19ea856d1ee131bdbddd`
- `clocking_verify/__main__.py`：`5df6562f4c7fb771be42af349473ebc7436e2feec23a3addbb9228d5c637d45e`
- `tests/run_vectors.py`：`e41264614c1fc007d338f5d013b5d559cede6c52e8d7b3f7404b898643f0dffc`

正常向量 `evidence.json` 中的三项复验器源码哈希与上述值一致。
