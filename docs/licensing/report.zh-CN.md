# AGPL 优先治理工程验收

最新的[许可证与发行核验记录](assurance.zh-CN.md)单独保留。以下为上一轮基线。

## 1　执行摘要

状态为 **BLOCKED**。完整仓库枚举与逐仓初审已完成，部分应用已按 MIT 原许可的再许可条款调整。权属、发行附件、部署映射和原生 CI 仍有缺口。本报告只给出工程证据，不能作为完整法律鉴定。

## 2　基线

2026-12-27 UTC 通过认证的 GitHub REST owner 清单及 GraphQL viewer.repositories 交叉核对 51 个仓库，其中 47 个公开、4 个私有。含 3 个公开上游派生及 4 个归档仓。两份接口清单和各个 Git 对象树按仓库 ID、默认分支提交核对。共 26,428 个文件树条目。初次观察后六仓有并行提交，二次扫描的许可输入指纹相同。变更项目另见底表及回读记录。

公开仓仅存公开证据。私有仓在受限工作区保存独立注册表、提交和归档记录，未公开名称、链接、路径和代码。内部状态与测试仓不自动授权，内容站点按内容和引擎分开处理。历史发行和标签未修改。

## 3　选择依据

遵循[正式制度](../../LICENSE_POLICY.md)。应用优先 AGPL-3.0-only，基础设施和 SDK 保持复用能力，保留原有后续版本选项。GitHub 识别值独立记录。未知、未识别或无根文件均不能推导出许可缺失。

## 4　逐仓结果

[公开矩阵](matrix.zh-CN.md)列出 47 个项目的基线、目标、决定、处理状态和定位链接。[机器清单](../../policy/license-inventory.json)记录提交、原生标识、声明文件、指纹、清单和风险代码。策略目标与默认分支实际状态分别查看。上游、归档及预览站点的处置理由均在矩阵内。

## 5　权利来源

每个压缩记录中 history.counts 提供 GitHub 作者与首末提交，coauthors 保留联署线索，licenseCommits 指向根授权历史。source.authors 为可得 Git 日志中的名称统计。浅历史看 shallow，派生仓的 API 作者抽样看 partial。姓名与机器人提交不能替代权属证明。source.provenance 只识别有限的版权和生成关键词，未命中不能排除生成或摘录风险。

[Entomarium](../../evidence/licensing/Entomarium-records.json) 的 389 个媒体条目保留逐照片来源和声明链接，仍须回查授权。[OPin](../../evidence/licensing/OPin-records.json) 的 87 条记录仅索引原网址和字段证据计数，统一标记为待审链接。未把外部公告、现代扫描或字体改为 CC0。原始记录仍在各自仓库，中央索引不复制正文或照片。

## 6　实际整改

查看 [PR、精确提交和原生检查链接](../../evidence/licensing/changes.json)。四个 MIT 应用 PR 以各自根 MIT 条款为授权依据，保留全文和版权，增加可机器读取的路径规则。PearLite727 网页 ZIP 随包提供授权和构建提交链接。Petite Grace 将来源和依赖正文带入用户脚本。chat-exportable 的应用与 SDK 各带相应许可，SDK 构建不再复制应用授权。V2Wpro 的网页应用、流式包、格式和 CLI 使用不同范围。OPin 修复公告数据集对软件许可的误用。具体合并状态以矩阵和链接为准。

### 按文件增加许可选项

权利人确认可就本人原创、独占权利的应用代码增加 AGPL-3.0-only 选项。对候选文件核对来源提交、GitHub 作者映射、联署、生成信号和第三方标记。任何一项存疑即排除。实际条款由各 PR 的 APPLICATION-LICENSE.md 和 licensing.json 确定。[文件清单](../../evidence/licensing/file-grants.json)记录 101 个路径、对象和历史。未合并的条目仅记录提案。第三方内容、未来修改和未审清的部分没有获得新授权。所有原 MPL 与 GPL 后续版本权利继续有效，组合发行条款不变。

