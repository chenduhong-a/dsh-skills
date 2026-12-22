# 小技能：同步本地网页数据 → 构建 → 测试 → 交付

**何时用**：库存/图鉴/花床/收获有变更，用户说「更新网页」「同步数据」「单文件更新了吗」「本地版/离线版」「完整花田不对」「打包发给朋友」。产出：新的 `app/js/data.js`、通用离线单文件、本地花材单文件（如存在）、分享包、测试回执。

## 项目地图（`config.json` 的 `app_dir`）

```text
APP/
├─ app/                         通用 PWA 源（无真实花材）
│  ├─ index.html styles.css manifest.webmanifest sw.js icon-192/512.png
│  ├─ js/data.js                由 tools/build_data.py 从 KB 自动生成（不要手改）
│  ├─ js/planner.js             JS 版 8 邻域模型（UMD；与 planner.py 同算法/向量对拍）
│  └─ js/app.js                 视图、状态、保存、迁移（唯一手改前端逻辑）
├─ local/local-assets.js        93 个花色图标的 webp data URI（只本机个人学习版用）
├─ tools/build_data.py          KB → data.js（库存、图鉴初始、实际花床、收获、seedId）
├─ tools/build_singlefile.py    app → 星布谷地花田工具-离线版.html（通用色块）
├─ tools/build_local_assets.py  KB 图鉴 → local/local-assets.js
├─ tools/build_local_singlefile.py → 星布谷地花田手册-本地版.html（真实花材，本机）
├─ tools/serve.py / 启动本地网页版.bat（PWA 本地 HTTPS? 实为 localhost 8765 静态服务）
├─ tests/vectors.json test_planner.js test_pwa.js ui_smoke.js
├─ tests/screenshots/           通用 + local-* 截图
├─ 使用说明.md                  面向用户的操作说明
└─ 星布谷地花田工具-分享包.zip  通用分享包（不含 local/* 与本地版 HTML）
```

核心浏览器数据：`localStorage` 键 `xbgd-huatian-tool-v1`；结构 `{version:1, inventory:{species:color:N}, unlocks:{species:color:true}, beds:[...], harvests:[...], meta:{seedId,...}}`；「数据备份」页可导出/导入 JSON。**不要用自动化去改用户的真实浏览器 localStorage**；要更新的是种子与迁移代码，在用户下次打开时自动跑。

## 同步流程（顺序不可省）

### 1. 更新花田源数据 `tools/build_data.py`
- `inv = json.load(... 最新 我的花种-YYYY-MM-DD.json)`；注释也写对 revision。
- `unlock_map` 同步最新已知图鉴；`unlocks` 会校验颜色存在；新解锁才添。不确定的不加。
- `beds = [...]`：只录**已实摆/已验收**的花床（或明确标 `status`: `active` 在跑 / `paused` 可停 / `done` 已收陈列）。每块 `bed(...)` 的 `a/b` 是 `(species,color)`，`aCount/bCount` 必须等于 layout 中 A/B 数；`score` 必须等于 planner 对该 layout 的评分；每块加进 `build_data.py` 时脚本会逐一断言并打印 `OK ...`。不要把规划床直接加入；计划不是实摆（2026-12-22 蓝补02/03 被用户纠正不存在，已移除；`KNOWN_SEED_BED_IDS` 保留旧 id 以便清理）。实际布局/床数若不清楚，先保留已知/待用户确认，而非编造。
- `harvests`：加当天**已确认**的收获。用统一 `note` 标记同一天批次（例：`今日杂交收获 · 绿框逐格计数`），每条 `{date,species,color,count,note}`；注意 build_data.py 的 `add_h` 产出 id `h-N`。
- `seed_state.meta.seedId` 改成新的唯一稳定字符串（此例 `garden-2026-12-22-full-v3`），并更新 `source/generatedAt/disclaimer`。每次影响默认数据的变化都要换 seedId，否则老缓存不会迁移。
- 花床、库存、图鉴字段都必须来自 KB 或用户确认；运行后会打印总花床/花株/判定数供对账。

