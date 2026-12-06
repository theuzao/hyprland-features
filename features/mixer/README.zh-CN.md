# Mixer

[功能集合](../../README.zh-CN.md) · [Português (Brasil)](README.md) · [English](README.en.md) · **简体中文**

适用于 Hyprland 的音量混音器，使用 GTK 4 界面，提供 **0–200%** 音量调节和实时峰值电平表。按 **Windows + A** 打开面板。

<table>
  <tr><th>Mixer 面板</th><th>选择输出设备</th></tr>
  <tr>
    <td><img src="screenshots/mixer.png" width="330" alt="Mixer 的输出音量与 Brave、Discord、Spotify 的独立控件" /></td>
    <td><img src="screenshots/outputs.png" width="300" alt="输出设备菜单，当前选择扬声器，也可选择 USB 耳机" /></td>
  </tr>
</table>

截图来自实际运行的应用，使用演示数据。

## 控件

| 控件 | 用途 |
| --- | --- |
| 水平滑块 | 调节所选输出设备的音量。重置按钮将音量恢复到 100%。 |
| 应用的垂直滑块 | 统一调节归入同一应用的播放流。 |
| 应用音量百分比 | 点击后恢复到 100%。 |
| 扬声器图标 | 对对应的输出设备或应用进行静音或取消静音。 |
| 显示器图标 | 打开输出设备列表。选择设备后，点击 **Tornar padrão** 可将其设为系统默认输出。 |
| 星形图标 | 开启或关闭所选输出设备的音频增强。 |

当 Spotify 直接使用 PipeWire 并提供 MPRIS 音量控制时，Mixer 会调节 Spotify 内部音量，使其在切换曲目后保持不变。此模式下 Spotify 的音量上限为 100%。

## 安装

参考测试环境为 Hyprland 0.56、GTK 4.22、libadwaita 1.9 和 PipeWire 1.6。Mixer 使用 Python 3、PyGObject、Pycairo、GioUnix、`gtk-launch`、`pactl`、`pacat`、`pw-cli` 和 `pw-dump`，并要求 `pipewire-pulse` 正在运行。

在克隆后的仓库根目录运行安装脚本。

```sh
./features/mixer/install.sh
```

将以下配置加入 `hyprland.conf`，即可启用快捷键和浮动窗口规则。若已为 Mixer 配置了 **Windows + A**，请只保留一条绑定。

```ini
source = ~/.config/hypr/hyprland-features/mixer.conf
```

也可通过应用菜单打开 **Mixer**，或运行 `~/.local/bin/controle-de-volume`。安装脚本会使用已设置的 `XDG_CONFIG_HOME` 和 `XDG_DATA_HOME`。

## 架构

| 组件 | 实现 |
| --- | --- |
| [GTK 界面](app/controle_de_volume.py) | 通过 `pactl` 的 JSON 输出读取播放流和输出设备。按应用标识分组，在工作线程中依次执行音量和静音操作。 |
| [电平表](app/audio_meter.py) | 使用 `pacat --monitor-stream` 从输出设备的监听源读取播放流。计算各流的峰值，并显示每个应用的最高峰值。 |
| [图标](app/desktop_integration.py) | 根据音频元数据和已安装的 `.desktop` 项查找图标，必要时使用通用图标。 |
| [音频增强](app/audio_enhancement.py) | 通过 `pw-cli` 在输出节点加载滤镜，提供轻度均衡、增益余量和峰值限制。可用性取决于输出设备。 |
| [Hyprland 集成](hyprland/mixer.conf) | 通过桌面菜单项 ID 启动应用，并按窗口类应用规则。 |

调节音量时会保留声道平衡。电平表遵循 GTK 的动画偏好，面板也会显示键盘导航的焦点指示。
