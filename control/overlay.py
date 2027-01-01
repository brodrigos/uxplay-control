#!/usr/bin/env python3
"""Janela de controle transparente por cima do vídeo do UxPlay.

O que faz:
  - Encontra a janela do UxPlay ("UxPlay-PC") e cobre exatamente a área de vídeo
    (com barras pretas se houver), usando o tamanho real da tela do aparelho.
    Em paisagem, a direção dos toques segue a orientação informada pelo
    ZXTouch (iPhone) ou escolhida para o iPad (backend ssh).
  - É registrada como janela "filha" (WM_TRANSIENT_FOR) da janela do UxPlay:
    fica acima do vídeo, mas atrás de qualquer outra janela que cobrir o UxPlay
    (e sobe junto com o UxPlay quando ele é trazido para a frente).
  - Clique do mouse  -> toque no aparelho.
  - Arrastar         -> deslizar (swipe).
  - Botão direito ou botão do meio do mouse -> botão Home.
  - Teclado (com a janela em foco, backend zx) -> digita no campo ativo do iPhone.
    Backspace apaga; Esc solta o foco (para de capturar o teclado);
    Ctrl+Q fecha a janela. Enter/Return ainda não é enviado (o ZXTouch não aceita CR/LF).
    No backend ssh (stouch) não há digitação.
  - Uma borda colorida mostra o estado: verde = conectado, azul = janela em foco,
    vermelho = sem conexão com o aparelho.

Backends:
  zx   ZXTouch no iPhone (porta TCP 6000). É o padrão; lê o tamanho da tela e
       a orientação direto do aparelho.
  ssh  stouch (SimulateTouch) no iPad 2 (iOS 8.4.1 ou 9.3.5/9.3.6) via SSH. Faz
       toque, arrasto e Home (Activator); o tamanho da tela vem de --screen
       (padrão 768x1024) e a orientação de --orientation (automática pela
       janela do UxPlay por padrão).

Requisitos: PyQt6, xdotool (geometria da janela do UxPlay; XWayland), o vídeo do
UxPlay rodando e ZXTouch ativo no iPhone, ou SimulateTouch+OpenSSH+Activator no
iPad com o cliente `ssh` no PATH.

Uso:
  python3 overlay.py                                   # iPhone 6, ZXTouch
  python3 overlay.py --iphone 192.168.1.123
  python3 overlay.py --backend ssh --ipad 192.168.1.50 --ssh-password alpine
  python3 overlay.py --backend ssh --ipad 192.168.1.50 --ssh-password alpine --orientation 4
  python3 overlay.py --rect 1700,100,750,1334          # área fixa (teste, sem UxPlay)
"""
import os

# Precisa ser X11 (XWayland) para o Qt conseguir posicionar a janela em
# coordenadas absolutas (no backend Wayland, move() é ignorado).
os.environ.setdefault("QT_QPA_PLATFORM", "xcb")

import argparse
import collections
import ctypes
import ctypes.util
import subprocess
import sys
import threading
import time

from PyQt6.QtCore import QRect, QTimer, Qt
from PyQt6.QtGui import QColor, QPainter, QPen
from PyQt6.QtWidgets import QApplication, QWidget

from ssh_stouch import SshStouch
from zx import TOUCH_DOWN, TOUCH_MOVE, TOUCH_UP, ZXTouch

PHONE_W, PHONE_H = 750, 1334      # tela do iPhone 6 (padrão inicial do backend zx)
IPAD_W, IPAD_H = 768, 1024        # tela do iPad 2 (padrão do backend ssh)
UPLAY_TITLE = "UxPlay-PC"
MIN_TAP_MS = 35                   # duração mínima do toque (down..up)


# --------------------------------------------------------------------------
# Trabalhadores: falam com o aparelho fora da thread da interface.
# --------------------------------------------------------------------------
class _WorkerBase(threading.Thread):
    def __init__(self, host, screen):
        super().__init__(daemon=True)
        self.host = host
        self.online = False
        self.orientation = None   # orientação do app: 1/2 retrato, 3/4 paisagem
        self.screen = screen      # tamanho real em retrato: (largura, altura)
        self._ops = collections.deque()
        self._cond = threading.Condition()
        self._stop = False
        self._pressed = None

    def put(self, op, *args):
        """Enfileira uma operação; movimentos repetidos são colapsados."""
        with self._cond:
            if op == "move" and self._ops and self._ops[-1][0] == "move":
                self._ops[-1] = (op,) + args
            else:
                self._ops.append((op,) + args)
            self._cond.notify()

    def stop(self):
        with self._cond:
            self._stop = True
            self._cond.notify()


