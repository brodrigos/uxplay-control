#!/usr/bin/env python3
"""Linha de comando para o backend SSH + stouch do iPad (SimulateTouch).

Exemplos:
  ./sshctl.py --ipad 192.168.1.50 ping
  ./sshctl.py --ipad 192.168.1.50 --password alpine tap 384 512
  ./sshctl.py --ipad 192.168.1.50 --password alpine swipe 384 800 384 300
  ./sshctl.py --ipad 192.168.1.50 --password alpine home

As coordenadas são pixels do painel em retrato (768x1024 no iPad 2), com
origem no canto superior esquerdo.
"""
import argparse
import os
import sys

from ssh_stouch import SshStouch, SshStouchError


def main():
    ap = argparse.ArgumentParser(description="Controle do iPad via SSH + stouch (SimulateTouch)")
    ap.add_argument("--ipad", default=os.environ.get("IPAD_IP", "192.168.1.123"), help="IP do iPad (Wi-Fi)")
    ap.add_argument("--port", type=int, default=22, help="porta do SSH (padrao: 22)")
    ap.add_argument("--user", default="root", help="usuário do SSH (padrão: root)")
    ap.add_argument("--password", default=os.environ.get("IPAD_PASSWORD"),
                    help="senha do SSH (padrão: variável IPAD_PASSWORD ou chave SSH)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("ping")
    p = sub.add_parser("tap")
    p.add_argument("x", type=float)
    p.add_argument("y", type=float)
    p = sub.add_parser("swipe")
    p.add_argument("x0", type=float)
    p.add_argument("y0", type=float)
    p.add_argument("x1", type=float)
    p.add_argument("y1", type=float)
    p.add_argument("--ms", type=int, default=250)
    sub.add_parser("home")
    args = ap.parse_args()

    ssh = SshStouch(args.ipad, port=args.port, user=args.user, password=args.password)
    try:
        ssh.connect()
        ssh.ping()
        if args.cmd == "ping":
            print("SSH conectado e stouch encontrado em %s" % args.ipad)
        elif args.cmd == "tap":
            ssh.tap(args.x, args.y)
            print("toque em (%g, %g)" % (args.x, args.y))
        elif args.cmd == "swipe":
            ssh.swipe(args.x0, args.y0, args.x1, args.y1, duration=args.ms / 1000.0)
            print("arrasto de (%g,%g) ate (%g,%g)" % (args.x0, args.y0, args.x1, args.y1))
        elif args.cmd == "home":
            ssh.home()
            print("Home")
        return 0
    except SshStouchError as exc:
        print("erro:", exc, file=sys.stderr)
        return 1
    finally:
        ssh.close()


if __name__ == "__main__":
    sys.exit(main())
