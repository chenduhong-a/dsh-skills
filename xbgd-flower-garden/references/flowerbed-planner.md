# 小技能：花田计算 → 摆法 → 出图

**何时用**：用户问「这些花怎么摆」「能不能升级床」「新收的×株怎么用」「出一版摆法图」「某花色怎么杂交」。产出：目标/亲本、用花数、经复核的布局、理论判定次数、单卡+总览 PNG、下一步与限制。

## 先看规则（不要凭印象）

- 配方：`KB/配方/recipes-1.0.0.json`（14 物种 93 变体，社区 1.0.0）。物种/颜色 key 必须匹配；`KB/图鉴/花卉索引.json` 管图标与展示名。可 `recipes/*.md` 查配方。
- 机制与冲突口径：`KB/机制/规则速查-多源对照.md`。每日上限三测口径蓝10/紫8/金6，但社区还有10/4/4、全岛合计10等，执行前以实机为准；退化三测蓝7/紫6/金5；每株每天最多5好友浇水；次日6点刷新。判定次数**不是成功率**。
- 8 邻域模型（`scripts/planner.py`）：
  - 每株看周围 8 格（含斜角）；图外和 `.` 算空地。
  - 若该株至少挨着 1 个目标对象，且有至少 1 个空格，则贡献 `目标邻居数` 次；否则 0。
  - 自交 `mode=self`：目标同色；杂交 `mode=hybrid`：A 的目标是 B，B 的目标是 A，两边贡献相加。中间空格 `.` 必须留；`_` 等同 `.`。其他花色/植物占格不算空地。
  - 每个花阵四周必须真留 1 整圈空地面（不能贴田埂/家具/路/其他花）；出图自动补外圈只是示意，现实要留。

## 输入需求（缺什么先查/问）

1. **当前库存**：最新 `KB/规划/我的花种-YYYY-MM-DD.json`（total = 总拥有量，含已种下）。读 `revision`、`totals.plants` 与各 species/color count。
2. **花床现状**：哪些床还在跑、哪些已收/可停、哪些只是旧规划。以最近验收/用户确认/核心读数为准（见 README 与种植日志）。不要把计划床当已摆床，也不要自行将用户没摆的床写进「完整真实花田」。
3. **目标**：优先从图鉴缺口（`APP/tools/build_data.py` 的 unlock 初始 + 用户可改）或用户指定花色。读 `KB/图鉴/花卉图鉴.md` 或 recipes 获取父母、品质（白/蓝/紫/金）。图鉴都已亮的线（例如百合/月季/向日葵等）通常不再为图鉴扩床，转向金线/用户目标。
4. **可用量**：库存是总量；已占用在现有床里的花不能重复算「可用」。先列现有床用花，计算真正可调剂量；白花/基础亲本往往同时被多条线占用（蓝色每日名额有限时先保主金线）。

## 计算与选型步骤

1. 选布局尺寸：`rows × cols` 尽量小且够用；最大外圈先留 1 格；不要用「外圈种东西」贪密度。
2. 用脚本求候选（启发式模拟退火，**不是穷举最优**；同参数多 seed 会给不同组合）：
   ```powershell
   $SK = "C:\Users\ZQY\.agents\skills\xbgd-flower-garden"
   $cfg = Get-Content "$SK\scripts\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json
   # 例：5×5 杂交，15 株 A + 6 株 B
   & $cfg.python "$SK\scripts\planner.py" solve --rows 5 --cols 5 --a 15 --b 6 --mode hybrid --seed 1
   ```
   自交用 `--mode self --a N`（没有 B）。搜索参数可调 `--iters 20000 --restarts 3 --seed N`。也可在 `APP` 网页「算摆法」走 JS `planner.js`，与 Python 共享同一模型；交付前用 Python 再复核。
