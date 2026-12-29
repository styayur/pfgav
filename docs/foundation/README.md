<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# PFGAV · Empiricism

[简体中文](README.zh-CN.md) · [Read the specification](https://styayur.github.io/pfgav/) · [Bilingual rule registry](../../pfgav/specification.json) · [Release criteria](acceptance.md)

The registry is the source for the site and the local policy viewer. Each rule carries a stable ID, scope, verification method and exception boundary. P01–P10 define Principles v1.0. S01–S06 govern contracts, versions, assurance, evidence, automation and licensing. A01–A03 describe trust boundaries. Q01–Q03 cover adoption and removal. M00–M10 and E01–E03 govern measurement and knowledge. Cite the rule ID and the source commit when recording a decision.

[Praxis 0.4](../empiricism/praxis.md) turns a confirmed finding into a reviewable proposal. The client stays read-only. A separate operator verifies each signed grant.

[Generality 0.3](../empiricism/generality.md) supports multi-owner plans, batch audits, offline comparisons and structured exports.

[Consolidation 0.2.1](../empiricism/consolidation.md) adds bounded parallel audits, scheduled run receipts and a shutdown drill.

## Architecture and trust boundaries

| Path | Authority | Evidence and limits |
| --- | --- | --- |
| Human owner → contract | Chooses policy, authorizes changes, accepts knowledge and revokes access | Scope, decision and content identity. One person can hold several roles. |
| GitHub public metadata → Core → local file | Anonymous, bounded reads | Reviewed names and numeric IDs, default head, protection, time, budget and gaps. A local digest checks consistency, never authorship. |
| Local file → CLI and loopback GUI | Read-only inspection | Core validates the snapshot. No repository actions or credential input in the viewer. |
| Product workflow → native checks → release | Repository’s own rules, runners and authorized jobs | Exact revision, applicable checks, package identities and deployment receipt. No central merge dependency. |
| Reference App → audit and watchdog | Reviewed public IDs, read-only | [Scope](../../policy/observation-scope.json), [reuse policy](../../policy/evidence-reuse-policy.json), live receipts. |
| Reference Project sync and limited repair | Separate Project credential or a reviewed recipe on a trusted checkout | [Plan, limits and read-back](../automation.md). Observation tokens cannot write. |

Keep [retired checks](../../evidence/retired/) archival. Do not require Evidence Gate, mandatory AI review, CodeForge or a second account. Preserve every native reviewer requirement. Follow [the reference owner exception](../native-governance-lifecycle.md#individual-maintenance) only where applicable.

## Adopt a contract

1. Choose the version identity before selecting controls. Set the format and compatibility promise. PFGAV uses ZeroVer forever, keeps command names and snapshot semantics within a minor line, and documents migrations for breaking changes. A stable release can have a zero major version.
2. Choose a [profile](../repository-admission.md) and document lifecycle, security, channels, checks, authorized actions and cost. Adapt the [example](pfgav.json) against the [schema](contract.schema.json) or retain equivalent local records. Use an empty list when a channel or action does not apply. The contract describes grants and never creates them.
3. Follow the [CLI guide](../../pfgav/USAGE.md). Start with a single public repository. For a recurring subset, review the output of `pfgav init OWNER/REPO` in an empty directory. Check public visibility, current owner, name and numeric ID against GitHub before accepting. Keep this configuration local. Renames require another identity check.
4. Verify the selected contract with `pfgav audit OWNER/REPO --contract PATH`. This public check applies the profile and request limit. Inspect other promises through native evidence. If controls conflict, preserve both findings, stop dependent writes and resolve the conflict with the owner. Record exceptions using S01.

| Scheme | Version identity to record |
| --- | --- |
| `semver` | Release version and compatible API surface |
| `zerover` | Zero-major release and explicit compatibility boundary |
| `calver` | Calendar convention, time zone and same-period revision |
| `rolling` | Channel, exact commit and artifact digest |
| `revision` | Immutable revision and build mapping |
| `unversioned` | Source snapshot or deployment commit |
| `custom` | Project-defined comparison rule and source mapping |

## Reading a result

The local exit codes are 0 for a complete scoped operation, 1 for partial evidence, 2 for invalid input, 3 for restricted access and 4 for a confirmed blocker. Preserve the status when inspecting a snapshot. Unknown coverage is never verified success.

- Record **governance health** for the collector and **coverage** for the observed evidence. A complete run can detect a failed repository.
- Determine **repository health** against the declared scope and retain **external blockers** with their affected subject and required check. Recheck the current advisory and product inputs before clearing a blocker.
- Determine **portfolio assurance** under [G1–G9](../automation.md#minimal-assurance-policy-v1) and **PFGAV release eligibility** under [F1–F14](acceptance.md). A public snapshot alone leaves unassessed decisions unknown. At formal acceptance a missing decisive input blocks the dependent decision.

PGI 0.2 lists observed risks and gaps first. Read maturity by dimension alongside coverage, confidence and evidence source. A missing denominator leaves a null rate. See [M01–M10 and local receipts](../empiricism/measurement.md) and [research limits](research.md). Fresh Foundation snapshots remain readable. Run a new audit to migrate.

[Empiricism acceptance and distribution](../empiricism/README.md) supplement F1–F14. [Separate authorized repairs](../empiricism/execution.md) create a local review ref. Remote PRs retain native checks. [Assurance VII](../assurance-vii/README.md) tracks portfolio health independently.

## Experience library

**DEFERRED_INDEFINITELY**. Preserve all nine candidates, observations and the empty register at their [v0.1.0 digests](../empiricism/knowledge.json). No additions, automatic admissions or deletions. Deferral does not block release.

[Observations](experience/observations.json) record the dated public facts behind [candidates](experience/candidates.json). Each candidate links to its observation, source, conditions and limitations. The public references support inspection of specific events. Full V and VI delivery packages remain under their existing access controls. Assurance VI stays **BLOCKED**.

Only [Approved Knowledge](experience/approved.json) may supply direct official knowledge. Foundation has no approved entries. Future admission requires explicit owner approval of the exact content, scope, source and digest. Keep the decision identifiable and revise the empty-register test only with that authority. A candidate, passing CI or an ordinary merge cannot grant approval. Turning knowledge into a rule requires a separate policy decision.

## Detachment and recovery

1. Inventory required checks, jobs, shared actions, release channels, grants and deployment sources. In an isolated checkout, replace any shared helper with a verified local equivalent first. Compare native builds, tests, scans, candidate checksums and deployment validation before and after removing observer access.
2. Stop the local viewer. Preserve any needed evidence. Remove the local configuration and run `python -m pip uninstall pfgav` if installed with pip. Local use leaves no remote hook to remove.
3. For hosted use, the authorized owner can pause only the corresponding schedules, disconnect dedicated integrations and revoke dedicated credentials. Preserve product controls, historical evidence and unrelated grants.
4. If native operations regress, halt the cutover. Restore reviewed configuration by ordinary PR. Reconnect only within existing authorization, starting read-only. Recheck inventory, current native runs and the [audit receipt](../automation.md#accepting-an-audit), preview Project sync and compare the plan before resuming any authorized writes. Revoked grants require new authorization.

[License boundaries](../../LICENSE_POLICY.md) · [Security](../../SECURITY.md) · [Release history](https://github.com/styayur/pfgav/releases)
