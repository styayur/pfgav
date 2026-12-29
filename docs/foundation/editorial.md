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

检查范围为快照提交中的常见 UTF-8 文档、源码、配置与界面资源。敏感模式也检查受保护目录，编辑建议跳过第三方、样本和历史证据。单文件上限为 2 MB，每仓库至多选择两万个文件、合计 128 MiB。缺失提交、编码、大小或覆盖缺口显示为 `PARTIAL`。链接规则只识别常见行内 Markdown 链接和简单标题。外部链接、语义等价、截图、压缩包、历史发布和实际交互需另行核验。历史基线记录已观察快照之间的差异，不推断未读取的提交。