class ZXWorker(_WorkerBase):
    """Backend ZXTouch (iPhone): toques ao vivo, teclado e orientação."""

    def __init__(self, host, port, screen=None):
        super().__init__(host, screen or (PHONE_W, PHONE_H))
        self.port = port

    def run(self):
        zx = None
        while True:
            with self._cond:
                if self._stop:
                    break
                op = self._ops.popleft() if self._ops else None
                if op is None:
                    self._cond.wait(timeout=0.8 if zx is not None else 0.25)
                if self._stop:
                    break
                if op is None and self._ops:
                    op = self._ops.popleft()
            if zx is None:
                try:
                    zx = ZXTouch(self.host, self.port, timeout=1.0)
                    zx.connect()
                    self._update_screen(zx.screen_size())   # confirma que o tweak responde
                    self.online = True
                    self._read_orientation(zx)
                    if self._pressed is not None:
                        # solta um dedo que ficou preso se a conexão caiu no meio de um toque
                        zx.touch(TOUCH_UP, self._pressed[0], self._pressed[1])
                        self._pressed = None
                except Exception:
                    self.online = False
                    zx = None
                    time.sleep(0.3)
                    continue
            try:
                if op is None:
                    # ocioso: ping e atualização do tamanho real da tela/orientação
                    self._update_screen(zx.screen_size())
                    self._read_orientation(zx)
                else:
                    self._run_op(zx, op)
            except Exception:
                self.online = False
                # mantém a última orientação conhecida: numa queda breve o
                # toque seguinte ainda sai girado certo
                try:
                    zx.close()
                except Exception:
                    pass
                zx = None
                with self._cond:
                    self._ops.clear()      # descarta texto/movimento enfileirados durante a queda

    def _update_screen(self, size):
        try:
            w, h = float(size[0]), float(size[1])
        except Exception:
            return
        if w <= 0 or h <= 0:
            return
        if w > h:
            w, h = h, w          # painel em retrato
        self.screen = (int(round(w)), int(round(h)))

    def _read_orientation(self, zx):
        try:
            self.orientation = zx.screen_orientation()
        except Exception:
            pass                  # tweak sem essa consulta: mantém a última orientação

    def _run_op(self, zx, op):
        name = op[0]
        if name == "down":
            self._pressed = (op[1], op[2])
            zx.touch(TOUCH_DOWN, op[1], op[2])
        elif name == "move":
            self._pressed = (op[1], op[2])
            zx.touch(TOUCH_MOVE, op[1], op[2])
        elif name == "up":
            if op[3] > 0:
                time.sleep(op[3])
            self._pressed = None
            zx.touch(TOUCH_UP, op[1], op[2])
        elif name == "text":
            zx.insert_text(op[1])
        elif name == "delete":
            zx.delete_backspace(1)
        elif name == "home":
            zx.home()


