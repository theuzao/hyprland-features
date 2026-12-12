# hyprland-features

[🇧🇷 Português (Brasil)](README.md) · [🇬🇧 English](README.en.md) · **🇨🇳 简体中文**

面向 Hyprland 的工具与配置集合。目前包含 Mixer（基于 PipeWire 的音量面板，可分别调节应用与输出设备）、Monitor（涵盖 CPU、内存、进程与清理的任务管理器）与 Wasting（按网站与应用统计的焦点时长）。

[安装 Mixer](features/mixer/README.zh-CN.md#安装) · [安装 Monitor](features/cpu-meter/README.zh-CN.md#安装) · [安装 Wasting](features/wasting/README.zh-CN.md#安装)

## 功能列表

| 功能 | 用途 | 集成 |
| --- | --- | --- |
| [Mixer](features/mixer/README.zh-CN.md) | 分别调节应用和输出设备的音量，显示实时电平，并提供音频增强。 | GTK 4、PipeWire、**Windows + A** |
| [Monitor](features/cpu-meter/README.zh-CN.md) | 每核 CPU 占用、内存、可结束任务的进程列表，以及缓存与临时文件清理。 | GTK 4、/proc、**Windows + C** |
| [Wasting](features/wasting/README.zh-CN.md) | 按网站、标签页与应用统计的焦点时长，带网站图标与短视频分类。 | GTK 4、Hyprland IPC、**Windows + T** |

<table>
  <tr><th>Mixer</th><th>Monitor</th><th>Wasting</th></tr>
  <tr>
    <td><img src="features/mixer/screenshots/mixer.png" width="260" alt="Hyprland Mixer 界面，显示三个应用各自的音量控件和垂直电平表" /></td>
    <td><img src="features/cpu-meter/screenshots/desempenho.png" width="280" alt="Hyprland 上的 Monitor：点阵式 CPU 占用、频率、温度与内存" /></td>
    <td><img src="features/wasting/screenshots/hoje.png" width="280" alt="Hyprland 上的 Wasting：当天的屏幕时间与网站列表" /></td>
  </tr>
</table>

## 目录结构

```text
features/
├── cpu-meter/
│   ├── app/           应用、启动器与菜单项
│   ├── hyprland/      快捷键与窗口规则
│   ├── screenshots/   界面截图
│   └── install.sh     为当前用户安装
├── mixer/
│   ├── app/           应用、启动器与菜单项
│   ├── hyprland/      快捷键与窗口规则
│   ├── screenshots/   界面截图
│   └── install.sh     为当前用户安装
└── wasting/
    ├── app/           采集器、应用、服务与菜单项
    ├── hyprland/      快捷键、窗口规则与采集器启动
    ├── screenshots/   界面截图
    └── install.sh     为当前用户安装
```
