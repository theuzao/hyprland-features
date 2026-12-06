# Mixer

[Coleção](../../README.md) · **🇧🇷 Português (Brasil)** · [🇬🇧 English](README.en.md) · [🇨🇳 简体中文](README.zh-CN.md)

Mixer de áudio para Hyprland com interface GTK 4, controle de **0 a 200%** e medidores de pico em tempo real. Abra o painel com **Windows + A**.

<table>
  <tr><th>Painel do Mixer</th><th>Escolha da saída</th></tr>
  <tr>
    <td><img src="screenshots/mixer.png" width="330" alt="Volume da saída e controles de Brave, Discord e Spotify" /></td>
    <td><img src="screenshots/outputs.png" width="300" alt="Menu de saídas com alto-falantes selecionados e uma opção de fones USB" /></td>
  </tr>
</table>

Capturas do aplicativo com dados de demonstração.

## Controles

| Controle | Ação |
| --- | --- |
| Barra horizontal | Ajusta a saída selecionada. O botão de retorno restaura 100%. |
| Barra vertical por aplicativo | Ajusta o volume dos fluxos agrupados no mesmo aplicativo. |
| Percentual do aplicativo | Clique para voltar a 100%. |
| Alto-falante | Silencia ou reativa a saída ou o aplicativo correspondente. |
| Monitor | Abre a lista de saídas. Use **Tornar padrão** para aplicar a seleção ao sistema. |
| Estrela | Liga ou desliga **Melhorar áudio** na saída selecionada. |

Quando o Spotify usa PipeWire diretamente, o Mixer ajusta o ganho do fluxo. Esse ajuste é independente do volume interno do Spotify e do volume da saída e se mantém na troca de faixa.

## Instalação

Ambiente de referência testado com Hyprland 0.56, GTK 4.22, libadwaita 1.9 e PipeWire 1.6. A aplicação usa Python 3, PyGObject, Pycairo, GioUnix, `gtk-launch`, `pactl`, `pacat`, `pw-cli` e `pw-dump`, com `pipewire-pulse` em execução.

Execute o instalador na raiz do clone.

```sh
./features/mixer/install.sh
```

Adicione a linha abaixo ao seu `hyprland.conf` para habilitar o atalho e a regra da janela flutuante. Se já houver um atalho do Mixer para **Windows + A**, mantenha uma única definição.

```ini
source = ~/.config/hypr/hyprland-features/mixer.conf
```

Também é possível abrir **Mixer** pelo menu de aplicativos ou executar `~/.local/bin/controle-de-volume`. O instalador usa `XDG_CONFIG_HOME` e `XDG_DATA_HOME` quando definidos.

## Arquitetura

| Componente | Implementação |
| --- | --- |
| [Interface GTK](app/controle_de_volume.py) | Lê saídas e fluxos com `pactl` em JSON. Agrupa por identidade do aplicativo. Serializa escritas de volume e mudo em uma thread de trabalho. |
| [Medidores](app/audio_meter.py) | Usa `pacat --monitor-stream` nas fontes de monitor das saídas. Calcula os picos dos fluxos e exibe o maior pico por aplicativo. |
| [Ícones](app/desktop_integration.py) | Usa os metadados do áudio e as entradas `.desktop` instaladas, com um ícone genérico quando necessário. |
| [Melhorar áudio](app/audio_enhancement.py) | Carrega um filtro no nó da saída via `pw-cli`. O perfil inclui equalização suave, margem de ganho e controle de picos. A opção fica disponível conforme o suporte da saída. |
| [Integração Hyprland](hyprland/mixer.conf) | Abre o aplicativo pelo ID da entrada `.desktop` e aplica a regra à classe da janela. |

O volume preserva o balanço entre canais. Os medidores usam a preferência de animações do GTK, e o painel oferece foco visível para navegação por teclado.
