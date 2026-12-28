# Portfolio Governance

[简体中文](README.zh-CN.md) · [Admission](docs/repository-admission.md) · [Native controls](docs/native-governance-lifecycle.md) · [Operations](docs/automation.md) · [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [MIT](LICENSE) · [AGPL-first policy](LICENSE_POLICY.md) · [License operations](docs/licensing/decision-tree.md)

This repository maintains policies, tests and public repository audits for [styayur](https://github.com/styayur). Each product owns its CI, security checks, releases and deployment. GitHub Rulesets enforce required checks on the current PR head. Eligible changes use repository-local native auto-merge where enabled. Maintainers review workflow and permission changes.

[Minimal Assurance Policy v1](docs/automation.md#minimal-assurance-policy-v1) · [Repository health and admission records](docs/INTEGRITY.zh-CN.md) · [Autonomy acceptance](docs/AUTONOMY.zh-CN.md)

## Operations

- [Accept the latest main audit](docs/automation.md#accepting-an-audit) separately from portfolio health. The [owner waiver](docs/native-governance-lifecycle.md#individual-maintenance) removes the second-maintainer requirement while retaining native checks and release evidence.
- Review public names and numeric IDs in [the inventory](policy/observation-scope.json) when admitting or renaming a repository. The daily watchdog checks main, alerts, scheduled runs and Pages. Weekly audits follow the [reuse policy](policy/evidence-reuse-policy.json). The first successful audit each month includes a [health review](docs/automation.md#low-intervention-maintenance).
- Project sync mirrors open public work into the restricted Portfolio board daily. A manual dispatch without a digest previews changes. App tokens are scoped to reviewed public repositories. Project writes use a separate credential.
- Run `python -m pip install -r requirements-dev.txt` and `python -m pytest -q`. Self-checks include CodeQL for Python, JavaScript and Actions. Dependabot maintains the workflow and Python dependencies.

## History

Evidence Gate, mandatory AI review, CodeForge checks and central repair experiments are retired. [Archived workflows](evidence/retired/), the automation catalog and dated Assurance reports preserve earlier decisions. They are not admission instructions. Keep private state, credentials and raw audit data out of this repository.
