# Hardware Design Skill · 硬件设计与打板复核

[Agent 入口](SKILL.md) · [设计与评审](references/design.md) · [副本迁移和验收](references/audit.md) · [下载 ZIP](https://github.com/chaccine/hardware-design-skill/archive/refs/heads/main.zip)

An Agent Skill for EasyEDA Pro. Plan a board, review schematics and PCB layouts, or compare manufacturing files on an isolated copy. See the [English quick start](#english-quick-start).

适用于嘉立创 EDA 专业版。可以从任务书开始设计，也可以只审查已有工程。离线评审页支持按网络或位号查找、切换铜层、定位引脚、查看物料和导出 Markdown 意见。

## 安装

支持 Agent Skills 的工具可以从仓库根目录发现唯一的 [SKILL.md](SKILL.md)。安装到当前用户的 Codex 环境可运行以下命令。

~~~sh
npx skills add chaccine/hardware-design-skill --skill hardware-design --agent codex --global
~~~

如已存在同名技能，先核对本机改动。其他宿主可省略 `--agent codex` 后按提示选择，也可下载 ZIP，解压后将仓库根目录命名为 `hardware-design`，保留 `scripts/`、`references/`、`agents/` 和 `vendor/`。手动安装到 Codex 时放在 `~/.codex/skills/hardware-design/`。

### 按需要准备依赖

| 用途 | 需要准备 |
|---|---|
| 需求、选型、手册对照、评审计划 | 任务资料及支持文件读取的 AI 助手 |
| 离线副本转换与 HTML 审图 | Python 3.11+、Node.js 18+ 及 [lceda-layout-skill](https://github.com/staystrongluo-eng/lceda-layout-skill) 的解析与评分工具 |
| Gerber 几何反查 | 在虚拟环境中运行 `python -m pip install -r requirements.txt` |
| 原生工程读写、客户端终审 | 嘉立创 EDA 专业版及对应 CLI。使用客户端编辑路线时另按 [easyeda-agent](https://github.com/zhoushoujianwork/easyeda-agent) 的说明配置连接器 |
| 离线原生工程生成 | 随附 [easyeda-eprj3-skill](vendor/eprj3/usage.md) 的工具与模板，需 Node.js |

需要独立审板时另装配套工具，或在命令行传入本地目录 `--layout PATH`。

~~~sh
npx skills add staystrongluo-eng/lceda-layout-skill --agent codex --global
~~~

## 给 AI 的示例

**新板设计**

> 使用 $hardware-design 读取任务书和芯片手册，整理产品定义、引脚分配、BOM 与待确认项。先输出原理图和布局评审方案，待我确认后再布线。

**只读审板**

> 使用 $hardware-design 在副本上只读检查这块板。不要移动器件、重铺铜或保存工程。按 P0、P1、P2 给出网络、位号、坐标和证据，分别标明已验证与未验证项。

**迁移与制造核对**

> 使用 $hardware-design 在全新目录验证 .epro2 到 .eprj3 的转换，生成离线审图页，比较原理图、PCB 和制造文件。保留原件和所有警告，禁止外发及下单。

## 离线试用

从仓库根目录运行。请把示例输入换为自己的文件。输出目录必须尚不存在，建议放在仓库之外。完整离线脚本会在本地生成候选工程，纯只读审板请按[只读流程](references/audit.md)单独运行解析和评分。

~~~sh
python -B scripts/review.py ../example.epro2 ../review-run
python -B scripts/isolate.py ../review-run --verify
~~~

有对应生产包时，可在第一条命令后加 `--gerber ../fabrication.zip`。打开输出目录中的 `review.html`，并检查 `parts.csv`、`diff.json`、`exit-codes.json` 和各工具的原始报告。退出码 2 可能表示参数错误或检查发现问题，请看标准错误及各项退出码。即使所有命令返回 0，也需核对报告和客户端结果。

### 已测范围

- 以单板、单页、顶面元件、双层全直插的 EasyEDA Pro 4.1.97 工程验证过副本迁移和 CAM 对比。实验适配器对文档名称、板框和工程结构有明确限制，详见[兼容范围](references/audit.md)。
- A4 横版原理图的高亮是预览定位，PCB 视图简化焊盘且不绘制实铺铜。原生图元、网表和实际 Gerber 是制造核对依据。
- 将脚本评分、离线 ERC/DRC、客户端检查、制板文件比较、实物测试分别记录。离线工具对电源符号、板框枚举、默认间距和锐角可能产生与客户端不同的结果。
- 仓库只含通用工具和上游模板。生成的审图页、压缩包、物料及报告可能含签名、路径或工程资料。分享前请另行检查。

## English quick start

Install with the first command above or copy this directory into your agent's skills folder as `hardware-design`. Ask the agent to read `SKILL.md` and use your preferred language. For offline migration, install Python 3.11+, Node.js 18+ and the separate layout skill above. Supply `--layout PATH` if it is installed elsewhere. Install `requirements.txt` for optional copper checks. Run `python -B scripts/review.py --help` to see the arguments.

The experimental migration adapter supports a limited single-board, single-sheet export format. Keep private designs outside the repository. Offline scoring cannot certify a design for fabrication.

## 许可与来源

- 本仓库自编部分采用 [MIT](LICENSE)。
- `vendor/eprj3/` 保留 [EasyEDA 官方工具](https://github.com/easyeda/easyeda-eprj3-skill/tree/93c2598e19ca433f833a32ad727aaaf3543c37ac) 2.2.13 的运行文件、文档、模板和[原 MIT 许可](vendor/eprj3/LICENSE)。为避免注册第二个技能，上游入口存为 `usage.md`。
- 设计评审思路参考[合宙的 AI 硬件设计演示](https://www.bilibili.com/video/BV1scCQz1ENa/)。其他依赖从各自的项目获取，按各项目的许可使用。
