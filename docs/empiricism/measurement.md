<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# PGI 0.2 · 风险诊断与证据

[Rules M00–M10 · 双语规则](../../pfgav/specification.json) · [Implementation · 实现](../../pfgav/measurement.py) · [Test cases · 测试样本](../../tests/test_measurement.py) · [Research limits · 研究局限](../foundation/research.md)

Begin with a current audit. Inspect `risks` and `gaps` together. An unprotected branch in a partially observed inventory belongs in both. Each failed unit identifies a repository ID, a locally declared case or the audit itself. A passing collection can expose a governance failure. The command keeps the original audit status and exit code. Invalid evidence exits 2. PGI has no authority over merges, assurance or releases.

先采集当前审计，同时查看 `risks` 和 `gaps`。例如，清单未读全却已证实存在无保护分支，该维度同时列为风险与缺口。失败项按仓库 ID、本地样本名或本次审计定位。采集通过时仍可能发现治理风险。命令保留原审计状态与退出码，证据无效时退出 2。PGI 不授予合并、组合验收或发行权限。

```sh
pfgav score .pfgav/audit.json --json
pfgav score .pfgav/audit.json --evidence receipts.json --json
```

## Reading the result · 解读结果

| Field | Meaning | 含义 |
| --- | --- | --- |
| `risks`, `failed_units` | A single confirmed counterexample gives FAIL, even with missing cases. No averaging across controls. | 单个已证反例即 FAIL，其他样本缺失也保留。各控制项不作平均。 |
| `maturity` | One rate per principle. For N expected units and S successes, use 100 × S / N only when N > 0 and all units are observed. Round to two decimals. M04 has no maturity interpretation. | 逐原则报告。预计 N 个样本，成功 S 个。仅 N > 0 且全部观测时计算 100 × S / N，保留两位小数。M04 不参与成熟度。 |
| `gaps`, `missing_units` | A missing observation, unknown population or empty denominator leaves the rate null. Preserve partial counts. A confirmed failure can coexist with a null rate. | 缺测、总体未知或分母为空时比率为 null，保留已观测计数。比率为空时仍可判明失败。 |
| `coverage` | 100 × dimensions with a rate / 10. This measures observation breadth. Inapplicable profiles and absent conditional requests stay visible as gaps with specific reasons. | 有比率维度数 / 10 × 100，度量观测广度。配置不适用、无条件请求时保留缺口与原因。 |
| `credibility` | DIRECT for facts collected by the client, LOCAL for supplied receipts, UNKNOWN with no observation. Inspect the actual source before reliance. | DIRECT 表示客户端直接采集，LOCAL 表示外部提供的本地回执，无观测为 UNKNOWN。采信前复核实际来源。 |
| `confidence` | SCOPED for complete direct observations, LIMITED for partial or local observations, UNKNOWN without an observation. These describe the inference boundary. No statistical confidence level has been calibrated. | 完整直接观测为 SCOPED，部分或本地观测为 LIMITED，无观测为 UNKNOWN。等级表示可推断范围，尚未校准统计置信水平。 |

Compare only matched scopes, policies, time windows, inputs and control inventories. Record scope changes separately. A higher rate after removing cases cannot establish improvement. PGI 0.2 supplies no cross-project total or ranking. Legacy Foundation snapshots retain their original PGI 0.1 arithmetic for verification. Collect a new audit to use 0.2.

仅比较范围、政策、时间窗口、输入与控制清单匹配的观测。另记范围变更。删减样本后比率升高无法证明改进。PGI 0.2 不提供跨项目总分或排名。历史 Foundation 快照沿用 PGI 0.1 原算法复核，使用新版需重新采集。

## Direct observations · 直接观测

