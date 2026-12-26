# clocking-verify

**A minimal independent re-verifier for a Lean 4 formalization bundle.** Give it a ZIP plus a hash you obtained from an *independent* channel; it rebuilds the development from a tree with no leftover `.olean`, runs the audit, and exports evidence a third party can re-check.

Companion artifact to *The Clocking Problem: Formal Boundaries for Imaging and Conditional Termination in Open Agent Ecologies* (Ming Yan, 2026).
Paper (archived v1.5): [10.5281/zenodo.25467923](https://doi.org/10.5281/zenodo.25467923) · Concept DOI: [10.5281/zenodo.24886144](https://doi.org/10.5281/zenodo.24886144) · Case audit: [10.5281/zenodo.25440086](https://doi.org/10.5281/zenodo.25440086)

> ### Open reproduction challenge: can you make it return the wrong verdict?
> Break one of the four verdicts (`supports` / `contradicts` / `inconclusive` / `not_run`), or make the audit pass on a bundle that should not pass.
> **[Join the challenge → Discussions #1](https://github.com/YM585/clocking-verifier/discussions/1)**
> Current status: **no external reproduction yet** — external-user trials and external CI are recorded as `not_run`, and will stay that way until someone actually runs it.

**Fastest path in:** [Environment and run](#环境与运行) (Python ≥3.10, Lean 4.36.0, no third-party dependencies, offline by default) · [Release v0.1.1 ZIP](https://github.com/YM585/clocking-verifier/releases/tag/v0.1.1) · [Implemented checks](#已实现的检查) · [What it does *not* prove](#四种裁决状态)

---

论文一公开工件的最小独立复验器，当前版本 `0.1.1`。

**Scoped verification: PASS for the published checks under Lean 4.36.0 and verifier v0.1.1. This is not a production-security certification. External CI and external-user trials: not_run.** The v0.1.0 release was rejected and is not inherited; the two blocking defects (direct `sorryAx`, timeout misclassification) are closed in v0.1.1. The independent review is an AI-assisted review separate from the execution workflow, not a human audit or third-party certification; its report is at `reviews/v0.1.1_independent_PASS.md`.

它只回答一个窄问题：给定一份 ZIP 和一条**从独立渠道取得的发布哈希**，能否在指定 Lean 环境中，从不含旧 `.olean` 的目录真实重跑构建与审计，并导出第三方可复核的证据。

它不证明 unrestricted T1／T2／T3，不证明经典 FLP 全证，不证明或 discharge L-EXT，也不评价期刊录用概率。这里的“独立复验”指第三方独立重跑，**不是独立 Lean 内核**；近邻工具和差异见 `NEIGHBOR_TOOLS.md`。

## 已实现的检查

- 外部预期 SHA-256 与 ZIP 实际哈希核对；不匹配则拒绝构建。
- ZIP 路径穿越、绝对路径、符号链接和异常扩张防护。
- 包内文件清单复核；清单用于完整性检查，不替代外部来源哈希。
- 唯一 Lean 根目录定位；兼容 r10 的 `T3_r10_20261219/source/` 布局。
- 构建前旧 `.olean` 数量检查。
- Lean 版本核对；r10 默认只接受 `4.36.0`，并通过 `ELAN_TOOLCHAIN` 和一次构建 PATH 探针防止预检与实际编译使用不同版本。
- 本地 `Clocking` 导入数量与外部导入检查。
- 注释和字符串之外的 `sorry`／`admit`／`sorryAx` 扫描；显式 `axiom` 声明报告。
- 真实执行 `build_clean.py`；r10 要求 50 个模块入口、10 项审计。
- 额外生成并运行 22 个论文实际声明的 `#check` 探针；`Clocking.LExt` 单列为命名空间前缀。
- 导出 JSON 证据、真实日志、命令记录、摘要和输出哈希清单，并生成证据 ZIP。

## 环境与运行

要求 Python 3.10 以上和 Lean 4.36.0。无需第三方 Python 依赖。

在本目录执行，无需安装：

```bash
export PYTHONPATH="$PWD"
export LEAN_BIN="$HOME/.elan/toolchains/leanprover--lean4---v4.36.0/bin/lean"

python3 -m clocking_verify verify \
  --bundle fixtures/Clocking_Paper1_v1.22_r10_20261219.zip \
  --expected-sha256 a77da8bfaae2e3e020e5918803ec0ff2a284d8a9cff1dca51736bdd2f4f8f2b1 \
  --lean-bin "$LEAN_BIN" \
  --output evidence-run
```

也可通过 `python3 -m pip install -e .` 安装后，将 `python3 -m clocking_verify` 换成 `clocking-verify`。

`fixtures/RELEASE.sha256` 只是本地便利副本，**不是独立信任根**。正式验收时，`--expected-sha256` 应与发布页、签名记录或其他独立渠道核对。若 ZIP 和同仓库内的哈希文件同时被修改，工具无法自行识别这种同源篡改。

`--output` 必须是新目录，避免覆盖既有证据。工具默认不联网；它会在证据目录内解包和构建，不改写原始 ZIP。

## 四种裁决状态

| 状态 | 含义 | 进程退出码 |
| --- | --- | --- |
| `supports` | 指定检查已对指定字节和环境实际运行并通过 | 0 |
| `contradicts` | 指定检查实际失败，或来源／工具链与固定要求冲突 | 2 |
| `inconclusive` | 只有部分结果，或超时等使结论不能落定 | 3 |
| `not_run` | 检查未实际执行，必须记录原因 | 4 |

总体 `supports` 只覆盖证据文件里的必需复现项。三个生态边界项始终单独保留为 `not_run`，不参与把复现成功包装成生态定理证明。

`contradicts` 也不自动等于数学定理被推翻。例如源码编译失败首先反驳的是“该包可按声明复现”，不是对相关数学命题的一般否证。

## 证据包

每次运行生成：

- `evidence.json`：机器可读的逐项状态、范围、原因和输入哈希；JSON Schema 见 `claims/evidence_schema.json`；
- `environment.json`：实际工具链与系统信息；
- `commands.jsonl`：本轮命令、时间、返回码和输出摘要；
- `stdout.log`、`stderr.log`：本轮真实输出；
- `summary.md`：人读结论与边界；
- `MANIFEST.sha256.json`：上述输出文件的哈希；
- 同级的 `evidence-run.zip`：便于转交的证据包。

第三方重跑仍需原始冻结 ZIP。证据包内的历史日志不能替代重跑。

## 正负测试

单元测试：

```bash
PYTHONPATH=. python3 -m unittest discover -s tests -p 'test_*.py' -v
```

真实向量测试需要同时准备 Lean 4.36.0 和另一个版本作为错误工具链对照：

```bash
PYTHONPATH=. python3 tests/run_vectors.py \
  --bundle fixtures/Clocking_Paper1_v1.22_r10_20261219.zip \
  --lean-bin "$HOME/.elan/toolchains/leanprover--lean4---v4.36.0/bin/lean" \
  --wrong-lean-bin "$HOME/.elan/toolchains/leanprover--lean4---v4.37.1/bin/lean" \
  --output evidence/vector-run
```

向量覆盖：

1. V0：冻结包正常通过，22 个声明探针通过；
2. V1：破坏必要源码，构建必须 `contradicts`；
3. V2：Lean 不存在，构建必须 `not_run`；
4. V3：只证明 `True` 的小包可以局部构建通过，但生态边界仍是 `not_run`；
5. V4：篡改 ZIP 后仍使用原发布哈希，必须拒绝；
6. V5：破坏源码并伪造包内历史 PASS 日志，仍以本轮真实失败为准；
7. V6：Lean 版本不匹配，工具链 `contradicts`，构建 `not_run`。

补充源码策略探针（必须单独运行）会同时注入 `sorry` 和额外公理；即使 Lean 构建本身通过，整体也必须为 `contradicts`：

```bash
PYTHONPATH=. python3 tests/run_source_policy_probe.py \
  --bundle fixtures/Clocking_Paper1_v1.22_r10_20261219.zip \
  --lean-bin "$HOME/.elan/toolchains/leanprover--lean4---v4.36.0/bin/lean" \
  --output evidence/source-policy-probe
```

直接 `sorryAx` 回归使用小李提供的有效形式 `sorryAx False true`，并先独立运行 `#print axioms`，确认探针定理确实依赖 `sorryAx`：

```bash
PYTHONPATH=. python3 tests/run_direct_sorry_ax_probe.py \
  --bundle fixtures/Clocking_Paper1_v1.22_r10_20261219.zip \
  --lean-bin "$HOME/.elan/toolchains/leanprover--lean4---v4.36.0/bin/lean" \
  --output evidence/direct-sorry-ax
```

另有三个模拟分支单元测试分别覆盖 Lean 预检、构建 PATH 探针和 22 声明探针超时；三者都必须是 `inconclusive`，而非 `contradicts`。这些测试明确是模拟过程结果，不冒称真实等待超时。

`generic` profile 只用于 V3 这类边界测试，不是论文一发布验收的替代路径。

## 持续集成

`.github/workflows/verify.yml` 提供单元测试、真实向量复跑和证据上传配置。当前只是本地工作流文件，**尚未在任何 GitHub 仓库运行**。

## 已知边界

- **T2 条件轮次界（2026-12-25 起标注）**：定理陈述已机检，但其当前前提被后续机检审计证明不能同时成立，结论仅为空泛成立；详见 [`KNOWN_ISSUES.md`](KNOWN_ISSUES.md)。冻结工件的 `supports` 裁决含义不变。
- 复验器会执行经外部哈希固定的 `build_clean.py`；这不是对任意不可信 ZIP 的安全沙箱。请只在一次性或 CI 环境中运行已确认来源的包。
- 静态扫描不是完整的 Lean 恶意代码分析器；定理与公理结论仍以真实构建和审计为准。
- 本轮不重新编译论文 PDF；包内 PDF 的哈希属于完整性检查，LaTeX 排版结论另有冻结记录。
- 本机 pdfLaTeX 的 0 overfull 属执行方报告；小李对同一引擎记为 `not_run`，Tectonic 的 2 个 overfull 属跨引擎兼容性备注。
- **许可证（自下一版本起）**：本仓库源代码按 **AGPL-3.0** 发布（见 `LICENSE`）；商业闭源使用需另行取得商业许可，见 [`COMMERCIAL-LICENSE.md`](COMMERCIAL-LICENSE.md)。v0.1.1 及之前版本按 Apache-2.0 发布，不受本次变更影响。论文、Zenodo 归档和 Lean 形式化包属于学术成果，沿用各自学术许可，不受 AGPL 约束。第三方材料沿用各自许可证。署名、公开渠道和发布时间仍待教授确认。

## 论文一冻结基线

- ZIP：`a77da8bfaae2e3e020e5918803ec0ff2a284d8a9cff1dca51736bdd2f4f8f2b1`
- PDF：`2da224ec9dbb3a044536a3da50e19a0d9205a8573523a3f1172ea08230c776ea`
- `main.tex`：`8c73725911e1a5300762a641a5151bd45bacdfeecfd87d4c2bf73ac9ab9e80b6`

工具③的开发不得改动这三项。公开范围、论文二、工具①②及合作议题均单独验收。