3. 从输出选一个**几何清楚、空格真的空、里外不拥挤**的布局；可用 `.`/`_` 表示空格。不要直接照抄搜索器第一行而不看 score/形状。
4. 写入卡片 spec 前，对每块做独立复核：
   ```powershell
   & $cfg.python "$SK\scripts\planner.py" score --layout "ABA.A/ABAB./A.AAA/ABAB./ABAAA" --mode hybrid --details
   ```
   `card_kit.render_layout_card` 内也会再调 `planner.score_grid` 并 assert `score == p["score"]`；用花数用 `layout.count("A")` 等算并与库存可用量核对。交付给用户的数一律来自复算。
5. 升级/扩产床同时比较旧方案与新方案（4×5 vs 5×5、蓝名额、两床如何分同一批亲本）；给出「本周优先」+备选。例：有限的黄风铃草在淡蓝、绯粉两床间的均衡分配；不要只算单床最大值而忽略另一条线。
6. 如果目标是给已实摆床改新方案：先明确「计划」还是已征得用户同意替换；不要把 plan 写进「实际花床」直到用户确认摆好/验收（见 local-web-sync）。

## 出图

### 方式 A：推荐用 layout_cards.py + JSON spec（可复用、可审）
1. 在 KB `规划/` 或临时目录写批次 spec（字段示例见 `scripts/layout_cards.py` docstring 与 `evidence/example_layout_spec.json`）：
   - `out_dir`, `date`, `poster:{file,tag,title,subtitle,footer?}`, `cards:[...]`
   - 每卡：`file`(PNG名), `tone`(gold|purple|blue|green|red), `tag`(小标签), `title`(大标题，短而准), `subtitle`, `layout`(list[str] 行), `symbols`({A:{sp,color,label},B:{...}}), `score`, `note`, `footer_date`。
   - `sp` 用 recipes species id（如 `stock`,`daisy`,`adonis`,`dahlia`,`campanula`）；`color` 必须存在于花卉索引。
   - 自交只放 `A`，不要放 B；杂交叉放 A/B。
2. 运行：
   ```powershell
   & $cfg.python "$SK\scripts\layout_cards.py" "$KB\规划\<batch-spec>.json"
   ```
   输出单卡 PNG + `00-总览-*.png`。
3. 归档到 `KB/规划/图/<批次名>/`，并写文字版 `KB/规划/<主题>.md`（目标、用花、布局串、判定、限制、旧床是否停/留）。多批升级的总览用 `card_kit.compose_poster`。
4. **标题坑**：总览函数签名是 `(paths,out_path,tag,title,subtitle)`；`tag` 小、`title` 大。早期把长句传给大标题导致右端裁切。新版 `fit_font` 会自动缩字号，但正文仍建议 `title` ≤约 16–20 中文字，把明细放 `subtitle`/`footer`。

### 方式 B：Python 里调 Kit（批量/自定义）
```python
import sys; sys.path.insert(0, r"<SKILL_HOME>\scripts")
import card_kit as ck
kit = ck.Kit()
im = kit.render_layout_card({...card spec...})
im.save("<KB>/规划/图/.../01-xxx.png")
kit.compose_poster([...], "<out.png>", "<tag>", "<短标题>", "<副标题>")
```
字段同方式 A。需要新插图/新品类时先看 `references/card-rendering.md`。

## 停止条件 / 验收

- [ ] 配方与库存版本已注明；已占用亲本没有重复计算；可用量够（或明说差多少）。
- [ ] 每块 `score_grid` 复算=所报理论次数；A/B 株数=所报用花数。
- [ ] 布局外圈至少 1 整格空；没有把空格/田埂/家具算成可用；每块给“非成功率”声明。
- [ ] PNG 已用 `read_image` 看过：标题/副标题/右侧数字/提示框/页脚不裁切、不重叠，图标颜色对应正确。
- [ ] 已标清这是「方案/建议」还是「已实摆验收」；若已实摆，同步到实际花床的数据并跑测试。
- [ ] 不直接操作游戏（无鼠标键盘权限）；需要用户去摆时给清晰步骤与要确认的结果。
