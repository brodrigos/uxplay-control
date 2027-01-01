#!/usr/bin/env bash
# Instala os atalhos do UxPlay Control (iPad) para o usuario atual:
# - atalho no menu de aplicativos (~/.local/share/applications)
# - atalho na area de trabalho (~/Desktop ou xdg-user-dir DESKTOP)
# - vigia no autostart (~/.config/autostart), reiniciado agora
# - configuracao padrao ~/.config/uxplay-control-ipad.conf (se nao existir)
# - icone 256x256 gerado do SVG em ~/.local/share/icons/hicolor/256x256/apps
set -eu

ROOT="$(cd "$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")/.." && pwd)"
APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
DESKTOP="$(xdg-user-dir DESKTOP 2>/dev/null || true)"
[ -n "$DESKTOP" ] || DESKTOP="$HOME/Desktop"
AUTOSTART="${XDG_CONFIG_HOME:-$HOME/.config}/autostart"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/uxplay-control-ipad.conf"
STATE="${XDG_STATE_HOME:-$HOME/.local/state}/uxplay-control"
WATCHER_PIDFILE="$STATE/watcher.pid"
LAUNCHER="$ROOT/scripts/uxplay-control-ipad.sh"
WATCHER="$ROOT/scripts/uxplay-control-watcher.sh"
ICON_SVG="$ROOT/packaging/uxplay-control.svg"
ICON_DIR="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps"
ICON="$ICON_DIR/uxplay-control.png"

for f in "$LAUNCHER" "$WATCHER" "$ICON_SVG"; do
  [ -f "$f" ] || { echo "faltando: $f" >&2; exit 1; }
done
command -v rsvg-convert >/dev/null 2>&1 || {
  echo "rsvg-convert nao encontrado (instale librsvg2-bin)" >&2
  exit 1
}
chmod +x "$LAUNCHER" "$WATCHER"
mkdir -p "$APPS" "$DESKTOP" "$AUTOSTART" "$ICON_DIR" "$STATE"
rsvg-convert -w 256 -h 256 "$ICON_SVG" -o "$ICON"
chmod 0644 "$ICON"

atalho="[Desktop Entry]
Type=Application
Version=1.0
Name=UxPlay Control (iPad)
Comment=Abre o overlay de toque do iPad sobre o video do UxPlay (USB)
Exec=$LAUNCHER
Icon=$ICON
Terminal=false
StartupNotify=false
Categories=Utility;"
printf '%s\n' "$atalho" > "$APPS/uxplay-control-ipad.desktop"
printf '%s\n' "$atalho" > "$DESKTOP/uxplay-control-ipad.desktop"
chmod 0644 "$APPS/uxplay-control-ipad.desktop"
chmod 0755 "$DESKTOP/uxplay-control-ipad.desktop"
gio set "$DESKTOP/uxplay-control-ipad.desktop" metadata::trusted true >/dev/null 2>&1 || true

vigia="[Desktop Entry]
Type=Application
Version=1.0
Name=UxPlay Control (iPad) - abrir com o UxPlay
Comment=Abre o overlay do UxPlay Control quando o espelhamento do iPad comeca
Exec=$WATCHER
Icon=$ICON
Terminal=false
NoDisplay=true
X-GNOME-Autostart-enabled=true"
printf '%s\n' "$vigia" > "$AUTOSTART/uxplay-control-watcher.desktop"

if [ ! -e "$CONF" ]; then
  cat > "$CONF" <<'EOF'
# Configuracao do atalho UxPlay Control (iPad).
# 4 = paisagem com Home a esquerda; 3 = paisagem com Home a direita;
# 1 = retrato; auto = pelo formato da janela do UxPlay.
: "${UXPLAY_CONTROL_ORIENTATION:=4}"
#: "${IPAD_USB_PORT:=2222}"
#: "${IPAD_PASSWORD:=alpine}"
# Caminho de outro UxPlay corrigido (padrao: dist/uxplay-ios8 do projeto):
#: "${UXPLAY_BIN:=$HOME/UxPlay/build/uxplay}"
EOF
  chmod 0600 "$CONF"
fi

# Encerra um vigia antigo para carregar a versao nova do script.
if [ -f "$WATCHER_PIDFILE" ]; then
  old=$(cat "$WATCHER_PIDFILE" 2>/dev/null || true)
  if [ -n "$old" ] && [ -r "/proc/$old/cmdline" ] &&
     tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null | grep -q 'uxplay-control-watcher\.sh'; then
    kill "$old" 2>/dev/null || true
    sleep 0.3
  fi
  rm -f "$WATCHER_PIDFILE"
fi

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "$APPS" >/dev/null 2>&1 || true
command -v kbuildsycoca6 >/dev/null 2>&1 && kbuildsycoca6 --noincremental >/dev/null 2>&1 || true

setsid "$WATCHER" >/dev/null 2>&1 < /dev/null &

echo "Atalhos instalados:"
echo "  $APPS/uxplay-control-ipad.desktop"
echo "  $DESKTOP/uxplay-control-ipad.desktop"
echo "Vigia (autostart, rodando agora): $AUTOSTART/uxplay-control-watcher.desktop"
echo "Configuracao: $CONF"
