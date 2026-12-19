---
author: "ZQY-LD"
name: video-reader
description: "看任意视频的总入口（本地视频/音频文件、B站、YouTube 等 video 链接、BV 号、av 号、b23.tv 短链、opus 图文）：画面用 dsh-video-storyboard 的 video_* 工具（video_probe 先探时长/轨道，video_storyboard 出宫格分镜图+时间码清单+转写，video_zoom 局部放大，video_locate 按词找秒，video_subtitles 切硬字幕条带，video_index B站雪碧图，video_danmaku 弹幕）；要完整口播/落盘/无字幕转写走 scripts\\video.mjs（字幕轨→ASR）；B站简介与评论区走 scripts\\bili-mcp\\client.mjs。当用户给出本地视频文件或视频链接，问「这视频讲了什么」「演示了什么」「长什么样」「转成文字」「值不值得装」时加载。不用于：直播实时抓取、纯图片理解、视频剪辑生成。"
---

# 看任意视频（dsh-video-storyboard 通道 + 技能内脚本）

给出本地视频文件或视频链接后，先判「要口播还是要画面」，再选通道。**不要临时写下载/转写/抓取脚本**：视频读证据用 dsh-video-storyboard 的 `video_*` 工具（`video_probe` / `video_storyboard` / `video_zoom` / `video_locate` / `video_subtitles` / `video_index` / `video_danmaku`），口播落盘与缓存用技能内 `scripts\video.mjs`，B 站简介评论区用 `scripts\bili-mcp\client.mjs`。

**覆盖范围**：本地视频/音频文件、B 站（BV 号 / av 号 / bilibili.com / b23.tv 短链 / opus 图文）、任何 yt-dlp 支持的 http(s) 视频链接（YouTube 等）。不接直播实时抓取、纯图片理解（直接读图）、视频剪辑生成。

## 1. 先判要什么（别默认全走口播）

| 用户要的 | 走哪条 | 判据 |
|---|---|---|
| 说了什么、观点、原话、论证（带时间码） | **`video_storyboard`** `textOnly:true`（免图，时间码清单）→ 需要完整逐句/落盘用 `scripts\video.mjs` | 答案在语音里，画面只是配角 |
| 要落盘、复用缓存、强制重转、opus 图文 | **`scripts\video.mjs`** | 需要 `source` 字段、cache 文件、`--force-asr`，或是 `/opus/` 链接 |
| 界面怎么操作、演示了什么、长什么样、有没有坑 | **`video_probe` → `video_storyboard` → `video_zoom`**（宫格分镜图 + 逐格时间码清单 + 可选 OCR） | 答案在图里；口播常说「像这样」 |
| 单纯只要文字、不想花视觉 token | **`video_storyboard` `textOnly:true`** | 明确说「转成文字 / 只要口播」 |
| B 站整片地图（排名、幻灯片、教程、演进展） | **`video_index`**（B 站雪碧图，不下载不解码） | 内容主要在画面里、想先廉价扫一遍 |
| 弹幕 / 观众在说什么 | **`video_danmaku`**（B 站弹幕聚合表） | 问「弹幕怎么说」，或评估类 |
| 图文帖子、专栏 | opus 通道（`video.mjs`）或 `bilibili_article_*` | 给的是 `/opus/<id>` 或 `read/cv` 链接 |

**两边都要时**：先 `video_probe`（免费）→ `video_storyboard`（按时间窗）拿画面骨架与时间码，再用 `video_locate` 找某句、`video_zoom` 放大某格，或 `video.mjs` 取完整口播。倒着做会漏「口播念了但重点在画面」的内容。

**别只凭口播回答画面问题**：曾有人只看了 ASR 去回答「这个插件长什么样」，得到的是一串功能名，分不清它是接管侧栏还是新开窗口——这种问题直接 `video_storyboard`。

## 2. 通道

### 2.0 先设本机常量（同一个 PowerShell 会话里设一次）

```powershell
$node  = "$env:USERPROFILE\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe"
$skill = "$env:USERPROFILE\.agents\skills\video-reader"
$mcp   = "$skill\scripts\bili-mcp"
$env:BILIBILI_COOKIE_FILE = "$mcp\cookie.json"
```

`node` 已在 PATH 时可直接写 `node`。换机器改这三行，别改命令主体。

### 2.1 `video_probe`（免费，第一次接触先调）

