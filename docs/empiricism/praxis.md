<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Praxis 0.4 · From finding to verified change

[中文](#中文操作指南) · [Contract](../foundation/pfgav.json) · [Client](../../pfgav/USAGE.md) · [Operator source](https://github.com/styayur/pfgav/tree/v0.4.0/praxis)

## First proposal

Keep the anonymous client and its saved observations. Earlier snapshot and portfolio formats require no migration. A public audit identifies the repository ID, protected head and gaps. A gap alone never justifies a patch. Bind the current owner ID, source file and corroborating evidence to that same revision. For example, inspect the README and the existing private reporting route. Substitute the reviewed public inputs for these demonstration values.

```python
import json
from pathlib import Path
import time
from pfgav.praxis import proposal, validate

finding = dict(repository="example/demo", owner_id=1, repository_id=2, base="a"*40,
    observed=int(time.time()), recipe="security-link", path="README.md", text="# Demo\n",
    source="Report privately", authority="maintainer", checks=["verify"], merge=False)
Path("finding.json").write_text(json.dumps(finding), encoding="utf8")
assert validate(proposal(**finding))["risk"] == "LOW"
```

```sh
pfgav remedy finding.json --output plan.json
pfgav preview plan.json --json
pfgav gui --remediation plan.json
```

Open Remediation to read the patch. An operator status export can replace the plan. The audit and export are independent local records. Match identities and revisions yourself. Neither display nor digest proves authorization. Treat files as sensitive because previews include source context. The [finding](../../pfgav/schemas/finding.schema.json) and [plan](../../pfgav/schemas/remediation.schema.json) schemas define structure. Python validation checks additional invariants. The executor rebuilds the proposal from live inputs.

## Adapter inputs

Use UTF-8 and preserve line endings. Every adapter modifies one existing file. Supply the entire input in `text`. Only the security link permits a separately granted native merge. All other proposals stop for human review. Never execute untrusted PR content in a privileged context.

| Recipe | Target and evidence | Constraints |
|---|---|---|
| security-link | README.md and the existing SECURITY.md | Confirm private instructions first. Append a single link only when absent. |
| release-link | README.md or README.zh-CN.md and GitHub Latest tag | One Markdown /releases/tag/vX.Y.Z link, old and new tags. |
| action-pin | .github/workflows YAML and confirmed upstream commit SHA | One standalone uses line. Same action. Review both full pins and compatibility. No new workflow permission. |
| ci-path | Same workflow scope and content of the correct lock file | One cache-dependency-path. Use a reviewed package-lock.json, Cargo.lock or uv.lock path. |
| baseline | evidence/baseline.json and THIRD_PARTY_NOTICES.md | One reviewed dependency-notices receipt. Existing license terms, package graph and compatibility review remain separate. |
| evidence | evidence/evidence.json and audit.json | Collapse stale or repeated audit receipts. No changes to the underlying audit. |

For the middle three supply `change` with `old` and `new` strings. Receipt files are arrays of objects with `subject` and `sha256`. The deployment's [incremental review](consolidation.md) retains its own package, notice and source checks. An input digest cannot grant rights. Reject ambiguous, missing or conflicting evidence. For a new adapter add a constrained transformation, host-side source verification, a schema and negative tests before considering an allowlist entry.

## Operator contract

Run a trusted checkout with Python 3.11+, Git, OpenSSH and a repository-scoped GitHub CLI login. The operator package is outside both Python distributions. Keep trust and state in separate protected directories outside any checkout. Keep the system clock, executable search path and host account trusted. Use one persistent state directory on a single host for all writers. The OS lease is released on process exit. Cross-host mutual exclusion requires external coordination. Native strict branch checks, exact head comparisons and Git object checks guard against competing changes.

1. The independent authority reviews the canonical JSON bytes from `pfgav.praxis.canonical(plan)`, scope, author, repository IDs, policy and original evidence. Requests expire exactly one hour after observation. Keep its private key off the executor. The authority provisions an OpenSSH allowed_signers file and a policy.json containing version 1, a revoked array and an allow object keyed by exact plan ID. Each value copies exactly the fields below. No wildcard, inherited observation authority or built-in grant exists.
2. Sign those canonical bytes offline with `ssh-keygen -Y sign -n pfgav-praxis-v1 -f KEY request`. Install the detached signature as PLAN_ID.sig in the trust directory. The principal must equal the plan's authority. Revoke by adding the plan ID or principal to revoked, or remove the signer. Keep policy updates atomic. The operator reads policy before every mutation. A write already accepted by the host cannot be revoked retroactively.
3. The default tier allows preview only. A review grant permits branch, commit, pull and withdrawal. A merge grant also covers squash and an inverse PR. The current merge adapter requires a protected main branch, enforced strict classic checks bound to GitHub Actions and PR review controls. Unsupported protection, forks, archives, mirrors and private repositories fail closed. Do not broaden grants to make a run pass.

```text
repository owner_id repository_id authority recipe scope operations base evidence checks
```

```sh
python -m praxis authorize plan.json --trust TRUST --state STATE
python -m praxis execute plan.json --trust TRUST --state STATE
python -m praxis status plan.json --trust TRUST --state STATE > status.json
python -m praxis verify plan.json --trust TRUST --state STATE
python -m praxis rollback plan.json --trust TRUST --state STATE
```

The Python equivalent is `praxis.engine.run(plan, Path("STATE"), Path("TRUST"), action)`. Use status for offline inspection. Use execute again after a CI completion or transport recovery. Verify reads the remote and records local evidence only. WAIT and REVIEW_READY leave work outstanding. VERIFIED requires a new read of the protected commit, exact single-file delta, blob bytes, parent and successful main checks. Native CI runs the tests. A failed pre-merge check withdraws the exact proposal on execute. Failed post-merge CI initiates an inverse PR subject to the same gates. Retain unmerged refs for inspection. If content, baseline, policy or rollback evidence is unsafe, preserve the journal, stop and resolve the conflict. Never reset main. PAUSED and STOPPED require reconciliation before retry. An intent with no observable result blocks a second write. Preserve the SQLite ledger and lease files across restarts. Investigate expired or ambiguous tasks with the owner before starting another plan for that subject.

### Optional branch retirement

Use `python -m praxis.cleanup preview plan.json STATE TRUST` after a verified merge. Review outstanding cross-repository uses and dependencies independently. Only the exact unprotected Praxis branch with identical integrated tree, unchanged main and no open dependent PR qualifies. The authority must also list the canonical receipt digest in the policy's cleanup array, permit namespace pfgav-cleanup-v1 and supply a detached signature named DIGEST.sig for the canonical receipt. Replace preview with retire or restore under the same short-lived authority. The bare recovery copy is verified before removal. A pre-push hook checks the advertised old object before Git's ref transaction. Keep the recovery copy. An uncertain result needs manual read-back. Default branches, unrelated branches and automatic bulk cleanup are excluded.

## Measurement

Use `pfgav.praxis.benchmark(rows, "field")` or the separate isolated population. A row represents one deduplicated subject. Supply Boolean eligibility fields planned, negative, executed, rollback and repeated, and adjudications correct, incorrect, verified, restored and extra_write where observable. Include elapsed_seconds, requests, job_seconds, cache_saved, interventions, charge and comparable risk_before and risk_after counts. Unknown outcomes have no denominator contribution. Keep unknowns and coverage explicit. Measure false positives against audited negatives. Never infer cost savings from a cache hit or a synthetic drill. The reference watchdog retains scheduled windows, advisory fingerprints and patch changes. Recheck changed subjects on receipt or CI events. Manual runs cannot satisfy M06.

## 中文操作指南

保留现有快照。按同一提交核对仓库 ID、所有者、保护状态、目标文件和佐证，再采用上面的示例生成计划。旧快照无需迁移。公开安装包仅生成、检查和浏览计划。用 `pfgav gui --remediation status.json` 查看待处理范围、补丁、申请的授权和操作记录。审计文件与整改导出各自独立，须核对对象及版本。预览含源码上下文，请按原材料的保密要求存储。

六类适配器分别处理安全政策链接、最新版本链接、同一动作的固定提交、CI 缓存锁路径、已审核的依赖通知摘要及重复或过期的审计摘要。仅安全政策链接可另授合并权。其余止于待审 PR。摘要记录不代替依赖兼容性、发行或许可审查。不修改许可证、安全设置、授权规则和必要检查。

执行层仅随可信源码提供。按上文在独立目录保管策略、签名和状态，运维进程不得持有授权私钥。逐项批准完整计划、输入摘要和仓库身份，签名自观察起一小时内有效。撤销时将主体或计划 ID 加入 revoked。所有执行进程共用同一台主机的持久状态目录。多机需要额外协调。不得通过删除日志重试。

按顺序核验授权、执行、导出状态和独立复验。CI 完成、限流解除或连接恢复后用同一计划继续。每次写入先记意图再回读。未能证明上次动作的结果时停止。PR 失败撤回提案，合并后检查失败通过逆向 PR 回滚，仍需全部原生检查。漂移、授权失效、回滚失败及不可信证据均需停手。可选清理仅针对已核实合并的本工具分支，另需排查外部依赖、签名和可恢复镜像。

实证按现场和隔离样本分列，保留每个比率的分子、分母和范围。缺少负样本无法判断误报率，未发生回滚无法判断现场回滚成功率。风险只比较相同问题的前后变化，不作项目排名。自然调度坚持原窗口，手动补跑单列。
