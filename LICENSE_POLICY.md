# AGPL-first · 许可证治理制度

本制度适用于新项目选择、已有项目变更审查和发行验收。本仓库继续使用 [MIT](LICENSE)。实际许可依据是权利人对具体文件及版本作出的授权。[逐仓决定](policy/license-policy.json)与[审计清单](policy/license-inventory.json)分别记录目标和证据，两者都不产生新授权。

## 选择授权

| 对象 | 新作默认选择 | 复核重点 |
|---|---|---|
| 完整应用、游戏、Web 服务 | AGPL-3.0-only | 对应源码、安装脚本、修改版网络交互入口 |
| SDK、Agent 基础设施与协议实现 | Apache-2.0 | 依赖、专利条款、NOTICE |
| 引擎、组件 | MPL-2.0 或 Apache-2.0 | 文件级互惠与独立复用 |
| 脚本、模板、示例 | MIT | 保留版权和许可全文 |
| 原创教材与文档 | CC-BY-SA-4.0 | 引用、翻译和图表单独核验 |
| 自有研究数据、规范 | CC-BY-4.0 或 CC0-1.0，规范优先 CC0 | 数据库权、个人信息、字段来源 |
| 字体、模型、素材、第三方代码 | 保留来源条款，自有字体可选 OFL-1.1 | 嵌入、修改、再分发与署名 |

## 变更权限

1. 固定仓库 ID、提交和发行版本。保存根授权、子目录、源码声明、历史贡献、依赖锁定版本和实际打包清单。区分作者、提交者和联署人。生成式辅助、翻译、移植、扫描与字体输入均须记录原始来源和授权。未识别或读取失败时停止相关再授权。
2. 列出每条路径、责任人、原授权和变更依据。优先按 REUSE 文件注释或目录规则记录。显式文件授权优先，冲突交人工核实。用户内容保留原有权利。导出物若包含运行时、模板、字体或代码，逐项适用相应条件。目录、进程、接口和网络边界都不能独立证明兼容。
3. 只有权利人同意或原条款明确允许的范围可变更。按 [MIT](https://opensource.org/license/mit) 再许可时保留原许可和版权。保留原有 or-later 选项及旧发行。按 [MPL 条款](https://www.mozilla.org/MPL/2.0/) 核对文件、修改与次级许可资格。[GPL 第 13 条](https://spdx.org/licenses/GPL-3.0-only.html) 允许特定组合，原 GPL 部分继续受 GPL 约束。[AGPL 第 13 条](https://spdx.org/licenses/AGPL-3.0-only.html) 涉及支持远程交互的修改版本，须向交互用户显著提供免费取得对应源码的方式。不得扩大到所有相邻程序。
4. 新贡献优先使用 [DCO](https://developercertificate.org/) 签署来源证明。另授许可须另有依据。若确需 CLA，应列明涉及作品、权利类型、期限、再许可范围与必要性。不得追溯强制签署。禁止增加自创用途限制。
5. PR 须列明前后授权、证据提交、路径、第三方处理、依赖组合、构建及站点影响、版本和未决事项。保留原生测试、安全门禁和审批。新依赖应先审确切版本、构建与运行用途、链接或捆绑方式、来源文本和通知。未知或冲突项阻止相应发行。签名、安装、离线包、网页和源码下载分别验证。
6. 例外走 PR，写入 [例外表](policy/license-exemptions.json)。必须有仓库 ID、范围、依据、负责人和到期日。每次发行和到期前复核。到期失效，不自动续期，不豁免第三方义务。上游和归档仓保留原状并持续登记。私有证据留在访问受限的存储中。
7. 自动化只读检查。人工审核后才可修复已确认的元数据、文本路径、SPDX 和通知。不得自动决定实质授权、版权或兼容争议。新仓或重命名先经现有准入程序，核对 ID 后再纳入授权范围。

## English operating policy

Prefer AGPL-3.0-only for new applications. Use Apache-2.0 for public SDKs and infrastructure, MPL-2.0 or Apache-2.0 for reusable components and MIT for small tools. Use appropriate Creative Commons terms only for rights-cleared content and data. Preserve existing grants, upstream notices and all later-version options. Keep private material private.

Trace ownership and distribution by path and revision. Require separate evidence for external contributions, AI-assisted material, translations, fonts, models, data and user exports. Prefer prospective DCO sign-off for provenance. Require explicit authority for relicensing. Document any necessary CLA narrowly. Preserve historical releases. Stop affected distribution on unresolved obligations. Review exemptions by scope, owner, evidence and expiry. The monitoring job cannot grant rights or change source.

Follow the [decision tree and operating instructions](docs/licensing/decision-tree.md) and [Chinese acceptance report](docs/licensing/report.zh-CN.md).
