<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Research and limits · 研究依据与局限

## Published observations · 已发表的观测

[Chakraborti et al., CHI 2024](https://doi.org/10.1145/3613904.3641980) studied 208 Apache Incubator projects. More written policy on a topic did not correspond to more observed governance activity on that topic. Their data concern communities in one foundation. They cannot establish how a single maintainer or an agent will behave.

该研究覆盖 Apache 孵化器的 208 个项目。某议题的成文规则更多，并未对应更多相关治理活动。研究对象限于同一基金会的社区，无法据此推断单一维护者或 Agent 的行为。

The [CeBASE report](https://www.cs.umd.edu/users/basili/publications/journals/J84.pdf#page=2) describes changes in defect rates and development costs over time in a particular software engineering laboratory. These historical comparisons provide a case for studying feedback cycles. They cannot predict a savings percentage for PFGAV.

CeBASE 报告记录特定软件工程实验室的缺陷率与开发成本随时间变化。这些历史对照提供了反馈循环的研究案例，无法预测 PFGAV 的节省比例。

## Methods borrowed · 借鉴的方法

| Source | Use in PFGAV | 采用范围 |
| --- | --- | --- |
| [Goal Question Metric](https://www.cs.umd.edu/~basili/publications/technical/T89.pdf) | Define the decision and question before selecting a proxy. M01 tests a branch flag, leaving actual provider coverage for separate verification. | 先明确决策和问题，再选代理指标。M01 测保护标志，检查提供方覆盖另验。 |
| [Quality Improvement Paradigm and Experience Factory](https://www.cs.umd.edu/users/basili/publications/journals/J84.pdf#page=2) | Capture context, run a change, inspect outcomes and retain lessons with conditions for reuse. | 记录情境、执行变更、复查结果并保存带有复用条件的经验。 |
| [SPACE](https://www.microsoft.com/en-us/research/publication/the-space-of-developer-productivity-theres-more-to-it-than-you-think/) | Inspect dimensions separately. A count of API calls cannot represent developer productivity. | 分维度查看。API 调用次数无法代表开发者生产力。 |
| [Principles of Chaos Engineering](https://principlesofchaos.org/) | Define expected steady behavior and bound fault impact. Use isolated fixtures for interruptions and denials. | 先定义预期稳态，再约束故障影响。中断和拒绝仅在隔离夹具中演练。 |
| [OpenSSF Scorecard](https://scorecard.dev/) | Inspect concrete automated security signals and identify what each misses. Keep security decisions independent of PGI. | 查看具体自动化安全信号及其局限，安全判定独立于 PGI。 |

## Design decisions · 本框架的选择

The ten [principles](../../pfgav/specification.json), the single owner’s approval boundary and the historical PGI 0.1 weights are PFGAV design decisions. These sources supply neither a validation of those weights nor an endorsement of PFGAV.

十项原则、单一主人的认可边界及 历史 PGI 0.1 等权方案由 PFGAV 自行提出。以上资料未验证这些权重，也未为 PFGAV 背书。

PGI 0.2 reports separate diagnostic dimensions. The reference cohort tests client behavior and cannot establish a causal link to governance outcomes.

PGI 0.2 分维度诊断风险。参考样本用于测试客户端行为，无法据此推断治理效果的因果关系。

## Open hypotheses · 待验证假设

- Revalidating unchanged inputs may lower cost while preserving decisions. Compare matched full and incremental audits with the same policy, fixtures and environment. Report divergence, network calls, elapsed time and human review time.
- An optional observer may reduce the impact of outages. Compare the same native checks and candidate builds with and without observer access. Record both failed and missing outcomes.

复验未变输入或许能在保持判定一致的同时减少成本。用相同策略、夹具和环境对照全量与增量审计，记录判定差异、网络请求、耗时与人工复核时间。可选观察器或许能减轻中断影响。对照有无观察权限时的同一组原生检查与候选构建，同时记录失败和缺失。单次演练无法证明这两项一般性假设。
