# Release and deployment evidence

Record the immutable tag or approved deployment revision, native CI on its
source commit, the exact build and its artifacts, their digests, the release
or deployment receipt, and the result of reading the public endpoint.
Keep CI, build, download integrity and environment acceptance as separate
fields. Select the required evidence by distribution type.

| Distribution | Evidence |
| --- | --- |
| Web or GitHub Pages | Current trusted main revision or an approved deployment revision, same-run artifact, deployment receipt and public route fetch. Verify a content digest or a source-bearing manifest |
| Windows desktop | CI and Windows package run, installer and portable archive checksums, platform signing status, and the project's install or upgrade acceptance |
| Android APK | Production signing identity fingerprint, APK digest, native emulator acceptance, and independent device verification where the channel requires it |
| Browser extension | Packed archive digest, production manifest and permissions inspection, Chromium acceptance and store evidence when applicable |
| Rust, Python or Node.js CLI | Registry or Release package checksums, supported runtime smoke test plus package inventory and license notices |
| Multi-repository release | Explicit repo-to-tag and release-to-asset manifest, native CI per component and target-specific joint validation |

Use the evidence verifier against the Phase 1 deployment receipt to validate
the two existing public Windows release packages. It checks the source SHA,
native CI, publication workflow, asset SHA-256 values and checksum manifest.
The digest establishes byte identity. Keep signer verification, attestation,
SBOM and reproducibility as distinct evidence.