### 2. 编写一次性幂等迁移（`app/js/app.js`）
什么时候需要改 app.js：当已经发过一个 seedId 的网页，用户浏览器可能存了老种子/老库存，而新的种子包含新的库存/花床/收获/图鉴。只改 data.js 不改迁移 → 老用户界面还是旧数据；粗暴重置 localStorage → 丢失用户自建房/改库存/图鉴勾选，禁止。

- 先读 `app.js` 顶部 `normalizeState`、`KNOWN_SEED_BED_IDS`、`TODAY_HARVEST_NOTE`、`rawStored`/`migratedSeed` 块（当前约在 48–86 行）。
- 迁移总体：仅当 `rawStored && state.meta.seedId !== DATA.seedState.meta.seedId` 时执行一次。
  1. 花床：`customBeds = state.beds.filter(b => KNOWN_SEED_BED_IDS.indexOf(b.id) === -1)`；`state.beds = clone(DATA.seedState.beds).concat(customBeds)`。保留用户自己新建床；替换所有内置床。**每次新增内置床 id 要加入 `KNOWN_SEED_BED_IDS`；历史内置 id 不要删**（否则旧失效内置床会被当自建保留）。
  2. 库存/收获增量：只在「旧状态还没有这次新收获」时把 `DATA.seedState.harvests` 的新批次加进 `state.inventory` 与 `state.harvests`。当前 v3 用 `hasTodayHarvest = state.harvests.some(h => h.date==="2026-12-22" && h.note===TODAY_HARVEST_NOTE)` 作防重复门，并把批次加在旧 harvests 前。若用户之前手动录过同 note 记录，要避免重复加；新一天把 `TODAY_HARVEST_NOTE` 改成当天唯一标记并沿用/升级这段逻辑（或维护已应用迁移 id 列表）。**新增普通库存改动**也需同样的只加一次保护。
  3. 图鉴：保留用户手动点亮结果（`state.unlocks` 不清空）；如果新种子带来全新初始解锁，要决定是否只补未设置的项/或按批次一次性补——写清并测。
  4. 最后 `state.meta.seedId = DATA.seedState.meta.seedId`，`migratedFrom` 保留旧值；`migratedSeed=true; writeStore()`。因为 seedId 已更新，重复刷新不再迁移。
- 同步更新测试期望（`tests/ui_smoke.js` 里的初始库存总数、改库存后总数、收获记录数量、种子 id 等；`tests/test_planner.js` 一般不受数据影响，但若算法改了要重跑）。
- 若改动 `planner.js`：必须同时改 `planner.py` 保持同一模型，并生成/更新 `tests/vectors.json` 33+组对拍，`test_planner.js` 通过。

### 3. 运行同步总闸
```powershell
$SK = "C:\Users\ZQY\.agents\skills\xbgd-flower-garden"
$cfg = Get-Content "$SK\scripts\config.json" -Raw -Encoding UTF8 | ConvertFrom-Json
& $cfg.python "$SK\scripts\sync_web.py"
```
它实际按序执行：
1. preflight：找最新 `我的花种-YYYY-MM-DD.json`，若 `build_data.py` 没引用它 → 直接失败（提示先改 builder/迁移；不要 `--allow-stale-builder` 绕过）。
2. 构建：`build_data.py` → `build_singlefile.py`；若存在 `local/local-assets.js` 还跑 `build_local_assets.py` → `build_local_singlefile.py`。
3. 测试：`test_planner.js`（Python/JS 模型对拍）、通用 `ui_smoke.js`（首页/算摆法/床/库存/图鉴/备份 + 移动布局，截 1365/390 宽 PNG）、`test_pwa.js`（起 localhost:8765、Chrome headless、Service Worker、断网刷新仍可用）、本地版 `ui_smoke.js`（环境变量 `XBGD_HTML=本地版.html`、`XBGD_SHOT_PREFIX=local-`）。
4. 打印通过/失败；任何非 0 退出立刻停并修，不跳过测试交付。若只想快速只构建：`--skip-tests`，但最终交付前要全跑。

