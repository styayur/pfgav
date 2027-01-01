<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->
# PFGAV public audits

Install from a trusted checkout with Python 3.11 or later. Run the following in a fresh directory after installation.

```sh
pfgav doctor
pfgav discover octocat/Hello-World --json
pfgav init octocat/Hello-World
pfgav audit
pfgav verify
pfgav score
pfgav report --json
pfgav gui
```

The observer makes anonymous GET requests to GitHub. It ignores GitHub tokens. No repository, account, check or approval changes. The GUI serves local evidence at `http://127.0.0.1:8765/`. Use `--port 0` for an available port. Stop it with Ctrl+C.

## Choosing the scope

- `pfgav audit OWNER/REPO` checks one public repository. `pfgav audit OWNER` requests that owner's public list, then checks each observed default branch. It does not add anything to a saved scope.
- `pfgav init` writes a blank review plan and configuration to `.pfgav/config.json` without network access. Supply a target to prepare a populated configuration. Incomplete discovery leaves the file unwritten. Use `--output PATH` for a new location. Existing configurations are preserved.
- `pfgav audit` uses the local configuration. `--config PATH` selects another. Only explicitly configured repositories are queried. Review each name and numeric ID before accepting a rename. An empty configuration cannot start an audit.
- `pfgav audit OWNER --scope PATH` compares a complete public inventory against a JSON object mapping names to numeric IDs. A mismatch blocks acceptance. In the reference checkout run `pfgav audit styayur --scope policy/observation-scope.json --admissions policy/repository-admissions.json` for the reviewed portfolio. Additional public repositories never acquire grants or profile checks through discovery.
- `pfgav audit OWNER/REPO --contract PATH` reads a [governance contract](../docs/foundation/contract.schema.json), applies its profile and caps GET attempts at its cost limit. The entire contract affects the cache key. Product-specific builds and compatibility promises remain subject to native checks.

A local subset can contain just one public ID.

```json
{
  "owner": "octocat",
  "repositories": {"Hello-World": 1296269},
  "profiles": {"Hello-World": "public"},
  "budget": 10
}
```

The default `public`, `documentation` and `experiment` profiles observe identity, default head and protection. `software` and `static-site` require an active repository with observed branch protection. `archived` requires the archive flag. No profile infers a test result or complete security assessment from these facts.

## Evidence and decisions

`audit --output PATH` saves a snapshot, replacing the previous audit at that path. The default is `.pfgav/audit.json`. Keep the directory local. Supply a snapshot path as the optional argument to `verify`, `score`, `report` or `gui`. Re-run the audit to refresh expired evidence. The GUI refuses invalid snapshots.

Each audit refreshes identity and revalidates the branch endpoint. A cached head and protection flag require a matching public identity, profile, branch, contract, budget, policy, tool and Python environment, a valid snapshot less than 24 hours old, and GitHub's HTTP 304. A failed request leaves evidence unavailable. SHA-256 covers canonical sorted compact JSON excluding the top-level `digest`. Integrity checks cannot authenticate a producer. Use snapshots from trusted local collection only.

`--budget N` bounds GET attempts, including pagination, conditional reads and retries. The default is 60 or a lower configured limit. Requests time out after eight seconds of socket inactivity. One retry is allowed on transient failure. Rate limits and three consecutive exhausted network retries stop requests. Coverage records the observed or configured denominator. If discovery fails mid-page sequence, additional identities may be missing.

Use `--blockers PATH` to include a JSON list of owner-reviewed, current external advisory observations. Each entry requires a public `repository_id` in this audit, a `GHSA-xxxx-xxxx-xxxx` identifier under `advisory`, a `gate` from G1 to G9, the affected positive integer `run_id` and `observed_at` in UTC (`YYYY-MM-DDTHH:MM:SSZ`, under 24 hours old). This input can block a gate. It cannot clear a risk. Verify the advisory and run independently before supplying the file.

| Exit | Meaning |
| --- | --- |
| 0 | Scoped observation or local operation completed |
| 1 | Partial, including rate limits or missing evidence |
| 2 | Invalid arguments, configuration or local evidence |
| 3 | Access restricted |
| 4 | Scope drift, failed profile requirement or recorded external blocker |

