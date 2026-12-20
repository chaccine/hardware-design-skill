# 副本迁移与独立验收

## 路径选择

- 只读审板从 lceda-layout-skill 的 SKILL.md 第 3 节开始，读对应板型 references。对文件副本使用 tools/epru_reader.py --input <copy> --output board.json，再以 tools/route_score.py --board board.json --rules rules/lceda-rules.yaml --output score.json 评分。保留原始输出。只有原生客户端检查能说明其自身规则结果。若指定版本或格式不符，说明具体未执行项及原因。cli_bridge.py --drc 含重铺铜动作，不用于严格只读审查。
- .eprj2 可能为 SQLite，从用户授权的独立工程导出 .epro2。已有 .eprj3 按索引找全套文件，含 .esch2、.ecfg、.evar、.epcb2。禁止单独复制索引冒充工程。不要把脚本失败解释为图纸损坏。
- 以下命令在 PowerShell 执行，S 是本 Skill 目录，R 是尚不存在的本地验证目录，P 是来源 epro2，G 是匹配的 Gerber ZIP。需 Python 3.11+、Node 18+ 和已安装的 lceda-layout-skill。选用铜层反查时还需要 Shapely 2.1+。使用独立环境安装依赖，不在工程目录内安装。无需做迁移时只运行 isolate.py 和只读工具。

~~~powershell
$env:PYTHONUTF8='1'
python -B "$S/scripts/review.py" "$P" "$R" --gerber "$G"
python -B "$S/scripts/isolate.py" "$R" --verify
~~~

省略 --gerber 可跳过制造检查。用 --layout 指向自定义审板 Skill 路径。review.py 执行隔离、解析、评分、官方 init、原生图元拆分、校验、网表、审图和可选铜层检查。不连接客户端。退出码 2 表示有非零结果，保留 exit-codes.json、错误流和各报告。其他异常同样需调查。即使返回 0 也要看各报告中的告警和未覆盖项。

**适配范围**　archive.py 为本地实验适配器。支持有独立 EPRU 的单板单页、Board1 / Schematic1 / P1 / PCB1、空拼板、顶层元件、单一闭合板框的 v4 导出。迁移仅保留活动图元和库，重建板、原理图、页、PCB 标识，未复制历史、空拼板及工程缩略图。预览使用来源归档的内嵌图，定位针对 A4 横版近似校准，以真实管脚表为准。review-data.json 为审图数据，不能交给 build.js 重建。缺少图片、规则不支持、多板多页、底层件、复杂板框或网表歧义时改用原生导出与逐项核查，不推断迁移成功。

## 经授权的候选工程实测

用新的 client-test 目录复制整个 candidate，先确认没有同名目录。不要在基准或 candidate 上执行测试。官方工具版本 2.2.13，来源 https://github.com/easyeda/easyeda-eprj3-skill ，提交 93c2598e19ca433f833a32ad727aaaf3543c37ac，MIT 许可证见 vendor/eprj3/LICENSE。按 vendor/eprj3/docs/cli.md 检查版本与会话。避免 easyeda-agent 的 easyeda 命令被误识别为客户端。若沙箱阻止写入立创日志，按宿主权限流程重试，勿更改 ACL。执行前先把 vendor/eprj3 复制到临时目录，避免桥接工具在全局脚本下写缓存。

~~~powershell
$T=Join-Path $R 'client-test'
if ((Test-Path $T) -or (Test-Path "$R/tools")) { throw 'Choose a clean destination' }
Copy-Item -LiteralPath "$R/candidate" -Destination $T -Recurse
Copy-Item -LiteralPath "$S/vendor/eprj3" -Destination "$R/tools" -Recurse
$cli="$R/tools/scripts/eda.js"
$env:LCEDA_PRO_CLI=(Get-Command lceda-pro.exe).Source
node $cli doctor
$index=Get-Content -Raw "$T/ReviewCopy.eprj3" | ConvertFrom-Json
$ids=@($index.profile.pcbs.PSObject.Properties.Name)
if ($ids.Count -ne 1) { throw 'Ambiguous identity' }
$arg=@{expected=$ids[0];exportGerber=$true} | ConvertTo-Json -Compress
node $cli run --dir $T --pcb --file "$S/scripts/readback.js" --args $arg --timeout 120000 | Set-Content -Encoding utf8 "$R/probe.raw.json"
node $cli sch-drc --dir $T | Set-Content -Encoding utf8 "$R/client-sch.json"
python -B "$S/scripts/compare_client.py" "$R"
python -B "$S/scripts/fab_diff.py" "$R"
python -B "$S/scripts/copper.py" "$R" client.zip
python -B "$S/scripts/isolate.py" "$R" --verify
~~~

先逐步核对 doctor 的真实客户端路径、版本与连接状态。以上导出按用户范围启用，无导出需求设 exportGerber 为 false，跳过两项制造对比。每步检查退出码及 ok、passed、counts，遇错保留证据。readback.js 不保存、不重铺。compare_client.py 可在目录后依次指定旧原生走线 JSON（result.lines）、泪滴计划 JSON（lines 含 net/layer/from/to/reason，单位 mil）。没有计划时勿由斜线数推断泪滴。归档微线段可能被客户端滤去，需对原生端点、线宽、网名与制板实铜另行比较。

## 结果边界

- 查看 validate.json、erc.json、drc.json、padcheck.json 和 diff.json。记录重名电源符号、层 11 的 NORMAL 板框与 BOARD_OUTLINE 枚举、离线默认阈值和原工程规则的差异。不能静默改值清零。有实质差异则隔离候选，保留原基准。
- copper.py 仅支持已核过的 EasyEDA Pro 4.1.97 两层全直插格式，要求毫米 4:5、GND、通孔、圆形 NPTH 和约定层名。检查钻孔、外框、铜层几何连接、异网间隙、开短路和可选飞针表，使用多边形近似。fab_diff.py 对该格式展开 G54 光圈引用，忽略未引用光圈和注释，比较制造指令。格式不符、内层、异形槽或复杂极性须换专用 CAM 工具。不能将比较相同视作生产良率保证。
- 输出原件前后 SHA-256、独立目录与 UUID、BOM 和逐脚差异、原始工具结论、实测与未测项。实际复核文件须与拟下单包同一版本。保留实际 DFM 警告，另核验孔径、孔距、板边、阻焊、丝印、接插件和机械装配。
