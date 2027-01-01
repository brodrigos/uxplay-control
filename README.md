# UxPlay Control

Janela transparente que fica **por cima do vídeo do [UxPlay](https://github.com/FDH2/UxPlay)** (espelhamento de tela do iPhone/iPad via AirPlay) e transforma o mouse e o teclado do PC em toque, deslizar e digitação no aparelho.

Dois backends de controle:

- **zx** (padrão): tweak **ZXTouch** no iPhone (jailbreak, porta TCP 6000). Faz toque, arrasto, digitação e Home, e informa o tamanho da tela e a orientação.
- **ssh**: **SimulateTouch** (`stouch`) no iPad 2 com jailbreak, por SSH. Faz toque, arrasto e Home.

O espelhamento continua sendo feito pelo UxPlay. No iPad 2 com iOS 8.4.1, veja a nota sobre o UxPlay na seção "iPad 2".

## O que faz

| Ação no PC (sobre a janela) | No aparelho |
|---|---|
| Clique esquerdo | Toque |
| Arrastar | Deslizar (swipe) |
| Botão direito **ou botão do meio** do mouse | Botão Home |
| Digitar (com a janela em foco) | Digita no campo ativo (só backend zx) |
| Backspace | Apaga (só backend zx) |
| Esc | Solta o foco do teclado |
| Ctrl+Q | Fecha a janela |

A janela acha sozinha a janela `UxPlay-PC` e cobre exatamente a área de vídeo (inclusive quando há barras pretas), usando o tamanho real da tela: no backend zx ele vem do ZXTouch (iPhone 6: 750x1334 em retrato e 1334x750 na horizontal); no backend ssh ele vem de `--screen` (padrão 768x1024, o iPad 2). No iPhone, a orientação do app em primeiro plano vem do ZXTouch, então a área coberta e a direção dos toques seguem o vídeo — inclusive quando a janela do UxPlay está em paisagem mas o app aberto é só retrato (barras pretas). Na horizontal, os toques são girados conforme o lado do botão Home. No iPad, o stouch não informa a orientação: use `--orientation` (veja "iPad 2" abaixo). Ela é registrada como janela "filha" da janela do UxPlay (`WM_TRANSIENT_FOR`): fica por cima do vídeo, mas **não cobre as outras janelas** — se outra janela cobrir o UxPlay, o controle fica atrás dela e volta a aparecer quando o UxPlay reaparece; e sobe junto com o UxPlay quando ele é trazido para a frente. Uma borda colorida mostra o estado: verde = conectado, azul = janela em foco, vermelho = sem conexão com o aparelho. Nenhum texto ou faixa cobre o vídeo.

## Requisitos

- iPhone com jailbreak e o tweak ZXTouch instalado e ativo (porta 6000, acessível pela rede Wi‑Fi) — backend zx; **ou**
- iPad 2 com jailbreak (iOS 8.4.1 ou 9.3.5/9.3.6), OpenSSH, SimulateTouch e Activator (`libactivator`) instalados (veja "iPad 2" abaixo) — backend ssh. O PC precisa do cliente `ssh` (OpenSSH) no PATH.
- UxPlay em execução e o **Espelhamento de Tela** do iPhone ou iPad conectado ao PC.
- PC Linux x86_64 com X11/XWayland (a janela do UxPlay precisa ser X11) e um gerenciador de janelas que respeite `WM_TRANSIENT_FOR` (testado no KWin do KDE Plasma 6 com XWayland; Xfwm, Openbox e Mutter também suportam essa propriedade).
- O AppImage precisa de FUSE 2 (`libfuse.so.2`). Sem ele, rode com `--appimage-extract-and-run` antes das opções.
- O AppImage da release é gerado no GitHub Actions (Ubuntu 24.04): exige glibc 2.38 ou mais nova. Em distros com glibc mais antiga (Ubuntu 22.04, Debian 12 etc.), gere o seu com `scripts/build-appimage.sh` na própria distro.

## AppImage

Baixe o arquivo da página de releases e rode:

```bash
chmod +x UxPlay-Control-1.1.0-x86_64.AppImage
./UxPlay-Control-1.1.0-x86_64.AppImage --iphone 192.168.1.123
```

O AppImage já leva Python, PyQt6/Qt 6 e xdotool. Ele não precisa de instalação.

Opções:

```
--iphone IP        IP do iPhone (backend zx; padrao: 192.168.1.123 ou IPHONE_IP)
--ipad IP          IP do iPad (backend ssh; mesmo destino de --iphone)
--backend zx|ssh   zx = ZXTouch no iPhone (padrao); ssh = stouch no iPad via SSH
--port PORTA       porta do ZXTouch (padrao: 6000)
--ssh-port PORTA   porta do SSH (padrao: 22)
--ssh-user USUARIO usuario do SSH (padrao: root)
--ssh-password SENHA senha do SSH (padrao: variavel IPAD_PASSWORD ou chave SSH)
--screen LxA       tamanho real da tela do iPad em retrato (padrao: 768x1024)
--orientation O    orientacao do iPad no backend ssh: auto (padrao), 1 retrato,
                   3 paisagem com Home a direita, 4 paisagem com Home a esquerda
--title TITULO     titulo da janela do UxPlay (padrao: UxPlay-PC)
--rect X,Y,L,A     area fixa em vez de seguir o UxPlay (para testes)
```

O AppImage 1.1.0 publicado na release tem os backends zx e ssh e o `sshctl` (descrito em "iPad 2"). Para comandos avulsos também traz o `zxctl`:

```bash
./UxPlay-Control-1.1.0-x86_64.AppImage zxctl info
./UxPlay-Control-1.1.0-x86_64.AppImage zxctl tap 375 700
./UxPlay-Control-1.1.0-x86_64.AppImage zxctl type "ola mundo"
./UxPlay-Control-1.1.0-x86_64.AppImage zxctl home
```

## iPad 2 (backend ssh + stouch)

O iPad 2 para no iOS 9.3.6 (32 bits) e não roda o ZXTouch. O controle usa o SimulateTouch, que funciona no iOS 8.4.1 e no 9.3.5/9.3.6. Testado em um iPad2,4 com iOS 8.4.1 (jailbreak untethered).

1. Faça o jailbreak: no iOS 8.4.1 use o jailbreak untethered (o Cydia já fica instalado); no iOS 9.3.5–9.3.6 use o [Phoenix](https://phoenixpwn.com/) (todos os aparelhos 32 bits; depois de reiniciar, abra o app Phoenix e toque em "Kickstart Jailbreak").
2. No Cydia, instale **OpenSSH**, **Cydia Substrate**, **RocketBootstrap**, **SimulateTouch** (`kr.iolate.simulatetouch`, repositório BigBoss) e **Activator** (`libactivator`, BigBoss; usado pelo botão Home).
   No SimulateTouch 0.7-17 do BigBoss o comando `stouch button` não existe; por isso o Home é enviado com `activator send libactivator.system.homebutton`. Se o Activator não estiver instalado, o backend tenta o antigo `stouch button 1 1; sleep 0.1; stouch button 1 0`.
3. Confirme o SSH e o `stouch` no PC (a senha padrão do root é `alpine`; troque com `passwd`):
   ```bash
   ssh -o HostKeyAlgorithms=+ssh-rsa root@IP_DO_IPAD stouch
   ```
   O OpenSSH antigo do iOS 9 só tem chave de host `ssh-rsa`, que clientes novos desativam por padrão; por isso a opção `-o HostKeyAlgorithms=+ssh-rsa` (o app já passa essa opção e `PubkeyAcceptedKeyTypes=+ssh-rsa` sozinho). O `stouch` sem argumentos mostra o uso (`touch`, `swipe`).
4. Conecte o Espelhamento de Tela do iPad no UxPlay.
   No iOS 8.4.1, o UxPlay 1.73.7 padrão não completa o SETUP unificado do iPad: responde `eventPort: 0` (`Setup events failed: kParamErr`) e, depois de corrigido isso, descarta o SPS/PPS do primeiro quadro por causa do timestamp diferente (`prepended sps_pps timestamp does not match`). O patch `patches/uxplay-ios8.patch` corrige os dois pontos no UxPlay 1.74 (commit `026f9ba`): o canal de eventos usa um listener TCP fixo na porta **7001** (aceita e drena as conexões), que precisa estar liberada no firewall do PC junto com as portas usuais do UxPlay, e o SPS/PPS é mantido quando o timestamp difere. Para compilar e rodar:
   ```bash
   git clone https://github.com/FDH2/UxPlay.git
   cd UxPlay && git checkout 026f9ba
   git apply /caminho/para/patches/uxplay-ios8.patch
   cmake -B build && cmake --build build -j
   ./build/uxplay -n UxPlay-PC -nh -p -avdec -srgb no -vs xvimagesink -vsync no -s 768x1024@60
   ```
   (O `-s 768x1024@60` abre a janela em retrato; é o comando usado nos testes. O patch não altera o UxPlay instalado no sistema.)
5. Rode o controle pelo backend ssh:
   ```bash
   cd control
   python3 overlay.py --backend ssh --ipad IP_DO_IPAD --ssh-password alpine
   ```
   Se omitir `--ssh-password`, o app usa a variável `IPAD_PASSWORD` ou uma chave SSH cadastrada no iPad. A tela do iPad 2 é 768x1024 (padrão do backend ssh); para outro tamanho, passe `--screen LxA`.

Orientação: o `stouch` não informa a orientação. No modo `auto` (padrão), a janela em retrato usa retrato e a janela em paisagem usa paisagem com o botão Home à direita. Se o iPad estiver em paisagem com o botão Home à esquerda, use `--orientation 4`. Para forçar retrato, `--orientation 1`. O modo `auto` deduz a orientação pelo formato da janela do UxPlay. Se o iPad girar com o espelhamento ligado, a janela do UxPlay não é redimensionada: por exemplo, uma janela em retrato (576x768) com vídeo em paisagem e barras pretas em cima e embaixo (576x432) continua tratada como retrato e os toques ficam deslocados; o mesmo vale para janela em paisagem com vídeo em retrato. Nesses casos, passe `--orientation` na mão (`3` ou `4` para paisagem, conforme o lado do botão Home, ou `1` para retrato).

Limitações do backend ssh:

- Não digita texto nem Backspace (o stouch só simula toque, arrasto e botões).
- O arrasto é enviado inteiro ao soltar o botão do mouse (não acompanha o movimento ao vivo).
- Cada gesto é um comando SSH; a resposta é um pouco mais lenta que o ZXTouch.
- O Home usa o Activator (`libactivator.system.homebutton`); sem ele, tenta o `stouch button` (que não existe no SimulateTouch 0.7-17 do BigBoss).

`sshctl.py` testa o backend sem abrir a janela:

```
sshctl.py --ipad IP [--port 22] [--user root] [--password alpine] ping | tap X Y | swipe X0 Y0 X1 Y1 [--ms 250] | home
```

As coordenadas de `tap`/`swipe` são pixels do painel em retrato (768x1024 no iPad 2), com origem no canto superior esquerdo.

### Atalhos no menu e na área de trabalho (iPad por USB)

`bash scripts/install-uxplay-control-ipad-desktop.sh` instala, para o usuário atual:

- o atalho **UxPlay Control (iPad)** no menu de aplicativos (`~/.local/share/applications/uxplay-control-ipad.desktop`) e na área de trabalho (`~/Desktop/uxplay-control-ipad.desktop`), com o ícone `uxplay-control.png` gerado do SVG em `~/.local/share/icons/hicolor/256x256/apps/`;
- o vigia `uxplay-control-watcher.sh` no autostart (`~/.config/autostart/uxplay-control-watcher.desktop`), já iniciado na hora;
- a configuração `~/.config/uxplay-control-ipad.conf` (padrão `UXPLAY_CONTROL_ORIENTATION=4`, paisagem com Home à esquerda).

O atalho executa `scripts/uxplay-control-ipad.sh`, que:

- sobe o túnel USB (`iproxy 2222 22`) se a porta 2222 não estiver escutando;
- sobe o UxPlay corrigido (`dist/uxplay-ios8`) se nenhum UxPlay estiver rodando e avisa se houver o UxPlay comum (`/usr/bin/uxplay`) rodando;
- se a janela do UxPlay do iPad já estiver aberta, abre o overlay (uma instância só, via `flock`); se não estiver, avisa para ligar o Espelhamento de Tela no iPad.

O vigia abre o overlay sozinho quando a janela do UxPlay do iPad aparece (início do espelhamento), mesmo que o UxPlay tenha sido iniciado por fora. Quando a janela some (fim do espelhamento), ele encerra o overlay para não reaparecer sobre o UxPlay do iPhone. Depois de fechar o overlay com Ctrl+Q, ele não reabre enquanto a janela continuar aberta; reabre na próxima sessão de espelhamento. O vigia ignora o UxPlay comum (`/usr/bin/uxplay`), usado com o iPhone 6.

O atalho usa o binário `dist/uxplay-ios8` (não versionado). Para gerá-lo, compile o UxPlay 1.74 com `patches/uxplay-ios8.patch` (passo 4 acima) e copie o binário:

```bash
install -m 0755 build/uxplay dist/uxplay-ios8
```

Para usar outro caminho de UxPlay corrigido (por exemplo `UxPlay/build/uxplay`), defina `UXPLAY_BIN` em `~/.config/uxplay-control-ipad.conf`; o mesmo arquivo aceita `UXPLAY_CONTROL_ORIENTATION` (padrão `4`), `IPAD_USB_PORT` (padrão `2222`) e `IPAD_PASSWORD` (padrão `alpine`). O instalador precisa de `rsvg-convert` (`librsvg2-bin`) para gerar o ícone a partir de `packaging/uxplay-control.svg`.

## Rodando direto do código-fonte

```bash
cd control
python3 overlay.py --iphone 192.168.1.123        # iPhone 6, ZXTouch (padrao)
python3 overlay.py --backend ssh --ipad 192.168.1.50 --ssh-password alpine   # iPad 2
```

Precisa de Python 3 com PyQt6 e `xdotool` instalados no sistema; o backend ssh também precisa do `ssh` no PATH.

`zxctl.py` é a linha de comando do ZXTouch (backend zx):

```
zxctl.py info | tap X Y | swipe X0 Y0 X1 Y1 | type "texto" | backspace N | home | open BUNDLE_ID
```

`sshctl.py` é a linha de comando do backend ssh (stouch):

```
sshctl.py --ipad IP [--password SENHA] ping | tap X Y | swipe X0 Y0 X1 Y1 [--ms 250] | home
```

## Gerar o AppImage

```bash
bash scripts/build-appimage.sh 1.1.0
```

O script baixa um CPython portátil (python-build-standalone) e o PyQt6 do PyPI, monta a AppDir e chama o `appimagetool`. O resultado fica em `dist/UxPlay-Control-1.1.0-x86_64.AppImage`. Precisa de `curl`, `tar`, `ldd` e `xdotool` no sistema. As bibliotecas do sistema (X11, xcb, glib, ...) são copiadas da máquina que roda o build, por isso a portabilidade do binário depende da glibc dela; fontconfig e freetype (fontes) vêm do sistema onde roda.

No GitHub, o workflow `.github/workflows/release.yml` roda esse script no Ubuntu 24.04 quando uma tag `v*` é enviada (ou pelo botão "Run workflow") e anexa o AppImage e o `SHA256SUMS.txt` na release da tag.

## Estrutura

```
control/overlay.py        janela de controle (PyQt6) sobre o video do UxPlay
control/zx.py             cliente TCP do protocolo do ZXTouch (backend zx)
control/ssh_stouch.py     cliente SSH + stouch/SimulateTouch (backend ssh, iPad 2)
control/zxctl.py          linha de comando do ZXTouch
control/sshctl.py         linha de comando do backend ssh
patches/uxplay-ios8.patch correções para o UxPlay 1.74 espelhar o iPad 2 com iOS 8.4.1
packaging/AppRun          inicializador do AppImage
packaging/uxplay-control.desktop, uxplay-control.svg (o PNG e gerado no build e no instalador dos atalhos)
scripts/build-appimage.sh, collect-libs.py
scripts/uxplay-control-common.sh     configuração e funções comuns (IPAD, UxPlay, overlay)
scripts/uxplay-control-ipad.sh        atalho: iproxy + UxPlay do iPad + overlay
scripts/uxplay-control-watcher.sh     abre o overlay quando a janela do UxPlay do iPad aparece
scripts/install-uxplay-control-ipad-desktop.sh  instala menu, área de trabalho e autostart
.github/workflows/release.yml
```

## Limitações

- O ZXTouch não aceita CR/LF no texto: **Enter/Return e Tab ainda não são enviados**.
- O gesto de borda do SpringBoard (Centro de Controle) não respondeu a toques sintéticos do ZXTouch. Se o espelhamento cair, reconecte pelo iPhone.
- O controle depende do jailbreak/tweak ativo, da tela acesa e do espelhamento conectado.
- Backend zx (iPhone 6): a tela é 750x1334 em retrato e 1334x750 na horizontal. A orientação 4 do ZXTouch (paisagem com o botão Home à esquerda) foi testada com toques reais; a 3 (botão Home à direita) usa a fórmula espelhada, não testada.
- Backend ssh (iPad 2): sem digitação; arrasto enviado ao soltar o mouse; orientação não vem do aparelho (`--orientation`); o stouch não informa o tamanho da tela (`--screen`, padrão 768x1024 do iPad 2). Testado com o AppImage em um iPad2,4 real com iOS 8.4.1: toque, arrasto e Home (Activator) por Wi‑Fi e por USB (`iproxy`, `--ipad 127.0.0.1 --ssh-port 2222`).
- O iPad 2 iOS 8.4.1 exige o UxPlay corrigido descrito na seção "iPad 2"; o UxPlay 1.73.7 padrão não completa o SETUP.

## Licença

GPL-3.0-or-later. O PyQt6 é distribuído sob GPL v3; o Qt 6 empacotado é LGPL v3.
