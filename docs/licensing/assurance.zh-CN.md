# 许可证与发行核验记录

2026-12-28 UTC。**全账户验收 BLOCKED**。**治理服务 OPERATIONAL**。[修复后集中巡检](https://github.com/styayur/portfolio-governance/actions/runs/52199974340) 在主线 13707753b8e42a5bf85f8d504190d7c9ba3bf7c2 成功。47 个登记对象无缺失，核对 47 组输入指纹后漂移为零，复核标记仍为 33 仓 64 项。中枢本地完整测试 454 项通过。见 audit.json.gz 的两轮观察。工作流健康另有未清项。巡检成功只证明该工作流覆盖的规则通过。

## 范围与证据

以永久 ID 对照两套接口，覆盖 47 个公开仓库和 4 个私有仓库。私有材料在隔离目录复核，公开记录仅含总数。未修改个人主页、旧标签、历史附件、基本制度或豁免。主线、被审提交、部署和发行独立登记，观察期间有并行提交。最大风险是把主线上的修复当成已经交付给用户的内容。

机器结果见 [closure.json](../../evidence/licensing/assurance/closure.json)。同目录中各表为 UTF-8 JSON 经 gzip 压缩。portfolio 按永久 ID 登记，ledger 记录施工范围，pulls 提供 PR、提交、检查链接、源码包摘要和文件核对。flags 列出 33 个仓库的 64 个标记及分类依据。未能确定范围的记录保留阻塞，未用例外冲抵。原始注册表和历史报告继续保留。

## 已执行的修复与限制

* [calligra #112](https://github.com/styayur/calligra/pull/112) 已纳入 #111 的 Web 安全修复。固定提交的 14 个授权对象再次匹配。原 21 项整改合并 20 项，授权对象合计 101 个，其中 87 个已合并。[原生检查](https://github.com/styayur/calligra/actions/runs/52195017621) 中 Web、Android、Windows 成功，API 在依赖审计失败。API 回归 161 项通过。Pillow 13.0.0 的 [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) 涉及 ImageMath 整数运算导致进程异常退出。未发现应用直接使用该接口，仍需排查间接调用。观察时 [PyPI](https://pypi.org/pypi/Pillow/json) 无修复版本，见 pillow.json。保留阻断，待可验证的修复可用后重跑 API、安全、视觉和发布验证。
* [compoto #84](https://github.com/styayur/compoto/pull/84) 在桌面端保留 opener 许可和改动记录，调整其 Linux/BSD 适配，锁定 zbus 6.9.0。[CI](https://github.com/styayur/compoto/actions/runs/52194744681) 和[已发布安装器测试](https://github.com/styayur/compoto/actions/runs/52196859573) 通过。v0.2.0 的 NSIS 清单未见独立许可文件。[#85](https://github.com/styayur/compoto/pull/85) 已合入六份随包文件及安装和卸载校验。[预览构建](https://github.com/styayur/compoto/actions/runs/52197707002) 下载后，三份与 Git 字节一致，另三份只差换行。见 preview.json。此证据不能替代新版签名发行、完整传递许可或 Linux 桌面实测。
* [PearLite727 #34](https://github.com/styayur/pearlite727/pull/34) 修复测试在初始化完成前判断菜单、保存后在事务提交前读取状态的时序风险。等待界面、焦点、保存提示和 IndexedDB 提交，再校验刷新后状态。Chrome、Firefox、WebKit 各用桌面与触摸模式运行三轮，共 18 个会话无报告错误。触摸与桌面覆盖不同交互，未证实旧超时只有一个原因。
* [治理中枢 #112](https://github.com/styayur/portfolio-governance/pull/112) 增加制品核验、来源绑定和例外到期检查。[首次集中巡检](https://github.com/styayur/portfolio-governance/actions/runs/52196717767) 的 5 处变动分别涉及中枢脚本、V2Wpro 导出、Jielliuq 样例、Skimmer-Scraper 内嵌包及 Entomarium 素材。按固定 Git 对象核对后重新生成登记表。两份内嵌 TGZ 都含许可正文，分别为 AGPL-3.0-only 和 MIT。Entomarium 现有 3,086 条图片声明，2,531 条 CC BY 与 555 条 CC0，均含来源、署名、修改、条款与摘要。尚未逐张取得独立上游确认。OPin 的原始 87 条链接继续保留来源边界。

## 依赖与发行

dependencies 保留最初 444 行和每行处置。309 个工作流引用、44 个依赖图根节点、50 行有精确包正文、5 行原包仅有声明及外链（已按确切包声明回读对应标准文本，见 nuget-references.json）、36 行仍需核实解析或工作区关系。工具引用中 286 行关联上游正文，其他行见具体引用证据。terms 保存包级证据，工作流正文见上一级 actions-notices.json.gz。受限的 7z-wasm 仍需核实实际捆绑、对应源码和 unRAR 限制。复合表达式和第三方子组件分别复核。未按包名推断授权，未把工具引用自动计入制品。

history 覆盖 39 仓 320 个已公开 Release，映射至按仓去重的 309 个提交。artifacts 逐项列出 1,980 个附件的 URL、摘要、来源和缺口。current 单列 33 个 Latest 的 194 个附件。公开取证截止时 190 个 Latest 附件通过长度与摘要核对。剩余 3 个媒体项目压缩包与 1 个视频附件未核。8 个关键附件另在干净目录重新下载，由 Windows certutil 复算，见 second.json.gz。sboms 保存 90 份基于附件的 Syft CycloneDX 扫描，空结果或只识别封装器时不能推定没有捆绑依赖。proofs 保存 GitHub 验证回执，25 个附件可按签名主体、摘要、工作流和源提交关联。工作流候选、同名文件、源码 ZIP 和摘要相符均不能独立证明构建来源。未宣称字节级复现。历史风险列表示标签层的待核起点，以附件级别的实际结果细分。

sites 覆盖 24 个 Pages 站点。入口及部署提交的固定源树均可访问。只有一个首页 HTML 直接提供精确提交链接，另有站点在资源中包含版本字符串。抽查浏览器入口时限制了跨域和媒体请求。matsh 两次等待加载超时，另行确认可读取文档主体。未穷尽动态菜单。九个部署提交与当时主线不同，已保留其固定源树。部署回执与固定源树可用，仍不足以证明全部生产页面具备可见、准确的源码和第三方声明入口。

## 历史附件校验警示

[LGXT-Assistant v3.2.0](https://github.com/styayur/LGXT-Assistant/releases/tag/v3.2.0) 与 [v3.2.1](https://github.com/styayur/LGXT-Assistant/releases/tag/v3.2.1) 的 Android APK 均与各自 SHA256SUMS.txt 声明不一致。在不同目录重新下载两份 APK 和两份清单，certutil 计算的每份文件摘要都与 GitHub 附件元数据一致，同版清单失配仍然存在。具体摘要和 URL 见 closure.json 的 historicalChecksumConflicts。涉及的 APK 附件 ID 为 576175746 和 576964320。附件表的 digest 只表示与 GitHub 平台记录一致。

暂停认可这两个旧 APK，待取得对应构建日志和签名身份核验。此结果无法判定原因，不能据此断言文件遭到篡改。历史标签和附件均保留。当前 Latest 在可比范围内未发现同类失配。

sidecars.json.gz 索引 462 个已核摘要的发布元数据、物料和校验文件。以同仓、同标签及文件名精确匹配，共 1,407 个附件在发布清单和独立下载间相符，其中 150 个属于 Latest。91 份明确提供完整提交的记录均与所映射标签一致。发布方自述与签名构建证据分列，未进入清单的附件仍保留原核验级别。

## 持续运行

按[维护手册](decision-tree.md)复算注册表、验证例外和制品、保存失败证据并复查生产站点。新版本须重新核对实际安装内容和来源。只在能确认权属时更新授权。构建失败、证据缺失和历史限制分别记录。此报告仅记录工程核验范围。

## 后续发行和部署核验

沿用原生依赖、安装和平台检查。公开仓库可在上传 Pages 之前调用固定提交的 `styayur/portfolio-governance/actions/pages`，传入已构建的 `directory`。只适用于当前提交直接构建且允许增加静态文件的站点。部署后对照 Pages 成功记录、`source-info.json` 中的提交和 HTML 摘要，另核对界面链接。其他标签构建和精确复现项目须单独适配。

`python scripts/archive_gate.py review.json` 用于已审核的公开 ZIP。输入须来自独立复核，沿用 license_gate 的提交、源码摘要和发行审查字段。另填 tag、workflow、asset、sha256、created（UTC 时间）、licenseSha256、reviewedMembers（成员路径到 SHA-256）和 texts（摘要到 UTF-8 正文）。每个捆绑或链接的 packages 条目用 noticeSha256 绑定含署名的全文。构建时调用 archive_gate.notices 生成 THIRD_PARTY_NOTICES.txt。校验会匿名下载、逐件核对、验证根 LICENSE 和通知，并用 gh 限定仓库、签发工作流、源提交及 SLSA v1 签名对象。保留输出中的 CycloneDX 文件清单和验证回执。文件层清单不确认组件完整性，仍须提供组件级物料和原生安全审计。

每周巡检按仓库 ID 对应的排序轮换抽查，记录最近 20 次发行中最新稳定版的一个附件。公开观察与强制发行检查分开，摘要、归档候选文件和证明存在性均不等同签名核验。缺失、不可用和媒体范围在 release-watch.json 分列。保留此前冻结记录，不追补历史签名。

### 对象与生成代码复核

[主线取样](https://github.com/styayur/portfolio-governance/actions/runs/52211941177) 报告四组输入变化。分别复核 compoto #86 的随包通知、rhizomaybor #81 的 7-Zip 组件条款、chat-exportable #25 的 remark-math 正文，以及 chat-exportable-beta #5 的版本边界。各仓扫描指纹均与该次观察逐项比对。beta 根目录仍缺独立授权，保留 ROOT_UNVERIFIED。

[对象清单](../../policy/component-objects.json) 将 Entomarium 署名、照片元数据及两组衍生图，Skimmer-Scraper 内嵌包和 rhizomaybor 的 7z 运行时绑定到 Git 对象。巡检比较实际文件及整棵目录树。新增、删除或同路径替换均需复核。更新前应检查上游许可、衍生关系、实际分发及源码义务。对象相同只说明内容未变。

gitpad-plus、glyphibe 与 ipa-first-tts 的三个文件同时包含源码头和生成模板。扫描器识别模板注释中的转义换行。三项生成内容的标识与各自文件头相同。保留无效标识的检查和原始审计快照。

### 发布后独立检查

将 actions/verify-release 固定到中枢的完整提交。调用方在可信 main 分支通过 workflow_dispatch 运行，使用全新 Ubuntu 作业，检出同一提交并关闭凭据持久化。仅需 contents、actions 和 attestations 的读取权限。先安装 requirements-dev.txt 指定的 packaging 版本，使用 Python 3.11 以上及 GitHub CLI。输入 review 指向已提交且经过审查的 JSON，禁止直接传入 PR、发行附件或用户上传的记录。

在 archive_gate.py 所需的发行记录之外，securityJob 记录原生依赖审计的 id、工作流文件路径 workflow、作业名 name 和实际审计步骤名 step。复核人应核对工作流和依赖范围。检查要求作业及运行均绑定发行提交，重跑次数一致，审计步骤实际成功。通过后在 RUNNER_TEMP 下生成 release-receipt.json，含安全作业、文件级清单和签名验证结果。组件识别仍需人工证据。适配器只接受具有逐文件审查清单、根授权和统一通知的公开 ZIP。安装器、平台信任及部署回读沿用项目原生门禁。

### 字体与渲染依赖

组件监控增加 calligra 的 13 对样本与压缩字体，以及 Caligura 的 Klee One、Ma Shan Zheng 和 musical-spinningtop 的 Noto Serif CJK SC。前三类以上游字体和 OFL 原文为据，后者核对 [Serif2.003](https://github.com/notofonts/noto-cjk/tree/Serif2.003/Serif) 的原始字形文件与许可。更新时要重新核对字体、署名、压缩关系和随包告知。

[分享卡渲染调整](https://github.com/styayur/musical-spinningtop/pull/38) 删除 Pillow，分别核对三种 Python 环境实际使用的 fonttools 和 pypng 包内正文。fonttools 的外部组件条款单独保留。数据与素材的复核继续开放。
