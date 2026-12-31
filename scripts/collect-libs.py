#!/usr/bin/env python3
"""Copia as bibliotecas do sistema necessarias para a AppDir do UxPlay Control.

Uso: collect-libs.py <AppDir>

A AppDir ja deve conter (montada por build-appimage.sh):
  usr/bin/python3.12, usr/bin/xdotool, usr/lib/libxdo.so.4,
  usr/lib/python3.12/ (stdlib + site-packages/PyQt6 com Qt6/lib e Qt6/plugins).

O script:
  1. descobre, por ldd, quais bibliotecas de PyQt6/Qt6/lib sao mesmo usadas
     pelos modulos do PyQt6, pelo sip e pelos plugins; apaga as outras;
  2. copia do sistema as bibliotecas que faltam (libX11, libxcb*, libxkbcommon*,
     glib, dbus, ...), pulando as que todo Linux desktop fornece (glibc,
     libstdc++, libgcc_s, drivers OpenGL/Vulkan, fontconfig/freetype).
"""
import os
import re
import shutil
import subprocess
import sys

EXCLUDE = re.compile(
    r"^(ld-linux.*"
    r"|libc\.so.*|libm\.so.*|libmvec\.so.*|libpthread\.so.*|libdl\.so.*|librt\.so.*"
    r"|libresolv\.so.*|libutil\.so.*|libnsl\.so.*|libanl\.so.*|libBrokenLocale\.so.*"
    r"|libnss_.*|libthread_db\.so.*|libstdc\+\+\.so.*|libgcc_s\.so.*"
    r"|libGL\.so.*|libEGL\.so.*|libGLX\.so.*|libGLdispatch\.so.*|libOpenGL\.so.*"
    r"|libGLESv2\.so.*|libglapi\.so.*|libdrm\.so.*|libgbm\.so.*|libvulkan\.so.*"
    r"|libfontconfig\.so.*|libfreetype\.so.*)$"
)


def ldd(path, libdirs):
    """Devolve [(soname, caminho)] das dependencias de path (vistas por ldd)."""
    env = dict(os.environ)
    env["LD_LIBRARY_PATH"] = ":".join(libdirs)
    env.pop("LD_PRELOAD", None)
    res = subprocess.run(["ldd", path], capture_output=True, text=True, env=env)
    deps = []
    for line in res.stdout.splitlines():
        parts = line.strip().split()
        if "=>" in parts:
            i = parts.index("=>")
            if i + 1 < len(parts) and parts[i + 1] != "not":
                deps.append((parts[0], parts[i + 1]))
            elif i + 1 < len(parts):
                print("aviso: dependencia nao encontrada para %s: %s"
                      % (os.path.basename(path), parts[0]))
        elif parts and parts[0].startswith("/"):
            deps.append((os.path.basename(parts[0]), parts[0]))
    return deps


def shared_objects(directory):
    out = []
    for root, _dirs, files in os.walk(directory):
        for f in files:
            if f.endswith(".so") or ".so." in f:
                out.append(os.path.join(root, f))
    return sorted(out)


def main():
    app = os.path.abspath(sys.argv[1])
    usr = os.path.join(app, "usr")
    lib = os.path.join(usr, "lib")
    pyqt = os.path.join(lib, "python3.12", "site-packages", "PyQt6")
    qt_lib = os.path.join(pyqt, "Qt6", "lib")

    # 1) bibliotecas do Qt6/lib que sao realmente usadas pelos modulos e plugins
    seeds = [os.path.join(pyqt, f) for f in os.listdir(pyqt) if f.endswith(".so")]
    seeds += shared_objects(os.path.join(pyqt, "Qt6", "plugins"))
    qt_keep = set()
    queue = list(seeds)
    seen = set()
    while queue:
        f = queue.pop()
        if f in seen:
            continue
        seen.add(f)
        for name, dep in ldd(f, [qt_lib, lib]):
            if os.path.realpath(dep).startswith(qt_lib + os.sep):
                if name not in qt_keep:
                    qt_keep.add(name)
                    queue.append(os.path.join(qt_lib, name))
    removed = 0
    for f in os.listdir(qt_lib):
        if f not in qt_keep:
            os.remove(os.path.join(qt_lib, f))
            removed += 1
    print("Qt6/lib: %d bibliotecas mantidas, %d removidas" % (len(qt_keep), removed))

    # 2) bibliotecas do sistema que faltam na AppDir
    app_files = [os.path.join(usr, "bin", "python3.12")]
    for extra in ("xdotool",):
        p = os.path.join(usr, "bin", extra)
        if os.path.exists(p):
            app_files.append(p)
    app_files += shared_objects(lib)
    seen = set()
    wanted = {}      # soname -> caminho real no sistema
    todo = list(app_files)
    while todo:
        f = todo.pop()
        if f in seen:
            continue
        seen.add(f)
        for name, dep in ldd(f, [qt_lib, lib]):
            real = os.path.realpath(dep)
            if real.startswith(app + os.sep):
                continue
            if EXCLUDE.match(name):
                continue
            if name in wanted or os.path.exists(os.path.join(lib, name)):
                continue
            wanted[name] = real
            todo.append(real)
    for name, real in sorted(wanted.items()):
        dest = os.path.join(lib, name)
        shutil.copyfile(real, dest)
        os.chmod(dest, 0o644)
    print("bibliotecas do sistema copiadas: %d" % len(wanted))


if __name__ == "__main__":
    main()