| 项目 | 范围 | 边界 |
|---|---|---|
| [fitimart](https://github.com/styayur/fitimart/pull/75) | 商城界面 50 个 | 排除 app/storefront.css、components/feed/feed-manager.tsx 中涉及的生成线索，见 [a8d4591](https://github.com/styayur/fitimart/commit/a8d459166b765694d00dc7922aad31c6be3e7bfc) 和 [ae4f203](https://github.com/styayur/fitimart/commit/ae4f20306fceca7e6d08b2f1973bf4a037563720)。另需贡献来源及权利确认 |
| [rhizomaybor](https://github.com/styayur/rhizomaybor/pull/80) | 编辑器 15 个 | 模板、运行时、Muya、7-Zip 和用户作品除外 |
| [glyphibe](https://github.com/styayur/glyphibe/pull/79) | 桌面与扩展 10 个 | 引擎、CLI、知识条目和集成除外 |
| [calligra](https://github.com/styayur/calligra/pull/112) | 网页控件 14 个 | apps/web/src/App.tsx 和 components/editor/Toolbar.tsx 等涉及 [00fb30a](https://github.com/styayur/calligra/commit/00fb30adb9ad094c8240aa4ca55e55773926ddb5) 或 [d82d4e2](https://github.com/styayur/calligra/commit/d82d4e27034282fb5c2403ebe34b84e7508ab2fa)，须取得作者归属与另授证明 |
| [Caligura](https://github.com/styayur/Caligura/pull/9) | 网页与 CLI 4 个 | MuPDF、运行时、测试 PDF、历史扫描和字体除外 |
| [ogleans](https://github.com/styayur/ogleans/pull/59) | 浏览器应用 8 个 | SDK 与通用包保留 MPL。授权正文使用现有小写 licenses 目录 |

元数据修复分别覆盖 compoto 根包、LGXT-Assistant 前端、matsh 的 MIT 声明及 Nickspeare 的代码和语料组合。个人资料仓的历史登记页指向本中枢。见[合并与测试快照](verification.zh-CN.md)。

## 7　未迁移与隔离

六个应用的额外选项仅覆盖下列清单。未核实部分继续隔离。rhizomaybor 的 lib/project/export.ts、模板、组件与实际导出代码应联合核验。导出网站带出的 MPL 文件仍需按原条款处理，另核验 Muya 和 7-Zip。ogleans 的浏览器应用与通用包维持既有边界。Nickspeare 的 Folger 材料保留非商业限制，不把语料合并为可自由再分发的软件授权。未批准任何自动放行例外。

## 8　依赖与分发

[依赖与附件报告](dependencies.zh-CN.md)关联各仓 SPDX、通知、锁文件和探测证据。GitHub 提供 47 份图导出，其中 44 份可公开。另三座公开派生仓和一座私有归档仓接口返回 404。公开图中 444 条版本或许可需复核，包括 421 条无许可字段。需结合实际分发判断，不能把构建工具等同于随包依赖。

V2Wpro 的 sdk.js 直接重导出 src 实现，二者保留原许可。docs/worldir.md、examples/CREDITS.md 和传入 GLB 的来源需随交换保留。Jielliuq 的引擎及示例和 Skimmer-Scraper 的飞行消费方继续采用各自许可。单独交换格式与直接引入引擎代码分别审查。用户世界、回放和模型按内容来源授权。未证实可独立再许可的 SDK 不切换。对跨仓打包仍需在发行提交复核实际嵌入内容。

## 9　持续执行

沿用 Portfolio audit 与现有 ID 准入。脚本只读扫描 Git 对象，无需检出或执行项目代码。变化、不可读项和未审核新增项目分别提示。Issue 同步是独立、有权限的维护操作，限定已证实的锁文件冲突。未授予定时工作流跨仓写权限。见[复现手册](decision-tree.md)。

## 10　集中验收

| 门禁 | 结论 | 证据与缺口 |
|---|---|---|
| G1 | 枚举完成 | 双接口 51 仓。公开与私有证据分开存放 |
| G2 | 部分完成 | MIT 再许可保留原文。GPL、MPL 和第三方权属未全部确认 |
| G3 | 部分完成 | 已改项目核对包、README、正文和构建输出。旧式标识及部分清单缺失待审 |
| G4 | 阻塞 | 依赖图和锁文件仍有未知项，不据此准入发行 |
| G5 | 部分完成 | 已抽验归档摘要。尚未完成所有安装器、离线包和对应源码验收 |
| G6 | 部分完成 | 本地及远端检查分开记录。未完成全平台、升级与部署回归 |
| G7 | 部分完成 | 清单重建、模式、合成漂移、未知项、上游保留、Issue 生命周期有测试。首次主分支运行识别三处漂移，更新后的快照须继续跟踪 |
| G8 | 部分完成 | 已独立探测 24 个 Pages 入口。HTTP 可访问不证明运行版本、免费源码及中英文入口一致 |

本地 Node 测试通过数分别为 PearLite727 167、V2Wpro 176、chat-exportable 325 和 Petite Grace 45。前两者完成构建，V2Wpro 还运行评估与依赖检查。chat-exportable 的 SDK 构建与消费测试通过。Petite Grace 的 Playwright 测试在隔离端口 45173 通过 8 项、跳过 1 项。OPin 的 pytest、Ruff、评分门禁和 163 页校验通过。公开快照保存的是取证时点，新增检查以 PR 实时链接为准。

## 11　后续维护

先解决缺失的权属证明与确切版本授权，再处理发行。当前未新建版本或覆盖现有生产包。保留旧版授权和旧标签，分别按产品的版本、签名、浏览器与原生平台要求发布，回读精确提交对应的归档和站点。不得用新分支授权描述旧版制品。

## 本轮抽验记录

治理中枢在 Windows 上使用 Python 3.13 和 tzdata 2026.6，初版完整测试 424 项通过，加入文件变更与发行门禁用例后 426 项通过。附加的时区数据解决了本机缺少 IANA 数据库引起的三个失败，未修改断言。公开发行探针的 262 个条目中，79 个归档摘要一致，7 个未能核验，5 个超过本轮 125,000,000 字节上限，171 个格式未由归档探针处理。没有抓取音乐发行内容。探测范围、版本和附件名见各仓记录。该统计不代表全历史发行合规率。
