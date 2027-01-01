<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# Portfolio Editorial Charter · 作品集编辑宪章

Write for the person about to take an action. Start with a concrete task, the first step and any condition that could change the decision. A game can begin with the first turn. A command-line tool can show one input, one result and a recovery step. Keep the author's voice and local terminology.

写给即将操作的人。先交代用途、第一步和影响选择的限制。游戏可以从一次转弯写起，命令行工具可以展示输入、输出和失败后的下一步。保留项目独有的语气、专名与叙述节奏。

- Check the version, download, platform, data location, permissions and network behavior against the relevant build. Name what was measured and where. An untested outcome stays unknown.
- 依照对应版本核对下载、平台、存储位置、权限和网络行为。测试结果写清环境与范围，计划、推测与已验证事实分开叙述。
- Put migrations with the affected release. Retain old limitations, exceptions and public anchors. Preserve attribution, quotations, research conclusions and the history of failed experiments.
- 把迁移步骤放在对应版本旁，保留历史限制、豁免、旧锚点、署名、引文、研究结论和失败记录。维护记录留在开发文档。
- Check English and Chinese for the same user decisions. Keep other languages intact. Never include credentials, private addresses, local usernames or unredacted examples in a public review.
- 中英文要让读者作出一致的选择。译文可各自成句，保留其他语种。公开复核只引用脱敏位置和必要信息。

## Terminology · 术语

| English | 中文 | Usage · 用法 |
| --- | --- | --- |
| Open / Import | 打开 / 导入 | Distinguish reading from adding to a library. 区分读取与加入资料库。 |
| Save / Export | 保存 / 导出 | Name the destination. 标明保存位置或输出格式。 |
| Install / Upgrade | 安装 / 升级 | Mention backup or migration before changes. 先交代备份和迁移。 |
| Retry / Restore | 重试 / 恢复 | Say what failed and which data remains. 说明失败步骤与数据状态。 |
| Permission / Access | 权限 / 访问 | Identify who reads what and when. 说明访问主体、范围和时机。 |
| Local processing / Offline use | 本地处理 / 离线使用 | Check setup, downloads and optional requests separately. 区分首次下载、缓存和可选请求。 |
| Stable release / Prerelease | 正式版 / 预发布版 | Keep the exact tag. 保留准确标签。 |
| Experimental / Unverified / Waived | 实验性 / 未验证 / 已豁免 | A waiver never implies a successful check. 豁免不代表通过。 |
| PFGAV / GitHub / Markdown | PFGAV / GitHub / Markdown | Use official capitalization. Package identifiers keep their spelling. 包名、接口和命令按原样书写。 |

## Local review from source · 在源码目录复查

Start in trusted PFGAV source with Git installed. Use a fresh public audit and trusted local clones in a separate directory, one subdirectory per repository name. Review the numeric IDs before selecting rules. No observation credential, remote lookup, code execution in the target project or working tree update is needed by the editorial command. Git itself runs locally. Store output outside the clones.

使用已核对永久 ID 的公开审计快照。每个本地副本以仓库名命名，须包含快照指定的提交。仅在可信的本地 Git 环境中操作。将结果保存在仓库之外。以下命令适用于含此模块的源码。

```sh
python -m pfgav editorial audit.json clones --output first.json
python -m pfgav editorial next.json clones --baseline first.json --policy review.json --output second.json --json
```

A policy is optional. Replace the example ID, release and brand with reviewed values. Use a version without the tag prefix. Require separate language files only where the project uses them.

```json
{"projects":{"123":{"brands":["ExampleTool"],"version":"1.2.0","bilingual":true}},"exceptions":[]}
```

Review each finding by repository ID, commit, rule, line and locator. To match a locator locally, compute `core.digest([repository_id, path])` using the Git path with forward slashes. Verify the source safely before opening an issue. For a reviewed warning or suggestion add an object with `id` (the full finding ID), `reason` and `until` (inclusive UTC date, YYYY-MM-DD) to `exceptions`. Keep reasons private. Errors cannot be excepted.

按仓库 ID、提交、规则、行号和路径摘要定位。复核普通提醒后，可在本地登记发现编号、理由和有效期。错误不能豁免。敏感信息只走私下处置流程。不要用发现的凭据做登录测试。对可疑历史记录，另行评估撤销和历史清理，保留原始证据。

