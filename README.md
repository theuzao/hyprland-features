# hyprland-features

**🇧🇷 Português (Brasil)** · [🇬🇧 English](README.en.md) · [🇨🇳 简体中文](README.zh-CN.md)

Coleção de ferramentas e configurações para o Hyprland. Hoje traz o Mixer, painel de volume por aplicativo e por saída para PipeWire, e o Monitor, gerenciador de tarefas com CPU, memória, processos e limpeza.

[Instalar o Mixer](features/mixer/README.md#instalação) · [Instalar o Monitor](features/cpu-meter/README.md#instalação)

## Recursos

| Recurso | O que faz | Integração |
| --- | --- | --- |
| [Mixer](features/mixer/README.md) | Volume por aplicativo e por saída, medidores ao vivo e melhoria de áudio. | GTK 4, PipeWire, **Windows + A** |
| [Monitor](features/cpu-meter/README.md) | Uso de CPU por núcleo, memória, processos com encerramento e limpeza de cache e temporários. | GTK 4, /proc, **Windows + C** |

<table>
  <tr><th>Mixer</th><th>Monitor</th></tr>
  <tr>
    <td><img src="features/mixer/screenshots/mixer.png" width="330" alt="Mixer no Hyprland com três aplicativos, volumes individuais e medidores verticais" /></td>
    <td><img src="features/cpu-meter/screenshots/desempenho.png" width="400" alt="Monitor no Hyprland com uso da CPU em matriz de pontos, velocidade, temperatura e memória" /></td>
  </tr>
</table>

## Estrutura

```text
features/
├── cpu-meter/
│   ├── app/           Aplicativo, launcher e entrada do menu
│   ├── hyprland/      Atalho e regra da janela
│   ├── screenshots/   Capturas da interface
│   └── install.sh     Instalação para o usuário atual
└── mixer/
    ├── app/           Aplicativo, launcher e entrada do menu
    ├── hyprland/      Atalho e regra da janela
    ├── screenshots/  Capturas da interface
    └── install.sh    Instalação para o usuário atual
```
