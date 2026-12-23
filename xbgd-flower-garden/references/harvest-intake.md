# 小技能：今日杂交收获 → 计数 → 入库 → 出海报

**何时用**：用户发来一段/几段录屏、截图或手写清单，说「这是今天的杂交收获」「帮我入库」「统计下」。输出一条闭环：可审计的数量表、更新后的库存、今日收获说明、今日杂交收获海报、必要的网页同步。

## 输入分诊（先判模式，再计数）

| 输入长什么样 | 模式 | 计数办法 |
|---|---|---|
| 花床近景，左上角有花名/操作提示（E旋转/F定位/R收回/Esc退出），**绿色高亮圆角框**在花格之间移动 | 布置模式悬停展示 / 点选收获陈列床 | **数绿框实际落到的有花格**，每格一株；每格读稳定段左上角花名。2026-12-23 是布置模式逐个悬停（不是点击），3×5 床共10个有花格；用户确认按今日新收获入库。先向用户确认「这是新收获需入库」再入账，别擅自当成操作教学。 |
| 同一个花床近景，但绿色高亮/文字只是在**轮播**，绿框没有逐格跳 | 仅展示品种（无数量） | **不能推断数量**；只报品种清单并请用户补数量/录屏 |
| 远景俯视扫过很多不同花床和空雪地 | 全景巡田 | 用于校对「实际有哪些床/摆法」；不要把它当今日收获计数 |
| 游戏背包/种植及材料页，图标上有数字、点开详情显示花名 | 库存/记录核对 | 以显示数量为准；不带「花苞」也可能仍是花株，需按用户口径记 |
| 用户口述/手写清单/聊天文字 | 清单 | 逐项复述确认；模糊笔误（如「蓝百合」）务必回问或查截图 |

**核心教训（2026-12-22）**：一个金色收获陈列床为 3 列×5 行 =15 格。用户每点一格出现一次绿色选中框；左上角花名有时连续多格同名（如青夏雏菊、淡粉雏菊连点），只看花名切换会把 15 株误判成 10 个品种各 1 株。最后一格常常只停留 1–2 秒，0.5s 抽帧可以抓到，不要只看 3 秒一帧的缩略图。

## 第一步：录屏取证

1. 找到文件：用户消息给的路径优先；没有则扫 `config.json` 的 `recordings_dir` 最新 mp4（文件名时间通常比 LastWriteTime 更接近录制时间）。用 `video_probe` 或 `harvest_video.py` 看时长/分辨率。
2. 抽帧，不只看故事板缩略图：
   ```powershell
   $SK = "C:\Users\ZQY\.agents\skills\xbgd-flower-garden"
   $cfg = Get-Content "$SK\scripts\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json
   & $cfg.python "$SK\scripts\harvest_video.py" "<mp4绝对路径>" --out "$env:TEMP\xbgd_harvest" --every 0.5 --labels
   ```
   - 4×4 联系表 `sheets/sheetNN.jpg` 看全局；每格只有 480px宽，**看不清就打开 `tXXXX.jpg` 原帧或裁切放大**。
   - `labels_N.jpg` 看左上角花名稳定段（用于给每个点击状态命名，不是用于数数量）。
   - 用 `read_image` 亲自看；不要依赖自动 OCR（容易漏小字/花名）。
3. 找绿色选中框：本机经验阈值（亮黄绿高亮，HSV H≈25–52、S≥115、V≥190，配合形态学闭运算和连通域）可以辅助，但 **花叶/草/光斑会误检**，之前自动追踪产生过十几个噪声状态。自动追踪最多用来提示“这里发生了切换”，最终以全帧眼看绿框所在格为准。若写临时追踪脚本，放临时目录，不要当最终计数依据。
4. 建立 **格→花名矩阵**：按行写下每一格；例如 2026-12-22 实际逐格为：
   ```
   r1: 黄小丽花   青小丽花   青小丽花
   r2: 青紫罗兰   粉紫罗兰   鹅黄紫罗兰
   r3: 青夏雏菊   青夏雏菊   淡粉雏菊
   r4: 淡粉雏菊   淡粉雏菊   青夏雏菊
   r5: 嫣夜紫罗兰 白冰凌花   红冰凌花
   ```
   合计 15 株；按品种颜色汇总：小丽花黄×1、青×2；紫罗兰青/粉/鹅黄/嫣夜各×1；雏菊青夏×3、淡粉×3；冰凌花白×1、红×1。
