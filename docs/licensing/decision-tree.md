# Decision tree and operations · 选择、维护与迁移

1. Is this a fork, mirror, archive, deployment or private project? Preserve upstream grants. Verify deployments against their source revision. Keep private evidence outside public artifacts.
2. Can the proposed scope be traced to an explicit grant? If evidence is missing, retain existing rights and request a path-specific review. Keep originals, translations, fixtures, AI-assisted work, models, fonts, databases and embedded libraries separate.
3. For original work, select by function using [policy](../../LICENSE_POLICY.md). Record the exact SPDX expression, owner, path and exceptions. Confirm combination, linkage and actual distribution before changing any grant.
4. Open a scoped PR. Preserve existing notices, verify packaged and hosted source, and check the final head with native CI. Record merge, deployment and release independently. A published version keeps its original terms.

先分上游、归档、部署与私有范围，再核对授权链和分发形态。来源未清时暂停对应部分。按路径记录现有条款和拟议授权，在独立 PR 保留原始声明并验证实际产物。分别回读默认分支、版本和生产站点。

## Reproduce · 复现

Use Python 3.12 or later and Git from the repository root.

```sh
python -m pip install -r requirements-dev.txt
python scripts/license_registry.py --check
python -m pytest -q
```

The registry rebuilds from the reviewed compressed JSON records under [evidence](../../evidence/licensing/). Each record contains repository metadata, immutable tree observations, release asset names and digests, contributor history, and available probes. The adjacent SPDX 2.3 files are dependency graph exports. They describe a repository at export time. They do not attest to the contents of a binary. Use the repository name as the filename without the suffix.

从发布目录之外的受限工作区采集。使用现有 Portfolio audit 的公开清单，核对观察范围，再运行下列只读命令。第一项按清单 SHA 获取 Git 对象。第二项以字节为上限读取最近观察到的发行归档。第三项预览锁文件冲突的 Issue 操作。

```sh
python scripts/license_audit.py "$AUDIT_OUTPUT_DIR"
python scripts/license_release.py pearlite727 125000000
python scripts/license_issues.py pearlite727
```

The weekly audit uses the existing admission and reporting workflow. A mismatch in public IDs stops token issuance. Review renamed or new repositories by numeric ID in observation-scope.json. The monitor reads public Git objects without checkout, then publishes identifiers, hashes and fixed review codes. A changed fingerprint or incomplete scan requires review. Unchanged review findings remain open risks. No content token is passed to the scanner. The separate operator command accepts --apply only for authenticated issue reconciliation. It checks the current default branch again, ignores forks and archives, and deduplicates threads by repository ID, author and type. Never run with write access on untrusted refs.

## Incremental input review · 增量核验

Keep the v0.2.0 records intact. The registry checks the aggregate SHA-256 and replays ordered [input reviews](../../evidence/licensing/transitions/). The original host observations, dependency graph and releases retain their observation dates. Only reviewed inputs advance. An input review cannot approve a release, license change or exception.

