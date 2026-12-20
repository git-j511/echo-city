# 听见一座城

小时候，每天早上六点十分，头班渡船的汽笛准时叫醒我。渡口停航的前一天，我赶到江边，录下了最后一声汽笛。

[**下载可编辑的 PowerPoint**](https://github.com/git-j511/echo-city/raw/refs/heads/main/show/echo-city.pptx)　·　[**观看 62 秒短片**](https://github.com/git-j511/echo-city/raw/refs/heads/main/show/echo-city.mp4)　·　[**下载完整项目**](https://github.com/git-j511/echo-city/archive/refs/heads/main.zip)

[![日出时渡船驶过柳浦，太阳的光圈像向外扩散的声波。点击下载短片。](docs/cover.png)](https://github.com/git-j511/echo-city/raw/refs/heads/main/show/echo-city.mp4)

《听见一座城》是为虚构的城市声音地图「回响」制作的概念短片。柳浦、渡口和故事人物均为虚构。11 幅插画由 ImageGen 生成，14 段立体声音效用 Python 合成。片中能听见河水、汽笛、车铃和落在瓦檐上的雨。

## 怎么听

**用 PowerPoint 放映。** 在桌面版 PowerPoint 打开演示文稿，按 F5。前 11 页自动播放，第 12 页停在声音地图。点击三个红点可以重听录音，点击「从头播放」回到日出。演示文稿引用华文中宋（STZhongsong），缺少字体时排版可能有变化。

**用浏览器听地图。** 下载并解压项目，双击 [listen.html](listen.html)。红点和下方的地名都能播放声音，再点一次或按 Esc 停止。无需安装软件或启动服务器。请保留同目录中的 `art/` 和 `sounds/`。

**只看故事。** MP4 版为 1920 × 1080、30 帧/秒，长 61.73 秒，保留故事和立体声混音。片尾的可点击地图仅在 PPT 和离线网页中提供。

| 柳浦渡口 | 石桥 | 老街 |
| --- | --- | --- |
| [最后一班船的汽笛](sounds/dock.wav) | [邮递员的两声车铃](sounds/bridge.wav) | [瓦檐上的雨](sounds/roof.wav) |

## 改编这座城

使用 Python 3.10 或更新版本，在项目根目录运行下列命令。生成 PPT 只用 Python 标准库。

```sh
python build.py
python -m unittest -v test_deck
```

成品写入 `build/echo-city.pptx`。构建不会覆盖发布版。每一页的文字仍是 PowerPoint 文本框，放映保留 43 个原生动画效果。

1. 在 [story.json](story.json) 中修改每页的 `text`、讲稿 `note`、图片说明 `alt` 或停留秒数 `seconds`。请保留 12 页顺序、字段名和最后一页的零时长。版式固定，长句需要在 PowerPoint 里检查是否换行。
2. 可以用自己的同名横版 PNG 或 WAV 替换素材。原图为 16∶9 构图，地图页有固定点击位置。替换地图后请同步调整按钮。音频采用 44.1 kHz、16 位、双声道 PCM。
3. 再次运行 `python build.py`。若要调整母版、动画与转场，可以在 PowerPoint 中另存编辑后的文件，或修改 [template](template) 下的 Office Open XML。直接改动成品不会回写到源码。

构建脚本也可以读入独立的素材目录和故事文件。可用 `python build.py --help` 查看参数。

## 制作过程

[插画与提示词](art/prompts.md) 记录了每幅画的构图、色彩和参考关系。[音效脚本](tools/effects.py) 用固定随机种子合成河面、渡船、雨滴等声音。第五页录音中的四秒汽笛，也是翌日清晨的闹铃。

[视频与音效构建说明](docs/production.md) 包含从原生动画导出画面、按实际转场对齐音效和检查成片的步骤。[校验值](docs/SHA256SUMS) 对应本次发布的原始演示文稿和视频。

## 许可

- 代码、测试及模板技术结构采用 [MIT](LICENSE)。
- 插画、文案和音效采用 [CC BY 4.0](MEDIA-LICENSE.md)。使用时请署名 git-j511、附上原作和许可链接，并说明改动。

可直接引用的署名为「[《听见一座城》](https://github.com/git-j511/echo-city) © 2026 git-j511，依 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 许可使用」。
