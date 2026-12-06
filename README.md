# hyprland-features

**Português (Brasil)** · [English](README.en.md) · [简体中文](README.zh-CN.md)

Coleção de ferramentas e configurações para o Hyprland. Cada recurso tem seu próprio diretório, com código, configuração e instruções de instalação.

## Recursos

| Recurso | O que faz | Integração |
| --- | --- | --- |
| [Mixer](features/mixer/README.md) | Volume por aplicativo e por saída, medidores ao vivo e melhoria de áudio. | GTK 4, PipeWire, **Windows + A** |

<p align="center">
  <img src="features/mixer/screenshots/mixer.png" width="340" alt="Mixer no Hyprland com três aplicativos, volumes individuais e medidores verticais" />
</p>

## Estrutura

```text
features/
└── mixer/
    ├── app/           Aplicativo, launcher e entrada do menu
    ├── hyprland/      Atalho e regra da janela
    ├── screenshots/  Capturas da interface
    └── install.sh    Instalação para o usuário atual
```

O Mixer é o primeiro recurso da coleção. A [documentação técnica](features/mixer/README.md) cobre instalação, atalhos e a integração com o PipeWire.