- `input` 传视频 URL、BV 号或**本地文件路径**；`allowAnonymous:true` 可匿名探。
- 只读容器头：时长、分辨率、帧率、编码、音轨/字幕轨；对链接用 yt-dlp 查标题、可用清晰度（实测 `https://www.bilibili.com/video/BV1bNns6BEEA` 返回 598.00s / 360p–1080p / 标题）。**不花图像 token**。
- 实测 2026-12-19：yt-dlp 已就位（`C:\deepseek\tools\bin\yt-dlp.exe` 2026.11.23），B 站链接可探可下。

### 2.2 `video_storyboard`（主体：宫格分镜 + 时间码清单）

- **长视频按窗口读**：`from` + `segment`（默认 300 秒），跟着结果末尾的 `next: from=…` 走；不要一次性 `maxFrames` 全片概览（会缩小每格、剧透节奏）。
- 常用参数：`input`（本地路径 / URL / BV）、`from`、`to` 或 `segment`、`detail`（`low` 60 / `med` 120 / `high` 400 字符每格）、`strategy`（默认 `auto`，**别传 `full`**——它是最贵不是最全）、`maxFrames`、`maxSheets`、`tierMap`（「6 格 / 12 格」≈ tier 3 / 4）、`budget`、`textOnly:true`（无图，只出清单，免费）、`dryRun:true`（只出计划）、`cellRange:[a,b]`（分页读长清单）、`transcript:"auto"|"off"`、`transcriptFile`、`hotwords`、`ocr`、`cutFloor`、`scanGap`、`integral`、`integralSeconds`、`pick`、`burn`、`quality`（low/medium/high，仅链接）、`scanHeight`、`cookies`（非 B 站站点需要登录态时传 cookies.txt）、`allowAnonymous`。
- 返回结构：头部 `<storyboard … transcript="asr|asr-empty|no-key" transcript-model="host:speechToText" cuts=…>` → plan → cost（≈N vision tokens）→ 逐格 `cell k = mm:ss–mm:ss` + 台词 → 建议。
- **ASR 走宿主 SenseVoice**（`transcript-model="host:speechToText"`，2026-12-19 实测）；本机 `~/.dsh/asr.json` 不存在也没关系，不需要配 siliconflow key。`transcript="asr-empty"` 表示这段真的没语音，不是失败。
- `video_help`（`topic`：cost/strategy/tiers/cuts/text/links/order/subtitles/danmaku/index）是完整手册，参数拿不准先查它。
- 转写文本来自 ASR，专有名词可能听错；引用前对照画面文字。

### 2.3 `video_zoom` / `video_locate` / `video_subtitles` / `video_index` / `video_danmaku`

- **`video_zoom`**：只看某一段——`from`+`to` 或上次故事板的 `cellId`；`maxFrames`（默认 9，最多 48）、`integralSeconds`、`tierMap`、`detail`、`ocr`、`zoomHeight`、`burn`。细节看不清时用。
- **`video_locate`**：按词找秒——`query`（模糊）、`from`/`to`、`max`（1–20）、`transcriptFile`。复用 storyboard 已产出的转写；没有时会为该窗口跑 ASR（长视频慢）。
- **`video_subtitles`**：硬字幕条带——把烧录在画面里的字幕条按时间顺序拼成一张长图；`from`/`to`、`stepSec`（默认 3）、`maxStrips`（默认 24）、`times`、`band:[y0,y1]`（默认 0.82–0.98）。无字幕轨也无转写时的兜底。
- **`video_index`**（仅 B 站，不解码）：站点自己的雪碧图 + `第 k 个数 = 第 k 格` 表；`page`、`allParts`、`maxGapSec`。**不要给前导零去重**——前两个 0 秒是不同画面，去重会让整张图错位一格。格 480×270 或旧上传 160×90（太疏就改用 storyboard）。
- **`video_danmaku`**（仅 B 站，不解码）：弹幕合并表——`page`、`topShort`（默认 20）、`minChars`（默认 10）、`maxLong`（默认 60）、`filterAds`。**先看集中度**：top-10 覆盖 >50% 是粉丝向、重复句就是内容；低占比是评测/讲解，长单句才有信息。**它是观众的话不是正文**，不能当转写引用；有限抽样要在结论里说明。
- **`video_storyboard_settings`**：看/改插件设置（不是读视频用）。

### 2.4 `scripts\video.mjs`（任意输入的口播转写：落盘、缓存、字幕轨 → ASR）

```powershell
# 本地视频 / 音频文件
& $node "$skill\scripts\video.mjs" "C:\path\to\video.mp4"

# B站：缓存 → B站字幕(MCP) → 无字幕自动 ASR
& $node "$skill\scripts\video.mjs" BV1v5n56QECK

# 任何 yt-dlp 支持的链接：缓存 → yt-dlp 字幕轨 → 无字幕下载 360p + ASR
& $node "$skill\scripts\video.mjs" "https://www.youtube.com/watch?v=..."

# opus 图文
& $node "$skill\scripts\video.mjs" "https://www.bilibili.com/opus/1217261987358048261"
```