注意：`test_pwa.js` 内硬编码本机 Python/Chrome 路径（若换机需相应改测试或配置）；端口 8765/9344 不可被占用；旧 server/chrome 残留会让测试挂——先确认无旧进程（必要时 taskkill 自己的 chrome headless 进程；不要杀用户 Chrome UI）。ui_smoke 会本地起停服务；不修改你的真实浏览器 profile（使用临时 profile）。

### 4. 截图与成品验收
- 用 `read_image` 抽查最新 `tests/screenshots/01-home-desktop.png`, `02-calc-result-desktop.png`, `03-beds-desktop.png`, `04-inventory-desktop.png`, `05-gallery-desktop.png`, `08-home-mobile.png`, `10-calc-result-mobile.png`, `11-inventory-mobile.png`, 以及 `local-01b-field-desktop.png`（真实花材完整花田）、`local-08b-field-mobile.png` 等。看数字：库存总数、花床数、图鉴数、收获数、总花株是否与 KB/latest 一致；布局图标是否对应。
- 本地版：真实花材来自 `图鉴/images`，只供本机个人学习；`build_local_singlefile.py` 将 `local-assets.js` 内嵌进本地版。通用单文件必须保持色块退回、体积小、可发朋友。不要把本地版或 `local/` 加进分享 zip。
- 重新打分享包：
  ```powershell
  & $cfg.python "$SK\scripts\pack_share.py"
  ```
  校验 zip 中无 `local/`、无本地版 HTML；把 zip 路径给用户。

## 常见故障 → 修法
| 症状 | 原因 | 修法 |
|---|---|---|
| 页面显示旧库存/旧床 | 只 build 源没换 seedId 或没迁移 | 换新 seedId、写幂等迁移、测试旧缓存迁移 |
| 新打开页面缺了用户自建床 | 迁移只取 seedState.beds / KNOWN_SEED_BED_IDS 缺旧 id | 保留所有非内置床；把过去作为种子出现过的 id 都加进 KNOWN 列表 |
| 用户库存每次刷新都涨 | 迁移防重复检查失效/seedId 没写回 | 写回新 seedId；用唯一 note 或迁移标记防重复；测两次启动/重复刷新 |
| 库存涨了两次 | 用户此前已手录过同批收获，迁移又加一次 | 让迁移检查同批次标记；必要时与用户确认后手工修；测试覆盖该场景 |
| `完整花田` 多出没摆过的床 | 把规划/旧床当实摆 | 移除未实摆床，保留历史 id 在 KNOWN；同步更新测试与实际总数 |
| 分享包太大或含真实素材 | 打包把 local/本地版带进去 | 用 `pack_share.py` 白名单只打通用 app/tools/单文件/说明 |
| 测试报 Chrome/devtools 超时/端口占用 | 旧 headless 或 server 残留/端口冲突 | 结束自己启动的旧 Chrome headless / python http.server；确认端口 8765/9344 空闲后重跑 |
| 单文件打开数据是旧版 | Chrome/PWA 缓存或打开的是旧路径 | 确认交付的是新构建的 `星布谷地花田工具-离线版.html` 或本地版；刷新 PWA（Service Worker 更新）后再验 |

## 停止条件 / 验收
- 不把「构建脚本 exit 0」等同测试通过；逐个列出 planner / UI / PWA / local 的实际结果（哪些跑、哪些没跑）。
- 初始总数 = sum(seed inventory keys) = KB 最新库存 plants total；花床数的实际/占比与 KB 状态一致；海报/网页显示与源数据一致。
- 已确认通用/本地两版差异；本地素材没进分享包；所有截图已查看无回归（标题不裁切、布局正常、移动端无横向溢出）。
