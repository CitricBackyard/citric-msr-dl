# GUI

![Citric MSR DL 界面](images/gui.png)

PySide6 界面是可选层：不安装 `ui` extra 时 CLI 不受影响。

```bash
uv tool install "citric-msr-dl[ui] @ git+https://github.com/CitricBackyard/citric-msr-dl.git"
citric-msr-dl gui
```

## 功能

- 专辑列表、关键词搜索和曲目表。
- 输出目录、格式、并发数、ffmpeg 路径、覆盖 / 封面 / 歌词开关。
- 专辑整体进度和每个活跃文件的独立进度条。
- 简介放在固定高度的滚动区，长文本不会改变窗口高度。
- 跟随系统深浅色主题，切换系统主题时实时更新调色板。

## 结构

- API 请求和下载在 `QThread` 中运行，内部用 `asyncio.run` 驱动 async 客户端。
- 进度和结果通过 Qt signal 回到主线程，UI 不直接碰网络或转换逻辑。
- 下载开始前会做 ffmpeg 预检；缺少 ffmpeg 时直接报错，不会把整张专辑下完才失败。
- `ui` 模块只在 `gui` 子命令中被导入；CLI 的导入路径不依赖 PySide6。

主题实现见 `src/citric_msr_dl/ui/theme.py`：用 `QStyleHints.colorScheme()` 读取系统
当前模式，监听 `colorSchemeChanged`，并通过 Fusion 风格重新套用浅色或深色调色板。
