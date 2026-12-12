# Wasting

[Coleção](../../README.md) · **🇧🇷 Português (Brasil)** · [🇬🇧 English](README.en.md) · [🇨🇳 简体中文](README.zh-CN.md)

Quanto tempo cada site, aba e aplicativo ficou em foco no Hyprland. Só a informação: sem metas, sem limites, sem alertas. Abra com **Windows + T**.

<table>
  <tr><th>Hoje</th><th>Abas de um site</th><th>7 dias</th></tr>
  <tr>
    <td><img src="screenshots/hoje.png" width="280" alt="Tempo em tela do dia, divisão por formato e lista de sites com favicon" /></td>
    <td><img src="screenshots/abas.png" width="280" alt="Um site expandido com o tempo de cada aba e o endereço de cada uma" /></td>
    <td><img src="screenshots/sete-dias.png" width="280" alt="A mesma leitura na janela de sete dias, com uma barra por dia" /></td>
  </tr>
</table>

## O que ele mostra

| Bloco | O que traz |
| --- | --- |
| **Tempo em tela** | Total do período e a distribuição por hora do dia, ou por dia na janela de sete dias. |
| **Formato** | O mesmo tempo dividido em vídeo curto, vídeo, sites e aplicativos. |
| **Sites e aplicativos** | Cada origem com o favicon do navegador, o tempo somado, quantas vezes voltou e a fatia do período. Abra a linha para ver as abas, com o tempo de cada título. |

**Vídeo curto** marca YouTube Shorts, Reels e Stories do Instagram, TikTok, Reels do Facebook, Kwai e Spotlight do Snapchat. **Vídeo** marca YouTube, Twitch, Netflix, Prime Video, Disney+, Globoplay e Vimeo. O rótulo descreve o formato, nada além disso.

## Como ele sabe

O coletor escuta o socket de eventos do Hyprland e marca quando a janela em foco muda. Quando a janela é de um navegador, o título da aba é cruzado com o histórico local do próprio navegador para descobrir o endereço; daí saem o site, o favicon e o formato.

Nada sai da máquina. O banco fica em `~/.local/share/wasting/wasting.db` e é o único lugar onde esses dados existem. Janelas de navegação privada entram apenas como tempo de navegador, sem site nem título. O tempo para de contar quando a sessão é bloqueada e quando a tela apaga.

## Instalação

Ambiente de referência testado com Hyprland 0.56, GTK 4.22 e libadwaita 1.9. A aplicação usa Python 3, PyGObject, Pycairo e `gtk-launch`. Navegadores reconhecidos: Brave, Google Chrome, Chromium, Vivaldi, Edge, Firefox, Zen e LibreWolf.

Execute o instalador na raiz do clone. Ele também registra e inicia o serviço de usuário do coletor.

```sh
./features/wasting/install.sh
```

Adicione a linha abaixo ao seu `hyprland.conf` para o atalho, a regra da janela e a subida do coletor junto da sessão.

```ini
source = ~/.config/hypr/hyprland-features/wasting.conf
```

Também é possível abrir **Wasting** pelo menu de aplicativos ou executar `~/.local/bin/wasting`. O instalador usa `XDG_CONFIG_HOME` e `XDG_DATA_HOME` quando definidos.

Para parar de coletar: `systemctl --user disable --now wasting-coletor.service`. Para apagar tudo que foi coletado: `rm -rf ~/.local/share/wasting ~/.cache/wasting`.

## Arquitetura

| Componente | Implementação |
| --- | --- |
| [Coletor](app/coletor.py) | Lê `activewindow` no `.socket2.sock` do Hyprland, fecha o trecho anterior a cada troca de foco e grava um ponto de controle a cada 30 segundos. Pausa com `hyprlock` em execução ou com a tela em DPMS desligado. |
| [Navegadores](app/navegadores.py) | Limpa o sufixo do título, consulta o histórico do navegador em modo somente leitura e classifica o endereço em curto, vídeo ou site. |
| [Favicons](app/favicons.py) | Extrai o ícone do banco de favicons do navegador e guarda em `~/.cache/wasting/icons`. |
| [Banco](app/armazenamento.py) | SQLite com um registro por trecho em foco, mais as consultas por site, formato, hora e dia. |
| [Interface GTK](app/wasting.py) | Monta os painéis, atualiza a cada 15 segundos e carrega as abas de um site sob demanda. |
| [Integração Hyprland](hyprland/wasting.conf) | Atalho, regra da janela e `exec-once` do serviço do coletor. |
