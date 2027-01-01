#!/usr/bin/env python3
"""Backend SSH + stouch (SimulateTouch) para o iPad 2 com jailbreak.

O iPad 2 para no iOS 9.3.6 (32 bits), que não roda o ZXTouch. Nesse aparelho o
controle usa o tweak SimulateTouch (pacote kr.iolate.simulatetouch) através do
comando `stouch`, executado por SSH (OpenSSH do Cydia), em iOS 8.4.1 ou
9.3.5/9.3.6.

Comandos usados (coordenadas em pixels do painel em retrato, origem no canto
superior esquerdo; o overlay converte a posição do vídeo para essas
coordenadas):
  stouch touch X Y                       toque
  stouch swipe X0 Y0 X1 Y1 DURACAO       arrasto (duração em segundos)
  activator send libactivator.system.homebutton    Home (pressiona e solta)

O SimulateTouch 0.7-17 do BigBoss não tem o comando `button`; o Home usa o
Activator (pacote libactivator, listener libactivator.system.homebutton). Sem o
Activator, o backend tenta `stouch button 1 1 ; sleep 0.1 ; stouch button 1 0`
(versões antigas do SimulateTouch).

O stouch não digita texto: o backend só faz toque, arrasto e Home.

A sessão SSH fica aberta numa shell remota; cada comando é uma linha enviada
pela entrada padrão e o fim de cada comando é marcado por __UXC_DONE__ <código>.
"""
import atexit
import os
import select
import shutil
import subprocess
import tempfile
import time

READY = "__UXC_READY__"
DONE = "__UXC_DONE__"

# Shell remota: lê uma linha por comando e marca o fim com o código de saída.
_REMOTE_LOOP = (
    "sh -c 'PATH=/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin:$PATH; export PATH; "
    "echo " + READY + "; "
    "while IFS= read -r line; do eval \"$line\"; echo \"" + DONE + " $?\"; done'"
)

ASKPASS = "#!/bin/sh\nprintf '%s\\n' \"$UXC_SSH_PASSWORD\"\n"

_ASKPASS_FILES = set()


def _cleanup_askpass_files():
    for path in list(_ASKPASS_FILES):
        try:
            os.unlink(path)
        except OSError:
            pass
    _ASKPASS_FILES.clear()


atexit.register(_cleanup_askpass_files)


class SshStouchError(RuntimeError):
    pass