5. **名称归一化**：游戏花名可能写「青夏雏菊花苞」「嫣夜紫罗兰花苞」，KB 花色是「雏菊·青夏」「紫罗兰·嫣夜」。以 `KB/图鉴/花卉索引.json` 的 species/color 为准；遇到「蓝百合」之类笔误要确认是蓝百子莲等，不可硬猜。
6. 如果格数、格内株数、绿框是否同一格重复点击不明确：停止入库，先给用户已确认的格表和问题（哪一格几株/是否每格1株），在回复中直说数量待确认；**不得用花名持续时间估数**。
7. 悬停展示类录屏常把同一花名连续落在多个格（如12-23白冰凌花占 r4c1/r4c3/r5c1 三格），必须按绿框位置逐格记；品种数≠株数（12-23 是8个花色、10株）。

## 第二步：核对并入库

先读最新库存，别读旧 rev 猜测：
```powershell
$KB = $cfg.kb_dir
Get-ChildItem "$KB\规划\我的花种-*.json" | Sort-Object Name | Select-Object -Last 3
```
确认当前 `revision`、`totals.plants`、是否已有当天 `harvestYYYYMMDD`。新的一天：先约定当天库存文件名（常见做法：复制上一版成 `我的花种-YYYY-MM-DD.json`，保留旧文件；同日继续则直接更新同一文件）。

1. 写 `KB/规划/今日收获-YYYY-MM-DD.md`：录屏绝对路径、时长/分辨率、模式、逐格行列表、按颜色汇总、每条对应的已确认程度（用户确认/自己从录屏读出）、是否新图鉴。先保存再入库，方便复核。
2. 运行合并脚本，**先 dry-run**：
   ```powershell
   & $cfg.python "$SK\scripts\update_inventory.py" `
     --inventory "$KB\规划\我的花种-YYYY-MM-DD.json" --date YYYY-MM-DD `
     --add dahlia:黄=1 dahlia:青=2 stock:青=1 `
     --recording "<录屏绝对路径>" `
     --method "金色收获陈列床3列×5行=15格，逐格点击绿色选中框；r1..r5逐格读左上角花名" `
     --note "全部已有花色回片，无新图鉴" --dry-run
   ```
   `--new-unlock` 只有在确认点亮新图鉴/新色时才加 `species:color`；**已有品种的收获不标记为新图鉴**（如 12-22 全部为已有色）。若该颜色库存里还没有条目（首次入库的新杂交色），`update_inventory.py` 会从 `图鉴/花卉索引.json` 按 species:color 精确查到唯一变体后自动补一条 count=0 的新条目再累加（itemName=索引名+"花苞"，需核对游戏内花名；12-23 奶黄小丽花首例）。
3. 检查 dry-run 输出（旧 rev→新 rev、每项旧数→新数、新总数）。无异议后去掉 `--dry-run`。脚本会：把旧 JSON 复制为 `...-rev{旧rev}.json`（已存在则不覆盖）、更新每项 `count`/`harvest{日期}Added`、写 `harvestYYYYMMDD` 字段（含 items/total/method/recording/newUnlocks/note）、revision+1、重生成同名 `.md`。失败/重复时：同一天同清单是 no-op；同一天清单不同会拒绝并退出——不要绕开，先查清是否已入过库或数错。
4. 可另存当天 `KB/规划/今日收获-YYYY-MM-DD.json` 作为可读 spec；至少库存 JSON 的 `harvestYYYYMMDD` 已保存。把结果回显给用户时用「旧总数→新总数（revN→revN+1）」并逐项列新增。

### 非杂交来源（星海旅行 / 星海探索 / 赠送 / 口述进账）分开记
`update_inventory.py` 的默认写入是 `harvestYYYYMMDD`，只适合当天**杂交收获**且当天还没有 harvest 记录时。若用户说「星海旅行/探索弄了×个××花」或当天已有杂交收获（同一天第二笔来源），**不要塞进 harvest 字段覆盖**，也**不要漏记**：
- 沿用同一原则：先备份 `我的花种-YYYY-MM-DD-revN.json`，按 `花卉索引` 校验品种/颜色/库存条目唯一，`count += N`、`revision += 1`、更新 `totals.plants`，在 JSON 单独加来源字段（例 `starSeaTravel20261222`，含 date/source/added[{species,speciesName,color,count,before,after}]/total/newUnlocks/note），`notes` 追加一行。
- 重生成/更新对应 `.md`（头行 revision/总数/旧版、最新变动表、花株明细中的数量），不要把早先的今日杂交获明细覆盖掉。
- 星海旅行得到的常用花色（如红冰凌花）通常图鉴已亮，**不新增解锁**；是否用于亲本/新床只在用户问规划时再算，别自动改花田。
- 例（2026-12-22 15:56）：用户口述星海旅行红冰凌花×5；红冰凌花 13→18，总585→590，rev13→14；JSON 加 `starSeaTravel20261222`，与既有 `harvest20261222`（15株）分列。脚本实例 `KB/工具/update_inventory_1222_rev14.py`。同步网页时同样更新 build_data harvests、seedId 与 app 一次性迁移（见 local-web-sync）。

## 第三步：出「今日杂交收获」海报

用今日库存中已入库的 `harvestYYYYMMDD` 自动生成：
```powershell
& $cfg.python "$SK\scripts\harvest_card.py" `
  --inventory "$KB\规划\我的花种-YYYY-MM-DD.json" --date YYYY-MM-DD `
  --out "$KB\规划\图\今日收获-YYYY-MM-DD\00-总览-今日杂交收获.png"
