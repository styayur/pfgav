<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Consolidation 0.2.1

[Foundation](../foundation/acceptance.md) and [Empiricism](README.md) still apply. Record each candidate and both public readbacks separately. Preserve Assurance VI and VII as BLOCKED. Recheck the portfolio independently. Neither an observed metric nor an external project's outcome grants release authority.

保留 Foundation 和 Empiricism 全部门禁。候选、公开渠道和组合独立核验。Assurance VI、VII 保持 BLOCKED。观测到真实失败不会自动阻止采集器发行，错误报告或掩盖失败则阻止发行。

| ID | Check | 核验 |
| --- | --- | --- |
| C01 | Replay the anchored notice and dependency reviews. Reject missing or altered evidence. | 复验许可变更链，拒绝缺项与篡改。 |
| C02 | Match natural slots to the observed commit. Preserve late runs, unknowns and retries. | 按提交、定时窗和首次尝试复核。 |
| C03 | Run the 2,000 ms stop drill with a positive control and explicit refusal. Keep the control timing. | 记录对照耗时，按原期限验证退出与连接拒绝。 |
| C04 | Exercise concurrent quota cutoff, invalidation and outage isolation. | 并发限额、证据失效、故障隔离。 |
| C05 | Recheck scoped audit, watchdog and Project preview on main. | 验收主线审计、看门狗及项目同步预演。 |
| C06 | Compare exact packages and check provenance and anonymous installation after release. | 分发前后比对，核验来源与匿名安装。 |

## Observation

Use `pfgav audit OWNER --workers 2` for a bounded branch scan. The default is one worker, the maximum four. Retries share one request budget. Already started requests can finish after a throttle. Use one client per independent audit. Partial, mismatched and expired caches cannot supply a hit. Keep the previous output separately when retaining history.

使用 `pfgav schedule AUDIT WORKFLOW_ID RUN_ID DUE_UTC WINDOW_SECONDS --output SLOT.json` 采集一个已审时隙，随后执行 `pfgav score AUDIT --evidence SLOT.json`。DUE_UTC 形如 2026-12-28T16:17:00Z。先根据目标工作流的 cron、时区和既定宽限期确定窗口，勿按结果选时。单次采集不代表日历覆盖率。

Use a fresh single-repository audit and a predeclared UTC slot. Only a completed scheduled run at that repository, workflow and revision supplies a receipt. A late start, retry or unsuccessful supported conclusion fails M06. A dispatch, missing run or unavailable observation leaves a gap. An identity conflict blocks collection. The proof digest covers the canonical run JSON. Preserve that response independently. This command does not infer the schedule or dispatch a workflow.

## Stop drill

With the candidate installed, run `python scripts/stop_benchmark.py AUDIT`. Time shutdown, socket close, handler and thread exit and a fresh connection attempt. Require an actual refusal. On Windows only the disposable probe suppresses SYN retransmission using [SIO_TCP_INITIAL_RTO](https://learn.microsoft.com/en-us/windows/win32/winsock/sio-tcp-initial-rto). System TCP settings are unchanged. The default-stack control, ten optimized samples and the old failure stay distinct.

停止基准保留 2,000 毫秒期限，先正向访问同一快照。仅探测连接使用本地套接字参数。线程未退出、连接超时或未收到明确拒绝均不能确认停止。只在本机演练，历史结果不改写。

## Praxis · Additive npm review / npm 增量复验

The npm adapter is restricted to reviewed root lockfile v3 additions. It requires unchanged
existing entries and root license bytes, explicit declarations, registry SHA-512, independent
archive hashes, full package notice bytes and two release bundles at the same commit.
It reads tar and zip members as data. It never installs dependencies. Package and role limits
are explicit. A new ecosystem, grant, unverified notice or distribution route needs separate review.

仅接受已审查的根目录 npm v3 锁文件增量。逐项比对原有条目、根许可、直接声明、归档完整性、
通知全文及同提交的两个发行包。只读归档，不安装包。验收只覆盖输入，保留历史记录和未决项。

For the [Ripple receipt](https://github.com/styayur/pfgav/blob/v0.4.0/evidence/licensing/transitions/ripple/0001.json),
put the exact nine npm source archives and the two named GitHub 0.3.0 zip files in PACKAGES.
Use a complete source clone at RIPPLE with both reviewed revisions available.
按回执给出的来源将九份 npm 归档和两份发行压缩包保存到 PACKAGES，并确保 RIPPLE 含前后两次提交。

~~~sh
python scripts/license_registry.py --check
python scripts/license_transition.py ripple RIPPLE 50b622a5e1c27b72f76ab514443f06713dd79f5f --recheck --packages PACKAGES
~~~
