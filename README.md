# UxPlay Control

Janela transparente que fica **por cima do vídeo do [UxPlay](https://github.com/FDH2/UxPlay)** (espelhamento de tela do iPhone via AirPlay) e transforma o mouse e o teclado do PC em toque, deslizar e digitação no iPhone.

O controle usa o tweak **ZXTouch** (jailbreak, escuta na porta TCP 6000 do iPhone). O espelhamento continua sendo feito pelo UxPlay.

## O que faz

| Ação no PC (sobre a janela) | No iPhone |
|---|---|
| Clique esquerdo | Toque |
| Arrastar | Deslizar (swipe) |
| Botão direito **ou botão do meio** do mouse | Botão Home |
| Digitar (com a janela em foco) | Digita no campo ativo |
| Backspace | Apaga |
| Esc | Solta o foco do teclado |
| Ctrl+Q | Fecha a janela |

A janela acha sozinha a janela `UxPlay-PC` e cobre exatamente a área de vídeo (inclusive quando há barras pretas). Funciona com o iPhone em retrato (750x1334) ou na horizontal (1334x750): a orientação do app em primeiro plano vem do ZXTouch, então a área coberta e a direção dos toques seguem o vídeo — inclusive quando a janela do UxPlay está em paisagem mas o app aberto é só retrato (barras pretas). Na horizontal, os toques são girados conforme o lado do botão Home. Ela é registrada como janela "filha" da janela do UxPlay (`WM_TRANSIENT_FOR`): fica por cima do vídeo, mas **não cobre as outras janelas** — se outra janela cobrir o UxPlay, o controle fica atrás dela e volta a aparecer quando o UxPlay reaparece; e sobe junto com o UxPlay quando ele é trazido para a frente. Uma borda colorida mostra o estado: verde = conectado, azul = janela em foco, vermelho = sem conexão com o iPhone. Nenhum texto ou faixa cobre o vídeo.

## Requisitos

- iPhone com jailbreak e o tweak ZXTouch instalado e ativo (porta 6000, acessível pela rede Wi‑Fi).
- UxPlay em execução e o **Espelhamento de Tela** do iPhone conectado ao PC.
- PC Linux x86_64 com X11/XWayland (a janela do UxPlay precisa ser X11) e um gerenciador de janelas que respeite `WM_TRANSIENT_FOR` (testado no KWin do KDE Plasma 6 com XWayland; Xfwm, Openbox e Mutter também suportam essa propriedade).
- O AppImage precisa de FUSE 2 (`libfuse.so.2`). Sem ele, rode com `--appimage-extract-and-run` antes das opções.
- O AppImage da release é gerado no GitHub Actions (Ubuntu 24.04): exige glibc 2.38 ou mais nova. Em distros com glibc mais antiga (Ubuntu 22.04, Debian 12 etc.), gere o seu com `scripts/build-appimage.sh` na própria distro.

## AppImage

Baixe o arquivo da página de releases e rode:

```bash
chmod +x UxPlay-Control-1.0.3-x86_64.AppImage
./UxPlay-Control-1.0.3-x86_64.AppImage --iphone 192.168.1.123
```

O AppImage já leva Python, PyQt6/Qt 6 e xdotool. Ele não precisa de instalação.

Opções:

```
--iphone IP        IP do iPhone (padrao: 192.168.1.123 ou variavel IPHONE_IP)
--port PORTA       porta do ZXTouch (padrao: 6000)
--title TITULO     titulo da janela do UxPlay (padrao: UxPlay-PC)
--rect X,Y,L,A     area fixa em vez de seguir o UxPlay (para testes)
```

O AppImage também traz o `zxctl` para comandos avulsos:

```bash
./UxPlay-Control-1.0.3-x86_64.AppImage zxctl info
./UxPlay-Control-1.0.3-x86_64.AppImage zxctl tap 375 700
./UxPlay-Control-1.0.3-x86_64.AppImage zxctl type "ola mundo"
./UxPlay-Control-1.0.3-x86_64.AppImage zxctl home
```

## Rodando direto do código-fonte

```bash
cd control
python3 overlay.py --iphone 192.168.1.123
```

Precisa de Python 3 com PyQt6 e `xdotool` instalados no sistema.

`zxctl.py` é a linha de comando do ZXTouch:

```
zxctl.py info | tap X Y | swipe X0 Y0 X1 Y1 | type "texto" | backspace N | home | open BUNDLE_ID
```

## Gerar o AppImage

```bash
bash scripts/build-appimage.sh 1.0.3
```

O script baixa um CPython portátil (python-build-standalone) e o PyQt6 do PyPI, monta a AppDir e chama o `appimagetool`. O resultado fica em `dist/UxPlay-Control-1.0.3-x86_64.AppImage`. Precisa de `curl`, `tar`, `ldd` e `xdotool` no sistema. As bibliotecas do sistema (X11, xcb, glib, ...) são copiadas da máquina que roda o build, por isso a portabilidade do binário depende da glibc dela; fontconfig e freetype (fontes) vêm do sistema onde roda.

No GitHub, o workflow `.github/workflows/release.yml` roda esse script no Ubuntu 24.04 quando uma tag `v*` é enviada (ou pelo botão "Run workflow") e anexa o AppImage e o `SHA256SUMS.txt` na release da tag.

## Estrutura

```
control/overlay.py        janela de controle (PyQt6) sobre o video do UxPlay
control/zx.py             cliente TCP do protocolo do ZXTouch
control/zxctl.py          linha de comando do ZXTouch
packaging/AppRun          inicializador do AppImage
packaging/uxplay-control.desktop, uxplay-control.svg (icone; o PNG e gerado no build)
scripts/build-appimage.sh, collect-libs.py
.github/workflows/release.yml
```

## Limitações

- O ZXTouch não aceita CR/LF no texto: **Enter/Return e Tab ainda não são enviados**.
- O gesto de borda do SpringBoard (Centro de Controle) não respondeu a toques sintéticos do ZXTouch. Se o espelhamento cair, reconecte pelo iPhone.
- O controle depende do jailbreak/ZXTouch ativo, da tela acesa e do espelhamento conectado.
- A tela é a do iPhone 6: 750x1334 em retrato e 1334x750 na horizontal. A orientação 4 do ZXTouch (paisagem com o botão Home à esquerda) foi testada com toques reais; a 3 (botão Home à direita) usa a fórmula espelhada, não testada.

## Licença

GPL-3.0-or-later. O PyQt6 é distribuído sob GPL v3; o Qt 6 empacotado é LGPL v3.
