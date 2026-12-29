<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Public reference audits · 外部公开实证

[Empiricism](README.md) · [PGI definitions / 指标定义](measurement.md) · [Cohort / 参考集](reference.json) · [Workflow / 工作流](../../.github/workflows/reference.yml)

The reference set covers individuals, organizations, educational examples, shared templates, a multilingual manual, libraries, large runtimes and an archived application. The groups follow file order and split the request budget. Their order has no quality meaning. This is a convenience sample. It cannot establish population statistics, contribution patterns or engineering maturity for any repository.

参考集涵盖个人和组织、教学示例、社区模板、多语种手册、程序库、大型运行时及归档应用。文件顺序只用于分组和分摊请求预算。样本有意覆盖可能存在不同贡献方式的项目，不能据此推断贡献模式、工程成熟度或总体统计分布。

## Run and verify · 运行与复验

Run from the reviewed source root with Python 3.11 or later. Use fresh output paths. With the client installed, the original `python scripts/reference_audit.py NEW_DIRECTORY` command also runs all twelve samples with a single shared budget. An uninterrupted full run uses 60 GET attempts before retries. On a shared network, reserve capacity or run the groups in separate quota windows. Keep the original failed attempt when retrying.

请在已核验的源码根目录使用 Python 3.11 或更高版本执行。每组使用新目录。已安装客户端时，原命令仍可一次采集全部样本，正常情况下共 60 次 GET，重试另计。共享出口可分时采集，重试时保留失败记录。

```sh
python -m scripts.reference_audit group-1 --group 1 --budget 30 --pagination
python -m scripts.reference_audit group-2 --group 2 --budget 30 --pagination
python -m scripts.reference_audit group-3 --group 3 --budget 30 --pagination
python -m scripts.reference_audit group-1 --replay
python -m scripts.reference_audit group-1 --combine group-2 group-3
```

The manual workflow runs the three groups independently on protected main. It uses checkout with persistence disabled and the anonymous client, without API credentials. Each group retains `cohort.json` and the available cold and warm snapshots, including partial observations. Record the source commit, workflow run, attempt, artifact IDs and external SHA-256 digests before trusting the results. Download each artifact into its own directory. Replay within the client's 24-hour freshness window. The combined check requires all three distinct groups, the same collector version and reference digest, two pages per group and twelve complete matched pairs. Expired snapshots stay historical. A local digest can detect corruption but cannot authenticate a producer.

受保护主线允许手动触发三组并行作业，不持久化检出凭据。客户端匿名读取，保留每组摘要与已获取的快照。验收前应独立记录提交、运行、尝试序号、制品 ID 及外部 SHA-256。三组分别解包，在 24 小时有效期内离线重放。合验要求三个不同组别、相同采集客户端版本和参考集摘要、每组两页探测以及全部 12 对完整匹配的快照。过期证据仅供历史复核。本地摘要可识别损坏，不能证明产出者身份。

## Evidence and limits · 证据及边界

- Each sample checks the repository ID, canonical path, visibility, owner type, primary language and size. One preflight GET precedes the two cold and two warm requests. The warm audit rechecks repository identity and conditionally reads the branch when a validator exists. A 304 consumes an attempt. Cost summaries separate preflight, cold and warm requests, retries, conditional reads, hits and elapsed milliseconds. Summed request-phase times exclude file handling and cannot measure parallel wall time or a bill.
- The optional pagination probe reads two one-item owner pages from the first organization in each group, validating distinct public IDs. This adds two requests per group before retries. These extra IDs never enter the evaluated scope. Exercise full-page drift, loss, throttling and transport failures separately with the [core tests](../../tests/test_pfgav_core.py) and [reference tests](../../tests/test_reference_suite.py).
- A changed head is inconclusive. A changed observation on the same bound revision fails. Identity drift, quota exhaustion, missing responses and restricted access retain their own evidence. A successful pair confirms scoped repeatability. It cannot clear an independent release or portfolio gate.

每仓先核对 ID、正式路径、可见性、所有者类型、主要语言与规模，随后各执行两次冷读与热读请求。热读重新核验身份，有验证器时进行条件请求。304 计入开销。摘要分开报告预检、冷读与热读的请求数、重试、条件请求、复用与耗时。分阶段时间之和不含文件操作，不能换算并行总时长或费用。每组另外向首个组织匿名读取两页，每页一条，核对两个公开 ID 互异，且不扩大评价范围。完整分页、漏页、限流及外部故障需结合故障注入回归。提交在两次读取间发生变化时，结果不可判定。同一绑定修订上的事实冲突判失败。重复性验收通过不替代产品和项目组合门禁。

| PGI | Interpretation | 适用性 |
| --- | --- | --- |
| M01 | No protection requirement is assumed for the public and archived profiles. The branch flag remains available. | 公开、归档配置未声明保护要求。保留保护标志，缺少适用控制不扣分。 |
| M02, M03 | Independence and effective permissions require local receipts. | 独立性与实际权限需本地回执。 |
| M04 | Conditional GETs describe collector reuse. A new response can be valid. | 条件请求衡量采集复用。没有验证器时保留空分母。 |
| M05, M06 | Fault handling and natural scheduling require declared populations and run evidence. | 缺测处理与自然调度均需已声明总体和运行证据，低活跃度不代表逾期。 |
| M07 | Budget completion concerns this collector and scope. | 预算只评价本次采集及其范围。 |
| M08, M09, M10 | Outage, stop-time and removal tests require independent controlled runs. | 故障、停机时限及可去除性需受控实测，网络耗时不能充作运行回执。 |

Every snapshot preserves all ten states, denominators, evidence gaps and reasons. Compare the observed size range with request counts and elapsed times. Missing language, low activity, small size, absent local evidence or an archived lifecycle cannot establish poor engineering. Neither popularity nor commit frequency enters the decision. No cross-project score is computed.

所有快照均保留十项状态、分母、缺口与原因。对照实测规模范围及各仓开销分析采集成本。语言为空、活跃度低、体量小、本地证据缺失或项目归档均不能证明工程质量低下。评价不采用知名度、Star 数或提交频率，不计算跨项目总分。
