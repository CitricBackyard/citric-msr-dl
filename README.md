# Citric MSR DL

An async CLI and optional PySide6 GUI for downloading, tagging, and converting
music from Monster Siren Records (MSR). It is a thin tool on top of the public
`citric-msr` SDK; the SDK has no dependency on this repository.

- WAV to FLAC by default, with MP3 passed through unchanged
- ffmpeg writes tags, cover art, and lyrics
- Per-track progress and bounded concurrency
- Optional GUI, installable without affecting the CLI

## Install

```bash
uv tool install "citric-msr-dl @ git+https://github.com/CitricBackyard/citric-msr-dl.git"
```

With the optional GUI:

```bash
uv tool install "citric-msr-dl[ui] @ git+https://github.com/CitricBackyard/citric-msr-dl.git"
citric-msr-dl gui
```

Python 3.12+ is required. `ffmpeg` must be on `PATH`, or passed with `--ffmpeg`.
The CLI does not require PySide6.

## Quick start

```bash
# List albums
citric-msr-dl albums

# Show one album and its tracks
citric-msr-dl album 2450

# Download a whole album
citric-msr-dl download album 2450

# Download one song
citric-msr-dl download song 461187 --out "~/Music/MSR"

# Print the plan without writing files
citric-msr-dl download album 2450 --dry-run
```

The `albums`, `search`, and `album` commands support `--json`.

## Documentation

- [Usage guide](docs/guide.md): output layout, formats, tags, options, and SDK boundary
- [GUI](docs/gui.md): screenshot, features, and system theme
- [Development](docs/development.md): setup, tests, live tests, and SDK updates

## License

MIT, see [LICENSE](LICENSE).

The music, artwork, text, and other content served by Monster Siren Records
belong to Shanghai Hypergryph Network Technology Co., Ltd. and/or their
respective rights holders. This project is an unofficial client and does not
redistribute that content.
