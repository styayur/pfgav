<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Empiricism 0.2 · 可复验的治理

[Operating guide / 操作指南](../foundation/README.md) · [中文指南](../foundation/README.zh-CN.md) · [PGI](measurement.md) · [Repairs / 整改](execution.md) · [Portfolio VII](../assurance-vii/README.md)

## Acceptance · 验收

Record the full revision, state and evidence for every row. Require PASS for each of [F1–F14](../foundation/acceptance.md) and E01–E08 before publishing a GitHub release. Repeat the channel checks on public bytes. E09 and E10 record the public distribution results separately. Report outstanding channels explicitly. The [frozen register](knowledge.json) has no approval requirement. The portfolio verdict, PGI values and observed prices do not decide release eligibility.

逐项记录完整修订号、状态及证据。GitHub 正式发布前须通过 F1–F14 与 E01–E08，公开后分别回读 E09、E10，明确未完成的渠道。知识库保持冻结，搁置无需额外审批。组合结论、指标值及费用不参与产品放行。

| ID | Evidence required | 必要证据 |
| --- | --- | --- |
| E01 | Ten PGI definitions, numerator, population, missing inputs and conflict tests | 十项定义、分子与总体、缺失和冲突测试 |
| E02 | Scoped requests, retries, conditional reads, elapsed time and one live CI attempt. Test receipt binding and unknown cost | 实测请求、重试、条件读取、耗时与 CI。验证费用凭据绑定及未知处理 |
| E03 | Cold and warm reads for each public reference, checked IDs and unchanged heads | 逐仓首次及缓存复验、身份和提交一致性 |
| E04 | Inject quota, transport, malformed data, paging drift and cache conflicts | 注入配额、传输、异常输入、分页漂移与缓存冲突 |
| E05 | Separate signed repair rehearsal, default deny, journal, replay, read-back and rollback | 独立签名整改演练、默认拒绝、日志、防重放、回读及回滚 |
| E06 | CLI, GUI, Python API, contract, legacy compatibility and independent gate results | 客户端、回环界面、API、契约、旧快照兼容与独立判定 |
| E07 | Installed candidate on native Windows PowerShell 7 and Linux, isolated build and bilingual browser tests | 双平台全新安装、隔离构建与双语浏览器验证 |
| E08 | Exact source builds, channel comparison, pinned publisher configuration and no unapproved grants | 精确源码重建、渠道比对、固定发布配置与权限核对 |
| E09 | Anonymous GitHub Latest assets, hashes, main, tag, production site and repeat clean installation | 匿名复核 Latest、制品、主线、标签、生产站点及再次全新安装 |
| E10 | PyPI project identity, verified upload and anonymous index installation of the identical wheel | PyPI 项目归属、上传回执与匿名安装同摘要 wheel |

Run `python -m pytest -q` and `python scripts/build_site.py --check`. With the client installed, run `python scripts/reference_audit.py NEW_DIRECTORY`. The [cohort](reference.json) deliberately includes a personal sample, organization projects and an archived application. GitHub size, owner type and primary language are observations. This convenience sample cannot establish project quality. Each sample uses five anonymous GET attempts before retries. A changed default head makes the pair inconclusive. A 304 still consumes a request. Keep partial observations with their time and scope.

执行上述测试和参考采集，输出目录需为新目录。选取个人示例、组织维护项目及归档应用，记录 GitHub 规模字段、所有者类型与主要语言。样本不用于推断项目质量。每个样本正常请求五次，提交变化时不判定两次结果等价。304 也占一次请求。保留部分观测及采集时点、范围。

## Distribution · 分发

1. Build the reviewed commit twice in empty directories using `python scripts/build_distribution.py DIR` with uv 0.13.13. Run `python scripts/verify_channel.py SHA FIRST SECOND`. The source archive carries the registry and guides. The wheel excludes reference operators and has no runtime dependencies. Test the exact candidate offline with `python -m pip install --no-index PATH_TO_WHEEL`.
2. Preserve existing releases. Match the new tag to the reviewed commit. After publication, fetch all four GitHub assets anonymously, compare the manifest digest out of band and repeat the comparison against a clean build.
3. The [Trusted Publishing template](../../automation/release/publish-pypi.yml) has no execution authority in its template directory. Activation requires a protected main-only GitHub environment named `pypi`, explicit job-scoped OIDC approval, and a [PyPI publisher](https://docs.pypi.org/trusted-publishers/creating-a-project-through-oidc/) for `pfgav`, owner `styayur`, repository `pfgav`, workflow `publish-pypi.yml`, environment `pypi`. Activate via reviewed PR in `.github/workflows/`. Dispatch only from main with the SHA-256 of the accepted GitHub checksum file. Verification runs without OIDC. The upload job never checks out project code.
4. Verify both PyPI SHA-256 entries, provenance and the public wheel in an empty environment with `python -m pip install --isolated --no-cache-dir --index-url https://pypi.org/simple pfgav==0.2.0` after publication. Compare pip's installation report with the signed publication provenance. Preserve discrepancies. Stop distribution on any mismatch and prepare a new reviewed version.

从已审提交独立构建两次，逐件比对。使用准确候选包离线安装。正式发布前核对新标签，发布后匿名下载再验。PyPI 模板默认不执行，限定 GitHub 环境与发布身份，经明确授权和 PR 审查后才可启用。发布作业只接收核验过的制品。上传后核对两个包的摘要和来源，再从公开索引全新安装。发现不一致须停止该渠道分发，保留证据，通过新版本纠正。