For a future public binary trial, create an attestation in the existing final
build job after the final bytes are available. Grant OIDC and attestation
permissions at job scope. Verify the downloaded subject with
`gh attestation verify` and pin the repository and signer workflow. GitHub's
plan requirements differ for private repositories. Continue to validate
platform signatures and APK certificates under existing product policies.
[GitHub artifact attestations](https://docs.github.com/en/actions/how-tos/secure-your-work/use-artifact-attestations/use-artifact-attestations)

Generate an SPDX or CycloneDX SBOM from the resolved graph when dependencies
are shipped to users. Tie its digest to the binary or platform variant.
Consider independent rebuilds for small CLIs with pinned toolchains and
deterministic packaging. Record differing digests and known non-determinism.
Keep genuine release-specific device and human waiver evidence.

## Examples for the next product release

- [Trucli](https://github.com/styayur/trucli/blob/1ad2811ccd0048c9b6f2f3bd24e15e7230b66af8/.github/workflows/ci.yml)
  records the build inputs, CycloneDX document and output digests. Compare
  independent builds of the same inputs using the same toolchain. Check the
  final ZIP bytes for both the extension and native host. State the tested
  platform and any differences before making a reproducibility claim.
- [Ergondesu](https://github.com/styayur/Ergondesu/blob/a2795f4cf7dc3b7330cfd996bffe1609fd22aebd/.github/workflows/release.yml)
  tests the extracted MCP binary, validates the payload set and generates
  SPDX and source.json. Check the release tag, commit and run attempt.
  Verify provenance separately for each downloaded subject against the
  expected repository and workflow. Metadata alone cannot establish identity.
- [Rhizomaybor](https://github.com/styayur/rhizomaybor/blob/8669e98babe0ecf26a3c243ee24222a3b47eb82b/.github/workflows/release.yml)
  validates each archive, compares extracted ZIP and 7z file digests and
  checks manifests separately after excluding only the creation time.
  Include the final installer, inventories and checksum file in verification.

Use the checks relevant to the product during its normal release. Compare the
published filenames, sizes and digests with the validated set after upload.
Stop distribution on mismatch and preserve the original evidence.

## Assurance IV

The weekly and manually dispatched Portfolio audit compares every published release
and prerelease in the reviewed public scope to policy/release-identities.json.
Each r ID binds the tag, dereferenced commit, publication instant and prerelease
flag. Each a ID binds the release ID, tag, commit, filename, length, update time,
download URL and GitHub SHA-256. See scripts/trust_watch.py for the canonical
JSON representation. Changes, missing records and unreadable scopes fail the
observation job. New IDs need independent anonymous download and evidence review
before a separate baseline update. Never auto-accept a replacement. Preserve the
prior record and investigate missing or changed identities, including tag moves.

The comparison reports metadata continuity only. Use the native security jobs,
archive gate and independent signature verification for byte-level evidence.
scripts/trust.py reads III receipts, plans downstream rechecks and evaluates
verified adapter outputs against iv.1. Keep the evaluator behind the verifiers.
Do not import untrusted JSON as facts. Unknown, expired, revoked or conflicting
evidence prevents promotion. File inventories alone cannot resolve components.
Keep production and supported-release coverage separate from historical holds.
The effective date for strict new formal releases is 2026-12-28 04:15 UTC.

The [Cangeq](https://github.com/styayur/cangeq/releases) and
[Suseng](https://github.com/styayur/suseng/releases) repository IDs are
1378504882 and 1409472340. Their 53 and 84 existing attachment fingerprints
were compared with the [earlier inventory](https://github.com/styayur/pfgav/blob/8fc3148c627c85f787568c7c1edd3c84be881292/policy/release-identities.json).
Substituting the former repository name in each URL reproduced the old
fingerprint. All 137 downloads matched the registered digests. Only those
URL changes advance the existing inventory. New IDs remain separate intake
subjects. A verified build signature alone does not authorize distribution.

[Skimmer-Scraper v0.21.1](https://github.com/styayur/Skimmer-Scraper/releases/tag/v0.21.1)
has ten files totaling 551,165,751 bytes. The original intake limit is 512 MiB
per batch. For this exact publication, scripts/trust_watch.py checks the repository,
publisher, uploaders and complete release fingerprint before sending the source
archive and the other nine files through two independent intake calls. Both calls
retain the original limits and byte checks. Any later additions use the ordinary
budget. The release stays under review until the separate evidence requirements
are met.

### Identity checks for signed tag builds

Run `python3 scripts/verify_subjects.py verified-subjects.json` with curl
and an authenticated GitHub CLI. The public identity pins in
`policy/signed-subjects.json` cover the specified releases of Ergondesu,
rhizomaybor, compoto and the three Cangeq 2026.12.0 betas. Download bytes without credentials. Verify the
GitHub attestation, then match the signed SLSA v1 statement against the
repository and owner IDs, hosted runner, workflow, exact tag, source commit,
run and attempt, filename, size and SHA-256. The run and subject must be
reviewed when onboarding any additional tag. A different build or rerun
cannot stand in for the one recorded here. This is a signed provenance check.
It does not establish component coverage, operating system code signing,
reproducibility or a SLSA certification level.

## Build-side archive inventory

After the native package tests, use the pinned composite action
`actions/distribution-inventory` with Python 3.11+ on PATH. Pass one
workspace-relative file pattern per line in `packages`. Upload the new
`distribution-inventory/` directory with the tested packages. The action
records runner identity fields, package digests, and CycloneDX 1.6 file
inventories for ZIP, JAR, XPI, WHL, APK, TGZ, tar.gz and crate archives.
The runner SHA may be a PR merge commit. Keep this evidence distinct
from a signed tag build and compare bytes again on publication.

Every pattern must match. Unsupported formats, empty archives, symbolic
links, ambiguous paths, repeated selections or a pre-existing destination
fail the step. Limits are 50 packages, 50,000 entries per archive, and
1 GiB each for compressed size and total file data per archive. Use a
read-only runner. No release permissions or secrets are needed. The action
does not unpack nested components or resolve license obligations.

## Read-only NSIS review

Run in an isolated, read-only environment with a trusted, pinned 7-Zip CLI.
Supply the original release name and independently verified digest. For example,

```sh
python scripts/nsis_inventory.py download --name app-setup.exe --sha256 "$SHA256" \
  --tool "$SEVEN_ZIP" --required required.json --output installer.cdx.json
```

The optional requirements file maps internal paths (forward slashes) to
lowercase SHA-256 digests from the reviewed source. Output must be new.
The reader streams files without installing. An independent parser checks
the observed solid NSIS LZMA layout, CRC, lengths, offsets and record digests.
An unsupported format, missing requirement or unaccounted difference fails.
The default also rejects unnamed records and size discrepancies. Add
`--observation` only to investigate accounted gaps. Review `@unlisted/`,
listed sizes and reconstructed uninstaller stubs separately. The CycloneDX
1.6 file inventory is incomplete in both modes. It cannot establish the
installed state, dependency licenses, a trusted signature or provenance.

## Producer-side checks

Pin both actions to a reviewed full governance commit. In the build job,
run actions/build-receipt with the staged directory and newline-separated
workspace input paths. It retains a separate receipt named for job, run and
attempt. The partial CycloneDX input inventory covers npm and Cargo lock
metadata. It cannot prove runtime inclusion, rights or installation.

For a flat release directory use actions/release-trust with directory,
checksums, workflow (the producer filename) and phase. Use candidate for
local set closure. Sign the exact same files in a separate hosted job with
attestations and OIDC write permissions. In the publication job provide
GH_TOKEN with attestations read and contents access. Run preflight before
creating the release and published immediately after creation. Both phases
require the original push or dispatch on a version tag. A branch dispatch
checking out a separate tag cannot prove that tag's build. Never run producer
code or unpack payloads in a privileged job. A failed public read requires
investigation, and never authorizes replacing a published asset.

The SHA-256 list must cover each other file exactly once. The signed set
includes the list itself. The verifier checks each subject against the same
run attempt and hosted builder. This does not prevent release creation with
other credentials. Continue monitoring the release inventory independently.
The V envelope and risk transitions live in scripts/evidence_v.py. The
read-only member observer in scripts/member_evidence.py reports package
declarations separately from file coverage. An incomplete observation cannot
establish a complete distribution BOM.