class SshWorker(_WorkerBase):
    """Backend SSH + stouch (iPad 2): toque, arrasto e Home via Activator.

    O stouch não tem down/move/up separados: o worker guarda o início e o fim
    do arrasto e manda um comando de toque (clique) ou de arrasto ao soltar.
    Não há digitação nem consulta de orientação; a orientação vem do overlay.
    """

    def __init__(self, host, port=22, user="root", password=None, screen=None):
        super().__init__(host, screen or (IPAD_W, IPAD_H))
        self.port = port
        self.user = user
        self.password = password

    def run(self):
        ssh = None
        while True:
            with self._cond:
                if self._stop:
                    break
                op = self._ops.popleft() if self._ops else None
                if op is None:
                    self._cond.wait(timeout=0.8 if ssh is not None else 0.4)
                if self._stop:
                    break
                if op is None and self._ops:
                    op = self._ops.popleft()
            if ssh is None:
                try:
                    ssh = SshStouch(self.host, port=self.port, user=self.user,
                                    password=self.password)
                    ssh.connect()
                    ssh.ping()          # confirma que o stouch está instalado
                    self.online = True
                    self._pressed = None
                    with self._cond:
                        self._ops.clear()   # não repete cliques feitos durante a queda
                    continue
                except Exception:
                    self.online = False
                    if ssh is not None:
                        try:
                            ssh.close()
                        except Exception:
                            pass
                    ssh = None
                    self._pressed = None
                    with self._cond:
                        self._ops.clear()
                    time.sleep(0.5)
                    continue
            try:
                if op is None:
                    ssh.ping()
                else:
                    self._run_op(ssh, op)
            except Exception:
                self.online = False
                try:
                    ssh.close()
                except Exception:
                    pass
                ssh = None
                self._pressed = None
                with self._cond:
                    self._ops.clear()

    def _run_op(self, ssh, op):
        name = op[0]
        if name == "down":
            self._pressed = (op[1], op[2], None, None)
        elif name == "move":
            if self._pressed is not None:
                x0, y0, first, _last = self._pressed
                now = time.monotonic()
                self._pressed = (x0, y0, now if first is None else first, now)
        elif name == "up":
            pressed, self._pressed = self._pressed, None
            if pressed is None:
                return
            x0, y0, first, last = pressed
            x1, y1 = op[1], op[2]
            if first is None:
                ssh.tap(x0, y0)
            else:
                duration = max(0.08, min(1.5, last - first))
                ssh.swipe(x0, y0, x1, y1, duration)
        elif name == "home":
            ssh.home()
        # "text" e "delete": o stouch não digita; ignora.


# --------------------------------------------------------------------------
# Geometria da janela do UxPlay (via xdotool, XWayland).
# --------------------------------------------------------------------------
def _xdo(*args):
    out = subprocess.run(["xdotool", *args], capture_output=True, text=True, timeout=1.0).stdout
    return out