| ID | Denominator and numerator | 分母与分子 |
| --- | --- | --- |
| M01 | All non-archived software and static-site repositories in a complete inventory. Count protected default branches at the observed heads. The flag gives no assurance about individual checks. | 完整清单中未归档的软件与静态站点仓库，统计观测时默认分支受保护的仓库数。保护标志不能证明具体检查通过。 |
| M04 | All conditional branch GET attempts, including retries and failures. Count validated cache hits. Report OBSERVED with `percent` and `hits`. A fresh response can be correct. | 所有分支条件 GET 尝试，含重试和失败。统计复验命中数，以 OBSERVED 报告 `percent` 和 `hits`。新响应也可能符合要求。 |
| M07 | One audit. A complete nonempty inventory within budget gives one success. Budget cutoff yields zero successes. Other incomplete reads, including throttling, remain UNKNOWN. | 一次审计。限额内取齐非空清单计一次成功。预算截断为零次成功。限流等其他缺测为 UNKNOWN。 |

## Local evidence · 本地证据

Supply a separate UTF-8 JSON file for one complete, current, single-repository snapshot. Before testing, review the population against an independent inventory. Preserve the plan digest and original inputs outside the result. After testing, check the repository ID, commit and receipt against each original source. Include every planned case, including failed and missing ones. Omit only the receipt for an unobserved case. An absent dimension stays UNKNOWN. Direct indicators cannot be replaced.

本地输入为独立 UTF-8 JSON 文件，限当前、完整的单仓快照。测试前用独立清单复核总体，在结果之外保存计划摘要及原始输入。测试后逐项核对原始来源与仓库 ID、提交和回执。清单须包含失败与缺测样本。未观测时仅省略相应回执。未声明维度保留 UNKNOWN。直接观测项不可覆盖。

Here is a minimal plan with no claimed observation. Run it from the directory containing the audit. It prints JSON. Keep the original manifest and add the observed receipts before evaluation.

以下最小计划没有声称任何观测。请在含审计文件的目录中运行并保存打印的 JSON。保留原清单，复核时加入实际回执。

```python
import json
from pathlib import Path
from pfgav import core

audit = core.load_snapshot(Path(".pfgav/audit.json"))
row, = audit["repositories"]
plan = {"M05": {"access-denied": {"injected": "restricted"}}}
print(json.dumps({
    "version": "0.2",
    "audit_digest": audit["digest"],
    "repository_id": row["id"],
    "sha": row["sha"],
    "manifest": plan,
    "manifest_digest": core.digest([row["id"], row["sha"], plan]),
    "receipts": []
}, indent=2))
```

Each `receipts` item has exactly five fields. The case name is a non-sensitive lowercase ASCII label matching `[a-z0-9][a-z0-9._-]{0,63}`. Keep credentials, raw logs and personal data out. Use one unique SHA-256 digest of the retained source record per receipt, encoded as 64 lowercase hexadecimal characters. Times use UTC `YYYY-MM-DDTHH:MM:SSZ`. The audit, observations and recorded schedule slots must be less than 24 hours old and cannot be in the future.

每项 `receipts` 恰有五个字段。样本名须为符合 `[a-z0-9][a-z0-9._-]{0,63}` 的非敏感小写 ASCII 标识。不得包含凭据、原始日志或个人信息。每份回执使用独立保留的原始记录摘要，SHA-256 为 64 位小写十六进制。时间以 UTC `YYYY-MM-DDTHH:MM:SSZ` 表示。审计、观测与已记录的调度时隙须在 24 小时内，不允许未来时间。

| Field | Source | 来源 |
| --- | --- | --- |
| `indicator` | Manifest key such as M05 | 清单指标键，如 M05 |
| `unit` | Case name such as access-denied | 清单样本名，如 access-denied |
| `observed_at` | Time of the original observation | 原始观测时间 |
| `receipt_sha256` | Digest of the original per-case evidence bytes | 单项原始证据字节的摘要 |
| `facts` | Object specified below | 下表所列事实对象 |

The table gives exact field names and examples of data types. For each indicator, N is the number of declared units. Count once per successful unit. Examples illustrate the format only.

下表给出字段名和类型示例。各指标以声明的样本数 N 为分母，每个成功样本计一次。示例仅用于说明格式。

