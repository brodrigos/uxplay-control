#!/usr/bin/env python3
"""Linha de comando rápida para o ZXTouch do iPhone.

Exemplos:
  ./zxctl.py info                     # tamanho da tela e dados do aparelho
  ./zxctl.py tap 375 700              # um toque em (375, 700) px da tela do iPhone
  ./zxctl.py swipe 375 1200 375 400   # arrasta de cima para baixo
  ./zxctl.py type "ola mundo"         # digita no campo em foco
  ./zxctl.py backspace 3              # apaga 3 caracteres
  ./zxctl.py home                     # volta para a tela inicial
  ./zxctl.py open com.apple.mobilesafari
"""
import argparse
import sys
import time

from zx import ZXTouch, ZXTouchError


def main():
    ap = argparse.ArgumentParser(description="Controle básico do iPhone via ZXTouch")
    ap.add_argument("--iphone", default="192.168.1.123", help="IP do iPhone (Wi-Fi)")
    ap.add_argument("--port", type=int, default=6000)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info")
    p = sub.add_parser("tap")
    p.add_argument("x", type=float)
    p.add_argument("y", type=float)
    p.add_argument("--hold-ms", type=int, default=45)
    p = sub.add_parser("swipe")
    p.add_argument("x0", type=float)
    p.add_argument("y0", type=float)
    p.add_argument("x1", type=float)
    p.add_argument("y1", type=float)
    p.add_argument("--ms", type=int, default=250)
    p = sub.add_parser("type")
    p.add_argument("text")
    p = sub.add_parser("backspace")
    p.add_argument("count", type=int, nargs="?", default=1)
    sub.add_parser("home")
    p = sub.add_parser("open")
    p.add_argument("bundle_id")
    args = ap.parse_args()

    try:
        zx = ZXTouch(args.iphone, args.port)
        zx.connect()
        if args.cmd == "info":
            w, h = zx.screen_size()
            print("tela: %dx%d px" % (w, h))
            print("aparelho:", zx.device_info())
        elif args.cmd == "tap":
            zx.tap(args.x, args.y, hold_ms=args.hold_ms)
            print("toque em (%g, %g)" % (args.x, args.y))
        elif args.cmd == "swipe":
            zx.drag(args.x0, args.y0, args.x1, args.y1, duration_ms=args.ms)
            print("arrasto de (%g,%g) ate (%g,%g)" % (args.x0, args.y0, args.x1, args.y1))
        elif args.cmd == "type":
            t0 = time.monotonic()
            zx.insert_text(args.text)
            dt = time.monotonic() - t0
            typed = sum(1 for c in args.text if c not in "\r\n")
            print("digitados %d caracteres em %.2f s" % (typed, dt))
        elif args.cmd == "backspace":
            zx.delete_backspace(args.count)
            print("apagados %d caracteres" % args.count)
        elif args.cmd == "home":
            zx.home()
            print("Home")
        elif args.cmd == "open":
            zx.switch_to_app(args.bundle_id)
            print("aberto", args.bundle_id)
        zx.close()
        return 0
    except ZXTouchError as exc:
        print("erro:", exc, file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
