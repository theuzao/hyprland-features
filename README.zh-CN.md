# hyprland-features

[🇧🇷 Português (Brasil)](README.md) · [🇬🇧 English](README.en.md) · **🇨🇳 简体中文**

面向 Hyprland 的工具与配置集合。首个工具是 Mixer，这是一个基于 PipeWire 的音量面板，可分别调节应用和输出设备的音量。

[安装 Mixer](features/mixer/README.zh-CN.md#安装)

## 功能列表

| 功能 | 用途 | 集成 |
| --- | --- | --- |
| [Mixer](features/mixer/README.zh-CN.md) | 分别调节应用和输出设备的音量，显示实时电平，并提供音频增强。 | GTK 4、PipeWire、**Windows + A** |

<p align="center">
  <img src="features/mixer/screenshots/mixer.png" width="340" alt="Hyprland Mixer 界面，显示三个应用各自的音量控件和垂直电平表" />
</p>

⭐ 如果 Mixer 对你有帮助，欢迎[在 GitHub 上为项目点亮星标](https://github.com/theuzao/hyprland-features)。

## 目录结构

```text
features/
└── mixer/
    ├── app/           应用、启动脚本和桌面菜单项
    ├── hyprland/      快捷键和窗口规则
    ├── screenshots/  界面截图
    └── install.sh    当前用户的安装脚本
```