Use `--json` for machine-readable output. Offline commands retain the audit exit status even when snapshot integrity verifies. Collector health, per-repository observations, coverage, portfolio assurance, external blockers and release eligibility are independent. The public CLI cannot establish the full [nine-gate assurance decision](../docs/automation.md#minimal-assurance-policy-v1) or issue release approval.

## Empiricism

New audits write schema 2 under policy empirical version `empiricism-0.2`. The 24-hour freshness limit still applies to reading schema 1. Archive any old file you need before collecting to the same path. Cache validators never cross policy versions. Schema 2 replaces the aggregate PGI score and interval with per-dimension maturity, risks, gaps, coverage and credibility. `pfgav score --evidence PATH --json` adds [local receipts](../docs/empiricism/measurement.md) in memory for a complete single repository. Direct observations take precedence. Opening the GUI displays the original snapshot.

`requests` counts every GET attempt for the audit. `conditional` counts attempts supplying a validator, including retries and errors. `cache_hit_pct` is 100 × verified 304 responses / conditional attempts, or null without a denominator. A hit still makes a network request. `elapsed_ms` measures monotonic collection time through the last read, including cache validation, excluding report serialization.

Run `pfgav costs OWNER/REPO RUN_ID --json` for the latest attempt observed at lookup. This sums timed, completed, non-skipped jobs, including failed jobs. Parallel runtime adds across jobs. A missing page or unfinished job produces partial evidence. The command ignores logs and makes no price assumptions. `billed` stays null until an operator supplies an exact charge via `--billing FILE` for a fully observed attempt. Required fields are numeric repository_id, run_id and attempt, the head sha, currency (three uppercase letters), nonnegative integer amount_micros in millionths of that currency and receipt_sha256 (lowercase hex). A confirmed match outputs only `LOCAL_RECEIPT_MATCHED`. Read the observed amount in the local record or use the Python API `pfgav.costs.local_charge(observation, billing)` in memory. Retain and verify the underlying receipt separately. This is a local claim, unauthenticated by GitHub. Keep billing data private.

## Generality

See [portable contracts and the Python API](https://github.com/styayur/pfgav/blob/main/docs/empiricism/generality.md).
Review the scope after migration. Keep a trusted copy of the plan. A cache file is optional.

```sh
pfgav migrate .pfgav/config.json --output plan.json
pfgav policy plan.json
pfgav batch plan.json --output cold.json
pfgav batch plan.json --cache cold.json --output warm.json
pfgav verify warm.json --plan plan.json
pfgav compare cold.json warm.json --json
pfgav export warm.json --output evidence.json
pfgav gui warm.json
```

## Consolidation

Use `audit OWNER --workers 2` to overlap branch reads within the same budget (1–4 workers).
Use `schedule AUDIT WORKFLOW_ID RUN_ID DUE_UTC WINDOW_SECONDS --output SLOT.json`
and `score AUDIT --evidence SLOT.json` for a predeclared natural slot. Keep the original
run and review its schedule, SHA and identity. A manual dispatch supplies no receipt.
See [the drill and migration notes](https://github.com/styayur/pfgav/blob/main/docs/empiricism/consolidation.md).

## Praxis 0.4

Use a reviewed JSON finding and a fresh output filename. The commands work offline.
使用已审阅的发现 JSON 和新的输出路径。以下命令均可离线运行。

~~~sh
pfgav remedy finding.json --output plan.json
pfgav preview plan.json --json
pfgav gui --remediation plan.json
~~~

Open **Remediation** to inspect the proposed diff and requested authority. Supply a status export
in place of the plan to inspect its history. The local viewer never accepts credentials or applies a patch.
See the [operator guide](https://github.com/styayur/pfgav/blob/main/docs/empiricism/praxis.md).
在 Remediation 页核对差异和请求的授权。改传状态导出文件即可查看历史。界面不接收凭据或应用补丁。


## Review public text from a checkout

With Git installed, run `python -m pfgav editorial audit.json clones --policy review.json --output first.json` from trusted source. Each clone in `clones/` must use the repository name and contain the commit in the verified audit. For the next snapshot add `--baseline first.json` and choose a fresh output path. Use `--json` to see the findings. To track full reads separately, save `{}` in a private file named `reading.json` and add `--reviews reading.json`. Look under `projects[].reading` for each item and `reading.pending` for the totals. See the [charter and policy format](../docs/foundation/editorial.md) for coverage, exceptions and review limits.

在可信的源码目录中运行上面的命令。每个本地副本以仓库名命名，并包含已核实快照中的提交。用新的输出文件名保存每次结果。第二次运行可附加 `--baseline first.json`。即使没有新增错误，也要复查 `open_errors` 和未读项目。要单独跟踪全文审读，请将 `{}` 写入私有文件 `reading.json`，再加上 `--reviews reading.json`。逐项记录见 `projects[].reading`，待审数量见 `reading.pending`。

For an offline review of one or more histories, add `--evidence inputs.json`. Use an object keyed by the numeric repository ID with a `head` matching the verified snapshot. Supply PR titles, release bodies or protected commit IDs only for projects you intend to check. Keep the input private. The [bilingual guide](../docs/foundation/editorial.md) describes the limits of this check.

如需检查历史，添加 `--evidence inputs.json`，用仓库永久 ID 对应快照里的完整 `head`。只填写本次要复查的项目。输入可能含有发行草稿、标题和历史标识，请仅在本地保存。详见[双语指南](../docs/foundation/editorial.md)。