def find_uplay_video_rect(title, phone_w, phone_h, orientation=None):
    """Retorna (id_da_janela, QRect da área de vídeo, paisagem) do UxPlay, ou None.

    orientation é a orientação do app em primeiro plano no aparelho (1/2 =
    retrato, 3/4 = paisagem); sem ela, a orientação é deduzida da proporção da
    janela.
    """
    try:
        ids = [t for t in _xdo("search", "--name", title).split() if t.isdigit()]
    except Exception:
        return None
    for wid in ids:
        try:
            name = _xdo("getwindowname", wid).strip()
            if name != title:
                continue
            geo = _xdo("getwindowgeometry", "--shell", wid)
            d = {}
            for line in geo.splitlines():
                if "=" in line:
                    k, v = line.split("=", 1)
                    d[k.strip()] = v.strip()
            x, y, w, h = int(d["X"]), int(d["Y"]), int(d["WIDTH"]), int(d["HEIGHT"])
            win = int(wid)
        except Exception:
            continue
        if w <= 0 or h <= 0:
            continue
        if orientation in (1, 2):
            landscape = False
        elif orientation in (3, 4):
            landscape = True
        else:
            landscape = w > h
        log_w, log_h = (phone_h, phone_w) if landscape else (phone_w, phone_h)
        # xvimagesink mantém a proporção do vídeo e põe barras pretas se sobrar espaço.
        va = log_w / float(log_h)
        if w / float(h) > va:
            vw, vh = int(round(h * va)), h
            return win, QRect(x + (w - vw) // 2, y, vw, vh), landscape
        vw, vh = w, int(round(w / va))
        return win, QRect(x, y + (h - vh) // 2, vw, vh), landscape
    return None


def set_transient_parent(child_wid, parent_wid):
    """Marca o overlay (child_wid) como janela filha da janela do UxPlay (parent_wid).

    O gerenciador de janelas (KWin, X11) então mantém o overlay logo acima do
    UxPlay, mas abaixo das outras janelas que cobrem o vídeo. Sem isso, o
    overlay teria de ser "sempre por cima" e cobriria as outras janelas."""
    try:
        lib = ctypes.util.find_library("X11") or "libX11.so.6"
        x = ctypes.CDLL(lib)
        x.XOpenDisplay.restype = ctypes.c_void_p
        x.XOpenDisplay.argtypes = [ctypes.c_char_p]
        x.XSetTransientForHint.restype = ctypes.c_int
        x.XSetTransientForHint.argtypes = [ctypes.c_void_p, ctypes.c_ulong, ctypes.c_ulong]
        x.XSync.argtypes = [ctypes.c_void_p, ctypes.c_int]
        x.XCloseDisplay.argtypes = [ctypes.c_void_p]
        dpy = x.XOpenDisplay(None)
        if not dpy:
            return False
        try:
            ok = bool(x.XSetTransientForHint(dpy, ctypes.c_ulong(child_wid), ctypes.c_ulong(parent_wid)))
            x.XSync(dpy, 0)
            return ok
        finally:
            x.XCloseDisplay(dpy)
    except Exception:
        return False


# --------------------------------------------------------------------------
# Sobreposição transparente.
# --------------------------------------------------------------------------
class Overlay(QWidget):
    def __init__(self, host, port, title=UPLAY_TITLE, forced_rect=None, worker=None,
                 orientation=None):
        super().__init__()
        self.title = title
        self.forced_rect = forced_rect
        self.orientation_override = orientation
        self.phone_w, self.phone_h = PHONE_W, PHONE_H
        self.landscape = bool(forced_rect is not None and forced_rect.width() > forced_rect.height())
        self.worker = worker if worker is not None else ZXWorker(host, port)
        self._refresh_screen()
        self.worker.start()

        self.setWindowTitle("Controle iPhone/iPad")
        flags = Qt.WindowType.Window | Qt.WindowType.FramelessWindowHint
        if forced_rect is not None:
            # modo de teste (--rect): sem janela do UxPlay para ser "pai"
            flags |= Qt.WindowType.WindowStaysOnTopHint
        self.setWindowFlags(flags)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        # Aparece sem roubar o foco do teclado; o foco vem quando o usuário clica.
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)

        self._rect = None
        self._press = None
        self._moved = False
        self._down_at = 0.0
        self._last_paint_state = None
        self._overlay_wid = int(self.winId())
        self._transient_wid = None  # janela do UxPlay já registrada como WM_TRANSIENT_FOR
        self._fallback_wid = None   # janela do UxPlay para a qual o fallback raise_() já foi usado

        self._sync_timer = QTimer(self)
        self._sync_timer.timeout.connect(self._sync)
        self._sync_timer.start(350)
        self._repaint_timer = QTimer(self)
        self._repaint_timer.timeout.connect(self._repaint_if_changed)
        self._repaint_timer.start(100)
        self._sync()

    # --- posição/tamanho -------------------------------------------------
    def _refresh_screen(self):
        """Usa o tamanho real da tela informado pelo backend."""
        scr = getattr(self.worker, "screen", None)
        if not scr:
            return
        try:
            w, h = int(scr[0]), int(scr[1])
        except (TypeError, ValueError, IndexError):
            return
        if w <= 0 or h <= 0:
            return
        if w > h:
            w, h = h, w          # o painel é tratado em retrato (origem no topo)
        self.phone_w, self.phone_h = w, h

    def _orientation(self):
        if self.orientation_override is not None:
            return self.orientation_override
        return self.worker.orientation

    def _sync(self):
        self._refresh_screen()
        if self.forced_rect is not None:
            geo, uplay_wid = self.forced_rect, None
        else:
            # A janela do UxPlay pode estar em paisagem com um app retrato dentro
            # (barras pretas), então a orientação do vídeo vem do aparelho.
            if self.orientation_override is not None:
                orientation = self.orientation_override
            else:
                orientation = self.worker.orientation if self.worker.online else None
            found = find_uplay_video_rect(self.title, self.phone_w, self.phone_h, orientation)
            if found:
                uplay_wid, geo, self.landscape = found
            else:
                uplay_wid, geo = None, None
        if geo is None:
            if self._press is not None:
                # o vídeo sumiu no meio de um clique: solta o dedo no iPhone
                self.worker.put("up", self._press[0], self._press[1], 0.0)
                self._press = None
            if self.isVisible():
                self.hide()
            self._rect = None
            self._transient_wid = None
            self._fallback_wid = None
            return
        if geo != self._rect:
            self._rect = QRect(geo)
            self.setGeometry(self._rect)
        if not self.isVisible():
            self.show()
            # o Qt remapeia a janela e reaplica os hints dela ao mostrar;
            # o WM_TRANSIENT_FOR precisa ser registrado de novo depois disso
            self._transient_wid = None
        raise_once = False
        if uplay_wid is not None and self._transient_wid != uplay_wid:
            # Registra o overlay como janela filha do UxPlay: o gerenciador de
            # janelas o mantém acima do vídeo, mas abaixo das outras janelas
            # que cobrem o UxPlay (e ele sobe junto com o UxPlay).
            if set_transient_parent(self._overlay_wid, uplay_wid):
                self._transient_wid = uplay_wid
                self._fallback_wid = None
            elif self._fallback_wid != uplay_wid:
                # sem suporte a WM_TRANSIENT_FOR: garante que apareça uma vez
                # (não insiste a cada ciclo para não cobrir outras janelas)
                self._fallback_wid = uplay_wid
                raise_once = True
        if raise_once:
            self.raise_()

    def _repaint_if_changed(self):
        state = (bool(self.worker.online), self.hasFocus())
        if state != self._last_paint_state:
            self._last_paint_state = state
            self.update()

    # --- desenho ---------------------------------------------------------
    def paintEvent(self, _event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, False)
        w, h = self.width(), self.height()
        online = bool(self.worker.online)
        focused = self.hasFocus()
        if not online:
            col = QColor(230, 80, 80, 230)
        elif focused:
            col = QColor(80, 170, 255, 235)
        else:
            col = QColor(70, 215, 120, 220)
        p.setPen(QPen(col, 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(1, 1, w - 3, h - 3)
        p.end()

    # --- mouse -----------------------------------------------------------
    def _to_phone(self, pos):
        w = max(1, self.width())
        h = max(1, self.height())
        u = max(0.0, min(1.0, pos.x() / float(w)))
        v = max(0.0, min(1.0, pos.y() / float(h)))
        orientation = self._orientation()
        if not self.landscape:
            x, y = u * self.phone_w, v * self.phone_h
        elif orientation == 4:
            # paisagem com o botão Home à esquerda: a UI é girada 90° horário
            # em relação ao painel (retrato) usado pelo aparelho
            x, y = v * self.phone_w, (1.0 - u) * self.phone_h
        else:
            # paisagem com o botão Home à direita (orientação 3); sem orientação
            # conhecida (nunca conectou) o worker está offline e nem envia toques
            x, y = (1.0 - v) * self.phone_w, u * self.phone_h
        x = max(0.0, min(self.phone_w - 1.0, x))
        y = max(0.0, min(self.phone_h - 1.0, y))
        return x, y

    def mousePressEvent(self, event):
        if event.button() in (Qt.MouseButton.RightButton, Qt.MouseButton.MiddleButton):
            self.worker.put("home")
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        x, y = self._to_phone(event.position())
        self._press = (x, y)
        self._moved = False
        self._down_at = time.monotonic()
        self.worker.put("down", x, y)

    def mouseMoveEvent(self, event):
        if self._press is None:
            return
        x, y = self._to_phone(event.position())
        if not self._moved:
            if abs(x - self._press[0]) < 3 and abs(y - self._press[1]) < 3:
                return
            self._moved = True
        self.worker.put("move", x, y)

    def mouseReleaseEvent(self, event):
        if event.button() != Qt.MouseButton.LeftButton or self._press is None:
            return
        x, y = self._to_phone(event.position())
        if not self._moved:
            x, y = self._press          # toque: usa o ponto exato do clique
        elapsed_ms = (time.monotonic() - self._down_at) * 1000.0
        wait = max(0.0, (MIN_TAP_MS - elapsed_ms) / 1000.0)
        self.worker.put("up", x, y, wait)
        self._press = None

    # --- teclado ---------------------------------------------------------
    def keyPressEvent(self, event):
        key = event.key()
        if key == Qt.Key.Key_Q and (event.modifiers() & Qt.KeyboardModifier.ControlModifier):
            self.close()
            QApplication.quit()
            return
        if key == Qt.Key.Key_Escape:
            self.clearFocus()
            return
        if key == Qt.Key.Key_Backspace:
            self.worker.put("delete")
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Tab):
            # ZXTouch não aceita CR/LF no texto; Enter fica sem efeito por enquanto.
            return
        text = event.text()
        if text and text.isprintable():
            self.worker.put("text", text)

    def _nudge_repaint(self):
        self._last_paint_state = None

    def focusInEvent(self, event):
        self._nudge_repaint()
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        self._nudge_repaint()
        super().focusOutEvent(event)

    def closeEvent(self, event):
        if self._press is not None:
            self.worker.put("up", self._press[0], self._press[1], 0.0)
            self._press = None
            time.sleep(0.15)          # deixa o Worker enviar o TOUCH_UP antes de parar
        self.worker.stop()
        super().closeEvent(event)


def parse_rect(text):
    try:
        x, y, w, h = (int(v) for v in text.split(","))
    except ValueError:
        raise argparse.ArgumentTypeError("use X,Y,L,A com 4 numeros inteiros, ex.: 1700,100,750,1334")
    if w <= 0 or h <= 0:
        raise argparse.ArgumentTypeError("largura e altura devem ser positivas")
    return QRect(x, y, w, h)


def parse_screen(text):
    try:
        w, h = (int(v) for v in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("use LARGURAxALTURA, ex.: 768x1024")
    if w <= 0 or h <= 0:
        raise argparse.ArgumentTypeError("largura e altura devem ser positivas")
    return w, h


def main():
    ap = argparse.ArgumentParser(description="Janela de controle sobre o vídeo do UxPlay")
    ap.add_argument("--iphone", "--ipad", dest="host", default=None,
                    help="IP do aparelho: iPhone (backend zx) ou iPad (backend ssh); "
                         "padrão: IPHONE_IP/IPAD_IP ou 192.168.1.123")
    ap.add_argument("--port", type=int, default=6000, help="porta do ZXTouch (backend zx; padrão: 6000)")
    ap.add_argument("--backend", choices=("zx", "ssh"), default="zx",
                    help="zx = ZXTouch no iPhone (padrão); ssh = stouch no iPad via SSH")
    ap.add_argument("--ssh-port", type=int, default=22, help="porta do SSH (backend ssh; padrão: 22)")
    ap.add_argument("--ssh-user", default="root", help="usuário do SSH (padrão: root)")
    ap.add_argument("--ssh-password", default=os.environ.get("IPAD_PASSWORD"),
                    help="senha do SSH (padrão: variável IPAD_PASSWORD ou chave SSH)")
    ap.add_argument("--screen", default=None, type=parse_screen,
                    help="tamanho real da tela em retrato, LARGURAxALTURA (backend ssh; "
                         "padrão 768x1024 do iPad 2; no zx vem do aparelho)")
    ap.add_argument("--orientation", choices=("auto", "1", "3", "4"), default="auto",
                    help="orientação no backend ssh: auto (padrão), 1 retrato, "
                         "3 paisagem Home à direita, 4 paisagem Home à esquerda")
    ap.add_argument("--title", default=UPLAY_TITLE, help="título da janela do UxPlay")
    ap.add_argument("--rect", default=None, type=parse_rect,
                    help="área fixa X,Y,L,A (teste; não segue o UxPlay)")
    args = ap.parse_args()
    if args.backend != "ssh" and args.orientation != "auto":
        ap.error("--orientation só se aplica ao backend ssh")

    host = args.host or os.environ.get(
        "IPAD_IP" if args.backend == "ssh" else "IPHONE_IP", "192.168.1.123")
    if args.backend == "ssh":
        worker = SshWorker(host, port=args.ssh_port, user=args.ssh_user,
                           password=args.ssh_password,
                           screen=args.screen or (IPAD_W, IPAD_H))
        orientation = None if args.orientation == "auto" else int(args.orientation)
    else:
        worker = ZXWorker(host, args.port, screen=args.screen)
        orientation = None

    app = QApplication(sys.argv[:1])
    app.setApplicationName("UxPlay Control")
    ov = Overlay(host, args.port, title=args.title, forced_rect=args.rect,
                 worker=worker, orientation=orientation)
    ov.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
