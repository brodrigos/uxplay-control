#!/usr/bin/env bash
# Gera o AppImage do UxPlay Control (Linux x86_64).
#
# Uso: bash scripts/build-appimage.sh [versao]
#   versao   padrao 1.1.0
# Saida: dist/UxPlay-Control-<versao>-x86_64.AppImage
#
# Variaveis opcionais:
#   APPIMAGETOOL=/caminho/appimagetool     usa um appimagetool ja baixado
#   BUILD_DIR=/tmp/uxplay-control-build    pasta de trabalho
#
# O script baixa um CPython portatil (python-build-standalone) e o PyQt6 do
# PyPI, entao nao usa o Python nem o Qt do sistema. Precisa de: bash, curl,
# tar, ldd e xdotool instalado (para empacotar o binario do xdotool).
set -euo pipefail

VERSION="${1:-${VERSION:-1.1.0}}"
ARCH="x86_64"
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BUILD="${BUILD_DIR:-/tmp/uxplay-control-build}"
DIST="$ROOT/dist"

PBS_TAG="20261215"
PBS_FILE="cpython-3.12.16%2B${PBS_TAG}-x86_64-unknown-linux-gnu-install_only_stripped.tar.gz"
PBS_URL="https://github.com/astral-sh/python-build-standalone/releases/download/${PBS_TAG}/${PBS_FILE}"
PYQT_VERSION="6.12.1"
APPIMAGETOOL_URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"

mkdir -p "$BUILD" "$DIST"
cd "$BUILD"

# 1. Python portatil ---------------------------------------------------------
if [ ! -x "$BUILD/python/bin/python3.12" ]; then
  echo ">> baixando Python portatil (python-build-standalone $PBS_TAG)"
  curl -fsSL --retry 2 -o pbs.tar.gz "$PBS_URL"
  tar xzf pbs.tar.gz
  rm -f pbs.tar.gz
fi
PY="$BUILD/python/bin/python3.12"
SITE="$BUILD/python/lib/python3.12/site-packages"

# 2. PyQt6 (os wheels do PyPI trazem o Qt 6 junto) ---------------------------
if [ ! -f "$SITE/PyQt6/Qt6/plugins/platforms/libqxcb.so" ]; then
  echo ">> instalando PyQt6 $PYQT_VERSION"
  "$PY" -m pip install --no-cache-dir --disable-pip-version-check "PyQt6==$PYQT_VERSION"
fi

# 3. AppDir ------------------------------------------------------------------
APPDIR="$BUILD/AppDir"
rm -rf "$APPDIR"
mkdir -p "$APPDIR/usr/bin" "$APPDIR/usr/lib" "$APPDIR/usr/share/uxplay-control"

# 3a. Python + biblioteca padrao, sem pip/testes/tkinter
cp -a "$BUILD/python/lib/python3.12" "$APPDIR/usr/lib/python3.12"
STD="$APPDIR/usr/lib/python3.12"
rm -rf "$STD/test" "$STD/idlelib" "$STD/tkinter" "$STD/turtledemo" "$STD/ensurepip" \
       "$STD/pydoc_data" "$STD/config-3.12-x86_64-linux-gnu"
rm -f "$STD/lib-dynload"/_tkinter*.so
find "$STD/site-packages" -mindepth 1 -maxdepth 1 -exec rm -rf {} +
install -m 0755 "$BUILD/python/bin/python3.12" "$APPDIR/usr/bin/python3.12"
ln -sf python3.12 "$APPDIR/usr/bin/python3"

