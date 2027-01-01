#!/usr/bin/env bash
# Abre o overlay do UxPlay Control para o iPad por USB (iproxy).
#
# - garante o tunel USB do iPad (iproxy) na porta local;
# - garante o UxPlay corrigido do iPad (UXPLAY_BIN, padrao dist/uxplay-ios8) rodando;
# - se a janela do UxPlay do iPad ja estiver aberta, abre o overlay;
#   senao avisa para ligar o Espelhamento de Tela no iPad e inicia o vigia
#   (uxplay-control-watcher.sh), que abre o overlay quando a janela aparecer.
set -u

DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
# shellcheck source=uxplay-control-common.sh
. "$DIR/uxplay-control-common.sh"

notify() {
  command -v notify-send >/dev/null 2>&1 || return 0
  notify-send -a "UxPlay Control" -i "$ICON" "UxPlay Control (iPad)" "$1" 2>/dev/null || true
}

# 1. Tunel USB (o overlay usa SSH em 127.0.0.1:$IPAD_USB_PORT).
if ! ss -ltn 2>/dev/null | grep -qE "[:.]${IPAD_USB_PORT}[[:space:]]"; then
  if command -v iproxy >/dev/null 2>&1; then
    setsid iproxy "$IPAD_USB_PORT" 22 >> "$STATE/iproxy.log" 2>&1 < /dev/null &
    sleep 0.4
  else
    echo "iproxy nao encontrado no PATH" >&2
  fi
fi

# 2. UxPlay corrigido do iPad (o UxPlay comum, /usr/bin/uxplay, nao espelha o iOS 8.4.1).
if ! uxplay_qualquer; then
  if [ -x "$UXPLAY_BIN" ]; then
    mkdir -p "$STATE/uxplay-home"
    [ -f "$STATE/uxplay.log" ] && mv -f "$STATE/uxplay.log" "$STATE/uxplay.log.1"
    HOME="$STATE/uxplay-home" setsid "$UXPLAY_BIN" -n UxPlay-PC -nh -p -avdec \
      -srgb no -vs xvimagesink -vsync no -s 768x1024@60 -d 1 \
      >> "$STATE/uxplay.log" 2>&1 < /dev/null &
    sleep 0.4
  else
    notify "UxPlay corrigido do iPad nao encontrado em $UXPLAY_BIN. Compile com patches/uxplay-ios8.patch (ou defina UXPLAY_BIN na configuracao)."
    exit 1
  fi
elif ! uxplay_do_ipad; then
  notify "Ha outro UxPlay rodando (nao e o do iPad: $UXPLAY_BIN). Feche-o antes de usar o iPad."
  exit 1
fi

# 3. Overlay: so abre se a janela do UxPlay do iPad existir; senao o vigia
#    abre quando o espelhamento comecar.
if ! uxplay_janela_aberta; then
  if [ -x "$DIR/uxplay-control-watcher.sh" ]; then
    setsid "$DIR/uxplay-control-watcher.sh" >/dev/null 2>&1 < /dev/null &
  fi
  notify "Ligue o Espelhamento de Tela no iPad. O overlay abre sozinho quando a janela do UxPlay aparecer."
  exit 0
fi

APPIMAGE="${UXPLAY_CONTROL_APPIMAGE:-}"
if [ -z "$APPIMAGE" ]; then
  APPIMAGE="$ROOT/dist/UxPlay-Control-1.1.0-x86_64.AppImage"
  if [ ! -x "$APPIMAGE" ]; then
    for f in "$ROOT"/dist/UxPlay-Control-*-x86_64.AppImage; do
      [ -x "$f" ] && APPIMAGE="$f"
    done
  fi
fi
if [ ! -x "$APPIMAGE" ]; then
  notify "AppImage nao encontrado em dist/."
  exit 1
fi

# Uma instancia so (flock); o overlay roda desacoplado para o atalho retornar.
# O PID fica em overlay.pid para o vigia encerrar o overlay quando a janela do
# UxPlay do iPad sumir.
setsid flock -n "$RUNTIME/uxplay-control-overlay.lock" sh -c '
  echo "$$" > "$1"
  shift
  exec "$@"
' sh "$PIDFILE" "$APPIMAGE" --backend ssh --ipad 127.0.0.1 \
  --ssh-port "$IPAD_USB_PORT" --ssh-password "$IPAD_PASSWORD" \
  --orientation "$UXPLAY_CONTROL_ORIENTATION" \
  >> "$STATE/overlay.log" 2>&1 < /dev/null &
exit 0
