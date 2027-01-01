#!/usr/bin/env bash
# Configuracao e funcoes comuns do UxPlay Control (iPad).
# Usado (source) por uxplay-control-ipad.sh e uxplay-control-watcher.sh.
#
# Configuracao opcional: ~/.config/uxplay-control-ipad.conf com linhas como:
#   : "${UXPLAY_CONTROL_ORIENTATION:=4}"   # 4/3 paisagem (Home esq./dir.), 1 retrato, auto
#   : "${IPAD_USB_PORT:=2222}"
#   : "${IPAD_PASSWORD:=alpine}"
#   : "${UXPLAY_BIN:=$HOME/.../uxplay}"     # padrao: dist/uxplay-ios8 do projeto
# Variaveis de ambiente tem prioridade sobre o arquivo.

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CONF="${XDG_CONFIG_HOME:-$HOME/.config}/uxplay-control-ipad.conf"
if [ -f "$CONF" ]; then
  # shellcheck disable=SC1090
  . "$CONF"
fi
: "${UXPLAY_CONTROL_ORIENTATION:=4}"
: "${IPAD_USB_PORT:=2222}"
: "${IPAD_PASSWORD:=alpine}"

if [ -z "${UXPLAY_BIN:-}" ]; then
  UXPLAY_BIN="$ROOT/dist/uxplay-ios8"
elif [ "${UXPLAY_BIN#/}" = "$UXPLAY_BIN" ]; then
  UXPLAY_BIN="$ROOT/$UXPLAY_BIN"
fi
UXPLAY_BIN="$(readlink -f "$UXPLAY_BIN" 2>/dev/null || echo "$UXPLAY_BIN")"

STATE="${XDG_STATE_HOME:-$HOME/.local/state}/uxplay-control"
RUNTIME="${XDG_RUNTIME_DIR:-/tmp}"
PIDFILE="$STATE/overlay.pid"
WATCHER_PIDFILE="$STATE/watcher.pid"
mkdir -p "$STATE" "$RUNTIME"
export DISPLAY="${DISPLAY:-:0}"

ICON="${XDG_DATA_HOME:-$HOME/.local/share}/icons/hicolor/256x256/apps/uxplay-control.png"
[ -f "$ICON" ] || ICON="$ROOT/packaging/uxplay-control.svg"

uxplay_janela_aberta() {
  xdotool search --name '^UxPlay-PC$' >/dev/null 2>&1
}

uxplay_pids() {
  local comm
  comm="$(basename "$UXPLAY_BIN")"
  comm="${comm:0:15}"
  {
    pgrep -x uxplay 2>/dev/null
    pgrep -x uxplay-ios8 2>/dev/null
    pgrep -x "$comm" 2>/dev/null
  } | sort -u
}

uxplay_do_ipad() {
  local pid exe
  for pid in $(uxplay_pids); do
    exe=$(readlink -f "/proc/$pid/exe" 2>/dev/null) || continue
    [ "$exe" = "$UXPLAY_BIN" ] && return 0
  done
  return 1
}

uxplay_qualquer() {
  [ -n "$(uxplay_pids)" ]
}