- **ERROR** covers credential patterns, missing relative README destinations and explicit `Current version` or `当前版本` declarations conflicting with a reviewed version. Confirm each match. A new error returns `BLOCKED` for this command only.
- **WARNING** covers local paths, temporary handoffs, repeated paragraphs, other local links, approximate anchors and differences in explicit versions or GitHub release links. **INFO** covers capitalization and style. Subjective advice never blocks a release.
- Only compare trusted reports. A digest detects accidental corruption. The same repository, commit, rules and project policy allow reuse of complete results. Exceptions are evaluated again. Older errors remain visible. `PASS` means no new error or coverage gap in this check. Read `review` even on a successful exit.

## File coverage · 文件覆盖

The reader checks common documentation, source, configuration and interface files. It reads each selected blob once per repository in batches of up to 1,000 objects or 16 MiB. The limits are 8 MiB per file, 20,000 selected paths and 128 MiB per repository. Large files over 2 MB and generator hints appear in `reads`. Check the generator before editing its output. Look for duplicate headings and inline code in headings when reviewing a fragment link. The parser covers common inline Markdown links. It does not render a site or resolve external URLs.

按文件类型选择文档、源码、配置和界面资源。每库按对象去重，单批上限为 1,000 个对象或 16 MiB。单文件最多 8 MiB，每库最多两万条路径、合计 128 MiB。优先读取 UTF-8 和带字节序标记的 UTF-16。仅当纯文本许可证或第三方通知无法按 UTF-8 解码时尝试 Windows-1252，结果标为候选编码。超过 2 MB 的文件及生成标记另行计数。

Symlinks resolve only to decoded Git blobs in the same tree or an explicitly supplied module at its recorded commit. A missing target, cycle, binary file or undecodable text leaves a gap. The report stores the path digest and reason in `unread`. An unread object stays unreviewed. An unmatched prior finding may have moved or fallen outside coverage. Check it before closing it. The first run with editorial-3 compares earlier IDs and reads the files again.

符号链接只解析到本树或明确指定的子模块锁定提交中已解码的文件。程序不会沿链接打开本机文件。断链、循环、超限和解码失败均留在未读清单内。旧发现本次没有匹配时，应先排除路径变化和覆盖缺口。升级规则后，第一次运行仍比对旧记录，但会重读文件。

## History and release review · 历史与发行审读

Use the source version that includes `--evidence`. Keep inputs and output outside the public tree. Replace the example ID and commit with values from the audit.

在包含此选项的源码目录中执行。将示例 ID 和提交替换为审计中的实际值。输出文件应当尚不存在。

~~~sh
python -m pfgav editorial audit.json clones --policy review.json --baseline first.json --evidence inputs.json --output checked.json --json
~~~

~~~json
{
  "123": {
    "head": "1111111111111111111111111111111111111111",
    "published": true,
    "protected": ["1111111111111111111111111111111111111111"],
    "titles": ["docs: explain how to restore a backup"],
    "releases": ["Back up your library before upgrading."],
    "deployment": {
      "sha": "1111111111111111111111111111111111111111",
      "run_id": 42,
      "functional": true
    }
  }
}
~~~

Only `head` is mandatory for a selected project. Set `fork`, `published` and `integrated` from independently checked records. Include release and downstream commit IDs under `protected`. Use `expected_trailers` for exact attribution lines required on the head. A missing required credit, missing protected ancestor in a complete history, credential pattern or inconsistent map is an error. `titles` checks proposed PR titles. Conventional Commits and short, specific summaries are suggestions. A release opens a semantic review item even when no wording rule fires. Confirm version, known limitations and downloads with the original release.

每个项目只必填 `head`。依据已核实的 Fork、发行与下游依赖信息设置标志。把受保护的发行提交及被引用提交列入 `protected`。如需核验当前提交的署名，在 `expected_trailers` 中逐行列出。普通标题和风格问题只作提示。发行审读还需对照原版本的限制、附件、迁移条件和贡献记录。部署回执只记录操作者报告的结果，不能证明线上功能正常。

`COMPLETE_FOR_HEAD` covers the local ancestry of this commit only. Other branches, remote PRs and unreachable objects require separate evidence. A shallow clone, missing object, message over 128 KiB or traversal limit produces partial coverage. The default is 25,000 commits. Set `limit` between 1 and 50,000. Supply only the repository IDs being reviewed in each batch. Omitted histories remain `NOT_REQUESTED`. The provisional risk tier ranges from H1 for single-author history to H4 for forks. H0 requires independent evidence of isolation.

历史覆盖只计算指定提交的祖先。浅克隆、对象缺失、单条提交超出 128 KiB 或超过提交数上限都会留下缺口。默认 25,000 条，可将 `limit` 设为 1 至 50,000。大批量审计可按仓库 ID 拆分输入。未选项目不计为已审历史。H1 至 H4 是初筛，独立实验 H0 需要另行核实。

