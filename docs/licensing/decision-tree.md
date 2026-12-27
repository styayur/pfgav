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

审批后更新对应压缩记录，使用 scripts/license_scan.py 的 scan(root, sha) 从完整 Git 对象重新扫描。保留原记录作历史证据，更新 decisions、授权变更依据和发行信息。运行 python scripts/license_registry.py 生成清单，再检查差异、模式和测试。例外不改变扫描结果。每次上线从独立环境核对最终 URL、源码下载、归档哈希、版本和中英文声明。

## Scope and limits · 覆盖边界

The scanner reads raw Git blobs. It records notice paths and blob IDs, literal SPDX headers, common manifests, lock entries, vendor directories and candidate assets. It does not follow symlinks, load submodules, fetch LFS objects or interpret code. Binary resources, unsupported manifests and text over 4 MB need separate inspection. Package ranges are declarations. Rust and Python lock entries often lack licenses. Review resolved versions against actual packages and SPDX evidence. Generated files, test fixtures and dependency licenses can cause false positives. A license filename, a README badge and a successful HTTP response are insufficient proof.

采用 [packaging](https://packaging.pypa.io/en/stable/licenses.html) 的 SPDX 解析器，版本固定在开发依赖中，许可为 Apache-2.0 或 BSD-2-Clause。它可验证表达式，无法识别任意自然语言许可。GitHub 依赖图减少重复安装成本，仍可能缺少工作区和内嵌资产。jsonschema 仅用于模式验收。新增高成本全文或二进制扫描工具前，须复核版本、维护状态、许可、运行时间与误报。归档探针验证摘要并统计候选文件名，安装器、通知正文、实际链接与源码完整性须另审。

## Release review · 发行复核

Use python scripts/license_gate.py REVIEW.json on a reviewed distribution manifest. Supply name, commit, builtFrom, sourceSha256 and the packages array. Each package must carry name, version, selectedLicense, use, evidence and a reviewed compatible flag. The test fixture in tests/test_license_governance.py shows the boolean attestations. A networked build also requires deployedCommit and sourceLinkVerified. Use a concrete selection for each OR choice. An empty package list needs noDependenciesVerified set to true. The command fetches the public revision archive and compares the independently recorded digest. The operator must first verify the actual binary, notices, installation materials and running site. A matching Git archive alone cannot establish completeness.

发行复核使用独立审查的分发清单。每一包都须绑定版本、实际用途、所选许可和证据。存在 OR 时记录实际选项。空依赖表须另行确认并将 noDependenciesVerified 设为 true。运行时入口及安装资料由验收人员另行核对。脚本会重新下载固定提交的源码并比对摘要，不接受未确认的分发清单。

## File-specific grants · 文件级另授

For a root licensing.json listing exact Git blobs, FILE_GRANT_REVIEW blocks a changed, missing or unreadable scope. Review the new authors, content, histories and grant authority before proposing any replacement. A former grant remains scoped to the original bytes. Directory manifests have separate rules and still require human review.

每次扫描重新比对文件路径和 Git 对象。清单所列文件发生变化、删除或被替换为符号链接时，暂停套用原另授范围。核验新增贡献和授权后才能调整清单。旧对象继续适用原条款。目录规则仍须人工复核。
