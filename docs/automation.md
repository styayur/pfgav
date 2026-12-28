# PFGAV reference deployment

The [reusable client](../pfgav/USAGE.md) needs no installation credential. The operations below apply to [styayur/pfgav](https://github.com/styayur/pfgav) and its existing public scope. The public site builds from main under `/docs` using native Pages. After changing the specification or site assets, run `python scripts/build_site.py --pages` and check the generated diff.

See [Assurance VII](assurance-vii/README.md) for read-only follow-up and [authorized repairs](empiricism/execution.md) for the separate local review workflow.

## Workflows

- `assurance-watchdog.yml` checks public health and scheduled receipts daily with read-only access.
- `portfolio-audit.yml` runs weekly and uploads live public-repository evidence.
- `project-sync.yml` runs daily and mirrors open public issues and pull requests into the user-owned **Styayur Portfolio** Project V2.
- `self-governance.yml` runs the central policy tests.
- The former central dependency pilot is [archived](dependency-pilot.md). Its filename referred to auto-merge, but it only observed candidates. Product repositories retain their local workflows.
- `reusable-portfolio-gate.yml` is retired. It is not an executable workflow; the historical copy is `evidence/retired/reusable-portfolio-gate.yml`.

See the [consolidation verification](PORTFOLIO-CONSOLIDATION.zh-CN.md) for the migration snapshot and rollback steps.

## Controlled repairs

The hosted watchdog remains read-only. It groups alerts by advisory, ecosystem,
package and affected range. A change to the first patched version changes the
receipt even if the alert ID stays the same. Check the native Dependabot PR and
product tests before acting. A registry release alone cannot clear a gate.
The daily collector reuses a complete branch history page for schedule evidence.
It queries the specific workflow when the page is full. A manual success leaves
the latest natural failure visible. Repeated failures with the same workflow,
head and outcome share one signal. A lost default-branch protection flag
triggers a daily warning. The weekly audit still checks the underlying rules.
Review the latest job logs on GitHub before acting on any signal.

The owner can run the following command from a trusted checkout with GitHub CLI.
Use a local journal outside the repository. Never run this with code from a PR.

```sh
python scripts/controlled_repair.py pearlite727 --mode plan --journal ../repairs.jsonl
python scripts/controlled_repair.py ripple --mode plan --journal ../repairs.jsonl
```

Use `propose` to reconcile one reviewed README edit. Run again to observe its
native checks. Use `merge` for a clean PR only when the same input, owner, head,
base, required check providers and strict rules still match. Existing native
auto-merge can finish first. Re-run to verify the merged file and main branch.
A closed PR retires its key. An unexpected write result requires re-reading
the deterministic branch before any retry. Read failures back off twice.
A changed base, foreign commit, extra file, permission error or concurrent
product PR stops writes. Never force-update or delete a conflicting branch.
Rollback uses a regular revert PR. Removing a recipe disables that repair.

Only the literal blob-bound link in RECIPES is admitted. Dependency, workflow,
permission, architecture, data, licensing and product changes require separate
review. Do not give the observation App write permissions. Receipts contain
public identifiers only. Do not publish the local journal automatically.

The accepted receipt adds seven dimensions. Active failures precede pending
evidence, required owner review and external waiting in remediation. Governance
uses the completed audit receipt. Compliance counts unverified workflow controls.
Portfolio health retains the audit classification. Supply chain counts observed
alerts and reports missing reads separately. Scheduler distinguishes failed or
overdue slots from absent first receipts. Platform coverage is public only.
These fields do not grant approval or certify release artifacts.

## Minimal Assurance Policy v1

Use these gates for current portfolio acceptance from Assurance VI onward.
Keep earlier verdicts and underlying audit results intact. Use the audit
receipt below for service health. Product checks, release safeguards and
repository rules still apply.

| Gate | Minimum evidence |
| --- | --- |
| G1 | A successful governance run covers the expected scope and applies the baseline policies. |
| G2 | License and notice boundaries are clear. No known material grant issue remains unaddressed. |
| G3 | No unaddressed serious security risk affects a primary download, including a preview recommended to users. |
| G4 | Current stable downloads work and match available checksums. |
| G5 | Tags resolve to the intended source. Published versions and primary packages agree with it under the project's version scheme. |
| G6 | Each production site maps to a specific deployed commit. |
| G7 | Core builds, tests, release jobs and deployments work on their intended triggers. |
| G8 | Serious historical risks have visible warnings, isolation or remediation. |
| G9 | Another maintainer can reproduce key decisions using identified inputs and checks. |

Reuse results while their inputs match. Check changed commits, deployments,
asset identities and advisories. A fixed candidate cannot clear a shipped
binary. Record the affected object and next action for each exception.
Keep a compact inventory, gate results and checksums.

Use `BLOCKED` for a failed minimum or missing evidence essential to decide it.
Use `ACCEPTED_WITH_WARNINGS` when only non-blocking issues remain and
`ACCEPTED` when all nine pass without warnings. Incomplete component SBOMs,
missing historical build proofs, incomplete enforcement across release paths
and auxiliary job failures alone do not block acceptance. Reassess any gap
that affects licensing, safety or a core user path.

## Accepting an audit

Run the existing Portfolio audit on main after self-checks finish. For a
completed run use
`python scripts/accept_audit.py RUN_ID`
from a current main checkout with GitHub CLI read access. The hosted audit
records VERIFYING until GitHub returns success. Read-back verifies the run,
attempt, current main SHA, artifact digest, scope and workflow identities.
Preserve that receipt before a later commit changes main.

The four fields in autonomy.json have independent meanings.

- Governance requires live self-checks, CodeQL, native controls, collection
  and the current audit, sync and watchdog services. A missing or expired
  artifact, failed service or incomplete collection blocks acceptance.
- Audit coverage measures collection across all reviewed public IDs.
  Explicit 403 restrictions on rules or protection are UNKNOWN_RESTRICTED.
  Authentication errors, ambiguous responses and failed run reads stay visible.
- Portfolio health includes product checks, open alerts, scheduled slots,
  sources and Pages observations. A product failure keeps its own release
  blocked. A late or failed scheduled slot remains in the evidence even if
  a later dispatch restores service. Manual runs cannot satisfy a cron slot.
- External dependencies track unfixed Pillow advisory GHSA-rr9w-vmjp-9cg9
  on live manifests. A published fix moves the work to product remediation.
  Each product owner must verify the updated lock, audit and native builds.

Workflow records retain outcomes and schedule IDs. ACTIVE_FAILURE calls for
diagnosis and repair in the owning repository. HISTORICAL_FAILURE preserves
the failed receipt. Only individually reviewed Dependabot attempts on older
commits with no open dependency alerts qualify under
[the reviewed list](../policy/reviewed-update-failures.json). A new failed
directory reopens the incident. EVIDENCE_PENDING awaits the next legitimate
event. NOT_APPLICABLE requires an inactive scope, a proven removed definition
or a matching event policy. Repository records carry EXTERNAL_BLOCKER and
the [owner waiver](native-governance-lifecycle.md#individual-maintenance).

## Low-intervention maintenance

The [reuse policy](../policy/evidence-reuse-policy.json) limits the checkpoint to
document metadata, proven absent registrations and typed facts from unscheduled
workflow definitions. Require the same repository ID, branch, commit, document
list, workflow IDs and paths. Parser facts also bind the blob and parser
environment. Expired or invalid evidence triggers fresh reads. Two repository
readers share one retry budget. Refresh controls, security alerts and patch
status, analysis coverage, open work, schedule windows and production on each
weekly audit. A source, lockfile, platform, toolchain, command, configuration,
coverage, advisory database or artifact change requires fresh evidence for
that scope. No cached observation satisfies a product test or release gate.

Daily observation uses the same reviewed public IDs and a smaller read subset
of the existing App grants. It checks default branch runs, alert identities,
Pages and the schedule obligations from the last verified weekly inventory.
The next weekly audit discovers new workflow registrations. A scope mismatch
or missing inventory blocks complete observation. Read failures stay local
and visible. Only a changed snapshot or expired baseline creates a small
`public-watch` artifact. The first snapshot establishes the baseline.
No issues, reruns or Project mutations are issued by the monitor.
The existing sync still plans, applies and reads back only changed fields.

The first successful weekly audit in each UTC month carries a review in
`maintenance.json`. Later audits carry the baseline. Compare active workflow
IDs, confirmed recoveries, unresolved and unconfirmed rows, governance faults,
review flags and external blockers. Report elapsed seconds from completed
default branch runs starting in the last seven days, capped at the latest
100 runs per repository. This sample excludes PR costs and cannot establish
billed minutes. Missing comparison data remains null. Keep the previous
artifact when investigating a failure. A manual dispatch cannot repair a
missed cron slot. Check only affected repositories, preserve release and
platform checks, then verify the current main run. Revert via a normal PR.

Compare observations by repository and workflow ID. CHANGED retains a new
outcome or signal. REVERIFIED requires a distinct successful receipt and
confirmed controls. Preserve prior artifacts to investigate removed rows.
Product maintainers remediate through their own PRs and verify on main.
No central write token, additional schedule or approval is needed.

## Audit evidence

Run `python scripts/audit_portfolio.py --output-dir evidence/current` for a public
inventory. Never publish raw local output. Hosted collection uses a fresh
runner directory. Only the allowlisted summaries from `scripts/public_export.py`
are uploaded. Inspect `audit-summary.md`, `portfolio-inventory.json`,
`audit-scope.json`, `app-permissions.json`, `automation-health.json`,
`special-sources.json` and `pages-versions.json`. The following detailed
fields describe runner-local evidence. A denied read remains unknown even
when a policy intentionally withholds the permission.

Collection status in `meta.status` is `COMPLETE`, `PARTIAL`, or `FAILED`. API
errors retain their category, HTTP status and command exit code in `api_status`
and the raw evidence. Only a successfully decoded list has an alert count,
including a genuine zero. Literal secret-scanning credential values are omitted
from evidence. Collection failures return a nonzero process exit code.
The contract validation step accepts consistent partial evidence, while the
failed collection step keeps the workflow failed.

Each repository's `codeql_coverage` binds analysis evidence to the sampled
default branch SHA and ref. Its status is `SUCCESS`, `MISSING`, `FAILED`,
`PENDING`, `PERMISSION`, `DISABLED`, `NOT_APPLICABLE`, or `ERROR`. The reason and
supporting analyses, current workflow runs, default setup and API errors remain
available for review. Current workflow failures, queued runs and stale analyses
retain their respective outcomes.

`current_analysis_count` and `successful_analysis_count` describe current
commit analyses, with `null` for unavailable counts. `language_coverage` records
detected, configured, analyzed and missing languages, with `COMPLETE`, `PARTIAL`, `MISSING`, `UNKNOWN`, or
`NOT_APPLICABLE` status. Expected languages combine supported repository languages,
GitHub Actions workflows and configured default-setup languages. Unidentified
analysis languages retain their IDs for review. A Python-only analysis in a
repository with workflows reports `PARTIAL`, with `actions` missing and overall
coverage `MISSING`. Portfolio totals expose both current-analysis presence and
language coverage. Collection completeness and CodeQL coverage have independent
status fields.

For unknown or incomplete language categories, the audit reads the existing
current successful analysis with the `application/sarif+json` media type.
Recognized CodeQL query packages establish the analyzed languages, including
multiple languages within one analysis. `language_evidence` retains the analysis
ID, SHA, ref, endpoint, package names and canonical JSON SHA-256 digest.
Library packages and workflow language declarations cannot establish coverage.
SARIF read failures retain their API error classification.

Archived repositories have coverage `NOT_APPLICABLE` with reason
`REPOSITORY_ARCHIVED`. Explicit disabled or archival-unavailable responses from
security endpoints remain in raw evidence and `api_status`, and appear in
`meta.expected_unavailable_endpoints`. Other failures, including permission
errors outside the explicit rules restriction and ambiguous 404 responses, still make collection `PARTIAL`. A missing
workflow file is classified `ABSENT` only when a complete tree at the sampled
default SHA confirms its absence.

Self-governance analyzes Python, Actions and the JavaScript App permission helper
through the existing workflow. The required `security CodeQL` check succeeds
after every matrix job succeeds.

## Authentication

The audit reads the existing App installation permissions, records them in
`app-permissions.json`, and requests a token containing the granted audit
permissions at read level. The helper uses the configured App client ID and
private key. Missing read grants remain explicit in the artifact and API
failures retain their classification. The installation's authorization controls
which reads can succeed.

The project sync uses a hybrid, least-privilege model:

1. A GitHub App installation token reads repository metadata, issues, and pull requests across `styayur` public repositories.
2. `PORTFOLIO_PROJECT_TOKEN` is a classic personal access token with only the `project` scope. It is used only for GraphQL access to the user-owned Project V2.

GitHub's platform currently does not grant fine-grained personal access tokens or installation tokens access to Projects V2 owned by a user account. This is why the project mutation uses the narrowly scoped classic token rather than claiming full GitHub App coverage.

## Stored configuration

- Variable: `PORTFOLIO_APP_CLIENT_ID`.
- Secret: `PORTFOLIO_APP_PRIVATE_KEY`.
- Secret: `PORTFOLIO_PROJECT_TOKEN`.

Both workflows verify the owner, public visibility, names and IDs against
[the reviewed inventory](../policy/observation-scope.json) before issuance,
then verify the exact repository set of the resulting read token. Update
the inventory through a reviewed PR whenever the public set changes. Check
the actual installation selection in the audit run. Keep secret alert access
frozen. Never put a local administrator credential into Actions.

Dispatch Project sync on main without inputs for a dry run. Inspect the
counts and digest. The scheduled run applies bounded changes and reads
them back. A manual apply requires the exact reviewed digest. Investigate
blocked plans and stale snapshots before retrying. Scheduled runs reject
oversized plans. For a backlog, a manual preview selects at most 20 items
in stable ID order. Review the digest for each batch and check attempted,
confirmed and read-back counts after applying. `BATCH_COMPLETE` with a
positive `deferred` count covers only that batch. Repeat from a fresh preview
until no changes remain. Never replay a failed mutation.

## Rotation

- The classic project token expires **2027-02-06**. Rotate it before expiry and update `PORTFOLIO_PROJECT_TOKEN`.
- Rotate the GitHub App private key through **Settings → Developer settings → GitHub Apps → Styayur Portfolio Governor Actions → Credentials** and update `PORTFOLIO_APP_PRIVATE_KEY`.
- Expiry or missing secrets must fail the scheduled workflow closed; they must never be converted into a PASS result.

## Residual limitation

A GitHub App installation token cannot perform the user-owned Project V2 mutation in this setup. The GitHub App is therefore used only for installed-repository reads; the project mutation remains dependent on the explicitly scoped classic token and its rotation.
