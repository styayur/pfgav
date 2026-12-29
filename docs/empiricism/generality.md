<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Generality 0.3 · Portable public audits

[中文说明](#公开仓库批量审计) · [Reference study](generality-reference.md) · [CLI](../../pfgav/USAGE.md) · [Python API](#python)

## Scope

Start with `pfgav audit OWNER/REPO`. Use `pfgav discover OWNER --json` for the public repositories of a user or organization. Check names, public visibility and numeric IDs before adopting a plan. A transferred or renamed project requires review. No installation on the observed project, App, OAuth grant or token is needed. Use the product's native security checks independently.

Save this example as `plan.json` or adapt the [sample](plan.json). An individual project is one entry. A portfolio contains one or more projects. Multiple portfolios may share a project under different policies. Within one portfolio, each ID appears once.

```json
{
  "schema": "pfgav-plan/1",
  "max_gets": 20,
  "policy": {"max_gets": 4},
  "portfolios": [
    {"name": "examples", "projects": [
      {"target": "octocat/Hello-World", "repository_id": 1296269}
    ]},
    {"name": "languages", "projects": [
      {"target": "rust-lang/rust", "repository_id": 724712},
      {"target": "golang/example", "repository_id": 22327691, "profile": "documentation"}
    ]}
  ]
}
```

```sh
pfgav policy plan.json --json
pfgav batch plan.json --output first.json
pfgav batch plan.json --cache first.json --output next.json
pfgav verify next.json --plan plan.json
pfgav compare first.json next.json --json
pfgav export next.json --output copy.json
pfgav gui next.json
```

Only the root `max_gets` is the total request budget. Each nested `policy.max_gets` narrows the inherited per-project limit. Once `require_protection` is true, descendants cannot disable it. The project then needs a software or static-site profile. Use a project-level `contract` object for the [Foundation contract](../foundation/pfgav.json). A conflicting profile is invalid. Its cost cap can only restrict the effective limit. Security text, lifecycle, channels and automation remain declarations to verify separately. No policy grants permission.

Entries run in plan order. The collector stops at the shared budget or rate limit, or after three consecutive exhausted network retries. A null snapshot indicates skipped work. Local failures remain scoped. A successful read measures coverage and may expose policy problems. PGI excludes popularity, activity and project size. Compare only matched facts. A changed plan, input binding or incomplete observation prevents a comparable result. No score or cross-project ranking is calculated.

## Python

```python
from pathlib import Path
from pfgav import core, portfolio

plan = core.read_json(Path("plan.json"))
projects = portfolio.resolve(plan)
first = portfolio.load(Path("first.json"), plan)
current = portfolio.batch(plan, cache=Path("first.json"))
portfolio.verify(current, plan)
comparison = portfolio.compare(first, current)
```

The packaged [contract](../../pfgav/schemas/contract.schema.json), [plan](../../pfgav/schemas/plan.schema.json), [single audit](../../pfgav/schemas/snapshot.schema.json) and [batch](../../pfgav/schemas/batch.schema.json) schemas use JSON Schema 2020-12. They check shape. Use the program for time limits, digest checks, inheritance, binding and consistency. Supply an independently retained plan to verify intent. Local hashes cannot authenticate a producer. Inspect the output before sharing since repository selection, budgets and timing may reveal sensitive context.

The public API accepts a reviewed plan as a dict. The CLI writes new UTF-8 files. Snapshots expire in 24 hours. Keep dated evidence separately. Migrate a previous ID map using `pfgav migrate .pfgav/config.json --output plan.json`. This creates a new plan without expanding the inventory. Existing audit commands and fresh schema 1 and 2 snapshots remain supported. Only batch v1 accepts batch cache input. Rerun after an upgrade to refresh validators. Unknown plan versions fail closed. To detach, stop the viewer, preserve any evidence needed and remove the client and local configuration. The signed local repair tool stays outside the package.

## 公开仓库批量审计

用户和公开组织均可用 `discover` 核对公开仓库与数字 ID。单仓可直接审计。批量配置见上方示例，按组合分组，支持跨所有者。迁移命令保留原配置和范围。默认匿名只读，无需产品仓安装 PFGAV。移除本地客户端不影响原生检查。签名整改仍限独立执行层。

根级预算控制所有请求总量。组合和单仓的策略只可收紧每仓上限，不能关闭继承的保护要求。项目内可放完整契约。身份、配置或策略冲突须先解决。限流、缺失、跳过和确认失败分开保留。带 `--plan` 的验证才复核原计划范围。Schema 只验证结构，程序另验摘要、有效期、绑定关系和语义。一致性校验不能认证作者。

## Acceptance · 验收

Retain [F1–F14](../foundation/acceptance.md), [E01–E10](README.md) and [C01–C06](consolidation.md). Validate each row on the reviewed revision. Channel checks follow publication. Keep Assurance VI and VII BLOCKED. Assess VIII separately.

| ID | Evidence | 核验 |
| --- | --- | --- |
| A01 | Single, grouped and multi-owner plans with stable IDs | 单仓、单组合、多组合与身份绑定 |
| A02 | Migration, monotone limits and contract conflicts | 迁移、策略继承、契约冲突 |
| A03 | JSON Schema, offline verification, comparison and export | 模式、离线复验、比较与结构化导出 |
| A04 | Twelve anonymous matched pairs and pagination probes | 十二仓冷暖配对和分页探测 |
| A05 | Ten PGI dimensions, small-project fairness, missing and failure cases | 十维度、小项目公平性与故障保真 |
| A06 | Real browser filters and evidence, separation and detachment | 浏览器筛选、证据、权限分离和可去除性 |
| A07 | Native checks, packaged API and matching public channels | 原生门禁、安装后 API 与渠道一致性 |
