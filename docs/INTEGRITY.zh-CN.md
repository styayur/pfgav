# 仓库完整性与项目入口

2026-12-27 UTC · **BLOCKED**

逐项比对所有者 API 与[公开清单](../policy/observation-scope.json)，47 个仓库的名称和数值 ID 全部一致。40 个非归档、非派生且不承担个人主页或跳转功能的公开仓库纳入产品与治理检查。另有 3 个上游派生仓库、2 个已归档项目和 2 个个人页面仓库。清单不纳入受控仓库。

## 默认分支

40 个目标仓库都以 main 为默认分支。整改前 36 个有分支保护，35 个有必需检查，共 84 个仓库内去重后的检查名。回读有效规则及经典保护后，两项覆盖均为 40 个，检查名合计 102 个。独立维护者无需第二人批准。以下 18 项新增检查均来自实际成功的 PR 作业，并绑定 GitHub Actions。预览归档校验与手动发布分离。Entomarium 保留经典保护。

| 变更 | Ruleset | 新增必需检查 | 交付方式 |
| --- | --- | ---: | --- |
| [chat-exportable](https://github.com/styayur/chat-exportable/pull/16) | [30639634](https://github.com/styayur/chat-exportable/rules/30639634) | 3 | verified stable archive |
| [Caligura](https://github.com/styayur/Caligura/pull/3) | [30639620](https://github.com/styayur/Caligura/rules/30639620) | 6 | verified main build |
| [Entomarium](https://github.com/styayur/Entomarium/pull/24) | [30639642](https://github.com/styayur/Entomarium/rules/30639642) | 6 | verified main build |
| [mzkpi](https://github.com/styayur/mzkpi/pull/5) | [30639649](https://github.com/styayur/mzkpi/rules/30639649) | 2 | Windows and Linux CLI |
| [chat-exportable-beta](https://github.com/styayur/chat-exportable-beta/pull/1) | [30639653](https://github.com/styayur/chat-exportable-beta/rules/30639653) | 1 | verified prerelease archive |

具体检查名、依赖生态和私密报告地址见[准入记录](../policy/repository-admissions.json)。40 个仓库均启用私密漏洞报告，默认工作流令牌只读。原生自动合并由本地策略决定，工作流和权限改动需逐项核实。

## 未通过项

- [Pillow 安全公告](https://github.com/advisories/GHSA-rr9w-vmjp-9cg9)影响 calligra、Entomarium、LGXT-Assistant、musical-spinningtop 和 Nickspeare。核验时 PyPI 最新版仍为 13.0.0。等待修复发行及平台兼容验证。
- [calligra #111](https://github.com/styayur/calligra/pull/111) 的 Web 修复通过对应测试，API 门禁仍然失败。[#110](https://github.com/styayur/calligra/pull/110) 同时受 Web 和 API 门禁阻塞。保留两项并按先修复依赖、再复验文档的顺序处理。
- 最近一次自然调度的[目录校验](https://github.com/styayur/musical-spinningtop/actions/runs/50795641991)、[提供方索引](https://github.com/styayur/vextessera/actions/runs/50784109157)和[周审计](https://github.com/styayur/portfolio-governance/actions/runs/50750572085)均失败。此后有成功的手动或事件触发运行。按原计划单独核验下一次自然运行。

本页是规则及准入快照。按[验收流程](automation.md#accepting-an-audit)核对当前主线与审计归档。成功采集不代表产品安全，也不证明未执行的发行路径。

## 构建时的文件清单

在原生打包测试后调用固定提交的 `actions/distribution-inventory`，用
`packages` 逐行指定工作区内的候选归档。将 `distribution-inventory/`
和候选包一同保存。需要 Python 3.11 或更高版本及只读运行环境。
清单绑定运行身份、候选文件和包内成员摘要。PR 的 SHA 可能指向临时合并提交。
发行时还须核验标签构建证明及公开下载字节。嵌套组件和许可义务需独立判断。
支持的格式和容量限制见[制品完整性指南](release-integrity.md#build-side-archive-inventory)。

## 只读检查 NSIS 安装包

请在隔离环境中固定可信的 7-Zip 版本，按[操作示例](release-integrity.md#read-only-nsis-review)
提供发行文件名和独立核实的 SHA-256。可用 `--required` 传入 JSON 对象，
将包内路径映射到源码文件的小写 SHA-256。输出路径必须尚不存在。
工具以流方式读取，不启动安装程序。独立解析器检查已支持的 NSIS LZMA
固实格式、CRC、长度、偏移及记录摘要。无法解释的差异、缺件或不支持的格式会失败。
默认模式还会拒绝无名记录及长度差异。仅在调查已核对的间隙时加 `--observation`，
另行审查 `@unlisted/`、列出长度与重建的卸载程序头。两种模式均生成不完整的
CycloneDX 1.6 文件清单，不能据此认定安装状态、依赖许可、签名可信或构建来源。

## 生产者验证接口

参见[发行与部署证据](release-integrity.md)。构建任务以 build-receipt 单列锁文件和候选清单。release-trust 在 candidate 阶段核对文件集合，在 preflight 阶段核对原始标签的签署身份和每件摘要，在 published 阶段匿名取件并复核。签发任务与发布任务分离。仅凭候选记录不能认定实际分发组件完整。仍需独立监测命令行和人工发布。上文的历史快照不随工具更新而变化。
