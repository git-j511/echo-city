# 从音效到短片

[返回项目首页](../README.md)

以下命令在项目根目录运行。构建演示文稿只需 Python 3.10+，音效生成、视频导出各有额外依赖。已经发布的 WAV 文件可以直接使用。

## 合成 14 段音效

```sh
python -m pip install numpy
python tools/effects.py
python build.py --sounds build/sounds
```

合成器将 WAV 写入 `build/sounds/`。其中 11 段对应故事中的 11 个场景。另 3 段由地图上的红点触发。

- `dock.wav` 取自录音场景中的 4 秒汽笛，首尾淡入淡出。起床场景重复使用同一次汽笛。
- `bridge.wav` 是带棘轮声、两下铃声和空间反射的自行车经过声。
- `roof.wav` 叠加了连续雨幕与单独打在瓦上的水滴。

合成器使用固定种子。不同数值库和硬件可能造成很小的采样差异。改动停留时间后，构建脚本不会自动拉伸已有音效。第 5 页需留够至少 4.84 秒，才能截出完整的录音。若要更改叙事节奏，请一同检查计时器动画、音效触发和场景时长。

## 导出视频

在 Windows 安装带视频导出功能的桌面版 PowerPoint 和支持 H.264、AAC 的 FFmpeg。确保 FFmpeg 在 PATH 中，或者通过 `--ffmpeg` 参数提供可执行文件路径。安装演示文稿所用字体后运行以下命令。

```sh
python -m pip install numpy pywin32
python build.py
python tools/video.py
```

该脚本让 PowerPoint 打开临时副本，在副本中隐藏第 12 页的互动地图，以 1080p 和每秒 30 帧导出前 11 页。脚本在画面变化最密集的位置估算各次转场，随后将音效对齐到画面并混入河水环境声。输出为 `build/echo-city.mp4`，时间点保存在 `build/echo-city.json`。

如果已经拥有用 PowerPoint 导出的前 11 页画面，也可以在装有 Python、NumPy 和 FFmpeg 的其他系统上单独混音。输入视频中的音轨会被替换。请使用与分镜时长一致的素材。

```sh
python tools/video.py --input picture.mp4 --sounds sounds -o build/remix.mp4
```

如果改用重新合成的音效，请把 `--sounds` 指向 `build/sounds`。转场检测针对本片的动画和切换节奏编写。改变画面或动画后，请复听汽笛、录音按钮和闹钟的衔接。

## 测试和校验

```sh
python -m unittest -v test_deck
```

测试从源码重新打包演示文稿，并检查内部文件引用、12 页讲稿和说明、图片、自动换页、43 个动画效果、地图声音及返回片头的按钮。测试还覆盖标题中的特殊字符和错误的地图时长。

[SHA256SUMS](SHA256SUMS) 记录项目首页所链接的发布文件。Linux 下可以从项目根目录运行 `sha256sum -c docs/SHA256SUMS`。在 PowerShell 中可用 `Get-FileHash show/* -Algorithm SHA256` 比对。不同压缩库或 PowerPoint 渲染版本可能改变二进制结果。

发布时用 Python 3.14 在 Windows 上复验，标准库构建的 PPTX 与发布版逐字节一致。视频复验得到相同的 1,852 帧长度和 AAC 音轨，重新编码的画面文件哈希可能不同。