For a rehearsal, supply `mapping` as a complete JSON object from each original SHA to its proposed SHA, including unchanged commits. Both sets of objects must already exist locally. The checker compares final trees, parent order, author identity and attribution. A many-to-one group must form a single chain. Merges, signatures, credits, supplied anchors and their ancestors are protected. The client does not validate signing trust, inspect every external consumer, back up a repository, move refs or authorize a push.

预演时可用 `mapping` 提供逐条旧新 SHA 对照，未变提交也要列出。两套对象都应已存在于本地。检查包括文件树、父提交顺序、作者和署名。合并组必须是一条连续链。签名、合并、署名和指定的锚点会连同必要祖先受到保护。结果不能替代签名验证、备份恢复、远端引用核验或独立审核。

Run `python -m pytest -q tests/test_editorial.py tests/test_editorial_history.py` for missing-object, mapping, privacy, link and coverage cases. In CI, use trusted source, a read-only checkout and sanitized inputs. Keep the review report private. Omit `--evidence` to disable history checks or remove the optional editorial step to revert to native CI alone. Preserve old reports.

在 CI 中使用可信源码、只读副本和脱敏输入。报告留在私有环境。移除 `--evidence` 即可停用历史审计。移除可选的编辑步骤即可恢复原生 CI，保留旧报告供复核。

## Resume a full read · 继续全文审读

With this source checkout, save `{}` as `reading.json` outside the clones. Add
`--reviews reading.json --json` to the first command above. A successful scan can
still have unread documents. Each decoded prose path gets a separate entry in
`projects[].reading`. Match its `locator` as described above. Equal `content`
digests let you read the text once, then check links, versions and readers at
each location. Source files stay in the automatic checks. A missing blob stays
in `unread` and cannot earn a reading receipt.

在仓库外新建 `reading.json`，写入 `{}`，给上文第一条命令加上
`--reviews reading.json --json`。扫描通过后仍可能有待审文档。按前文方法匹配
`projects[].reading` 中的路径摘要。正文摘要相同时可共读一次，再逐处核对链接、
版本和读者。源码仍参与自动检查。未读到的文件保留在 `unread`，不能登记为已通读。

~~~json
{
  "shards": 4,
  "projects": {
    "123": {
      "releases": [{"id": 42, "tag": "v1.2.0", "body": "Back up your settings."}],
      "modules": {"tools": {"name": "tools-clone", "sha": "1111111111111111111111111111111111111111"}}
    }
  },
  "receipts": {}
}
~~~

Replace the example values. Omit unused sections. Each release needs its numeric
ID, exact tag and full body. For a link into a submodule, supply the Git path,
the name of a trusted sibling clone and the exact gitlink SHA. Only direct
regular file targets are read. The client never fetches a URL or follows
working tree links. A missing or mismatched pin leaves coverage incomplete.

请替换示例值，可省略不用的部分。发行说明需提供数字 ID、原标签和完整正文。
跨子模块链接需提供模块路径、同级可信副本名和父仓库记录的完整提交号。只读取
直接指向的普通文件，不联网获取模块，也不跟随工作区链接。锁定提交缺失或不匹配
会留下覆盖缺口。

Assign each reviewer a different `shard` (0 to `shards - 1`, up to 256 shards).
After reading, use the item's `key` as a key in `receipts`. Supply nonempty
strings for `purpose`, `audience`, `summary`, `facts`, `reason`, `change` and
`verification`. Set `decision` to `KEEP`, `COPYEDIT`, `RESTRUCTURE`, `CORRECTION`,
`HISTORICAL_NOTICE` or `PROTECTED`. Keep unfinished work pending by omitting
the receipt. Merge private receipts by key and resolve conflicts before rerunning
with a new output path. Check `reading.unmatched` for stale or out-of-scope keys.

按 `shard` 分工，从 0 编号，最多 256 组。全文读完后，把条目的 `key` 作为
`receipts` 的键，按上列英文名填写用途、读者、摘要、事实核查、理由、改动、
验证及结论。未完成时暂不登记。按键汇总私有记录，核对冲突，再用新输出路径复查。
文档的提交、路径或对象变化，或发行记录的标签、编号或正文变化，都需要重新核对。
查看 `reading.unmatched` 中失效或超出范围的键。

A new commit, path or blob invalidates a document receipt. A different release
ID, tag or body invalidates a release receipt. The report records the decision
and receipt digest. It cannot verify the reviewer's judgment. Keep inputs and
outputs private. Receipts cannot waive findings or approve publication.
审读结论和摘要不能证明判断正确，也不能豁免发现或批准发行。输入输出均须保密。