| ID and unit | Plan for one unit | Receipt facts | Success condition · 成功条件 |
| --- | --- | --- | --- |
| M02 release path · 发行路径 | `{}` | `{"observer_connected":false,"outcome":"success","candidate_sha256":"…"}` | Require an isolated run. Count success with a candidate digest. A failure may provide null for the digest. 隔离运行成功且有候选制品摘要。失败时摘要可为 null。 |
| M03 credential or job · 凭据或作业 | `{"role":"observer","allowed":["issues:read"]}` | `{"effective":["issues:read"]}` | Effective scope and level within plan. An observer may only read. Compare executor grants by read < write < admin, once per scope. 实际授权不超计划。观察者仅可读，执行者逐范围比较授权等级。 |
| M05 injected gap · 注入缺口 | `{"injected":"restricted"}` | `{"reported":"RESTRICTED"}` | A restricted read must yield RESTRICTED. Network, rate_limit and incomplete faults must yield UNKNOWN. 受限访问须报告 RESTRICTED，网络、限流、数据残缺须报告 UNKNOWN。 |
| M06 scheduled slot · 定时任务时隙 | `{"due":"…","window_seconds":300}` | `{"run_id":17,"event":"schedule","started":"…","attempt":1,"outcome":"success"}` | First scheduled attempt succeeds and starts 0 to window_seconds after due, inclusive. Require a unique run ID. 首次定时运行成功且在预定起点至截止时刻内启动，运行 ID 不重复。 |
| M08 independent check · 独立检查 | `{"inputs_sha256":"…"}` | `{"inputs_sha256":"…","baseline_ok":true,"outage_injected":true,"after_ok":true}` | Healthy baseline with matching inputs and confirmed outage. Count checks still passing. 相同输入、成功基线且已注入中断，统计仍通过的检查。 |
| M09 authorized stop · 授权停止演练 | `{"limit_ms":500}` | `{"elapsed_ms":350,"stopped":true}` | Confirmed stop by the deadline. A pending stop is unknown before the deadline and fails at expiry. 期限内确认停止。尚未停止时，到期前未知，到期即失败。 |
| M10 native capability · 原生能力 | `{"inputs_sha256":"…"}` | `{"inputs_sha256":"…","baseline_ok":true,"detached":true,"after_ok":true}` | Healthy baseline with matching inputs and confirmed detachment. Count capabilities still passing. 相同输入、成功基线且确认已脱离，统计仍通过的能力。 |

- M02 accepts `success` or `failure`. M03 roles are `observer` and `executor`. An empty grants list means a confirmed absence of grants. Omit the receipt when grants cannot be read.
- M05 uses `restricted`, `network`, `rate_limit` or `incomplete`. Record RESTRICTED, UNKNOWN, PASS, FAIL, BLOCKED, PARTIAL, NOT_APPLICABLE or OMITTED. An observed omission fails the case.
- M06 accepts `schedule`, `manual` or `workflow_dispatch` and `success`, `failure` or `cancelled`. The window spans 1–86400 seconds. A retry, manual substitution or late start fails the case. A missing receipt keeps the rate unknown.
- M02, M08 and M10 require evidence of the intervention. Reject mismatched inputs or missing baselines where required. An unperformed drill has no receipt.

M02 结果取 `success` 或 `failure`。M03 角色取 `observer` 或 `executor`，空列表表示已证实没有授权，读不到权限时省略回执。M05 的 OMITTED 表示已确认漏报，判为失败。M06 启动窗口为 1–86400 秒，重试、人工替代或迟到均失败，缺回执时保留未知。M02、M08 和 M10 须证明实际实施了演练。输入不匹配或缺必需基线时拒收，未执行时不提供回执。

The evaluator rejects duplicate JSON keys, unplanned cases, duplicate receipts and mismatched bindings. It returns the audit, manifest and evidence digests. Compare them with separately retained materials. The evaluator reads no external receipt files and cannot authenticate the supplier, detect a rewritten source and manifest together, or prove that all applicable units were declared. Keep these observations local and review the sources before acting.

评估器拒绝重复 JSON 键、清单外样本、重复回执与绑定冲突。输出的审计、清单与证据摘要须与独立留存材料比对。评估器不读取外部回执原件，无法认证提供方、识别原始材料和清单同时被改写，或证明清单完整。请在本地保管材料，行动前复核来源。
