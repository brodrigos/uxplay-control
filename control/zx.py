#!/usr/bin/env python3
"""Cliente mínimo para o tweak ZXTouch, que roda no SpringBoard do iPhone
(jailbreak) e escuta na porta TCP 6000.

Protocolo (texto, cada comando termina com CR LF):
  - Os 2 primeiros caracteres são o tipo da tarefa (2 dígitos).
  - Toque  : "10" + "<n><tipo><dedo:02><x*10:05><y*10:05>..."  (tipo: 1=desce, 2=move, 0=sobe;
             até 9 dedos por comando; x/y em pixels da tela, ex.: 0..750 x 0..1334)
  - Teclado: "24" + "<subtarefa>;;<conteúdo>"
             (1=inserir texto, 2=teclado virtual 1=esconde/2=mostra, 4=apagar N caracteres)
  - Processo: "11" + "<bundle id>"   (traz o app para frente; "com.apple.springboard" = Home)
  - Info   : "25" + "<subtarefa>"    (1=tamanho da tela, 2=orientação, 30=nome/versão/modelo/ID)
  - Resposta: "0;;..." = ok, "-1;;erro" = falha. Toque não gera resposta.
"""
import socket
import threading
import time

TOUCH_UP = 0
TOUCH_DOWN = 1
TOUCH_MOVE = 2

TASK_TOUCH = "10"
TASK_APP = "11"
TASK_KEYBOARD = "24"
TASK_INFO = "25"

KB_INSERT_TEXT = "1"
KB_VIRTUAL_KEYBOARD = "2"
KB_DELETE = "4"

INFO_SCREEN_SIZE = "1"
INFO_SCREEN_ORIENTATION = "2"
INFO_DEVICE = "30"


class ZXTouchError(RuntimeError):
    pass


class ZXTouch:
    """Conexão TCP com o ZXTouch do iPhone."""

    def __init__(self, host, port=6000, timeout=2.0):
        self.host = host
        self.port = port
        self.timeout = timeout
        self._sock = None
        self._buf = b""
        self._lock = threading.Lock()

    # --- conexão ---------------------------------------------------------
    def connect(self):
        with self._lock:
            self._close_locked()
            try:
                s = socket.create_connection((self.host, self.port), timeout=self.timeout)
            except OSError as exc:
                raise ZXTouchError("não conectou em %s:%s (%s)" % (self.host, self.port, exc)) from exc
            s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            s.settimeout(self.timeout)
            self._sock = s

    def close(self):
        with self._lock:
            self._close_locked()

    def _close_locked(self):
        if self._sock is not None:
            try:
                self._sock.close()
            except OSError:
                pass
            self._sock = None
        self._buf = b""

    @property
    def connected(self):
        return self._sock is not None

    # --- envio/recepção --------------------------------------------------
    def _send_locked(self, payload):
        if self._sock is None:
            raise ZXTouchError("sem conexão com o ZXTouch")
        try:
            self._sock.sendall(payload.encode("utf-8") + b"\r\n")
        except OSError as exc:
            self._close_locked()
            raise ZXTouchError("falha ao enviar: %s" % (exc,)) from exc

    def _recv_line_locked(self):
        while b"\n" not in self._buf:
            try:
                chunk = self._sock.recv(4096)
            except OSError as exc:
                self._close_locked()
                raise ZXTouchError("falha ao receber: %s" % (exc,)) from exc
            if not chunk:
                self._close_locked()
                raise ZXTouchError("o iPhone fechou a conexão")
            self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        return line.rstrip(b"\r").decode("utf-8", "replace")

    def _notify(self, payload):
        """Comando sem resposta (toque)."""
        with self._lock:
            self._send_locked(payload)

    def _request(self, payload):
        """Comando com resposta; devolve a linha de resposta do iPhone."""
        with self._lock:
            self._send_locked(payload)
            return self._recv_line_locked()

    @staticmethod
    def _ok(reply):
        if reply.startswith("0"):
            return reply[1:].lstrip(";").split(";;")
        raise ZXTouchError("iPhone respondeu: %s" % reply)

    # --- toque -----------------------------------------------------------
    @staticmethod
    def _event(kind, finger, x, y):
        x10 = max(0, min(99999, int(round(x * 10))))
        y10 = max(0, min(99999, int(round(y * 10))))
        return "%d%02d%05d%05d" % (int(kind), int(finger), x10, y10)

    def touch(self, kind, x, y, finger=1):
        self._notify(TASK_TOUCH + "1" + self._event(kind, finger, x, y))

    def touches(self, events):
        """Vários dedos de uma vez: [(kind, finger, x, y), ...] (máx. 9)."""
        body = "".join(self._event(k, f, x, y) for k, f, x, y in events[:9])
        self._notify(TASK_TOUCH + str(len(events[:9])) + body)

    def tap(self, x, y, hold_ms=45):
        self.touch(TOUCH_DOWN, x, y)
        time.sleep(hold_ms / 1000.0)
        self.touch(TOUCH_UP, x, y)

    def drag(self, x0, y0, x1, y1, duration_ms=250, steps=12):
        self.touch(TOUCH_DOWN, x0, y0)
        t0 = time.monotonic()
        total = duration_ms / 1000.0
        for i in range(1, steps + 1):
            f = i / float(steps)
            time.sleep(max(0.0, total * f - (time.monotonic() - t0)))
            self.touch(TOUCH_MOVE, x0 + (x1 - x0) * f, y0 + (y1 - y0) * f)
        time.sleep(0.02)
        self.touch(TOUCH_UP, x1, y1)

    # --- teclado ---------------------------------------------------------
    def insert_text(self, text):
        """Digita texto no campo em foco do iPhone (um caractere por comando)."""
        for ch in text:
            if ch in "\r\n":
                continue
            self._request(TASK_KEYBOARD + KB_INSERT_TEXT + ";;" + ch)

    def delete_backspace(self, count=1):
        self._request(TASK_KEYBOARD + KB_DELETE + ";;" + str(int(count)))

    def show_keyboard(self):
        self._request(TASK_KEYBOARD + KB_VIRTUAL_KEYBOARD + ";;2")

    def hide_keyboard(self):
        self._request(TASK_KEYBOARD + KB_VIRTUAL_KEYBOARD + ";;1")

    # --- apps / informações ----------------------------------------------
    def switch_to_app(self, bundle_id):
        self._request(TASK_APP + bundle_id)

    def home(self):
        self.switch_to_app("com.apple.springboard")

    def screen_size(self):
        parts = self._ok(self._request(TASK_INFO + INFO_SCREEN_SIZE))
        return float(parts[0]), float(parts[1])

    def screen_orientation(self):
        """Orientação do app em primeiro plano: 1/2 = retrato, 3/4 = paisagem
        (3 = botão Home à direita, 4 = botão Home à esquerda)."""
        parts = self._ok(self._request(TASK_INFO + INFO_SCREEN_ORIENTATION))
        return int(float(parts[0]))

    def device_info(self):
        parts = self._ok(self._request(TASK_INFO + INFO_DEVICE))
        return {
            "name": parts[0] if len(parts) > 0 else "",
            "system": parts[1] if len(parts) > 1 else "",
            "version": parts[2] if len(parts) > 2 else "",
            "model": parts[3] if len(parts) > 3 else "",
        }
