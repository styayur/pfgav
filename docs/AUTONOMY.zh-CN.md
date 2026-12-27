# 自治治理验收

2026-12-27 UTC · [治理主线 eb2a9d6](https://github.com/styayur/portfolio-governance/commit/eb2a9d668adeb67b1469fc9115fef155e06d5538) · **GOVERNANCE_OPERATIONAL · PORTFOLIO_DEGRADED · EXTERNAL_PENDING**

[上轮验收](PORTFOLIO-CONSOLIDATION.zh-CN.md)记录了整改前状态。本页记录[范围更新后的主线审计](https://github.com/styayur/portfolio-governance/actions/runs/52083951419)和随后补证的快照，覆盖已核准的公开仓库。后续提交需按[验收指引](automation.md#accepting-an-audit)重新核实运行和制品。受控证据留在所有者环境。

| 维度 | 结论 | 核验 |
| --- | --- | --- |
| 治理 | OPERATIONAL | [#102](https://github.com/styayur/portfolio-governance/pull/102) 的[主线自检](https://github.com/styayur/portfolio-governance/actions/runs/52083785969)通过。已回读成功审计、主线 SHA、运行尝试、制品摘要和仓库范围。运行中只显示 VERIFYING |
| 审计覆盖 | COMPLETE | 47 库，340 条工作流记录，采集错误 0。47 次受冻结策略约束的密钥扫描读取继续跳过，值为 null |
| 产品健康 | DEGRADED | 保留产品审计失败、调度超时、缺少的运行回执及未配置的保护 |
| 外部依赖 | PENDING | 五个产品受同一 Pillow 公告影响。发行仍由各自安全门禁约束 |

[自然同步](https://github.com/styayur/portfolio-governance/actions/runs/52076999136)完成 3 次写入并回读。当天 01:43 UTC 的任务于 07:46:18 启动，超过原有六小时宽限 198 秒，仍记为 ACTIVE_FAILURE。下次自然调度核对准点性，手动运行不抵扣。[第一次新增](https://github.com/styayur/portfolio-governance/actions/runs/52084069852)与[第二次新增](https://github.com/styayur/portfolio-governance/actions/runs/52084298298)各按已复核的摘要计划执行并回读 1 项。[复验](https://github.com/styayur/portfolio-governance/actions/runs/52084380963)中 365 项无需变更。保留[每日监控](https://github.com/styayur/portfolio-governance/actions/runs/52001593291)、每日同步、每周审计和自检。未增加工作流、权限、定时任务或审批层。监控任务成功只表示观察完成。

## 主线增量复验与范围变化

[#101](https://github.com/styayur/portfolio-governance/pull/101) 合并后，[主线自检](https://github.com/styayur/portfolio-governance/actions/runs/52065970156)和[第二次审计](https://github.com/styayur/portfolio-governance/actions/runs/52066160469)均成功。回读制品摘要并核对提交后，四个维度保持不变。复用 331 项文件观察，340 条工作流中 328 条不变、12 条发生变化，采集错误为零。[项目同步预览](https://github.com/styayur/portfolio-governance/actions/runs/52066164606)计划写入 0 项。

随后新增公开仓库 [Caligura](https://github.com/styayur/Caligura)。纳入时 GitHub 返回空仓库且没有分支。依照[准入指引](repository-admission.md)核对名称和数字 ID，公开清单由 46 增至 47。首个提交前保留待证状态，首个提交后按现有流程采集分支、保护、测试和扫描结果。本次采样时仍为空仓库。随后[首个提交的验证和部署](https://github.com/styayur/Caligura/actions/runs/52084026039)成功。旧快照仅对应当时的清单。

范围更新后复用 322 项文件观察。319 条工作流记录不变，16 条变化，5 条在新提交上复验通过。后者包括 [rhizomaybor 的主线性能检查](https://github.com/styayur/rhizomaybor/actions/runs/52082678743)，由产品侧更新，保留先前的失败证据。

## 所有者决策与合并

- 两篇旧文永久撤稿。生产站点的两组路径分别以有、无尾斜杠验证，四次均为 404。覆盖 56 条站点地图路径、3 个订阅源及站点地图本身，未发现撤稿引用。匿名 Chromium 验证中英文归档导航，以及启用和禁用脚本的十个兼容入口用例。禁用脚本时兼容缺页仍有通用首页回退。[兼容入口 #21](https://github.com/styayur/styayur.github.io/pull/21) 改用示例路径，保留参数、片段和固定域断言。[Pages 已部署](https://github.com/styayur/styayur.github.io/actions/runs/52062953452)。
- [trucli #26](https://github.com/styayur/trucli/pull/26) 仅对 htmlparser2 10.1.0 指定 domutils 4.1.2。验证文本、查询、序列化、RSS、24 项单测、8 项浏览器测试、类型、静态检查、安全和许可审计及生产构建。Windows 打包和 Rust 审计见[主线 CI](https://github.com/styayur/trucli/actions/runs/52063374665)。两组 CodeQL 通过，开放告警清零。
- [Vextessera #105](https://github.com/styayur/vextessera/pull/105) 在固定数据变更上补验原生 CI，批准原待执行作业后通过。合并后 [CI](https://github.com/styayur/vextessera/actions/runs/52064185830)、[GLib](https://github.com/styayur/vextessera/actions/runs/52064185842)、[CodeQL](https://github.com/styayur/vextessera/actions/runs/52064184985) 和 [Pages](https://github.com/styayur/vextessera/actions/runs/52064185820) 通过。
- 41 个自维护公开仓库适用[所有者豁免](native-governance-lifecycle.md#individual-maintenance)。原生规则未要求第二位维护者，未改动保护。独立的样本来源复核、算法评分、未解决异议和测试仍有效。[Wumen #15](https://github.com/styayur/wumen/pull/15) 增加所有者验收路径，核对账户、合并树、真实报告摘要和未编辑的所有者回执，保留人工场景、登录态及自动化检查。已发布 0.8.0 的单次例外没有扩展。[主线 CI](https://github.com/styayur/wumen/actions/runs/52065067242) 和 [CodeQL](https://github.com/styayur/wumen/actions/runs/52065067223) 通过。
- 对权限或套餐明确限制的规则读取记录 UNKNOWN_RESTRICTED。保护缺失单列。没有将认证失败、网络错误或未知 404 视为权限例外。

## 数量与口径

| 指标 | 上轮 | [首次主线采样](https://github.com/styayur/portfolio-governance/actions/runs/52064450480) | #102 主线采样 |
| --- | ---: | ---: | ---: |
| 原始工作流记录 | 339 | 340 | 340 |
| 原始健康 / 降级 / 缺证 | 167 / 17 / 32 | 164 / 20 / 30 | 166 / 15 / 33 |
| 原始不适用 / 失败 | 117 / 6 | 118 / 8 | 118 / 8 |
| 自维护库 CodeQL 成功 / 待证 | 40 / 1 | 38 / 3 | 41 / 1 |
| 治理测试 | 395 | 407 | 414 |

原始结论保留。相同秒内启动的任务增加运行 ID 排序，Dependabot 的目录失败另列。首次采样时三项执行中的 CodeQL 分别为 Vextessera、Wumen 及 [rhizomaybor](https://github.com/styayur/rhizomaybor/actions/runs/52064236376)，随后均已完成。后续新增 [rhizomaybor 主线失败](https://github.com/styayur/rhizomaybor/actions/runs/52064237051)，选区 p50 相对基线未达到原有不高于 1 的要求。后续主线已复验通过。代码扫描通过不能替代性能验收。

[上轮的 55 条](autonomy/exceptions.json)逐条按仓库和工作流数字 ID 配对，分组互斥。

| 处置 | 条数 | 后续依据 |
| --- | ---: | --- |
| 主线服务实测恢复 | 1 | 审计在运行期间等待自身回执，完成后独立回读 |
| 补齐成功回执 | 2 | Entomarium CodeQL 和 compoto GLib |
| 历史失败 | 8 | 8 条已复核的 Dependabot 工作流。新失败、现提交目录失败和告警仍需处理 |
| 当前异常 | 13 | 11 条产品定时义务未在原宽限内成功，1 条定时同步逾期，1 条 Calligra 更新失败。待下次自然调度及产品安全复验 |
| 仍待证 | 31 | 16 条按需发布、2 条部署、11 条可选任务、1 条 OPin 首次调度、1 条 Entomarium 新提交 CI。关联 27 条其他上下文的回执，其中包含失败，不作为主线成功 |

采样后 [Entomarium CI](https://github.com/styayur/Entomarium/actions/runs/52083885893) 已完成，包含部署和匿名生产检查。另有 gitpad-plus 的 3 条新提交运行当时待证，单列在异常清单中。上轮公开告警 26 条，本轮开始复查时为 10 条，trucli 合并后为 9 条。

实际变更与异常分类分开计数。trucli 的依赖修复和旧更新任务归档涉及同一产品，不能叠加成两次修复。撤稿是所有者批准的可用性要求变更。独立审批豁免按适用仓库记录，未抵扣任何工作流失败。

## 解除条件和接续

[安全公告](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)覆盖 Pillow 13.0.0 及更早版本。[PyPI](https://pypi.org/project/Pillow/) 与[上游发行](https://github.com/python-pillow/Pillow/releases/tag/13.0.0)核验时均无已修复发行。涉及 Calligra、LGXT-Assistant、Entomarium、Nickspeare 和 musical-spinningtop。Calligra 依赖图像解码、字体绘制、裁剪与 OCR，替换库需验证相同行为、打包和供应链。降级、跳过审计、仅避开特定调用或采用未经验证的源码构建均不能满足验收。

上游发布安全版本后，产品维护者核对公告、可安装包与平台兼容性。同步 Calligra 的 API、伴随程序及项目依赖，验证 pip-audit、Web 依赖、API、Windows 和 Android，再依次处理 [#111](https://github.com/styayur/calligra/pull/111) 与 [#110](https://github.com/styayur/calligra/pull/110)，复核默认分支和 Pages。各产品使用自己的原生 CI，下一次审计重新读取告警和运行，保持失败回执。未新增自动合并或发行机器人。

[开放 PR 记录](../policy/pr-retention.json)绑定提交。新提交使旧处置失效。主版本迁移、研究草稿、性能和真实设备验证各按本仓要求推进。定时异常以原时区和宽限复核，手动运行不抵扣历史调度。补验时 24 个 Pages 入口均为 200，20 个部署对应采样主线，两个对应 gh-pages。purqiek 后续仅有文档和扫描变更，Caligura 有新提交待部署复验。未配置版本标记的页面仍记为未配置。

[40 项矩阵](autonomy/acceptance.json)包含沿用的历史事项及无法证明的范围。[证据索引](autonomy/evidence-index.json)包含主线提交、运行、部署与制品摘要。若需回滚，通过正常 PR 回退对应变更并复验。保留撤稿记录、安全门禁、历史失败、已发布制品与原有标签。
