# 依赖、资产与发行证据

每个仓库名链接到压缩 JSON。source.dependencies 按锁文件、包、版本、许可与用途记录。source.assets 为候选资产路径，source.notices 为通知路径和 Git 对象，history 提供提交与联署线索。releases 保存历次公开发行链接、附件和摘要。archiveChecks 对本次抽取的归档核对 SHA-256 并统计声明文件。siteCheck 为入口页探测。逐项查看 [待复核包和版本](../../evidence/licensing/dependency-review.json.gz)。

[固定提交的 Actions 许可补证](../../evidence/licensing/actions-notices.json.gz)按项目、包名和实际引用映射到上游提交。records 内的 upstreamRoot 提供路径、Git 对象、SHA-256 和识别结果，utf8BySha256 按摘要保存原文。49 个固定版本对应 292 条记录。其中 280 条根文件识别为 MIT，5 条为 Apache-2.0。7 条仍为 NOASSERTION，涉及 Swatinem/rust-cache 与 taiki-e/install-action。来源为固定 ref 的 GitHub 许可接口，接口不可读时从相同提交读取原文并与已知条款正文比对。保留各自的版权头。没有推定传递依赖、组合包或运行时分发权。未固定版本及其他 152 条记录仍须另查。下表保留初始扫描数。

锁文件条目可能重复。依赖图来自 GitHub SPDX 导出，含项目本身、工具、CI 和可选包。待核列计入无版本、无许可、旧式及无法解析表达式，同一个包可能在多处出现。另查锁文件中许可为空的记录。覆盖限制包括二进制指针、大文件及未支持的清单。归档列是核对成功数与探测列表条目数，0/0 表示无探测。安装、嵌入和许可义务仍需独立核验。

