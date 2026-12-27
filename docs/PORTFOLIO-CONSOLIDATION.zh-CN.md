# 公开治理整合验收

本页保留历史快照。最新结论见[自治治理验收](AUTONOMY.zh-CN.md)。

2026-12-27 UTC · **CONSOLIDATION_BLOCKED**

公开采集恢复完整。fitimart 和 Terics 的指南 PR 已合并，Glyphibe 联网测试已在主线通过。未通过的项目包括工作流健康检查、Calligra 安全门禁和两篇旧文的公开终点。本文承接[上一轮验收](https://github.com/styayur/portfolio-governance/blob/9ac7a8825912943de0452efcdf924dbc203fe356/docs/PORTFOLIO-CONSOLIDATION.zh-CN.md)，受限资源的证据仅保存在本地。

## 本轮产品验收

| 产品 | 修复与原生门禁 | 合并后验证 |
| --- | --- | --- |
| Calligra | [calligra #111](https://github.com/styayur/calligra/pull/111) 将 postcss-selector-parser 从 7.1.6 更新到 7.1.8。Web、Android、Windows 通过，[API 依赖审计失败](https://github.com/styayur/calligra/actions/runs/52047437304)。 | [calligra #110](https://github.com/styayur/calligra/pull/110) 和 #111 均未合并。原 [#110 失败](https://github.com/styayur/calligra/actions/runs/51972889105)同时涉及 Web 和 API。 |
| fitimart | [fitimart #74](https://github.com/styayur/fitimart/pull/74) 在可见钱包卡片内精确定位余额，保留购买、复制和恢复断言。三轮本地检查最终有四份订单。 | [fitimart #73](https://github.com/styayur/fitimart/pull/73) 已合并至 cd04ec6，[CI](https://github.com/styayur/fitimart/actions/runs/52048054795) 和 [Pages](https://github.com/styayur/fitimart/actions/runs/52048122587) 通过。 |
| Terics | [terics #48](https://github.com/styayur/terics/pull/48) 用点击和触控选择有课程的周，避免运行日落在学期外。工作台本地 40 项通过。 | [terics #47](https://github.com/styayur/terics/pull/47) 已合并至 1db34de，[CI](https://github.com/styayur/terics/actions/runs/52047667281) 和 [Pages](https://github.com/styayur/terics/actions/runs/52047670854) 通过。 |
| Glyphibe | [glyphibe #78](https://github.com/styayur/glyphibe/pull/78) 等待取消完成，再按真实路径搜索 helpers.py。保留真实网络读取。 | 26aa12e 的 [主线 CI](https://github.com/styayur/glyphibe/actions/runs/52048318517) 通过。[浏览器任务](https://github.com/styayur/glyphibe/actions/runs/52048318517/job/160933095994)中取消后恢复和公开源码流式读取两项均通过。 |

Calligra 的 [GHSA-rr9w-vmjp-9cg9](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9) 覆盖 Pillow 13.0.0 及更早版本。核验时 [PyPI](https://pypi.org/project/Pillow/) 尚无已修复发行版。保留 pip-audit、Windows 安装和 API 运行时要求。发行后需同步 API 和伴随程序依赖并验证原生检查，再依次合并修复与指南。

以下项目在已有检查中增加手动入口，没有新增定时工作流。[Nickspeare #49](https://github.com/styayur/Nickspeare/pull/49) 的 [Verify](https://github.com/styayur/Nickspeare/actions/runs/52050427658)、[wutnet #23](https://github.com/styayur/wutnet/pull/23) 的 [Windows](https://github.com/styayur/wutnet/actions/runs/52049440887)、[styayur #41](https://github.com/styayur/styayur/pull/41) 的 [验证](https://github.com/styayur/styayur/actions/runs/52049441714)、[publishing-workbench #41](https://github.com/styayur/publishing-workbench/pull/41) 的 [Windows](https://github.com/styayur/publishing-workbench/actions/runs/52050716401) 均按合并提交复核。[petite-grace #30](https://github.com/styayur/petite-grace/pull/30) 同时修复快捷键绑定和标注保存时序，[端到端检查](https://github.com/styayur/petite-grace/actions/runs/52049442051)通过。旧提交缺证仍保留。另核验 [AnamaAura](https://github.com/styayur/AnamaAura/actions/runs/52051881709) 和 [rhizomaybor](https://github.com/styayur/rhizomaybor/actions/runs/52051881201) 的 GLib 回归，以及 compoto 的 [Windows 迁移](https://github.com/styayur/compoto/actions/runs/52050551583) 与 [依赖安全检查](https://github.com/styayur/compoto/actions/runs/52051948727)。

## 范围与架构

核对了 46 个公开仓库的默认分支、工作流注册与调用、开放事项及生效规则。44 个未归档公开仓库的生效分支规则在两次采样间一致。9 个活跃公开仓库没有返回生效的规则集条目。未配置规则的仓库也纳入比较，规则不变不代表每个项目都已充分覆盖。

| 公开入口 | 基线 | 功能验收提交 | 职责 |
| --- | --- | --- | --- |
| [portfolio-governance](https://github.com/styayur/portfolio-governance) · MIT | [e59baf9](https://github.com/styayur/portfolio-governance/commit/e59baf99818602bb86b43b1edf27e2ffee73bdd7) | [7f0a35f](https://github.com/styayur/portfolio-governance/commit/7f0a35f929a5fdabd95bbd8e0d797203407ae9f8) | 准入、审计、看板、原生合并规范与治理测试 |
| [styayur.github.io](https://github.com/styayur/styayur.github.io) · GPL-3.0 | [037cee9](https://github.com/styayur/styayur.github.io/commit/037cee92bc43ca5e7f7a2cc6aa87bc5329720d6f) | [82a4de4](https://github.com/styayur/styayur.github.io/commit/82a4de49ab1da37542f8082ed021d88f4a8dfa1a) | main 根目录发布的 HTTPS 兼容入口，项目站独立部署 |

治理仓库原先同时包含旧门禁安装器、依赖试验和 PR 影子评估。现由[原生规则](native-governance-lifecycle.md)约束合并，各产品负责测试、安全与发布。[准入](repository-admission.md)时核对公开 ID 和名称。历史 Assurance 报告、automation 目录内的锁文件与模型只用于追溯和回归，不能据此启用旧任务。未移植私有代码、历史或测试夹具。

## 工作流处置

| 文件或服务 | 处置 | 验收依据 |
| --- | --- | --- |
| self-governance.yml | KEEP | PR、main 推送与手动自检，保留三类 CodeQL 分析和汇总检查 |
| portfolio-audit.yml | KEEP | 每周与手动只读采集，只上传白名单摘要 |
| project-sync.yml | SIMPLIFY | 每日同步。手动预览分批处理积压，每次最多 20 项和 20 个字段，手动写入前比对摘要，写后回读 |
| assurance-watchdog.yml | SIMPLIFY | 每日检查同步与审计的时效和制品，移除 PR 采样及 checks 和 pull-requests 读取权限 |
| 中央 native-automerge.yml | RETIRE | 仅观察两个仓库，旧[运行](https://github.com/styayur/portfolio-governance/actions/runs/51762670855)没有提案。原文件移至[历史证据](../evidence/retired/dependency-pilot.yml)，停止每周两次采样 |
| compatibility.yml | KEEP | 兼容路径、固定域、参数和无脚本回退。关闭检出凭据持久化 |
| Pages 的 native-automerge.yml | KEEP | 同仓 PR 元数据判断，不检出提议代码。敏感变更走维护者合并 |
| GitHub 托管的 Dependabot、依赖图、Pages、CodeQL | KEEP | 保留原生服务。文件名带 agentic 的两个在用产品扫描仍运行 CodeQL |
| 历史调用模板、Evidence Gate、AI 审核、CodeForge 门禁 | HISTORICAL | [只读记录](../evidence/retired/)。此前已停用的兼容站 Agentic 工作流保持停用 |

Project 在合并后重新[预览](https://github.com/styayur/portfolio-governance/actions/runs/52050723337)，核对公开事项和摘要后执行[写入](https://github.com/styayur/portfolio-governance/actions/runs/52050822609)。5 项均已确认并回读，[复查](https://github.com/styayur/portfolio-governance/actions/runs/52051110306)无变更，360 项无需写入。没有重放较早的预览。

## 审计与安全边界

[基线](https://github.com/styayur/portfolio-governance/actions/runs/51975656642)有 336 条工作流记录。[portfolio-governance #96](https://github.com/styayur/portfolio-governance/pull/96) 校验默认提交的完整文件树和事件类型，区分本地 SARIF 与上传分析，补读被运行窗口挤出的定时记录。[中间审计](https://github.com/styayur/portfolio-governance/actions/runs/52048259418)仍为 PARTIAL。[portfolio-governance #97](https://github.com/styayur/portfolio-governance/pull/97) 修正了 [fork 不提供社区指标](https://docs.github.com/en/rest/metrics/community#get-community-profile-metrics)、未启用扫描时的明确响应、经典分支保护和默认分析迁移判定。[复核](https://github.com/styayur/portfolio-governance/actions/runs/52050897793)首次采集完整，健康仍失败。[portfolio-governance #98](https://github.com/styayur/portfolio-governance/pull/98) 按注册时间判定首次到期，保留原宽限和当前提交检查。三次主线自检分别见 [#96](https://github.com/styayur/portfolio-governance/actions/runs/52048193441)、[#97](https://github.com/styayur/portfolio-governance/actions/runs/52050717744)、[#98](https://github.com/styayur/portfolio-governance/actions/runs/52051564552)。

[最终审计](https://github.com/styayur/portfolio-governance/actions/runs/52051707927)绑定 7f0a35f。采集 COMPLETE，健康检查失败。46 库共 339 条，健康 167、降级 17、缺证 32、不适用 117、失败 6。下表只追踪基线的 175 条异常，按仓库和工作流数字 ID 配对。新增记录和原先健康的工作流不在此表中。

| 原状态 | 健康 | 降级 | 缺证 | 不适用 | 失败 | 原合计 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| DEGRADED | 22 | 15 | 4 | 69 | 0 | 110 |
| NO_EVIDENCE | 0 | 0 | 26 | 31 | 0 | 57 |
| FAILED | 1 | 1 | 0 | 0 | 6 | 8 |

32 条缺证包括 16 条按需发布、2 条按需部署、11 条可选任务以及 3 条其他记录。后者是 Entomarium 新提交的 CI 和扫描，以及尚未到首次调度时间的 OPin 刷新。Entomarium 的 [CI 和部署](https://github.com/styayur/Entomarium/actions/runs/52052434335)与扫描随后均通过，已按新提交复核部署。17 条降级包括 13 个应执行的定时工作流、3 个 Dependabot 目录信号和当时尚在运行的 compoto Rust 检查。

独立初查中，69 条登记在默认提交中已无定义，32 条只响应事件。初查与线上审计时间不同，事件到来后分类可能改变。缺少发布、部署和按需运行证据的项目不计成功。没有为取证触发正式发布。逐项原始状态、路径、运行号、检查状态和新结论保存在本地。

在原异常中单独核对了 15 个定时工作流。Entomarium 和 trucli 的 CodeQL 在上个应执行时刻后才登记。其余 13 个中有 12 个启动晚于宽限，另一个按时启动但失败。手动执行不抵扣历史定时义务。保留原日程，等待下一次实际调度核验。三组特殊来源均通过。所有返回的必需检查上下文均按应用和默认提交核验，保留无适用检查的项目。

### 八条原始失败

| 仓库与原始运行 | 原因与处置 |
| --- | --- |
| [AnamaAura](https://github.com/styayur/AnamaAura/actions/runs/49434958155) | TypeScript 包别名查询返回 404。复查未见开放依赖告警，保留更新器失败。 |
| [Calligra](https://github.com/styayur/calligra/actions/runs/51283346373) | 选择器解析器固定版本阻止自动更新。#111 修复 Web，API 阻塞见下。 |
| [fitimart](https://github.com/styayur/fitimart/actions/runs/49438459565) | minimatch 约束冲突。现主线安全检查通过，旧更新任务仍失败。 |
| [mzk](https://github.com/styayur/mzk/actions/runs/49435108316) | Cargo 更新器生成锁文件时发生 RuntimeError。复查未见开放依赖告警。 |
| [rhizomaybor](https://github.com/styayur/rhizomaybor/actions/runs/51610039216) | 选择器解析器约束冲突。现已无开放依赖告警。 |
| [trucli](https://github.com/styayur/trucli/actions/runs/51496290915) | domutils 无兼容自动升级路径。[trucli #26](https://github.com/styayur/trucli/pull/26) 将覆盖限定到 htmlparser2 10.1.0，测试和构建通过。跨主版本变更保留草稿，待维护者决定。 |
| [Vextessera 目录](https://github.com/styayur/vextessera/actions/runs/50784109157) | 来源未返回有效条目，任务拒绝覆盖快照。另行核实公开目录有内容后，[新候选刷新](https://github.com/styayur/vextessera/actions/runs/52047989790)通过。保留原定时失败。 |
| [Vextessera Windows](https://github.com/styayur/vextessera/actions/runs/50454111700) | WebView 未暴露测试目标。核对隔离变更后，[候选包验证](https://github.com/styayur/vextessera/actions/runs/52047986019)通过，未发布。 |

Dependabot 的历史结论与当前开放告警数分别记录。Ergondesu、compoto 的子目录更新错误和 gitpad-plus 已改用根工作区前的子目录失败也单列追踪。不能用空告警列表替代更新器成功回执。

### CodeQL、Pages 与规则

- CodeQL 从 30 成功、9 缺证、5 错误、2 不适用变为 DISABLED 3、NOT_APPLICABLE 2、PENDING 1、SUCCESS 40。采集时 compoto 有四项当前分析，[Rust 本地 SARIF 检查](https://github.com/styayur/compoto/actions/runs/52051941429)尚未完成。任务结束后用同一版采集器独立复核 08d01fc，结果为 SUCCESS。Entomarium 的并行更新 696c0de 也通过[扫描](https://github.com/styayur/Entomarium/actions/runs/52052434355)。合并两份证据，41 个自维护活跃公开库均有成功分析。仅对没有扫描的自维护仓库启用原生默认设置，见 [mzkpi](https://github.com/styayur/mzkpi/actions/runs/52047680434) 和 [chat-exportable-beta](https://github.com/styayur/chat-exportable-beta/actions/runs/52047644201)。在已有配置补齐语言的 PR 为 [Entomarium #16](https://github.com/styayur/Entomarium/pull/16)、[matsh #9](https://github.com/styayur/matsh/pull/9)、[purqiek #12](https://github.com/styayur/purqiek/pull/12)、[zakruor #9](https://github.com/styayur/zakruor/pull/9)、[wumen #13](https://github.com/styayur/wumen/pull/13)。Wumen 同时修复了 WXT 引入的 domutils 高危依赖，保留安全阈值，[主线通过](https://github.com/styayur/wumen/actions/runs/52049451572)。
- 23 个 Pages 入口均缺少经批准的版本标记，记录为 not_configured。匿名访问与部署记录另核。最终比对时 20 个部署等于默认提交，compoto 和 Jielliuq 等于各自 gh-pages 分支。purqiek 的两个后续提交没有改动站点发布目录或发布工作流。没有批量写入版本标记。
- 9 个活跃公开库无生效规则集条目。gtk-rs-core、sherpa-onnx、three-mesh-bvh 为上游 fork，扫描未启用。Entomarium 采用经典 PR 保护，siny 采用经典 windows 检查。chat-exportable、chat-exportable-beta、matsh 和 mzkpi 未发现分支保护，分别核查现有 CI、候选预览及扫描。保留这四处准入缺口，不把运行成功视为强制保护。
- App 的管理、扫描和依赖告警权限维持只读，令牌限于已核准的公开 ID。密钥告警在注册、安装、请求三层均为 none，省略 46 次读取，值为 null。使用独立授权逐库核对的开放密钥告警数均为 0。公开报告不含原始日志、认证材料或受限仓库标识。

## 匿名线上验证

Chrome 159 使用独立匿名上下文。无尾斜杠入口首测超时，独立复核取得完整响应链。下列记录区分初始文档、浏览器导航和目标站的 HTTP 响应。浏览器片段不进入服务器请求。

| 输入 | 实测行为 |
| --- | --- |
| / 与 /index.html | Pages 200，脚本导航至固定主站，主站 302 至 /zh/ 后 200 |
| /projects/ 与 /writing/ | Pages 404，404.html 在客户端保留路径，主站 301、302 后 /zh/ 返回 200 |
| /feed.xml | Pages 404，浏览器导航后主站同路径 200 |
| /writing/architecture-of-memory/ 与 /writing/garden-log-001/ | Pages 404 后浏览器已到主站同路径，目标仍 404。原文可用性未通过 |
| /calligraphy-studio/ | 200，脚本导航至 /calligra/ 200。无尾斜杠入口先收到 Pages 301 |
| 中文编码、保留字符、重复参数、外部 URL 参数与片段 | 路径按编码转发，参数和片段保留，未跳往参数指定的域。虚构路径在主站返回 404，无循环 |
| 禁用 JavaScript | 根与缺页经静态回退到主站，Calligra 入口保留可读说明、文档和演示链接 |
| /calligra/、/OPin/、/Jielliuq/ | 各自首响应 200，浏览器留在相应项目路径，正文可读 |

两个文章终点仍返回 404。未在站点地图、订阅源和中英文入口找到可确认的对应地址。没有改动主站或把旧文导向首页。

## 量化比较

按两处公开入口的 main 上已注册、可执行的自定义 YAML 计数，排除动态服务。脚本统计治理库 scripts 与 automation/scripts 中的 Python 和 CommonJS 文件。检查数按活跃公开仓库生效规则中的上下文条目计。

| 指标 | 前 | 后 | 变化 |
| --- | ---: | ---: | ---: |
| 活跃公开入口 / 归档公开入口 | 2 / 0 | 2 / 0 | 0 |
| 活跃自定义工作流 | 7 | 6 | −1 |
| 含定时触发的工作流 | 4 | 3 | −1 |
| 额外中央依赖观察机制 | 1 | 0 | −1 |
| 治理脚本 | 45 | 36 | −9 |
| 活跃产品直接调用中央可复用工作流 | 0 | 0 | 0 |
| 观察清单失配或缺失的公开 ID | 7 | 0 | −7 |
| 仍要求旧门禁的活跃产品指南 | 13 | 1 | −12 |
| 本地 pytest 用例 | 381 | 395 | +14 |
| 非中央仓库的 native-automerge 工作流 | 29 | 29 | 0 |
| 生效 Required Checks 条目 | 81 | 81 | 0 |

## 验收矩阵

| 编号 | 结果 | 依据 |
| --- | --- | --- |
| A01、A02、A03、A04、A05、A06 | PASS | 两个公开入口继续分工。中央试验保持退役，恢复链独立，未增设服务或仓库 |
| B01 | FAIL | 采集完整，健康检查仍失败。定时和依赖更新历史按实记录 |
| B02 | PASS | 5 次写入均回读一致，再次预览无变更 |
| B03、B04、B05、B06 | PASS | 产品原生合并与检查保留，公开清单和令牌范围复核通过，保留工作流见上表 |
| B07 | NOT_VERIFIED | 同一批次未发现重复写入，无法穷举未接入的外部调度 |
| C01、C02 | PASS | 活跃公开规则及 81 个规则集检查条目保持一致。经典保护和未设保护分别列出 |
| C03 | PASS | 账户审计与后续同提交核验证实 41 个自维护活跃公开库有当前分析。3 个上游 fork 未启用，2 个归档库不适用 |
| C04、C05、C06 | PASS | 公开改动经差异和凭据扫描，App 权限未扩大，冻结项仍为空值 |
| C07 | PASS | 审计和同步限定 main，保留元数据作业的信任边界 |
| C08 | PASS | 归档与依赖记录保留，恢复副本已验证 |
| D01、D02 | PASS | 更名依赖源、Project 和受限恢复任务有实际运行回执，未制造事故 |
| D03 | NOT_VERIFIED | 可见入口未新增定时任务，无法排除账户外未接入的调度器 |
| D04、D05 | PASS | 备份在独立裸仓库还原，校验完整性并比对分支和标签 |
| D06 | NOT_APPLICABLE | 本轮没有跨仓样本迁移 |
| E01、E03、E04、E05、E06、E07 | PASS | 首页、演示、编码参数、无脚本回退、独立项目和兼容入口部署经实测 |
| E02 | FAIL | 两个文章终点均为 404 |
| F01 | BLOCKED | Calligra #110、#111 仍受原生安全检查阻止 |
| F02 | PASS | 两个公开入口和已合并产品主线通过，Glyphibe、Nickspeare、wutnet 的当前提交已补验。未合并项见 F01 |
| F03 | NOT_VERIFIED | 尚有未合并修复和历史失败，不能证明所有问题均早于本轮 |
| F04、F05、F06 | PASS | 双语指南和职责保持一致，未增设治理脚本或定时任务，归档保留恢复证据 |

## 收尾与回滚

1. 保留原有门禁，等待 Pillow 安全版本。由维护者决定 trucli 的跨主版本覆盖。核对下一轮真实定时和依赖更新任务，不能用手动结果覆盖历史失败。
2. 两篇文章需由内容所有者确认可公开的原文或逐篇替代地址。保留密钥告警冻结，不申请 App 扩权。
3. 需要回滚时按受影响 PR 逆序提交 revert 并走原生检查。先核对公开 ID 和规则，避免恢复旧清单。Pages 回滚后复测部署和路径。Project 变更先回读，避免重放或批量删除。

## 2026-12-26 合并与验证记录

- 治理 [#92](https://github.com/styayur/portfolio-governance/pull/92) · [568e2a8](https://github.com/styayur/portfolio-governance/commit/568e2a86feb44018558c1d74b582f0594eb57c80) 修复三个更名（AnamaAura、cdswitch、compoto）和四个新增公开 ID，移除旧安装器与影子执行路径。[主线自检](https://github.com/styayur/portfolio-governance/actions/runs/51972982905)通过。
- 治理 [#93](https://github.com/styayur/portfolio-governance/pull/93) · [14255ff](https://github.com/styayur/portfolio-governance/commit/14255ff6a30d4757d8a82151e5cd330d57a55839) 处理积压。[初次预览](https://github.com/styayur/portfolio-governance/actions/runs/51972992967)因超限未写入。[第一批](https://github.com/styayur/portfolio-governance/actions/runs/51974650894)和[第二批](https://github.com/styayur/portfolio-governance/actions/runs/51975789454)共 29 次写入全部确认并回读。[复查](https://github.com/styayur/portfolio-governance/actions/runs/51976290339)没有剩余变更。
- 治理 [#94](https://github.com/styayur/portfolio-governance/pull/94) · [c5bf1ac](https://github.com/styayur/portfolio-governance/commit/c5bf1ac0a64d4e31c4f018dc950a235d95be8ed5) 退役中央试验，按 Skimmer 当前导入映射检查 8 个依赖包的来源、路径和 SHA-512。[自检](https://github.com/styayur/portfolio-governance/actions/runs/51975646923)和[监控](https://github.com/styayur/portfolio-governance/actions/runs/51975662910)通过。监控成功仅说明完成观察。
- Pages [#19](https://github.com/styayur/styayur.github.io/pull/19) · [deaf189](https://github.com/styayur/styayur.github.io/commit/deaf189823bc2c805daf6cd10f1ffd3003cde1eb) 增加回归断言。[#20](https://github.com/styayur/styayur.github.io/pull/20) 修复无脚本入口，已通过[主线验证](https://github.com/styayur/styayur.github.io/actions/runs/51974122463)、[代码扫描](https://github.com/styayur/styayur.github.io/actions/runs/51974121960)与[部署](https://github.com/styayur/styayur.github.io/actions/runs/51974121214)。

以下为上轮历史快照，当时下游仅修正 AGENTS.md，逐项比对 PR 文件、提交与默认分支。保留所有产品测试及发布配置。

| 下游 PR | 提交 | 结果 |
| --- | --- | --- |
| [calligra #110](https://github.com/styayur/calligra/pull/110) | [baba54a](https://github.com/styayur/calligra/commit/baba54ae35c93ce41ff11a260cf1190064ca07f5) | [API 依赖安全与 Web 依赖审计失败](https://github.com/styayur/calligra/actions/runs/51972889105) |
| [cdswitch #25](https://github.com/styayur/cdswitch/pull/25) | [28063a8](https://github.com/styayur/cdswitch/commit/28063a8c7a5fdb8b2d03c27d827a9be7e0e26b75) | 已合并，[主线 CI 通过](https://github.com/styayur/cdswitch/actions/runs/51975414363) |
| [fitimart #73](https://github.com/styayur/fitimart/pull/73) | [298121a](https://github.com/styayur/fitimart/commit/298121afac81e2e03b52b60c382f43cd86e39a1d) | [购买测试的 .wallet-value 匹配两个元素](https://github.com/styayur/fitimart/actions/runs/51972959155) |
| [glyphibe #77](https://github.com/styayur/glyphibe/pull/77) | [43df263](https://github.com/styayur/glyphibe/commit/43df26371f7c48845b14ee89c43716f99718b9a5) | 已合并，[PR 重试通过](https://github.com/styayur/glyphibe/actions/runs/51972990518)，[主线手动验证](https://github.com/styayur/glyphibe/actions/runs/51976868688)的扩展联网测试未找到 helpers.py |
| [ipa-first-tts #25](https://github.com/styayur/ipa-first-tts/pull/25) | [4b0a33e](https://github.com/styayur/ipa-first-tts/commit/4b0a33e92e2738c8a0f951d558c1a0b942d53eac) | 已合并，[主线 CI 通过](https://github.com/styayur/ipa-first-tts/actions/runs/51975416614) |
| [musical-spinningtop #35](https://github.com/styayur/musical-spinningtop/pull/35) | [aafe379](https://github.com/styayur/musical-spinningtop/commit/aafe3790a365095d6fdb558918abac82600d224d) | 已合并，[主线 CI 通过](https://github.com/styayur/musical-spinningtop/actions/runs/51975424004) |
| [mzk #18](https://github.com/styayur/mzk/pull/18) | [6cc0527](https://github.com/styayur/mzk/commit/6cc0527d56744e8f3c13c88d9b0bf2e5cca0cba2) | 已合并，[主线 CI 通过](https://github.com/styayur/mzk/actions/runs/51975425805) |
| [Nickspeare #48](https://github.com/styayur/Nickspeare/pull/48) | [dd8a363](https://github.com/styayur/Nickspeare/commit/dd8a36323acf0d3a5f57932fd2eea39c05514c6d) | 已合并，产品 CI 不提供同提交手动入口 |
| [OmniRoute-PS #19](https://github.com/styayur/OmniRoute-PS/pull/19) | [73f0e29](https://github.com/styayur/OmniRoute-PS/commit/73f0e291be08a9480850e648b1efeadebbad265c) | 已合并，[主线 CI 通过](https://github.com/styayur/OmniRoute-PS/actions/runs/51975224976) |
| [ripple #21](https://github.com/styayur/ripple/pull/21) | [4cf6b3a](https://github.com/styayur/ripple/commit/4cf6b3a8e10765703764ee613e2dc44aa6c6229f) | 已合并，[主线 CI 通过](https://github.com/styayur/ripple/actions/runs/51975175706) |
| [terics #47](https://github.com/styayur/terics/pull/47) | [6fbfb5d](https://github.com/styayur/terics/commit/6fbfb5db016953ee46e21b32e43ad880cda5dcd8) | [工作台可见性和移动端触控测试失败](https://github.com/styayur/terics/actions/runs/51973210034) |
| [whinset #48](https://github.com/styayur/whinset/pull/48) | [27b710f](https://github.com/styayur/whinset/commit/27b710fa225d21b111ff57e7e71b2312e80507c3) | 已合并，[主线 CI 通过](https://github.com/styayur/whinset/actions/runs/51975432754) |
| [wutnet #22](https://github.com/styayur/wutnet/pull/22) | [9e65929](https://github.com/styayur/wutnet/commit/9e65929ebc58bbcf14c28d857c5de67858c4a916) | 已合并，产品 CI 不提供同提交手动入口 |
