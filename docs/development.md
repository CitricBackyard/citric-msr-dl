# 开发与测试

## 环境

```bash
uv sync
```

`uv sync` 会安装开发依赖，包括 PySide6。只运行 CLI 时可以跳过 `ui` extra，
运行时不会导入 Qt。需要显式只安装运行依赖时用 `uv sync --no-dev`。

## 质量门

```bash
uv run ruff check .
uv run ruff format --check .
uv run ty check
uv run pytest
```

测试会用 ffmpeg 生成短测试音频，覆盖下载编排、WAV → FLAC / MP3 转码、
FLAC / MP3 / WAV 标签、CLI 退出码和可选的 UI 冒烟测试。

可选 Qt 层不纳入核心覆盖率闸门；相关测试见 `tests/test_ui.py`。

## 真实网络测试

默认跳过。需要真实请求时：

```bash
CITRIC_MSR_DL_LIVE=1 uv run pytest -m live --no-cov
```

## SDK 版本

`pyproject.toml` 的 `[tool.uv.sources]` 把 `citric-msr` 固定到 `0.1.0` tag，
`uv.lock` 再固定到具体提交。升级时改 tag 后运行：

```bash
uv lock --upgrade-package citric-msr
```

## 包名

- distribution / CLI：`citric-msr-dl`
- Python 包：`citric_msr_dl`
- 入口：`citric-msr-dl = "citric_msr_dl.cli:main"`
