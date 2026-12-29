<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# PFGAV · Empiricism

[English](README.md) · [阅读规范](https://styayur.github.io/pfgav/zh/) · [双语规则登记册](../../pfgav/specification.json) · [发行标准](acceptance.md)

官网与本地策略查看器共用这份登记册。每条规则有稳定 ID、适用范围、验证方法和例外边界。P01–P10 为原则 v1.0，S01–S06 规定契约、版本、保障、证据、自动化及许可，A01–A03 界定信任边界，Q01–Q03 指导接入与退出，M00–M10 和 E01–E03 分别规范度量和知识。记录决策时注明规则 ID 与对应源码提交。

[Praxis 0.4](../empiricism/praxis.md) 把已确认的发现转换为可预览的整改计划。客户端保持只读，独立执行器只接受逐项签名授权。

[Generality 0.3](../empiricism/generality.md) 提供跨账户计划、批量审计、离线比较和结构化导出。

[Consolidation 0.2.1](../empiricism/consolidation.md) 提供有预算上限的并发审计、自然调度回执与停止演练。

## 架构与信任边界

| 路径 | 权限 | 证据与局限 |
| --- | --- | --- |
| 人类主人 → 契约 | 制定规则、授权变更、认可知识、撤销权限 | 记录范围、决定与内容身份。同一人可承担多个角色。 |
| GitHub 公开元数据 → Core → 本地文件 | 匿名、有界读取 | 核对已审名称与数字 ID、默认分支提交、保护状态、时间、预算及缺口。本地摘要只能检查一致性，无法证明作者身份。 |
| 本地文件 → CLI 与回环 GUI | 只读查看 | Core 验证快照，查看器无仓库操作及凭据输入。 |
| 产品工作流 → 原生检查 → 发布 | 仓库自身规则、运行器及已授权作业 | 准确修订、适用检查、制品身份及部署回执。合并无需中央服务。 |
| 参考 App → 审计与 Watchdog | 仅已审公开 ID，只读 | [范围](../../policy/observation-scope.json)、[复用策略](../../policy/evidence-reuse-policy.json)及实时回执。 |
| 参考 Project 同步与有限修复 | 独立 Project 凭据，或在可信源码中执行已审配方 | [计划、限制与回读](../automation.md)。观察令牌不得写入。 |

[退役检查](../../evidence/retired/)只作归档。不得强制使用 Evidence Gate、AI 审核、CodeForge 或第二个账户。保留全部原生审核要求。仅在适用范围内采用[参考部署的主人豁免](../native-governance-lifecycle.md#individual-maintenance)。

## 接入契约

1. 先选版本身份，再选治理措施。注明格式和兼容承诺。PFGAV 永久采用 ZeroVer，保持同一次版本系列的命令名和快照语义，破坏性变更前记录迁移方式。零主版本可正式稳定发行。
2. 选择[准入类型](../repository-admission.md)，记录生命周期、安全、渠道、检查、已授权操作与成本。可按[模式](contract.schema.json)修改[示例](pfgav.json)，也可保留等效的本地记录。不适用的渠道或操作用空列表。契约描述已有权限，不产生新权限。
3. 参阅 [CLI 指南](../../pfgav/USAGE.md)，从单个公开仓库开始。如需长期观察部分仓库，在空目录运行 `pfgav init OWNER/REPO`，对照 GitHub 核对公开性、当前所有者、名称和数字 ID，再接受配置。配置留在本地，改名时重新核对身份。
4. 运行 `pfgav audit OWNER/REPO --contract PATH`。此公开检查应用准入类型和请求预算，其他承诺需另查原生证据。规则冲突时保留双方发现，暂停受影响写入，与主人解决冲突。例外按 S01 登记。

| 制度 | 登记的版本身份 |
| --- | --- |
| `semver` | 发行版本与承诺兼容的 API 范围 |
| `zerover` | 零主版本与明确的兼容边界 |
| `calver` | 日期格式、时区和同周期修订号 |
| `rolling` | 渠道、准确提交与制品摘要 |
| `revision` | 不可变修订号与构建映射 |
| `unversioned` | 源码快照或部署提交 |
| `custom` | 项目自定的比较规则与源码映射 |

## 解读结果

本地退出码 0 表示限定范围内操作完成，1 为部分证据，2 为输入无效，3 为权限受限，4 为确认阻塞。查看快照时仍保留其判定。未知覆盖不能作为已验证成功。

- 分别记录采集器的**治理服务健康**和证据的**观测覆盖**。完整采集也能发现失败的仓库。
- 对照声明范围判断**仓库健康**，记录**外部阻塞**影响的对象及必需检查。解除阻塞前重新核对当前公告与产品输入。
- 依照 [G1–G9](../automation.md#minimal-assurance-policy-v1) 判断**项目组合验收**，依照 [F1–F14](acceptance.md) 判断 **PFGAV 发行资格**。仅凭公开快照无法评估的决策标记未知。正式验收时，决定性输入缺失阻塞相关决策。

PGI 0.2 优先列出风险与证据缺口，再按维度展示成熟度、覆盖率、置信度和证据来源。缺少分母时比例为 null。先看 [M01–M10 与本地回执](../empiricism/measurement.md)，再看[研究局限](research.md)。旧版快照在有效期内可读，重新审计后才生成新版数据。

[Empiricism 验收与分发](../empiricism/README.md)补充 F1–F14。[独立整改流程](../empiricism/execution.md)只创建本地待审引用，远程 PR 仍受原生检查约束。[Assurance VII](../assurance-vii/README.md)独立追踪组合健康。

## 经验库

**DEFERRED_INDEFINITELY**。九类候选、原始观测和空白正式登记册按 [v0.1.0 摘要](../empiricism/knowledge.json)冻结。不扩充、不自动认可、不删除。搁置不阻塞发行。

[客观观测](experience/observations.json)记录[候选经验](experience/candidates.json)所依据的历史公开事实。每项候选均可追溯到观测、来源、条件及局限。公开链接供复核具体事件，完整 V、VI 交付包保持原访问边界。Assurance VI 仍为 **BLOCKED**。

只有[正式知识](experience/approved.json)可作为官方直接知识语料。Foundation 尚无获认可条目。未来准入须由主人明确认可具体内容、范围、来源和摘要。保留可追溯决定，仅在获得此授权后修改空登记册测试。候选记录、CI 成功和普通合并均不产生认可。将知识转成规则还须单独的政策决定。

## 退出与恢复

1. 盘点必需检查、作业、共享 Action、发行渠道、授权及部署来源。在隔离检出中先用已验证的本地等效实现替代共享功能。断开观察权限前后，对比原生构建、测试、扫描、候选摘要和部署验证。
2. 停止本地查看器，保留所需证据。移除本地配置。如用 pip 安装，运行 `python -m pip uninstall pfgav`。纯本地使用无需移除远程钩子。
3. 云端使用者由获授权的主人仅暂停对应调度，断开专用集成并撤销专用凭据。保留产品控制、历史证据和无关授权。
4. 原生能力退化时停止切换。通过普通 PR 恢复已审配置。在现有授权内从只读开始重连。核对清单、当前原生运行及[审计回执](../automation.md#accepting-an-audit)，预览并比对 Project 同步计划，再恢复已授权写入。已撤销的权限需要重新授权。

[许可边界](../../LICENSE_POLICY.md) · [安全](../../SECURITY.md) · [发行历史](https://github.com/styayur/pfgav/releases)
