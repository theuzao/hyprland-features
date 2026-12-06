# hyprland-features

**🇧🇷 Português (Brasil)** · [🇬🇧 English](README.en.md) · [🇨🇳 简体中文](README.zh-CN.md)

Coleção de ferramentas e configurações para o Hyprland. O primeiro recurso é o Mixer, um painel de controle de volume por aplicativo e por saída para PipeWire.

[Instalar o Mixer](features/mixer/README.md#instalação)

## Recursos

| Recurso | O que faz | Integração |
| --- | --- | --- |
| [Mixer](features/mixer/README.md) | Volume por aplicativo e por saída, medidores ao vivo e melhoria de áudio. | GTK 4, PipeWire, **Windows + A** |

<p align="center">
  <img src="features/mixer/screenshots/mixer.png" width="340" alt="Mixer no Hyprland com três aplicativos, volumes individuais e medidores verticais" />
</p>

⭐ Se o Mixer foi útil para você, considere [dar uma estrela ao projeto no GitHub](https://github.com/theuzao/hyprland-features).

## Estrutura

```text
features/
└── mixer/
    ├── app/           Aplicativo, launcher e entrada do menu
    ├── hyprland/      Atalho e regra da janela
    ├── screenshots/  Capturas da interface
    └── install.sh    Instalação para o usuário atual
```
