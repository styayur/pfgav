<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# PFGAV

[简体中文](README.zh-CN.md) · [Principles & specification](https://styayur.github.io/pfgav/) · [Architecture & adoption](docs/foundation/README.md) · [CLI](pfgav/USAGE.md) · [Releases](https://github.com/styayur/pfgav/releases)

**Portfolio Framework for Governance, Assurance & Verification** helps individual maintainers and agents inspect public GitHub repositories while each project keeps its own checks, releases and deployment. The human owner controls permissions and policy.

To [review documentation and interface text](docs/foundation/editorial.md), start with a public audit and local clones. The source checkout can compare release links across translations and track which documents still need a full read. Keep your notes outside the repository.

[Praxis 0.4](docs/empiricism/praxis.md) turns a confirmed finding into a reviewable proposal. The client stays read-only. A separate operator verifies each signed grant.

[Generality 0.3](docs/empiricism/generality.md) supports multi-owner plans, batch audits, offline comparisons and structured exports.

[Consolidation 0.2.1](docs/empiricism/consolidation.md) adds bounded parallel audits, scheduled run receipts and a shutdown drill.

## Try it locally

With uv and Git, create a configuration for review in a new working directory. This command runs the current main branch.

```sh
uvx --from git+https://github.com/styayur/pfgav.git@main pfgav init
```

For a local install, use Python 3.11+ in a virtual environment at the root of a trusted checkout.

```sh
python -m pip install .
pfgav audit styayur/pfgav --contract docs/foundation/pfgav.json
pfgav verify
pfgav score
pfgav gui
```

The audit reads public identity, default head and branch protection without a token. It writes `.pfgav/audit.json` locally. The viewer binds to `http://127.0.0.1:8765/` until Ctrl+C. A successful observation covers those inputs only. See [measurement limits and exit codes](docs/foundation/README.md#reading-a-result).

[Empiricism](docs/empiricism/README.md) on main includes [PGI 0.2](docs/empiricism/measurement.md) risk diagnostics, cache revalidation and CI usage. Check [release records](https://github.com/styayur/pfgav/releases) and matching artifact digests for published versions and channels.

## Reference deployment

[styayur](https://github.com/styayur) uses a reviewed [public inventory](policy/observation-scope.json), [admission profiles](docs/repository-admission.md) and [native controls](docs/native-governance-lifecycle.md). The daily watchdog and weekly audit use read-only access. Project sync uses a separate write credential. The [operations guide](docs/automation.md) separates collector acceptance from [portfolio assurance](docs/automation.md#minimal-assurance-policy-v1).

[Repository health](docs/INTEGRITY.zh-CN.md) · [Autonomy](docs/AUTONOMY.zh-CN.md) · [Experience library](docs/foundation/README.md#experience-library) · [Retired workflows](evidence/retired/)

## Contribute

Run `python -m pip install -r requirements-dev.txt` and `python -m pytest -q`. Keep private data, credentials and restricted evidence outside this repository.

[Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Licensing](LICENSE_POLICY.md) · [License operations](docs/licensing/decision-tree.md)

Foundation original software uses AGPL-3.0-only. Original documentation, governance specifications and PGI methodology use CC-BY-SA-4.0. Historical MIT grants and third-party terms remain in effect. Adoption leaves each product’s own license in place.
