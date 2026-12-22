---
name: xbgd-flower-garden
description: "星布谷地（星布谷地花田手册）日常总入口：从录屏/截图逐格计数今日杂交收获并入库、把收获和升级方案算成摆法并出图、同步离线/本地花材网页并验证。用户提到「今天的杂交收获」「录屏」「入库」「算花田/算摆法/升级床」「出个图」「同步本地网页/更新网页数据/完整花田」「星布谷地」时使用。不用于游戏账号自动化、改内存，也不用于通用视频OCR工具开发。"
---

# 星布谷地花田复合技能（路由）

只做一件事：把「看录屏 → 记库存 → 算摆法 → 出图 → 同步网页 → 验证」这条星布谷地日常流程做对、做省。本文件只负责路由与跨篇铁律；具体操作读对应专门小技能（`references/` 下一篇就是一个小技能）。

## 一分钟路由

| 用户在说什么 / 发了什么 | 先读这篇 | 产出 |
|---|---|---|
| 发来今日杂交收获录屏、截图、手写清单；说「这是今天的收获」「入库」「统计一下」 | `references/harvest-intake.md` | 逐格/逐条计数表 → 库存 revision+1 → 收获 md/json → 今日杂交收获海报 PNG → 网页同步 |
| 问「怎么摆」「算花田」「哪些能升级」「这块床怎么排」「出个摆法图」 | `references/flowerbed-planner.md` | 用花清单与可用量 → 布局（先 score 复核）→ 单卡+总览 PNG → 规划 md |
| 说「同步本地网页数据」「更新网页」「离线版/本地花材版」「完整花田」「数据不对/少了块床」 | `references/local-web-sync.md` | 更新 KB→`app/js/data.js`→单文件/本地版→测试 → 交付路径与口径 |
| 需要改/复用出图版式、配色、总览或图标；出现标题裁切、素材缺失、图不像预期 | `references/card-rendering.md` | 用 `card_kit.py` 或适配新 spec；出图后必须 `read_image` 看图验收 |
| 想改这个技能本身 / 想查以前踩过的坑 | `skill-authoring` 技能 + 本目录 `evidence/lessons-2026-12.md` | 改完提交到技能 git，并做独立子代理验收 |

跨篇动作顺序默认：**计数入库 → 同步网页 → 算新摆法/升级 → 出图与验收**。如果用户只要其中一步，就只做该步，不要擅自重排别人的库存或直接改浏览器存储。

## 路径与运行环境

脚本目录 `scripts/` 的 `config.json` 保存本机路径；正文不写死用户名或绝对路径。首次换机：复制 `scripts/config.example.json` 为 `config.json` 并填好路径。

```powershell
$SK   = "C:\Users\ZQY\.agents\skills\xbgd-flower-garden"
$cfg  = Get-Content "$SK\scripts\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json
$PY   = $cfg.python
$NODE = $cfg.node
$KB   = $cfg.kb_dir
$APP  = $cfg.app_dir
```

依赖：Python 3.12 + Pillow（绘图）与 opencv-python（只有抽视频帧需要，模块名 `cv2`）；Node.js（网页测试/构建）；Chrome（headless 测试）。`config.json` 已有的 Python 是带这些库的虚拟环境。

## 跨篇铁律（做任何一步前先守）

1. **规划 ≠ 已实摆。** 我们的摆法图、计划床、旧版数据都可能是「计划」而非用户田里真的存在。实际花床必须有录屏、截图、验收记录或用户明确口述；拿不准标「待确认」，不能把规划直接同步成「完整真实花田」。已收/可停的床保留为陈列时标 `paused/done`，不要凭空补出用户没摆过的床。
2. **库存是总拥有量（含已种下花株）。** 入库是 `旧 count + 新增`，不是覆盖；绝不能把已种下的当消耗扣掉，除非用户明确说丢花/卖花。不要改用户浏览器 localStorage 来「修数据」；要改的是 KB 源文件和 app 构建/迁移。
3. **判定次数是理论值，不是成功率。** 它来自 UP 评论区 8 邻域模型；配方来自社区 1.0.0 数据，版本/每日蓝紫金名额/退化次数以实机为准（三测与公测口径有冲突）。任何卡片必须写「理论判定次数（非成功率）」。
4. **外圈留空是现实约束。** 花阵四周至少 1 整格真的没有花/其他植物/田埂/家具；花床内的空格也不能被别的床借来放花。PNG 上自动补的一圈「空」是提醒，不代表实际田里自动有。
5. **录屏计数看绿框落格，不只看花名。** 花名稳定段可能是同一花名连续点多格；只数「左上角换了几次名字」会漏。绿框移到的每一格各算一次（一般为 1 格 1 株，若一格多株以用户说明为准）。文字轮播/全景巡田不等于可点数，先判模式；不确定就问。
6. **素材与版权。** 真实花色 webp/图标来自社区站点，只放本机个人学习版 `本地版` 与知识库；通用分享包/发给朋友的包不能内嵌这些素材。通用版用色块，本地版才用真实花材。
7. **先写结果、再出图、再验收。** 所有脚本写了 assert/测试；仍必须亲眼看生成的 PNG、检查字段（分数/用花数/总数/图标名）并读测试输出，不能只凭退出码。
8. **备份与幂等。** 改库存前保留 `revN` 备份；同日同清单重复运行必须 no-op；app seedId 迁移要一次性、可重复启动不重复加数量，保留用户自建床/改过的库存。
9. **不要默默清理或永久删除。** 若要删除/归档用户文件或记录，按更高层规则先用一句话问清「什么会消失、什么会保留」，得到明确同意再做临时备份之外的永久动作。

