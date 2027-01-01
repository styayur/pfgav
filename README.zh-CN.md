<!-- SPDX-License-Identifier: CC-BY-SA-4.0 -->

# PFGAV

[English](README.md) · [原则与规范](https://styayur.github.io/pfgav/zh/) · [架构与接入](docs/foundation/README.zh-CN.md) · [CLI](pfgav/USAGE.md) · [发行记录](https://github.com/styayur/pfgav/releases)

**Portfolio Framework for Governance, Assurance & Verification** 帮助个人维护者与 Agent 观察 GitHub 公开仓库。每个项目保留自己的检查、发行和部署流程，权限和规则由仓库所有者决定。

准备好公开审计快照和本地仓库后，可在源码目录中[核对文档和界面文字](docs/foundation/editorial.md)，比较译文中的发行链接，查看哪些文档还需要通读。把审读笔记保存在仓库之外。

[Praxis 0.4](docs/empiricism/praxis.md) 把已确认的发现转换为可预览的整改计划。客户端保持只读，独立执行器只接受逐项签名授权。

[Generality 0.3](docs/empiricism/generality.md) 提供跨账户计划、批量审计、离线比较和结构化导出。

[Consolidation 0.2.1](docs/empiricism/consolidation.md) 提供有预算上限的并发审计、自然调度回执与停止演练。

## 本地体验

安装 uv 和 Git 后，在新的工作目录中生成可审阅的配置。此命令运行当前 main 分支。

```sh
uvx --from git+https://github.com/styayur/pfgav.git@main pfgav init
```

如需本地安装，在可信源码检出目录的根目录中使用 Python 3.11+ 虚拟环境。

```sh
python -m pip install .
pfgav audit styayur/pfgav --contract docs/foundation/pfgav.json
pfgav verify
pfgav score
pfgav gui
```

审计无需令牌，读取公开仓库身份、默认分支提交和保护状态，并在本地写入 `.pfgav/audit.json`。查看器绑定到 `http://127.0.0.1:8765/`，按 Ctrl+C 退出。观测成功仅覆盖这些输入。参阅[度量局限与退出码](docs/foundation/README.zh-CN.md#解读结果)。

[Empiricism](docs/empiricism/README.md) 在主线提供 [PGI 0.2](docs/empiricism/measurement.md) 风险诊断、缓存复验和 CI 消耗测量。正式版本与可用分发渠道以[发行记录](https://github.com/styayur/pfgav/releases)和对应制品摘要为准。

## 参考部署

[styayur](https://github.com/styayur) 使用已审[公开清单](policy/observation-scope.json)、[仓库准入配置](docs/repository-admission.md)和[原生治理](docs/native-governance-lifecycle.md)。每日 Watchdog 和每周审计采用只读访问，Project 同步另用独立写凭据。[运维指南](docs/automation.md)将采集服务验收与[组合最低保障政策](docs/automation.md#minimal-assurance-policy-v1)分开处理。

[仓库健康](docs/INTEGRITY.zh-CN.md) · [自治治理](docs/AUTONOMY.zh-CN.md) · [经验库](docs/foundation/README.zh-CN.md#经验库) · [归档工作流](evidence/retired/)

## 贡献

运行 `python -m pip install -r requirements-dev.txt` 和 `python -m pytest -q`。私有数据、凭据和受限证据保留在仓库之外。

[贡献指南](CONTRIBUTING.md) · [安全](SECURITY.md) · [许可政策](LICENSE_POLICY.md) · [许可审计与迁移](docs/licensing/decision-tree.md)

Foundation 原创软件采用 AGPL-3.0-only，原创文档、治理规范和 PGI 方法采用 CC-BY-SA-4.0。历史 MIT 授权与第三方条款继续有效。接入治理不改变产品自身许可。
