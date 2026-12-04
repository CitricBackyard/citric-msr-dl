# Citric MSR Downloader

塞壬唱片（Monster Siren）音乐下载器。通过仓库链接依赖 `citric-msr`，负责下载、打标
和格式转换；SDK 只暴露公开 API，不感知这个项目的存在。

当前提供可测试的 core 与 CLI，PySide6 界面后续接在 core 之上。

## 依赖

- Python 3.12+
- `ffmpeg`（在 PATH 中，或用 `--ffmpeg` 指定）；它是外部运行时依赖，不随本项目分发
- `citric-msr`：在 `pyproject.toml` 的 `[tool.uv.sources]` 里固定到 `0.1.0` tag，
  `uv.lock` 再固定到具体提交

ffmpeg 只作为外部命令调用，项目本身是 MIT；如果要再分发，请自行确认所选 ffmpeg
构建的许可证（本机测试用的 full build 含 GPL 组件）。

项目按源码仓库使用 `uv sync` 运行；`[tool.uv.sources]` 的 git tag 只影响 uv 的解析，
不会写进 wheel 的包元数据。

## 安装

```bash
git clone https://github.com/CitricBackyard/citric-msr-downloader.git
cd citric-msr-downloader
uv sync
```

## 快速上手

```bash
# 列出全部专辑
uv run citric-msr-downloader albums

# 搜索专辑
uv run citric-msr-downloader search 孤星

# 查看专辑与曲目
uv run citric-msr-downloader album 2450

# 下载整张专辑
uv run citric-msr-downloader download album 2450

# 下载单曲
uv run citric-msr-downloader download song 461187 --out "D:/Music/MSR"

# 只打印计划，不落盘
uv run citric-msr-downloader download album 2450 --dry-run
```

`albums`、`search`、`album` 都支持 `--json`，方便脚本消费。

## 默认行为

- 输出目录默认 `~/Music/Monster Siren`，每张专辑一个子目录。
- 文件名默认 `NN 标题.扩展名`。
- 下载策略 `--format auto`：WAV 转 FLAC，MP3 原样保留；`copy` 完全不转码，
  `flac` / `mp3` 强制转成对应格式。
- 标签由 ffmpeg 直接写入，项目不依赖 GPL 的 mutagen：标题、艺人、专辑、专辑艺人、
  音轨号 / 总数、封面、歌词、来源 cid。
- 歌词额外写一份同名 `.lrc`。
- WAV 目标的 RIFF/INFO 只保留基础字段，不能嵌入封面和歌词；要完整标签请用 FLAC
  （默认 `auto` 策略就会把 WAV 转成 FLAC）。
- 音频先下载到隐藏临时文件，转码与打标完成后再原子替换目标文件。
- 单曲失败不会中断同专辑的其他曲目；CLI 最终返回非 0 表示有失败项。
- 需要转码时 CLI 会先检查 ffmpeg；缺失时立即退出，不会把整张专辑下完才报错。

常用开关：

```bash
--out PATH          输出根目录
--format auto|flac|mp3|copy
--concurrency N     同时处理的曲目数（默认 2）
--force             覆盖已存在文件
--no-cover          不嵌入封面
--no-lyrics         不嵌入歌词，也不写 .lrc
--dry-run           只解析并打印计划
--ffmpeg PATH       ffmpeg 路径
```

## SDK 边界

下载器只调用 `citric_msr` 的公开方法与公开返回字段：`get_albums`、`get_album_info`、
`get_album_detail`、`get_song`、`iter_search_albums` 等，以及 `SongDetail` / `AlbumInfo`
里的 `coverUrl`、`lyricUrl` 媒体地址。标签、转码、文件命名、下载队列和 UI 状态全部
留在本仓库，不向 SDK 回流任何下载器概念。

## 开发

```bash
uv sync
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest
```

升级 SDK 时改 `[tool.uv.sources]` 里的 tag，然后：

```bash
uv lock --upgrade-package citric-msr
```

测试会用 ffmpeg 生成几秒钟的测试音频，覆盖下载编排、WAV→FLAC / MP3 转码、
FLAC / MP3 / WAV 标签与 CLI 退出码。

真实网络测试默认跳过：

```bash
CITRIC_MSR_DOWNLOADER_LIVE=1 uv run pytest -m live --no-cov
```

## UI 计划

PySide6 界面将作为薄层接在 `download_album` / `download_song` 之上：worker 线程里跑
asyncio，通过 Qt signal 回传进度。core 不依赖 Qt，便于继续用 CLI 和测试驱动。

## License

MIT，见 [LICENSE](LICENSE)。
