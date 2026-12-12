# Monitor

[功能合集](../../README.zh-CN.md) · [🇧🇷 Português (Brasil)](README.md) · [🇬🇧 English](README.en.md) · **🇨🇳 简体中文**

面向 Hyprland 的任务管理器，采用 GTK 4 界面：每个核心的 CPU 占用、内存、可结束任务的进程列表，以及内存缓存与临时文件的清理。按 **Windows + C** 打开。

大号数字、图表与进度条均以点阵绘制，整体为黑白配色，红色只用于需要注意的地方：活动指示点、占用超过 85% 的核心，以及强制结束。

<table>
  <tr><th>性能</th><th>进程</th><th>清理</th></tr>
  <tr>
    <td><img src="screenshots/desempenho.png" width="280" alt="性能页面：点阵式 CPU 占用、频率、温度与内存" /></td>
    <td><img src="screenshots/processos.png" width="280" alt="按程序分组的进程列表，并标出 CPU 与内存占用最高的项" /></td>
    <td><img src="screenshots/limpeza.png" width="280" alt="清理页面：内存缓存与系统日志，并显示已选总量" /></td>
  </tr>
</table>

## 页面

| 页面 | 内容 |
| --- | --- |
| **Desempenho**（性能） | 120 个采样点的 CPU 总占用曲线、平均频率、温度、进程与线程数量、开机时长、L1/L2/L3 缓存，并可在 **Núcleos** 中查看每个逻辑核心。下方显示已用内存、缓存与交换空间。 |
| **Processos**（进程） | 按 CPU、内存或名称排序，并可按名称或 PID 过滤。**Finalizar tarefa** 发送 `SIGTERM`，**Forçar** 发送 `SIGKILL`，两者都会要求确认。 |
| **Limpeza**（清理） | 扫描可释放的内容，仅删除勾选的项目，始终需要确认，并在结束时显示释放的字节总量。 |

## 清理

| 项目 | 作用 | 需要密码 |
| --- | --- | --- |
| Lixeira | 清空 `~/.local/share/Trash`。 | 否 |
| Miniaturas | 删除 `~/.cache/thumbnails` 中的缩略图缓存。 | 否 |
| Cache sem uso | 删除 `~/.cache` 中超过 7 天未使用的项目。 | 否 |
| Arquivos temporários | 删除 `/tmp` 与 `/var/tmp` 中属于你且超过 3 天未使用的项目。 | 否 |
| Cache de memória RAM | 执行 `sync` 与 `drop_caches`，释放内核缓存页。 | 是 |
| Pacotes baixados | `paccache -rk2`，每个软件包保留最新的两个版本。 | 是 |
| Registros do sistema | `journalctl --vacuum-time=7d`。 | 是 |

需要密码的项目默认不勾选，并通过 `pkexec` 执行。文件删除仅限于 `$HOME`、`/tmp` 与 `/var/tmp`，且只针对属于当前用户的项目。

## 安装

参考环境：Hyprland 0.56、GTK 4.22 与 libadwaita 1.9。应用使用 Python 3、PyGObject、Pycairo 与 `gtk-launch`。`pkexec`、`paccache` 与 `journalctl` 为可选项：系统提供时对应的清理项才会出现。

在克隆目录根部运行安装脚本。

```sh
./features/cpu-meter/install.sh
```

在 `hyprland.conf` 中加入下面这行，以启用快捷键与浮动窗口规则。

```ini
source = ~/.config/hypr/hyprland-features/cpu-meter.conf
```

也可以从应用菜单打开 **Monitor**，或运行 `~/.local/bin/monitor-de-cpu`。安装脚本会遵循已设置的 `XDG_CONFIG_HOME` 与 `XDG_DATA_HOME`。

## 架构

| 组件 | 实现 |
| --- | --- |
| [GTK 界面](app/monitor_de_cpu.py) | 构建三个页面，每秒刷新性能数据，每两秒刷新进程列表。扫描与清理在工作线程中执行。 |
| [CPU 读取](app/cpu_stats.py) | 通过 `/proc/stat` 的差值计算占用，从 `cpufreq` 读取频率，从 `hwmon`（`k10temp`、`coretemp` 或 `zenpower`）读取温度，从 `/proc/meminfo` 读取内存，从 `/proc/cpuinfo` 读取拓扑。 |
| [进程](app/processos.py) | 读取 `/proc/<pid>`，将 CPU 时钟滴答换算为全部线程的百分比。通过信号结束进程，且不会结束应用自身或 PID 1。 |
| [清理](app/limpeza.py) | 操作前先测量每个目标，仅在允许的目录内删除，并把管理员命令合并为一次 `pkexec` 调用。 |
| [图形](app/graficos.py) | Cairo 绘制：点阵数字、点阵历史图，以及内存与交换空间的分段条。 |
| [Hyprland 集成](hyprland/cpu-meter.conf) | 通过 `.desktop` ID 启动应用，并将规则应用到窗口类。 |

所有页面都支持键盘导航，按 **Esc** 关闭面板。
