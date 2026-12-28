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

Use `--json` for machine-readable output. Offline commands retain the audit exit status even when snapshot integrity verifies. Collector health, per-repository observations, coverage, portfolio assurance, external blockers and release eligibility are independent. The public CLI cannot establish the full [nine-gate assurance decision](../docs/automation.md#minimal-assurance-policy-v1) or issue release approval. PGI 0.1 reports [two experimental proxies](specification.json) and eight unknowns. Passing observations never substitute for native release evidence.