# 3b. PyQt6: so QtCore, QtGui, QtWidgets, sip e o Qt6 que eles usam
PYQT_DST="$STD/site-packages/PyQt6"
mkdir -p "$PYQT_DST"
SRC="$SITE/PyQt6"
cp -a "$SRC/__init__.py" "$SRC/QtCore.abi3.so" "$SRC/QtGui.abi3.so" "$SRC/QtWidgets.abi3.so" "$PYQT_DST/"
cp -a "$SRC"/sip.cpython-*.so "$PYQT_DST/"
cp -a "$SRC/Qt6" "$PYQT_DST/Qt6"
rm -rf "$PYQT_DST/Qt6/qml" "$PYQT_DST/Qt6/translations" "$PYQT_DST/Qt6/qsci"
PLUGDIR="$PYQT_DST/Qt6/plugins"
KEEP_PLUGINS="
platforms/libqxcb.so
platforms/libqminimal.so
platforms/libqoffscreen.so
xcbglintegrations/libqxcb-glx-integration.so
xcbglintegrations/libqxcb-egl-integration.so
platforminputcontexts/libcomposeplatforminputcontextplugin.so
platforminputcontexts/libibusplatforminputcontextplugin.so
"
for d in "$PLUGDIR"/*/; do
  for f in "$d"*; do
    [ -f "$f" ] || continue
    rel="${f#$PLUGDIR/}"
    keep=0
    for k in $KEEP_PLUGINS; do
      [ "$rel" = "$k" ] && keep=1
    done
    [ "$keep" = 0 ] && rm -f "$f"
  done
done
find "$PLUGDIR" -type d -empty -delete

# 3c. xdotool (usado para achar a janela do UxPlay)
XDOTOOL="$(command -v xdotool || true)"
if [ -n "$XDOTOOL" ]; then
  install -m 0755 "$XDOTOOL" "$APPDIR/usr/bin/xdotool"
  XDO="$(ldd "$XDOTOOL" | awk '/libxdo\\.so/ {print $3; exit}')"
  if [ -n "$XDO" ]; then
    cp -L "$XDO" "$APPDIR/usr/lib/$(basename "$XDO")"
  else
    echo "aviso: libxdo nao encontrada; o xdotool empacotado pode nao funcionar"
  fi
else
  echo "aviso: xdotool nao instalado no sistema; o AppImage vai usar o xdotool do PATH"
fi

# 3d. bibliotecas do sistema que faltam (X11, xcb, glib, ...)
"$PY" "$ROOT/scripts/collect-libs.py" "$APPDIR"

# 3e. aplicativo, AppRun, .desktop e icone
install -m 0644 "$ROOT/control/overlay.py" "$ROOT/control/zx.py" "$ROOT/control/zxctl.py" \
  "$ROOT/control/ssh_stouch.py" "$ROOT/control/sshctl.py" \
  "$APPDIR/usr/share/uxplay-control/"
install -m 0755 "$ROOT/packaging/AppRun" "$APPDIR/AppRun"
install -m 0644 "$ROOT/packaging/uxplay-control.desktop" "$APPDIR/uxplay-control.desktop"

# 3f. icone 256x256 gerado do SVG com o Qt do build (offscreen)
QT_QPA_PLATFORM=offscreen "$PY" - "$ROOT/packaging/uxplay-control.svg" "$APPDIR/uxplay-control.png" <<'PYEOF'
import sys
from PyQt6.QtCore import QSize, Qt
from PyQt6.QtGui import QImage, QPainter
from PyQt6.QtSvg import QSvgRenderer

src, dst = sys.argv[1], sys.argv[2]
img = QImage(QSize(256, 256), QImage.Format.Format_ARGB32)
img.fill(Qt.GlobalColor.transparent)
painter = QPainter(img)
QSvgRenderer(src).render(painter)
painter.end()
if not img.save(dst, "PNG"):
    sys.exit("nao consegui salvar o icone %s" % dst)
PYEOF

# 4. AppImage ----------------------------------------------------------------
TOOL="${APPIMAGETOOL:-}"
if [ -z "$TOOL" ]; then
  if command -v appimagetool >/dev/null 2>&1; then
    TOOL="$(command -v appimagetool)"
  else
    TOOL="$BUILD/appimagetool-x86_64.AppImage"
    [ -x "$TOOL" ] || curl -fsSL -o "$TOOL" "$APPIMAGETOOL_URL"
    chmod +x "$TOOL"
  fi
fi
OUT="$DIST/UxPlay-Control-${VERSION}-x86_64.AppImage"
rm -f "$OUT"
echo ">> gerando $OUT"
ARCH="$ARCH" VERSION="$VERSION" "$TOOL" --no-appstream "$APPDIR" "$OUT"
echo ">> pronto: $OUT ($(du -h "$OUT" | cut -f1))"
