#!/usr/bin/env bash
# Vigia do UxPlay Control (iPad): quando a janela do UxPlay do iPad aparece
# (inicio do espelhamento), abre o overlay. Se o usuario fechar o overlay
# (Ctrl+Q) com a janela ainda aberta, nao reabre; so reabre na proxima sessao
# de espelhamento. Quando a janela some (fim do espelhamento ou tela apagada),
# encerra o overlay. O UxPlay comum (/usr/bin/uxplay, usado com o iPhone) e
# ignorado.
set -u

DIR="$(dirname "$(readlink -f "${BASH_SOURCE[0]}")")"
# shellcheck source=uxplay-control-common.sh
. "$DIR/uxplay-control-common.sh"
LAUNCH="$DIR/uxplay-control-ipad.sh"
LOG="$STATE/watcher.log"

# Uma instancia so do vigia (PID em watcher.pid).
if [ -f "$WATCHER_PIDFILE" ]; then
  old=$(cat "$WATCHER_PIDFILE" 2>/dev/null || true)
  if [ -n "$old" ] && [ -r "/proc/$old/cmdline" ] &&
     tr '\0' ' ' < "/proc/$old/cmdline" 2>/dev/null | grep -q 'uxplay-control-watcher\.sh'; then
    exit 0
  fi
fi
echo "$$" > "$WATCHER_PIDFILE"

uxplay_janela_do_ipad() {
  uxplay_janela_aberta || return 1
  local wid pid exe pids n
  # Prefere o dono da janela (_NET_WM_PID) para nao confundir com o UxPlay comum.
  for wid in $(xdotool search --name '^UxPlay-PC$' 2>/dev/null); do
    pid=$(xdotool getwindowpid "$wid" 2>/dev/null) || continue
    [ -n "$pid" ] || continue
    exe=$(readlink -f "/proc/$pid/exe" 2>/dev/null) || continue
    [ "$exe" = "$UXPLAY_BIN" ] && return 0
    return 1
  done
  # Sem _NET_WM_PID: aceita so quando existe um unico UxPlay rodando, o do iPad.
  pids="$(uxplay_pids)"
  n=$(printf '%s\n' "$pids" | grep -c .)
  [ "$n" -eq 1 ] && uxplay_do_ipad
}

fechar_overlay() {
  local pid
  [ -f "$PIDFILE" ] || return 1
  pid=$(cat "$PIDFILE" 2>/dev/null || true)
  rm -f "$PIDFILE"
  [ -n "$pid" ] || return 1
  [ -r "/proc/$pid/cmdline" ] || return 1
  tr '\0' ' ' < "/proc/$pid/cmdline" 2>/dev/null | grep -q 'overlay\.py' || return 1
  kill "$pid" 2>/dev/null || return 1
  return 0
}

aberto=0
while :; do
  if uxplay_janela_do_ipad; then
    if [ "$aberto" -eq 0 ]; then
      aberto=1
      echo "$(date '+%F %T') janela do UxPlay do iPad aberta; abrindo o overlay" >> "$LOG"
      setsid "$LAUNCH" >/dev/null 2>&1 < /dev/null &
    fi
  else
    if [ "$aberto" -eq 1 ] && fechar_overlay; then
      echo "$(date '+%F %T') janela do UxPlay do iPad fechou; overlay encerrado" >> "$LOG"
    fi
    aberto=0
  fi
  sleep 1
done