class SshStouch:
    """Conexão SSH persistente que executa o stouch no iPad."""

    def __init__(self, host, port=22, user="root", password=None, timeout=5.0):
        self.host = host
        self.port = int(port)
        self.user = user
        self.password = password
        self.timeout = float(timeout)
        self._proc = None
        self._buf = b""
        self._askpass = None

    # --- conexão ---------------------------------------------------------
    def connect(self):
        self.close()
        ssh = shutil.which("ssh")
        if not ssh:
            raise SshStouchError("ssh não encontrado no PATH")
        env = dict(os.environ)
        env["LC_ALL"] = "C"
        argv = [
            ssh, "-T", "-p", str(self.port),
            "-o", "ConnectTimeout=%d" % max(1, int(self.timeout)),
            "-o", "ServerAliveInterval=5",
            "-o", "ServerAliveCountMax=3",
            "-o", "StrictHostKeyChecking=no",
            "-o", "UserKnownHostsFile=/dev/null",
            "-o", "LogLevel=ERROR",
            "-o", "NumberOfPasswordPrompts=1",
            # O OpenSSH do iOS 9 (6.7p1) só tem chave de host ssh-rsa; clientes
            # novos (OpenSSH 8.8+) desativam ssh-rsa por padrão.
            "-o", "HostKeyAlgorithms=+ssh-rsa",
            "-o", "PubkeyAcceptedKeyTypes=+ssh-rsa",
        ]
        if self.password is None:
            # sem senha: usa só chave/agente (não pergunta nada no terminal)
            argv += ["-o", "BatchMode=yes"]
        else:
            env["SSH_ASKPASS"] = self._make_askpass()
            env["SSH_ASKPASS_REQUIRE"] = "force"
            env.setdefault("DISPLAY", ":0")
            env["UXC_SSH_PASSWORD"] = self.password
            argv += ["-o", "PreferredAuthentications=publickey,password,keyboard-interactive"]
        argv += ["%s@%s" % (self.user, self.host), _REMOTE_LOOP]
        try:
            self._proc = subprocess.Popen(
                argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT, env=env, bufsize=0,
                start_new_session=True)
        except OSError as exc:
            raise SshStouchError("não consegui rodar o ssh: %s" % (exc,)) from exc
        self._buf = b""
        try:
            self._wait_for(READY, self.timeout + 3.0)
        except Exception:
            self.close()
            raise

    def _make_askpass(self):
        self._remove_askpass()
        fd, path = tempfile.mkstemp(prefix="uxc-askpass-")
        try:
            os.write(fd, ASKPASS.encode("ascii"))
        finally:
            os.close(fd)
        os.chmod(path, 0o700)
        _ASKPASS_FILES.add(path)
        self._askpass = path
        return path

    def _remove_askpass(self):
        path, self._askpass = self._askpass, None
        if path:
            _ASKPASS_FILES.discard(path)
            try:
                os.unlink(path)
            except OSError:
                pass

    # --- leitura/escrita na sessão --------------------------------------
    def _read_line(self, deadline):
        proc = self._proc
        if proc is None:
            raise SshStouchError("SSH não conectado")
        fd = proc.stdout.fileno()
        while b"\n" not in self._buf:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise SshStouchError("tempo esgotado falando com o iPad")
            try:
                ready, _, _ = select.select([fd], [], [], remaining)
            except (OSError, ValueError) as exc:
                raise SshStouchError("erro lendo a conexão SSH: %s" % (exc,)) from exc
            if not ready:
                raise SshStouchError("tempo esgotado falando com o iPad")
            try:
                chunk = os.read(fd, 4096)
            except OSError as exc:
                raise SshStouchError("erro lendo a conexão SSH: %s" % (exc,)) from exc
            if not chunk:
                raise SshStouchError("a conexão SSH foi fechada")
            self._buf += chunk
        line, self._buf = self._buf.split(b"\n", 1)
        return line.decode("utf-8", "replace").strip()

    def _wait_for(self, prefix, timeout):
        deadline = time.monotonic() + timeout
        extra = []
        while True:
            try:
                line = self._read_line(deadline)
            except SshStouchError as exc:
                if extra:
                    raise SshStouchError("%s (%s)" % (exc, " | ".join(extra[-3:]))) from exc
                raise
            if line.startswith(prefix):
                return line
            if line:
                extra.append(line)
                del extra[:-5]

    def _command(self, command, timeout=None):
        proc = self._proc
        if proc is None or proc.poll() is not None:
            raise SshStouchError("SSH não conectado")
        try:
            proc.stdin.write(command.encode("utf-8") + b"\n")
            proc.stdin.flush()
        except (OSError, ValueError) as exc:
            raise SshStouchError("falha ao enviar comando: %s" % (exc,)) from exc
        line = self._wait_for(DONE, timeout if timeout is not None else self.timeout)
        parts = line.split()
        try:
            code = int(parts[1])
        except (IndexError, ValueError):
            code = 1
        if code != 0:
            raise SshStouchError("comando falhou (código %d): %s" % (code, command))

    # --- comandos --------------------------------------------------------
    def ping(self, timeout=None):
        """Confirma que a sessão SSH está viva e que o stouch existe."""
        self._command("command -v stouch >/dev/null 2>&1", timeout=timeout)

    @staticmethod
    def _coord(value):
        return int(round(float(value)))

    @staticmethod
    def _seconds(value):
        return max(0.05, min(2.0, float(value)))

    def tap(self, x, y):
        self._command("stouch touch %d %d" % (self._coord(x), self._coord(y)))

    def swipe(self, x0, y0, x1, y1, duration=0.25):
        self._command("stouch swipe %d %d %d %d %.2f" % (
            self._coord(x0), self._coord(y0), self._coord(x1), self._coord(y1),
            self._seconds(duration)))

    def home(self):
        # SimulateTouch 0.7-17 (BigBoss) não tem "button": usa o Activator.
        self._command(
            "if command -v activator >/dev/null 2>&1 && "
            "activator send libactivator.system.homebutton; then :; "
            "else stouch button 1 1; sleep 0.1; stouch button 1 0; fi")

    def close(self):
        proc, self._proc = self._proc, None
        self._buf = b""
        if proc is not None:
            try:
                if proc.poll() is None:
                    try:
                        proc.stdin.write(b"exit\n")
                        proc.stdin.flush()
                    except (OSError, ValueError):
                        pass
                    try:
                        proc.wait(timeout=0.5)
                    except subprocess.TimeoutExpired:
                        proc.kill()
                        try:
                            proc.wait(timeout=0.5)
                        except subprocess.TimeoutExpired:
                            pass
            finally:
                for stream in (proc.stdin, proc.stdout):
                    try:
                        stream.close()
                    except Exception:
                        pass
        self._remove_askpass()