```
- 海报自动：标题、总株数、花色数、新图鉴项数、3列图标卡（真实花材图标 + 花名 + ×数量）、下一步/备注、来源文件名。长标题自动缩字号。
- 想加 `next_steps`/`next_title` 或 `new:true`、特殊笔记：复制/生成 spec JSON（字段见 `harvest_card.py` docstring 或 `card_kit.py:render_harvest_poster`），`harvest_card.py <spec.json>` 调用。spec 建议存到 `KB/规划/今日收获-YYYY-MM-DD.json`（注意它与库存 harvest 字段可并存）。
- **验收**：用 `read_image` 打开 PNG，逐项核对：数量加总=总株数，图标/名字/数量对应当天清单，标题未裁切、无重叠、底注完整。必要时改 spec 或 `card_kit.py` 后重出（不要用缩略图猜文字）。
- 需要多日/多张图可把 spec 复制到 `KB/规划/图/今日收获-YYYY-MM-DD/`；图用本地真实花材图标，仅个人学习，不放入通用分享 zip。

## 第四步：同步网页（如果本轮要更新工具）

按 `references/local-web-sync.md`：先把当天汇总写进 `APP/tools/build_data.py` 的 `harvests`（note 用「今日杂交收获 · 绿框逐格计数」等真实方法），更新 inventory 源、seedId 和 app.js 一次性迁移（需要时），再跑 `sync_web.py`。只出图不入网页时，明确告诉用户「图已出，网页数据未同步」。

## 停止条件 / 验收清单

- [ ] 录屏模式已判定；绿框/格数/每格株数有依据；不确定已在回复中说明而非猜测。
- [ ] 库存 JSON：`revision` 递增 1，`totals.plants == sum(plants.count)`，旧文件备份存在。
- [ ] 当日 harvest 字段 total == 各 item count 之和 == 海报总株数；newUnlocks 无误标。
- [ ] 非杂交来源（星海旅行/探索/口述进账）单独字段、单独说明，不混进当天 harvest 字段；没有伪造杂交记录。
- [ ] `今日收获-YYYY-MM-DD.md` 有来源+逐格矩阵/汇总；必要时含用户更正说明。
- [ ] 海报 PNG 已打开验收；若网页同步，测试回执已如实报告。
