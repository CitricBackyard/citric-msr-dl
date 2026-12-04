# 使用指南

`citric-msr-dl` 是 `citric-msr` 之上的下载器：SDK 只负责请求和类型，下载队列、
格式转换、标签和文件命名都在本仓库。

## 依赖

- Python 3.12+
- `ffmpeg`：在 `PATH` 中，或用 `--ffmpeg` 指定。它是外部运行时依赖，不随本项目分发。
- `citric-msr`：由 `[tool.uv.sources]` 固定到 `0.1.0` tag，`uv.lock` 再固定到具体提交。
- 可选：PySide6，通过 `ui` extra 安装，只有 GUI 需要。

## 命令

```bash
citric-msr-dl albums                 # 全部专辑
citric-msr-dl search 孤星             # 搜索专辑
citric-msr-dl album 2450             # 专辑详情与曲目
citric-msr-dl download album 2450    # 下载整张专辑
citric-msr-dl download song 461187   # 下载单曲
citric-msr-dl gui                    # 可选图形界面
```

`albums`、`search`、`album` 都支持 `--json`，适合脚本消费。下载时 CLI 会显示
tqdm 进度条；输出不是 TTY 时自动关闭。

## 输出目录

默认输出到 `~/Music/Monster Siren Records`，每张专辑一个子目录，文件名是
`NN 标题.扩展名`。`--out` 支持 `~`，会展开到当前用户目录。

音频先写入隐藏临时文件，转码和打标完成后才原子替换目标文件。单曲失败不会中断
同专辑的其他曲目，CLI 最终用非 0 退出码表示有失败项。

## 格式

`--format auto` 是默认策略：

- WAV 转 FLAC。
- MP3 保持原格式，不重新编码。
- `copy` 完全不转码，保留源扩展名。
- `flac` / `mp3` 强制转成对应格式。

需要转码时 CLI 会先检查 ffmpeg，缺失时立刻退出，不会等整张专辑下完才报错。

## 标签

标签由 ffmpeg 直接写入：标题、艺人、专辑、专辑艺人、音轨号 / 总数、封面、歌词、
来源 cid。歌词还会额外写一份同名 `.lrc`。

WAV 的 RIFF/INFO 只保留基础字段，不能嵌入封面和歌词。需要完整标签时用 FLAC，
默认的 `auto` 策略就会把 WAV 转成 FLAC。

## 常用开关

```text
--out PATH          输出根目录
--format auto|flac|mp3|copy
--concurrency N     同时处理的曲目数，默认 2
--force             覆盖已存在文件
--no-cover          不嵌入封面
--no-lyrics         不嵌入歌词，也不写 .lrc
--dry-run           只解析并打印计划
--ffmpeg PATH       ffmpeg 路径
```

## SDK 边界

下载器只调用 `citric_msr` 的公开方法和公开返回字段：`get_albums`、
`get_album_info`、`get_album_detail`、`get_song`、`iter_search_albums` 等，以及
`SongDetail` / `AlbumInfo` 里的 `coverUrl`、`lyricUrl` 媒体地址。UI 状态、下载队列、
转换和标签都在本仓库，不向 SDK 回流任何下载器概念。

## 相关文档

- [GUI](gui.md)
- [开发与测试](development.md)
