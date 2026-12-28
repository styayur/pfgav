<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Portfolio Assurance VII

[Minimum gates G1–G9](../automation.md#minimal-assurance-policy-v1) apply to the public portfolio. [F1–F14](../foundation/acceptance.md) and Empiricism acceptance apply to PFGAV. [Assurance VI](../foundation/experience/observations.json) remains BLOCKED. The experience register is frozen.

## Operator follow-up

1. Install [development requirements](../../requirements-dev.txt) in an isolated checkout. Use an existing GitHub CLI login with public metadata, Actions and Dependabot read access. Keep operator JSON outside the checkout and out of public artifacts.
2. Await the scheduled [public audit](../../.github/workflows/portfolio-audit.yml) or dispatch it on main. Verify completion with `python scripts/accept_audit.py RUN_ID` before main advances. Retain the receipt, verified artifact and any new failures.
3. Run `python scripts/assurance_vii.py --output ../follow-up.json` with a fresh filename. If the Foundation artifact has expired, pass `--baseline PATH` pointing to the original ZIP from [run 52327912193](https://github.com/styayur/pfgav/actions/runs/52327912193). The script checks its pinned SHA-256. That archive supplies only the historical comparison rows. The live public ID list must match the reviewed scope before and after collection. An identity change requires inventory review.
4. Reconcile original workflow IDs against current receipts. Require the expected event and default head for required CI. Retain missed slots and check the next natural event against the repository cron and grace period. A successful dispatch can establish service recovery only. Verify Dependabot runs by directory and inspect product locks and native checks. Reconcile alerts by repository ID and alert number against the restricted operator record. Unavailable reads yield null counts. An absent open alert needs a detail read to distinguish fixed, dismissed and other states.
5. Use the [daily watchdog](../../.github/workflows/assurance-watchdog.yml) for changes and the weekly audit for full workflow coverage. On advisory changes, updated locks, changed permissions, missed deadlines or failed checks, repeat the reads. New patches and advisory withdrawals call for reassessment. Confirm the dependency graph and native checks on the candidate. Inspect shipped artifacts separately.
6. Assemble dated evidence for release IDs, tags, commits, assets, deployments and retained warnings. Reuse prior download checks only after verifying their manifest and identical bindings. Re-fetch changes anonymously and verify available publisher checksums. The follow-up script records observations and cannot award a G1–G9 verdict.

## 运维复核

从当前主线验收公开审计包，以实采清单确定范围。冻结的 Foundation 回执仅用于逐项追踪旧异常。上述脚本使用现有只读访问，结果含受限告警索引，应存入仓外的新文件。保留每一项原运行 ID、尝试次数、提交、定时时窗及异常。手动运行不补自然调度。按仓库 ID 和告警号逐项核查，读取失败保留未知，告警消失须查明原因。日常 Watchdog 跟踪信号变化，周审计补足新工作流。上游修复、撤回公告或锁文件变化后，重新核对产品原生检查和已发布制品。

OPin 的 PR、分支和 SHA 只用于身份核对，无清理授权。LGXT-Assistant 历史 APK 维持禁装，whinset 与 compoto 草稿保持原状，历史许可材料保留。交付时另核验下载件、生产部署和历史警示，依据 G1–G9 独立判定组合状态。Assurance VI 的 BLOCKED 与知识库冻结均保留。
