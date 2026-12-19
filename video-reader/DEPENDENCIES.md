# 依赖清单（video-reader）

2026-12-19 由 `bili-transcript` 重写并改名。原 `C:\deepseek\tools\bili-mcp` 已整块搬进 `scripts\bili-mcp\` 并删除旧目录；大二进制与 ASR venv 留在本机工具目录。

## 脚本（都在本技能 `scripts\` 下，自包含）

| 文件 | 作用 |
|---|---|
| `scripts\video.mjs` | 任意输入的口播转写：本地文件 / BV / av / 视频URL / b23.tv / opus；缓存 → B站字幕(MCP) / yt-dlp 字幕轨 → 无字幕下载 360p + asr.py → 写 `<数据目录>\cache\<key>.txt` |
| `scripts\asr.py` | faster-whisper 转写；先把音频解成 numpy 再喂模型（绕开 `av.open(metadata_errors=...)` 兼容错误）；GPU 库缺失自动回 CPU |
| `scripts\bili-mcp\client.mjs` | 调 bilibili-mcp-server 任意工具：`node client.mjs <tool> '<json>'`；`list` 列工具；默认用同目录 `cookie.json` |
| `scripts\bili-mcp\login-flow.mjs` | 扫码登录：生成 `cwd\bili-login-qr.png` 并轮询；需要 `qrcode`（在 bili-mcp\node_modules 里） |
| `scripts\bili-mcp\node_modules\` | bilibili-mcp-server 1.2.0 + qrcode（pnpm 布局；2026-12-19 搬入时 315 个 junction 已重指向新路径）。**本地必需，不入 git**；换机器在 `scripts\bili-mcp\` 里 `pnpm install`（package.json + pnpm-lock.yaml 已入库）还原 |
| `scripts\bili-mcp\cookie.json` | B 站登录态（快照，勿外传） |

`args.json`（旧测试遗留）未随迁，已删。备份目录 `C:\deepseek\插件\backups\skills-20261118\bili-transcript` 是旧快照，别改错。

## 外部依赖（不在技能目录）

| 依赖 | 路径 | 缺了会怎样 |
|---|---|---|
| dsh-video-storyboard 插件 | 0.9.0（npm，2026-12-19 装）；9 个 `video_*` 工具 | 视频主通道不可用（口播可退 `video.mjs`） |
| DSH 宿主 speechToText | 内核自带 `speech-to-text-sensevoice`（已在跑） | storyboard 的 ASR 不可用（transcript 显示 `no-key`） |
| bili-vision venv | `~\.dsh\bili-vision-venv\Scripts\python.exe`（faster-whisper 1.2.1 / ctranslate2 / av / numpy / yt-dlp） | 无字幕时无法 ASR / 本地文件无法转写 |
| ffmpeg | `C:\deepseek\tools\bin\ffmpeg.exe`（9.0.2；同目录还有 ffprobe / ffplay） | 无法抽音频 / storyboard 抽帧 |
| yt-dlp | `C:\deepseek\tools\bin\yt-dlp.exe`（2026.11.23；在 PATH） | 无法下载链接（storyboard 链接与 `video.mjs` 都要它） |
| Node | `C:\Users\ZQY\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe`（v24.21.0） | 脚本无法运行；不在 PATH 时用全路径 |

## 环境变量

| 变量 | 作用 |
|---|---|
| `VIDEO_READER_DATA` | 覆盖数据目录（默认 `cwd\.video-reader`；旧名 `BILI_READER_DATA` 仍认） |
| `VIDEO_PYTHON`（旧名 `BILI_VISION_PYTHON`） | 覆盖 ASR 用的 python |
| `VIDEO_TOOLS_BIN` / `DSH_TOOLS_BIN` | 覆盖放 ffmpeg/yt-dlp 的 bin 目录（默认 `C:\deepseek\tools\bin`） |
| `VIDEO_YTDLP` / `DSH_YTDLP_PATH` | 覆盖 yt-dlp 可执行路径 |
| `VIDEO_SUB_LANGS` | yt-dlp 字幕轨语言列表（默认 `zh-Hans,zh-Hant,zh,zh-CN,zh-TW,en,en-US,en-GB`） |
| `BILI_MCP_DIR` | 覆盖 bili-mcp 目录（默认技能内 `scripts\bili-mcp`） |
| `BILIBILI_COOKIE_FILE` | 覆盖 cookie 路径（`client.mjs` 默认同目录 cookie.json） |
| `FORCE_ASR` / `--force-asr` | 跳过字幕直接 ASR（仍先读缓存） |
| `FORCE_CPU` / `--force-cpu` | 强制 CPU；默认 auto，GPU 不可用自动回退 |

## 数据目录

- 缓存：`<数据目录>\cache\<key>.txt`（B 站 key = BV 号；本地文件 `local-<sha1前12>`；其他 URL `url-<sha1前12>`）
- opus：`<数据目录>\opus\<id>.txt`
- 临时：`<数据目录>\tmp\`（成功即清；失败留 `*.ytdlp.err` / `*.subs.err` / `*.asr.err`）
- 旧 `cwd\.bili-transcript\cache\<BV>.txt` 会被自动读入并复制到新的 `<数据目录>\cache\`
