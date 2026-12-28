# Contributing

Start from a trusted local checkout or a GitHub Codespace. Follow [the component licenses](LICENSE_POLICY.md) and identify any imported material and its terms. Keep the change scoped to the governance contract or one repository at a time.

Before opening a PR:

```bash
python3 -m pytest -q
python3 -m compileall -q pfgav scripts tests
python3 scripts/build_site.py --check
git diff --check
```

Do not add secrets or private data. Do not weaken a gate to make a PR pass.

Pull requests run the repository's normal GitHub checks. Verify the current head,
required checks and resolved discussions before a squash merge. Use the
authenticated maintainer path for workflow, permission and signing changes.
Keep retired automation out of live workflows.
