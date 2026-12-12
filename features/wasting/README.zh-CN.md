# Wasting

[功能合集](../../README.zh-CN.md) · [🇧🇷 Português (Brasil)](README.md) · [🇬🇧 English](README.en.md) · **🇨🇳 简体中文**

记录在 Hyprland 上每个网站、标签页与应用获得焦点的时长。只呈现信息：没有目标、没有限制、没有提醒。按 **Windows + T** 打开。

<table>
  <tr><th>今天</th><th>某个网站的标签页</th><th>七天</th></tr>
  <tr>
    <td><img src="screenshots/hoje.png" width="280" alt="当天的屏幕时间、按形式的划分，以及带网站图标的列表" /></td>
    <td><img src="screenshots/abas.png" width="280" alt="展开一个网站后显示每个标签页的时长与地址" /></td>
    <td><img src="screenshots/sete-dias.png" width="280" alt="同样的数据在七天视图中，每天一根柱子" /></td>
  </tr>
</table>

## 它展示什么

| 板块 | 内容 |
| --- | --- |
| **Tempo em tela**（屏幕时间） | 该时间段的总时长，以及按小时（或七天视图中按天）的分布。 |
| **Formato**（形式） | 把同一段时间分为短视频、视频、网站与应用。 |
| **Sites e aplicativos**（网站与应用） | 每个来源都带有浏览器中的图标、累计时长、回访次数及其占比。展开一行即可查看各标签页的时长。 |

**短视频**涵盖 YouTube Shorts、Instagram Reels 与 Stories、TikTok、Facebook Reels、Kwai 与 Snapchat Spotlight。**视频**涵盖 YouTube、Twitch、Netflix、Prime Video、Disney+、Globoplay 与 Vimeo。标签只说明形式，不含其他判断。

## 它如何得知

采集器监听 Hyprland 的事件套接字，记录焦点窗口的每次变化。当窗口属于浏览器时，用标签页标题去匹配该浏览器的本地历史记录，从而得到网址，网站、图标与形式都来自这里。

数据不会离开本机。数据库位于 `~/.local/share/wasting/wasting.db`，也是这些数据唯一存在的地方。隐私浏览窗口只计为浏览器时间，不记录网站与标题。会话锁定或屏幕熄灭时停止计时。

## 安装

参考环境：Hyprland 0.56、GTK 4.22 与 libadwaita 1.9。应用使用 Python 3、PyGObject、Pycairo 与 `gtk-launch`。可识别的浏览器：Brave、Google Chrome、Chromium、Vivaldi、Edge、Firefox、Zen 与 LibreWolf。

在克隆目录根部运行安装脚本，它同时会注册并启动采集器的用户服务。

```sh
./features/wasting/install.sh
```

在 `hyprland.conf` 中加入下面这行，以启用快捷键、窗口规则，并让采集器随会话启动。

```ini
source = ~/.config/hypr/hyprland-features/wasting.conf
```

也可以从应用菜单打开 **Wasting**，或运行 `~/.local/bin/wasting`。安装脚本会遵循已设置的 `XDG_CONFIG_HOME` 与 `XDG_DATA_HOME`。

停止采集：`systemctl --user disable --now wasting-coletor.service`。清除已采集的全部数据：`rm -rf ~/.local/share/wasting ~/.cache/wasting`。

## 架构

| 组件 | 实现 |
| --- | --- |
| [采集器](app/coletor.py) | 从 Hyprland 的 `.socket2.sock` 读取 `activewindow`，每次焦点变化即结束上一段，并每 30 秒写入一次检查点。`hyprlock` 运行中或屏幕处于 DPMS 关闭时暂停。 |
| [浏览器](app/navegadores.py) | 去掉标题后缀，以只读方式查询浏览器历史，并把网址分类为短视频、视频或网站。 |
| [网站图标](app/favicons.py) | 从浏览器的图标数据库中取出图标，缓存在 `~/.cache/wasting/icons`。 |
| [数据库](app/armazenamento.py) | SQLite，每个焦点时段一行，并提供按网站、形式、小时与天的查询。 |
| [GTK 界面](app/wasting.py) | 搭建各个面板，每 15 秒刷新一次，并按需加载某个网站的标签页。 |
| [Hyprland 集成](hyprland/wasting.conf) | 快捷键、窗口规则，以及采集器服务的 `exec-once`。 |