## 脚本总表

都在 `scripts/`。`card_kit.py` 是供 import 的库（无 CLI）；其余命令行脚本除 `pack_share.py` 无参数外都支持 `python <脚本> --help`。

| 脚本 | 用途 | 典型入口 |
|---|---|---|
| `planner.py` | 确定性核心：8 邻域打分 `score_grid` / 模拟退火搜索 `solve` / CLI | `& $PY "$SK\scripts\planner.py" score --layout "AA.AA/ABABA/ABABA/AA.AA" --mode hybrid`；`solve --rows 5 --cols 5 --a 15 --b 6 --mode hybrid` |
| `card_kit.py` | 共享 Pillow 出图库：`Kit`（图标/字体/折行/标题缩放）、`render_layout_card`、`compose_poster`、`render_harvest_poster` | 被下面两个脚本 import，也可在 Python 里直接调用 |
| `layout_cards.py` | 从 JSON 渲染多张摆法卡+总览，逐卡复核 score | `& $PY "$SK\scripts\layout_cards.py" "<批次 spec.json>" [--out-dir ...]` |
| `harvest_card.py` | 渲染今日杂交收获海报；可直接读库存里 `harvestYYYYMMDD` 或自定义 spec | `& $PY "$SK\scripts\harvest_card.py" --inventory "$KB\规划\我的花种-YYYY-MM-DD.json" --date YYYY-MM-DD` |
| `update_inventory.py` | 把收获并入库存 JSON：校验、备份 revN、revision+1、写 harvest 字段、重生成 md；幂等/可 dry-run | `& $PY "$SK\scripts\update_inventory.py" --inventory ... --date YYYY-MM-DD --add species:color=N --dry-run` |
| `harvest_video.py` | 把录屏抽成带时间戳联系表与可选花名裁剪条，只做取证辅助，**不自动最终计数** | `& $PY "$SK\scripts\harvest_video.py" "<mp4>" --out "<临时目录>" --every 0.5 --labels` |
| `sync_web.py` | 网页同步总闸：preflight 最新库存 → build_data → 单文件/本地版 → planner/UI/PWA 测试 | `& $PY "$SK\scripts\sync_web.py"` |

## 输出放置约定（符号化）

- `KB/规划/我的花种-YYYY-MM-DD.json` 与同名 `.md`：当前库存源；旧版 `...-revN.json` 不覆盖。
- `KB/规划/今日收获-YYYY-MM-DD.md` 与 `.json`：当天收获逐格表/入库汇总与出图 spec。
- `KB/规划/图/今日收获-YYYY-MM-DD/00-总览-今日杂交收获.png`：当天杂交收获海报。
- `KB/规划/图/<批次名>/00-总览-*.png` + 单卡 PNG；文字方案 `KB/规划/<主题>.md`。
- `APP/星布谷地花田工具-离线版.html`（通用分享版，色块）、`APP/星布谷地花田手册-本地版.html`（本机真实花材）、`APP/星布谷地花田工具-分享包.zip`、`APP/app/*`、`APP/local/*`。
- 截图/验收 `APP/tests/screenshots/`。

## 完成标准

至少做到：① 库存数字与 rev 自洽、有备份；② 每张卡 score 与用花数复核，PNG 已打开看过；③ 若同步网页，`sync_web.py` 或等价测试通过且报告哪些通过/哪些未跑；④ 给用户的回报只列关键结果、文件路径、测试与待确认项，不把未跑说成通过。
