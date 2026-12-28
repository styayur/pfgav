<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Foundation release criteria · Foundation 发行标准

Use these fourteen checks for PFGAV’s own release. For each record PASS, FAIL, BLOCKED or UNKNOWN, an evidence reference and the applicable revision. Require all fourteen to pass. No PGI threshold, candidate lesson or unrelated product outcome enters this decision. The [portfolio gates](../automation.md#minimal-assurance-policy-v1) have their own subject and verdict.

以下十四项仅用于 PFGAV 自身发行。各项记录 PASS、FAIL、BLOCKED 或 UNKNOWN，附证据索引和适用修订。全部通过才可放行。PGI 阈值、候选经验与无关产品结论均不参与本次决策。[组合门禁](../automation.md#minimal-assurance-policy-v1)有独立对象与结论。

| ID | Required verification | 必需验证 |
| --- | --- | --- |
| F1 | Confirm styayur/pfgav retains repository ID 1449400406. Record old URL and Pages behavior. | 原仓更名后 ID 仍为 1449400406，记录旧链接和 Pages 行为。 |
| F2 | Compare rules, effective permissions, App scope and public inventory before and after. No broader grant. | 比对前后规则、实际权限、App 范围和公开清单，确认权限未扩大。 |
| F3 | Verify current main audit, watchdog and Project sync with scoped receipts. | 据限定范围回执核验当前主线审计、Watchdog 及 Project 同步。 |
| F4 | Read another owner’s public repository anonymously. Check ID and default head. | 匿名读取其他所有者的公开仓库，核对 ID 与默认分支提交。 |
| F5 | Install in clean environments on Windows PowerShell 7 and Linux. Exercise CLI output, errors and exit codes. | 在 Windows PowerShell 7 和 Linux 干净环境安装，验证 CLI 输出、错误及退出码。 |
| F6 | Exercise the loopback GUI with real public evidence, filters, details, empty, denied and malformed inputs. | 用真实公开证据验证回环 GUI、筛选、详情、空状态、拒绝和错误输入。 |
| F7 | Check the ten principles, contract, version and licensing policy against the implementation and both languages. | 双语核对十项原则、契约、版本和许可政策与实现的一致性。 |
| F8 | Test evidence binding, reuse, invalidation, restricted reads, unknowns, conflicts and blockers. | 测试证据绑定、复用、失效、受限读取、未知、冲突及阻塞。 |
| F9 | Inject network and quota failures in isolation. Verify unaffected operations continue. | 隔离注入网络及配额故障，核实无关操作继续运行。 |
| F10 | Remove observation access in isolation and verify independent native governance paths. | 在隔离环境移除观察访问，验证原生治理路径独立可用。 |
| F11 | Match the Pages deployment to source. Check anonymous HTTPS, both languages, links, commands, layout and accessibility. | 对照部署源码，核对匿名 HTTPS、双语入口、链接、命令、布局和无障碍。 |
| F12 | Reconcile rights, dependencies, retained notices, SPDX and license copies in all distributions. | 逐项核对权属、依赖、保留通知、SPDX 及各分发包许可副本。 |
| F13 | Verify available historical manifests and retain [VI](experience/observations.json) as BLOCKED. | 核对可访问的历史清单并保留 VI 的 BLOCKED 结论。 |
| F14 | Match the fresh tag, reviewed main SHA, package versions, build inputs, distributions and SHA-256 manifest. | 核对新标签、已审主线 SHA、包版本、构建输入、分发制品和 SHA-256 清单。 |

Before publication, use the exact tested bytes and verify that the new tag resolves to their source. Preserve the PR, main CI and security runs. After publication, confirm Latest, retrieve the assets anonymously, verify the same hashes and repeat the installation in a clean environment. Keep discrepancies visible and never rewrite a release or tag.

发布前使用已测试的准确字节，核实新标签对应源码。保留 PR、主线 CI 与安全运行。发布后确认 Latest，匿名下载核验同一组摘要，在干净环境复现安装。保留差异，不得改写发行或标签。