| 仓库 | 锁条目 | 图中包 | 图待核 | 覆盖限制 | 发行数 | 附件摘要 | 站点 |
|---|---:|---:|---:|---:|---:|---:|---|
| [AnamaAura](../../evidence/licensing/AnamaAura.json.gz) | 802 | [779](../../evidence/licensing/AnamaAura.spdx.json.gz) | 16 | 3 | 2 | 1/3 | [访问](https://styayur.github.io/AnamaAura/) |
| [Caligura](../../evidence/licensing/Caligura.json.gz) | 4 | [11](../../evidence/licensing/Caligura.spdx.json.gz) | 7 | 7 | 8 | 5/6 | [访问](https://styayur.github.io/Caligura/) |
| [Entomarium](../../evidence/licensing/Entomarium.json.gz) | 208 | [214](../../evidence/licensing/Entomarium.spdx.json.gz) | 12 | 1 | 10 | 3/5 | [访问](https://styayur.github.io/Entomarium/) |
| [Ergondesu](../../evidence/licensing/Ergondesu.json.gz) | 696 | [807](../../evidence/licensing/Ergondesu.spdx.json.gz) | 20 | 1 | 10 | 5/12 | — |
| [Jielliuq](../../evidence/licensing/Jielliuq.json.gz) | 107 | [115](../../evidence/licensing/Jielliuq.spdx.json.gz) | 6 | 1 | 9 | 11/14 | [访问](https://styayur.github.io/Jielliuq/) |
| [LGXT-Assistant](../../evidence/licensing/LGXT-Assistant.json.gz) | 228 | [257](../../evidence/licensing/LGXT-Assistant.spdx.json.gz) | 23 | 4 | 16 | 0/7 | [访问](https://styayur.github.io/LGXT-Assistant/) |
| [Nickspeare](../../evidence/licensing/Nickspeare.json.gz) | 5 | [17](../../evidence/licensing/Nickspeare.spdx.json.gz) | 9 | 0 | 3 | 1/3 | [访问](https://styayur.github.io/Nickspeare/) |
| [OPin](../../evidence/licensing/OPin.json.gz) | 23 | [28](../../evidence/licensing/OPin.spdx.json.gz) | 6 | 0 | 1 | 1/2 | [访问](https://styayur.github.io/OPin/) |
| [OmniRoute-PS](../../evidence/licensing/OmniRoute-PS.json.gz) | 0 | [5](../../evidence/licensing/OmniRoute-PS.spdx.json.gz) | 5 | 0 | 2 | 1/2 | — |
| [Skimmer-Scraper](../../evidence/licensing/Skimmer-Scraper.json.gz) | 587 | [599](../../evidence/licensing/Skimmer-Scraper.spdx.json.gz) | 14 | 67 | 27 | 1/10 | [访问](https://styayur.github.io/Skimmer-Scraper/) |
| [TinySTT](../../evidence/licensing/TinySTT.json.gz) | 482 | [1](../../evidence/licensing/TinySTT.spdx.json.gz) | 1 | 0 | 1 | 1/2 | — |
| [TinyTTS](../../evidence/licensing/TinyTTS.json.gz) | 498 | [1](../../evidence/licensing/TinyTTS.spdx.json.gz) | 1 | 0 | 0 | 0/0 | — |
| [V2Wpro](../../evidence/licensing/V2Wpro.json.gz) | 35 | [44](../../evidence/licensing/V2Wpro.spdx.json.gz) | 9 | 8 | 17 | 2/7 | [访问](https://styayur.github.io/V2Wpro/) |
| [calligra](../../evidence/licensing/calligra.json.gz) | 289 | [347](../../evidence/licensing/calligra.spdx.json.gz) | 15 | 28 | 12 | 4/11 | [访问](https://styayur.github.io/calligra/) |
| [cdswitch](../../evidence/licensing/cdswitch.json.gz) | 0 | [5](../../evidence/licensing/cdswitch.spdx.json.gz) | 5 | 0 | 5 | 1/3 | — |
| [chat-exportable](../../evidence/licensing/chat-exportable.json.gz) | 645 | [639](../../evidence/licensing/chat-exportable.spdx.json.gz) | 10 | 0 | 18 | 2/22 | [访问](https://styayur.github.io/chat-exportable/) |
| [chat-exportable-beta](../../evidence/licensing/chat-exportable-beta.json.gz) | 0 | [4](../../evidence/licensing/chat-exportable-beta.spdx.json.gz) | 4 | 0 | 0 | 0/0 | [访问](https://styayur.github.io/chat-exportable-beta/) |
| [compoto](../../evidence/licensing/compoto.json.gz) | 543 | [849](../../evidence/licensing/compoto.spdx.json.gz) | 19 | 2 | 5 | 0/4 | [访问](https://styayur.github.io/compoto/) |
| [fitimart](../../evidence/licensing/fitimart.json.gz) | 460 | [466](../../evidence/licensing/fitimart.spdx.json.gz) | 11 | 0 | 9 | 1/2 | [访问](https://styayur.github.io/fitimart/) |
| [gitpad-plus](../../evidence/licensing/gitpad-plus.json.gz) | 0 | [447](../../evidence/licensing/gitpad-plus.spdx.json.gz) | 19 | 18 | 3 | 0/40 | — |
| [glyphibe](../../evidence/licensing/glyphibe.json.gz) | 1476 | [1060](../../evidence/licensing/glyphibe.spdx.json.gz) | 20 | 0 | 8 | 4/10 | — |
| [gtk-rs-core](../../evidence/licensing/gtk-rs-core.json.gz) | 197 | 未提供 | 未知 | 43 | 0 | 0/0 | — |
| [ipa-first-tts](../../evidence/licensing/ipa-first-tts.json.gz) | 115 | [121](../../evidence/licensing/ipa-first-tts.spdx.json.gz) | 6 | 0 | 3 | 2/6 | — |
| [matsh](../../evidence/licensing/matsh.json.gz) | 392 | [398](../../evidence/licensing/matsh.spdx.json.gz) | 9 | 0 | 14 | 1/4 | [访问](https://styayur.github.io/matsh/) |
| [musical-spinningtop](../../evidence/licensing/musical-spinningtop.json.gz) | 0 | [12](../../evidence/licensing/musical-spinningtop.spdx.json.gz) | 11 | 3 | 4 | 0/0 | [访问](https://styayur.github.io/musical-spinningtop/) |
| [mzk](../../evidence/licensing/mzk.json.gz) | 191 | [196](../../evidence/licensing/mzk.spdx.json.gz) | 5 | 0 | 4 | 2/4 | — |
| [mzkpi](../../evidence/licensing/mzkpi.json.gz) | 165 | [168](../../evidence/licensing/mzkpi.spdx.json.gz) | 3 | 0 | 11 | 2/3 | — |
| [ogleans](../../evidence/licensing/ogleans.json.gz) | 0 | [227](../../evidence/licensing/ogleans.spdx.json.gz) | 6 | 1 | 6 | 2/3 | — |
| [pearlite727](../../evidence/licensing/pearlite727.json.gz) | 0 | [8](../../evidence/licensing/pearlite727.spdx.json.gz) | 8 | 0 | 17 | 2/4 | [访问](https://styayur.github.io/pearlite727/) |
| [petite-grace](../../evidence/licensing/petite-grace.json.gz) | 154 | [162](../../evidence/licensing/petite-grace.spdx.json.gz) | 8 | 0 | 7 | 1/5 | — |
| [portfolio-governance](../../evidence/licensing/portfolio-governance.json.gz) | 0 | [12](../../evidence/licensing/portfolio-governance.spdx.json.gz) | 7 | 92 | 0 | 0/0 | — |
| [publishing-workbench](../../evidence/licensing/publishing-workbench.json.gz) | 816 | [800](../../evidence/licensing/publishing-workbench.spdx.json.gz) | 10 | 1 | 8 | 3/12 | — |
| [purqiek](../../evidence/licensing/purqiek.json.gz) | 152 | [162](../../evidence/licensing/purqiek.spdx.json.gz) | 10 | 0 | 2 | 2/3 | [访问](https://styayur.github.io/purqiek/) |
| [rhizomaybor](../../evidence/licensing/rhizomaybor.json.gz) | 1130 | [1089](../../evidence/licensing/rhizomaybor.spdx.json.gz) | 19 | 2 | 15 | 1/13 | [访问](https://styayur.github.io/rhizomaybor/) |
| [ripple](../../evidence/licensing/ripple.json.gz) | 152 | [159](../../evidence/licensing/ripple.spdx.json.gz) | 6 | 1 | 2 | 0/4 | — |
| [sherpa-onnx](../../evidence/licensing/sherpa-onnx.json.gz) | 2285 | 未提供 | 未知 | 533 | 0 | 0/0 | — |
| [siny](../../evidence/licensing/siny.json.gz) | 505 | [515](../../evidence/licensing/siny.spdx.json.gz) | 11 | 0 | 3 | 3/10 | — |
| [styayur](../../evidence/licensing/styayur.json.gz) | 0 | [6](../../evidence/licensing/styayur.spdx.json.gz) | 6 | 0 | 0 | 0/0 | — |
| [styayur.github.io](../../evidence/licensing/styayur.github.io.json.gz) | 0 | [4](../../evidence/licensing/styayur.github.io.spdx.json.gz) | 4 | 0 | 0 | 0/0 | [访问](https://styayur.github.io/) |
| [terics](../../evidence/licensing/terics.json.gz) | 197 | [224](../../evidence/licensing/terics.spdx.json.gz) | 28 | 2 | 9 | 3/4 | [访问](https://styayur.github.io/terics/) |
| [three-mesh-bvh](../../evidence/licensing/three-mesh-bvh.json.gz) | 366 | 未提供 | 未知 | 2 | 0 | 0/0 | — |
| [trucli](../../evidence/licensing/trucli.json.gz) | 57 | [350](../../evidence/licensing/trucli.spdx.json.gz) | 7 | 1 | 2 | 2/3 | — |
| [vextessera](../../evidence/licensing/vextessera.json.gz) | 882 | [854](../../evidence/licensing/vextessera.spdx.json.gz) | 19 | 2 | 9 | 1/3 | [访问](https://styayur.github.io/vextessera/) |
| [whinset](../../evidence/licensing/whinset.json.gz) | 0 | [5](../../evidence/licensing/whinset.spdx.json.gz) | 5 | 0 | 20 | 1/4 | [访问](https://styayur.github.io/whinset/) |
| [wumen](../../evidence/licensing/wumen.json.gz) | 0 | [339](../../evidence/licensing/wumen.spdx.json.gz) | 7 | 1 | 10 | 4/5 | — |
| [wutnet](../../evidence/licensing/wutnet.json.gz) | 0 | [6](../../evidence/licensing/wutnet.spdx.json.gz) | 6 | 0 | 5 | 0/3 | — |
| [zakruor](../../evidence/licensing/zakruor.json.gz) | 102 | [113](../../evidence/licensing/zakruor.spdx.json.gz) | 11 | 0 | 2 | 3/4 | [访问](https://styayur.github.io/zakruor/) |
