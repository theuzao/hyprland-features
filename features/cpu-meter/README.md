# Monitor

[Coleção](../../README.md) · **🇧🇷 Português (Brasil)** · [🇬🇧 English](README.en.md) · [🇨🇳 简体中文](README.zh-CN.md)

Gerenciador de tarefas para Hyprland com interface GTK 4: uso de CPU por núcleo, memória, lista de processos com encerramento e limpeza de cache de RAM e arquivos temporários. Abra com **Windows + C**.

Os números grandes, os gráficos e as barras são desenhados em matriz de pontos, em preto e branco, com o vermelho reservado para o que exige atenção: o ponto de atividade, um núcleo acima de 85% e o encerramento forçado.

<table>
  <tr><th>Desempenho</th><th>Processos</th><th>Limpeza</th></tr>
  <tr>
    <td><img src="screenshots/desempenho.png" width="280" alt="Painel de desempenho com uso da CPU em matriz de pontos, velocidade, temperatura e memória" /></td>
    <td><img src="screenshots/processos.png" width="280" alt="Lista de processos agrupados por programa, com marcador de maior uso de CPU e de memória" /></td>
    <td><img src="screenshots/limpeza.png" width="280" alt="Página de limpeza com cache de memória e registros do sistema, com o total selecionado" /></td>
  </tr>
</table>

## Páginas

| Página | O que traz |
| --- | --- |
| **Desempenho** | Uso total da CPU em gráfico de 120 amostras, velocidade média, temperatura, contagem de processos e threads, tempo ligado, caches L1/L2/L3 e um gráfico por núcleo lógico em **Núcleos**. Abaixo, memória em uso, cache e swap. |
| **Processos** | Processos ordenados por CPU, memória ou nome, com filtro por nome ou PID. **Finalizar tarefa** envia `SIGTERM`; **Forçar encerramento** envia `SIGKILL`. Ambos pedem confirmação. |
| **Limpeza** | Analisa o que pode ser liberado e remove apenas o que estiver marcado, sempre com confirmação e com o total em bytes ao final. |

## Limpeza

| Item | O que faz | Precisa de senha |
| --- | --- | --- |
| Lixeira | Esvazia `~/.local/share/Trash`. | Não |
| Miniaturas | Remove o cache de pré-visualizações em `~/.cache/thumbnails`. | Não |
| Cache sem uso | Remove itens de `~/.cache` parados há mais de 7 dias. | Não |
| Arquivos temporários | Remove seus itens em `/tmp` e `/var/tmp` parados há mais de 3 dias. | Não |
| Cache de memória RAM | Executa `sync` e `drop_caches`, liberando páginas de cache do kernel. | Sim |
| Pacotes baixados | `paccache -rk2`, mantendo as duas versões mais recentes de cada pacote. | Sim |
| Registros do sistema | `journalctl --vacuum-time=7d`. | Sim |

Os itens com senha vêm desmarcados e passam pelo `pkexec`. A remoção de arquivos é limitada a `$HOME`, `/tmp` e `/var/tmp`, e apenas a itens do seu usuário.

## Instalação

Ambiente de referência testado com Hyprland 0.56, GTK 4.22 e libadwaita 1.9. A aplicação usa Python 3, PyGObject, Pycairo e `gtk-launch`. `pkexec`, `paccache` e `journalctl` são opcionais: cada item de limpeza aparece apenas quando o sistema o oferece.

Execute o instalador na raiz do clone.

```sh
./features/cpu-meter/install.sh
```

Adicione a linha abaixo ao seu `hyprland.conf` para habilitar o atalho e a regra da janela flutuante.

```ini
source = ~/.config/hypr/hyprland-features/cpu-meter.conf
```

Também é possível abrir **Monitor** pelo menu de aplicativos ou executar `~/.local/bin/monitor-de-cpu`. O instalador usa `XDG_CONFIG_HOME` e `XDG_DATA_HOME` quando definidos.

## Arquitetura

| Componente | Implementação |
| --- | --- |
| [Interface GTK](app/monitor_de_cpu.py) | Monta as três páginas, atualiza o desempenho a cada segundo e os processos a cada dois. As varreduras e a limpeza rodam em threads de trabalho. |
| [Leitura da CPU](app/cpu_stats.py) | Calcula o uso por diferença de `/proc/stat`, lê frequência em `cpufreq`, temperatura no `hwmon` (`k10temp`, `coretemp` ou `zenpower`), memória em `/proc/meminfo` e topologia em `/proc/cpuinfo`. |
| [Processos](app/processos.py) | Lê `/proc/<pid>` e converte os tiques de CPU em percentual do total de threads. Encerra por sinal, nunca o próprio aplicativo nem o PID 1. |
| [Limpeza](app/limpeza.py) | Mede cada alvo antes de agir, remove somente dentro das pastas permitidas e concentra os comandos administrativos em uma única chamada ao `pkexec`. |
| [Gráficos](app/graficos.py) | Desenho em Cairo: histórico com malha de pontos, área de acento e barras segmentadas para memória e swap. |
| [Integração Hyprland](hyprland/cpu-meter.conf) | Abre o aplicativo pelo ID da entrada `.desktop` e aplica a regra à classe da janela. |

A navegação por teclado funciona em todas as páginas e **Esc** fecha o painel.
