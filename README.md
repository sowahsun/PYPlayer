# PYPlayer

Windows 本地播放器壳：读取 FongMi/TVBox 风格的 PY 站源脚本（本地文件、本地目录、远程单个 PY、远程 JSON 接口），站源负责找片，VLC 负责解码播放。也可直接拖入本地 MP4/MKV 等媒体文件播放。

本仓库不包含任何站源、接口地址或影视内容。接口与站源由使用者自行填入。

## 功能

- 本地 PY 文件 / 源目录下拉切换，记住最后使用的站源
- 远程 JSON 接口（只列 type=3 的 PY 站源）与远程单个 PY 链接
- 历史记录：本地目录与远程接口统一管理，远程可填别名
- 分类、详情、海报、线路、选集；整表选集移入 VLC 播放列表，从点选集起播
- 单源搜索；本地目录多源并行搜索；远程接口下多源自动兜底当前站源
- 本地媒体文件拖拽播放（MP4/MKV/AVI/MOV/WEBM/TS/FLV/WMV/MP3/FLAC 等）
- UA 全自动：接口与 PY 分开默认 UA，403 时轮询兜底

## 运行（源码）

需要 Python 3.10+ 与 VLC（或 mpv/PotPlayer）。

```
pip install -r requirements.txt
python main.py
```

## 打包 exe

Windows 上运行 `build_exe.bat`：它会把 `C:\Program Files\VideoLAN\VLC` 复制到本地 `vlc\` 并用 PyInstaller 打成单个 `dist\PYPlayer.exe`。

VLC 为 VideoLAN 的开源项目（GPL）。分发打包了 VLC 的 exe 时请保留其版权与许可证文件。

## 说明

- `config.json`、远程 PY 缓存、播放列表等运行时文件生成在 exe 同目录，已列入 .gitignore，不要提交。
- 播放地址直连 VLC；证书不规范的站点会由 VLC 弹窗提示，可选择永久接受。