- 输入自动识别：本地文件 → `local`；BV 号 / B 站视频 URL / b23.tv 短链（自动展开）/ av 号（API 换 BV）→ `bili`；其他 http(s) → `url`；`/opus/<id>` → `opus`。
- 选项：`--force-asr`（跳过字幕轨直接 ASR；**仍先读缓存**，要强制重转先删对应 cache 文件）、`--force-cpu`、`--model <name>`（默认 `base`）、`--lang <code>`（默认 `zh`）、`--help`。
- 输出 JSON：`kind`（bili/local/url/opus）、`key`（BV 号 / opus id / `local-<hash>` / `url-<hash>`）、`bvid`（仅 B 站）、`input`、`source`、`seconds`（**本次耗时，不是视频时长**——判断完整性看 `lines` 与缓存 txt 最后一条时间戳）、`lines`、`cache`、`head`。`source` 取值：`cache`、`B站字幕`、`yt-dlp 字幕`、`ASR base`、`ASR base (forced)`。
- 全文落 `<数据目录>\cache\<key>.txt`，格式 `[mm:ss] 文本`。数据目录默认 `cwd\.video-reader`，可用 `VIDEO_READER_DATA` 覆盖（旧名 `BILI_READER_DATA` 仍认）；旧的 `cwd\.bili-transcript\cache\<BV>.txt` 会被自动读入并复制到新目录。**运行会写数据目录**（`cache\` 保留、`tmp\` 成功即清），不会往输入文件所在目录写中间文件。
- opus 输出 JSON：`kind / id / title / author / paragraphs / chars / pics / source / out / seconds / head`；正文落 `<数据目录>\opus\<id>.txt`，图片只统计数量不下载。
- 本地文件不做字幕探测：直接 `asr.py`（faster-whisper）。非 B 站链接先试 yt-dlp 字幕轨（`--write-subs --write-auto-subs`，语言列表可用 `VIDEO_SUB_LANGS` 改），没有字幕才下载 360p + ASR。
- `video.mjs` 的 ASR 是独立 faster-whisper 通道（`scripts\asr.py`），与 `video_*` 工具用的宿主 SenseVoice 无关；两者模型不同，转写有出入是正常的。
- ASR 全链路实测（2026-11-26，6:42 视频）：426 秒 B 站字幕 1.9 秒；`FORCE_ASR=1` 全链路 59.5 秒（360p 下载 + 抽音频 + base/CPU 转写）。CPU 兜底可用，耗时随机器/视频变。
- 依赖的 python/yt-dlp/ffmpeg 路径见 `DEPENDENCIES.md`；可用 `VIDEO_PYTHON` / `VIDEO_YTDLP` / `VIDEO_TOOLS_BIN` 覆盖。

## 3. B 站简介 + 评论区（评估类必读）

2026-11-02 用户要求：**评估类请求看 B站视频时，简介和评论区都要看**，不能只看字幕正文——只读字幕就给「值不值得装 / 有没有坑」的结论＝不完整。

标准流程（默认四个步骤都走，例外见本节末）：

1. **字幕/转写或画面**——`video_storyboard`（textOnly 或分镜）或 `video.mjs`，拿口播/证据。
2. **简介**——`bilibili_video_info` 取 `desc` 全文。UP 主常把**插件链接、仓库地址、参数、勘误、补充说明**放在这里。
3. **评论区**——`bilibili_video_comments`（一次最多 25 条，`page` 可翻）。看三类：①纠错（「视频里说的 X 我实测是 Y」）；②补充（UP 漏讲的坑）；③真实口碑（尤其负面反馈与踩坑记录）。弹幕可加看 `video_danmaku`。
4. **三者分开写**——结构化为「正文说了什么 / 简介补充了什么 / 评论区怎么说」，**不要把评论区观点混进正文当作者原话**；有明显反面意见单独标出。

```powershell
& $node "$mcp\client.mjs" bilibili_video_info '{"videoId":"BV1v5n56QECK"}'
& $node "$mcp\client.mjs" bilibili_video_comments '{"videoId":"BV1v5n56QECK","page":1}'
```

2026-11-26 实测：`client.mjs` 能拉起 22 个工具，`video_info` 返回标题/时长/简介/aid，`video_comments` 返回 9 条评论并带 `rpid`。`client.mjs` 现在默认用同目录的 `cookie.json`（`BILIBILI_COOKIE_FILE` 可覆盖）。非 B 站视频没有这一节（简介/评论区由 yt-dlp 或页面本身提供）。

**例外（只有一种）**：用户明确只要「转成文字 / 把口播给我」时，跑完第 1 步就交付；只要涉及评估、推荐、决策，或问「讲了什么 / 靠不靠谱 / 值不值得装」，第 2–4 步必做。

## 4. 行为与依赖

**视频（video_* 工具）**：`video_probe`（容器头）→ `video_storyboard`（切镜 + 宫格 + 时间码清单 + 转写；链接由 yt-dlp 下载一次并缓存）→ `video_zoom` / `video_locate`。ASR 优先走宿主 `speechToText`（DSH 自带 SenseVoice），无需 `~/.dsh/asr.json`。

**视频（video.mjs）**：缓存命中 → 直接返回；B 站否则先查字幕（`bilibili_video_subtitle`，已登录，通常 1 秒），无字幕 → yt-dlp 下 360p → `asr.py --device auto` → 写缓存。非 B 站链接先试 yt-dlp 字幕轨，无字幕 → 360p 下载 + ASR。本地文件直接 ASR。

**opus 图文**：PC UA fetch 页面 → 取 `window.__INITIAL_STATE__.detail.modules` → `MODULE_TYPE_CONTENT` 的 `paragraphs[].text.nodes[].word.words` → 写 `<数据目录>\opus\<id>.txt`。无需登录；图片只计数不下载。

**依赖**（缺了会怎样见 `DEPENDENCIES.md`）：

- `dsh-video-storyboard` 0.9.0 插件（`video_*` 9 个工具；ASR 靠 DSH 宿主 SenseVoice）；
- 技能内 `scripts\bili-mcp\`（`bilibili-mcp-server` 1.2.0 + `qrcode` node_modules、`cookie.json`、`client.mjs`、`login-flow.mjs`）——字幕/简介/评论；
- `C:\deepseek\tools\bin\yt-dlp.exe`（2026-12-19 从 venv 复制过来，在 PATH；也可用 `DSH_YTDLP_PATH` / `VIDEO_YTDLP`）；
- `~\.dsh\bili-vision-venv\Scripts\python.exe`（faster-whisper 1.2.1 + ctranslate2 + av + numpy + yt-dlp；`VIDEO_PYTHON` / `BILI_VISION_PYTHON` 可覆盖）；
- `C:\deepseek\tools\bin\ffmpeg.exe`（抽音频；`video.mjs` 把 `C:\deepseek\tools\bin` 前置到 PATH）；
- `$node`（DSH 自带 Node v24.21.0）。

**GPU 不可用是默认状态**：venv 里没有 cublas/cudnn，`asr.py` 自动回 CPU；要 GPU 就装 `nvidia-cublas-cu12 nvidia-cudnn-cu12`（约 2 GB），不装也能跑。

**ASR 脚本随技能走**：`scripts\asr.py` 先把音频解成 numpy 再喂 faster-whisper，绕开 `av.open(metadata_errors=...)` 的兼容错误。**转写成功后自动删下载的视频/音频/中间文件**，只留 `cache/`；失败时保留 `tmp\<key>.ytdlp.err` / `.subs.err` / `.asr.err` 便于排查。不要为省时间改成「只下音频」：无字幕时下载视频（画面可留作取证）。

## 5. 什么时候停

- **ASR 两次结果都一样地空/短** → 停，换 `video_storyboard` 读画面（或 `video_subtitles` 切硬字幕条带），别第三次重跑。
- **拿不到字幕且音频不可下** → 停，说明原因并给替代（读简介、评论区，或让用户提供文件）。
- **评论数远少于预期** → 拉 3–5 个相关视频聚合后还少，按现有样本下结论并注明样本量，不无限翻页。
- **平台风控（`-509` / 验证码 / 空 body）** → 停手，别继续手搓 HTTP；走现成 MCP（专栏 `bilibili_article_info`，评论 `bilibili_video_comments`）。
- **非 B 站链接 yt-dlp 报 unsupported URL / 需要登录 / 被墙** → 停，把报错原话给用户，让用户提供本地文件或带 cookie 的 cookies.txt；不反复换代理重试。

## 6. 干完怎么算对（验收）

- **字幕/转写拿到了**：有 `source`、`lines`、缓存路径，或 storyboard 的 `transcript="asr"`；用缓存 txt 最后一条 `[mm:ss]` 对比 `video_probe` / `bilibili_video_info` 的 `duration`，明显短就换对路，不反复重试。
- **简介与评论区一起看**（B 站）：发布类视频的实质内容常在简介给的仓库里；评论区的纠错与补充要写进总结。
- **错字与不可还原的词要标出来**：自动字幕/ASR 的专有名词错误不要当事实转述，拿不准的标「字幕疑似 X」。
- **画面问题有帧作证**：回答「长什么样 / 演示了什么」时，引用 storyboard 的格号/时间码（`cell k = mm:ss–mm:ss`），不靠口播猜。
- **本地文件 / 非 B 站链接**：说明处理的是哪个输入（路径 / URL）、走的哪条 source，不要把 ASR 输出当画面描述。

## 7. 排障

- **无字幕 / 转写为空**：先看 `tmp\<key>.ytdlp.err` / `.subs.err` / `.asr.err`，再判「没人声」还是「下载不全」；样本见 `evidence\asr-cases.md`。
- **storyboard 说 `transcript="no-key"`**：说明宿主没有 speechToText 且没配 asr.json（CLI 下正常）；在 DSH 会话里应显示 `transcript-model="host:speechToText"`，若仍 no-key 查 `speech-to-text` 插件是否启用。
- **storyboard 说 `transcript="asr-empty"`**：这段确实无人声，不是失败；读图或看 `video_subtitles`。
- **yt-dlp 找不到**：确认 `C:\deepseek\tools\bin\yt-dlp.exe` 在 PATH（`doctor` 第 2 项应 ✅），或设 `DSH_YTDLP_PATH` / `VIDEO_YTDLP`。
- **缓存 txt 只有标题行**：先 `video_probe` 查真实时长；缓存 txt 只有标题行＝下载不全或音频为空，删缓存 + `--force-asr` 只重试一次，仍空就换 `video_storyboard`。
- **GPU 崩（`0xC0000409`、无 traceback）**：`--force-cpu` 重跑。
- **`-101` / WBI 报错**：cookie 过期，`client.mjs bilibili_refresh_cookie` 或重新扫码（`scripts\bili-mcp\login-flow.mjs`）；确认 `BILIBILI_COOKIE_FILE` 指对（默认同目录 cookie.json）。
- **MCP 工具数会变**（2026-11-26 实测 22，历史上出现过 31）：写代码前先 `client.mjs list`；`bilibili_video_info` 的参数是 `videoId`，不是 `bvid`。
- **opus 抓不到**：报「页面没有 `__INITIAL_STATE__`（可能被风控/改版）」时，改用 `bilibili_article_info`（cvid 传**数字**）或让用户打开页面；专栏标题可能挂羊头，以正文为准。
- **`video_storyboard` 参数没把握**：先 `video_help`（主题 cost/strategy/text/order/subtitles/danmaku…），或 `dryRun:true` 看计划不花钱。

## 8. 附录：路径约定（跨机器可用）

| 符号 | 含义 | 作者机器实例 | 通用写法 |
|---|---|---|---|
| `DSH_HOME` | DSH 数据根 | `C:\Users\ZQY\.dsh` | `%USERPROFILE%\.dsh`（或 `DSH_HOME`） |
| `SKILLS_DIR` | 用户技能目录 | `C:\Users\ZQY\.agents\skills` | `%USERPROFILE%\.agents\skills` |
| `NODE_BIN` | Node 可执行 | `DSH_HOME\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe` | DSH 自带运行时，或 PATH 里的 `node` |
| `BILI_MCP_DIR` | bili-mcp 目录 | `SKILLS_DIR\video-reader\scripts\bili-mcp` | 技能内自带；用环境变量 `BILI_MCP_DIR` 可覆盖 |
| `VIDEO_PYTHON` | ASR venv 的 python | `DSH_HOME\bili-vision-venv\Scripts\python.exe` | 任选，用环境变量覆盖（旧名 `BILI_VISION_PYTHON`） |
| `TOOLS_DIR` | 自建工具目录 | `C:\deepseek\tools` | 任选；ffmpeg、yt-dlp 在 `TOOLS_DIR\bin`（`VIDEO_TOOLS_BIN` 覆盖） |

换机器三步：①确认 `DSH_HOME`、`SKILLS_DIR`、`NODE_BIN`；②设 `VIDEO_PYTHON`（bili-vision-venv 在新机器的位置）；③ffmpeg / yt-dlp 不在 `C:\deepseek\tools\bin` 时设 `VIDEO_TOOLS_BIN` 或 `VIDEO_YTDLP`。其余判据（命令、字段、报错串）与路径无关。