先核实公开仓库 ID、默认分支 SHA 和来源，固定前后两个 Git 对象，逐项检查依赖、清单、锁、贡献者和通知差异。保留旧记录及每次增量，禁止重置原始摘要。使用受信任的本地副本，不执行目标代码。以 [AnamaAura 第一次复核](../../evidence/licensing/transitions/AnamaAura/0001.json) 为例，复核者应独立下载其中 source 指定的包及 supplement 指定的文本，按原始文件名和补充文件键保存。检查压缩包内部的清单、通知、实际署名、来源、使用范围、组合条件及摘要。查看 [MPL 文件边界](https://www.mozilla.org/en-US/MPL/2.0/FAQ/)、[MIT 声明义务](https://opensource.org/license/mit)和 [SQLite 自身声明](https://www.sqlite.org/copyright.html)。新仓、新授权和未支持的依赖来源须另行审查。

```sh
python scripts/license_transition.py NAME REPO REVISION
python scripts/license_transition.py NAME REPO REVISION --append REVIEW.json --packages DIR
python scripts/license_registry.py
python scripts/license_registry.py --check
python scripts/license_transition.py NAME REPO REVISION --recheck --packages DIR
python -m pytest -q tests/test_license_governance.py
```

The first command previews the exact change. Put it under `change` in the independent review and supply reviewer, source, ownership, distribution, compatibility, limits, decision and packages. The current automatic package verifier supports new crates.io entries in root Cargo.lock with a reviewed MIT choice. Unresolved or unsupported additions need separate review and verifier support. Archive verification checks lock digests, manifests, selected terms, notice digests and supplemental references. The offline registry checks the saved chain. Keep both reviews and receipts under native PR controls. SHA-256 detects changes to the recorded bytes and cannot authenticate the reviewer.

For the [explicitly reviewed lock revisions](../../scripts/lock_review.py), the verifier checks both commits, both scan digests and the full reviewed package list. Store each npm archive as `name-version.tgz`, replacing the slash in scoped names with `+`. Keep Python archives under their original filenames. The OPin change is a version bump of its editable local project. Its external resolution must be identical. The Biome CLI packages reference the same-version wrapper’s MIT and Apache texts. Recheck the actual bundle separately before distribution.

For a review marked `resolutionReview`, match the previous and target Git revisions and the digest of the entire decision. Collect each remote archive under its recorded `file` name. For each entry in `supplementSources`, save the linked upstream notice in the same directory under the indicated filename. A `file:` reference is read directly from the target commit. The verifier checks the locks and the recorded archive and notice hashes. A lock can include optional, test or platform-specific entries. Inspect the actual distribution separately.

标有 `resolutionReview` 的复核记录绑定前后两个 Git 对象及完整决定的摘要。按 `file` 保存归档，按 `supplementSources` 的文件名和来源补齐上游许可。`file:` 项从目标提交读取。锁中的可选项、测试组件和平台依赖可能不随产品分发，仍须核对实物。

指定的依赖更新仅适用于清单内一组精确的前后对象。新的提交、替换包、通知或摘要均须另行核验。更名前的历史记录仍使用原仓库名，现行监测按固定仓库 ID 和已审查的对应名称进行。

PFGAV 可在写入登记表前，以已审查的暂存树 `git write-tree` 作为 REVISION，避免自引用。无依赖变化时 packages 为空数组并省略 --packages。使用 --append 前后均须核对差异，合并后以主线完整提交 SHA 再执行 --recheck 比对输入指纹。回滚以新变更留痕。发行文件、站点及历史豁免分别复核。

## Scope and limits · 覆盖边界

The scanner reads raw Git blobs. It records notice paths and blob IDs, literal SPDX headers, common manifests, lock entries, vendor directories and candidate assets. It does not follow symlinks, load submodules, fetch LFS objects or interpret code. Binary resources, unsupported manifests and text over 4 MB need separate inspection. Package ranges are declarations. Rust and Python lock entries often lack licenses. Review resolved versions against actual packages and SPDX evidence. Generated files, test fixtures and dependency licenses can cause false positives. A license filename, a README badge and a successful HTTP response are insufficient proof.

采用 [packaging](https://packaging.pypa.io/en/stable/licenses.html) 的 SPDX 解析器，版本固定在开发依赖中，许可为 Apache-2.0 或 BSD-2-Clause。它可验证表达式，无法识别任意自然语言许可。GitHub 依赖图减少重复安装成本，仍可能缺少工作区和内嵌资产。jsonschema 仅用于模式验收。新增高成本全文或二进制扫描工具前，须复核版本、维护状态、许可、运行时间与误报。归档探针验证摘要并统计候选文件名，安装器、通知正文、实际链接与源码完整性须另审。

## Release review · 发行复核

Use python scripts/license_gate.py REVIEW.json on a reviewed distribution manifest. Supply name, commit, builtFrom, sourceSha256 and the packages array. Each package must carry name, version, selectedLicense, use, evidence and a reviewed compatible flag. The test fixture in tests/test_license_governance.py shows the boolean attestations. A networked build also requires deployedCommit and sourceLinkVerified. Use a concrete selection for each OR choice. An empty package list needs noDependenciesVerified set to true. The command fetches the public revision archive and compares the independently recorded digest. The operator must first verify the actual binary, notices, installation materials and running site. A matching Git archive alone cannot establish completeness.

发行复核使用独立审查的分发清单。每一包都须绑定版本、实际用途、所选许可和证据。存在 OR 时记录实际选项。空依赖表须另行确认并将 noDependenciesVerified 设为 true。运行时入口及安装资料由验收人员另行核对。脚本会重新下载固定提交的源码并比对摘要，不接受未确认的分发清单。

## File-specific grants · 文件级另授

For a root licensing.json listing exact Git blobs, FILE_GRANT_REVIEW blocks a changed, missing or unreadable scope. Review the new authors, content, histories and grant authority before proposing any replacement. A former grant remains scoped to the original bytes. Directory manifests have separate rules and still require human review.

每次扫描重新比对文件路径和 Git 对象。清单所列文件发生变化、删除或被替换为符号链接时，暂停套用原另授范围。核验新增贡献和授权后才能调整清单。旧对象继续适用原条款。目录规则仍须人工复核。

## 制品与部署复核 · Distribution and deployment

在独立目录下载固定提交源码和发行附件。以发布平台、独立构建或签名清单的 SHA-256 核对原始附件。保留失败响应、长度、摘要和观察时间，逐个核对归档内声明的路径与原始字节。安装程序须在对应平台的隔离工作机完成安装、启动、声明访问和卸载。记录旧版共存、更新和恢复结果。使用实际制品生成清单，空扫描或仅能识别封装器时须回查安装后的文件与构建输入。

运行 `python scripts/distribution_gate.py path/to/distribution.json`。使用 [离线测试](../../tests/test_distribution_gate.py) 的 bundle 函数查看最小字段结构。只在受信任的本地证据目录运行。每个附件单独提交一份记录。公开仓库的 repository、repositoryId 必须与准入表一致，version、commitSha、sourceUrl、license、buildWorkflow、buildRunId、artifact 和 artifactSha256 应分别对应发行版本、固定源树、适用条款、工作流和原始文件。notices 列出包内路径及正文 SHA-256。sbom 与 provenance 分别提供同目录的 file、sha256。review 嵌入原发行审核记录，含固定源码归档的 sourceSha256。持续巡检按 UTC 检查例外到期和重复范围，例外仍不改变漂移判定。

该命令适用于 ZIP 和 TAR 的严格子集。CycloneDX JSON 应在 metadata.component 指明附件名、版本与 SHA-256。组件列表使用扁平结构，逐个对照审核记录中的捆绑及链接项。以真实组件版本和来源区分同名组件，无法无歧义表示时停止。声明路径与摘要来自独立审核。保留 AND 的全部义务、WITH 的特定例外和 OR 的实际选项。需单独复核声明正文、著作权和兼容性。

先使用发行方的签名验证工具校验附件和签发身份，保存完整回执。对于 GitHub 原生证明，可用 `gh attestation verify ARTIFACT --repo styayur/REPOSITORY --format json`，核对签发工作流和源提交，提取已验证的 in-toto v1 声明。当前接口检查 SLSA v1 的主体、精确 Git 来源、工作流路径和运行尝试链接。结构一致不证明签名可信、组件覆盖完整或可复现。

生产部署按最后一次成功的环境回执定位，比较部署 SHA、页面内版本与实际来源链接。重新访问线上站点、交互界面、通知和固定源码下载。未发布的主线提交单列。重命名按永久 ID 对账，归档与历史标签单独维护。发现失配时保留原始快照，修复后另存新证据。私有项目以只读身份在受限目录核对，公开报告只列总数。按仓库 ID、提交、附件 ID、运行及观察时间归档，保存独立摘要副本。恢复时先复算摘要，再重放登记表生成、离线门禁和线上回读。

Run the distribution gate once per downloaded ZIP or TAR after authenticating the build statement. Retain the original bytes, verified signature receipt, review, flat CycloneDX inventory, SLSA statement and installation results. The command verifies internal consistency and the public source archive. It cannot certify the signer, component completeness, compatibility, installer behavior or the live deployment. Unsupported formats require a separate review. Keep historical grants and failed checks available for replay.
