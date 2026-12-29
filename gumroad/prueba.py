#!/usr/bin/env python3
"""Prueba revisar.py con un ZIP correcto y otro con fallos conocidos."""
import json, subprocess, sys, tempfile, zipfile
from pathlib import Path
AQUI = Path(__file__).parent

def corre(ficha, z, *x):
    r = subprocess.run([sys.executable, AQUI / "revisar.py", ficha, z, *x], capture_output=True, text=True)
    assert not r.stderr, r.stderr
    return r.returncode, r.stdout

with tempfile.TemporaryDirectory() as t:
    t = Path(t); f = t / "f.json"
    f.write_text(json.dumps({"producto": "Prueba", "sin_internet": True, "contenido": [
        {"nombre": "Loops", "patrones": ["*.mp4"], "cantidad": 1, "medios": {"ancho": 320, "alto": 180, "fps": 24, "duracion": 2, "codec": "h264", "audio": False, "bucle": True}},
        {"nombre": "Licencia", "patrones": ["*licencia*"]}]}))
    def video(n, filtro):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", filtro, "-pix_fmt", "yuv420p", "-c:v", "libx264", t / n], check=True)
    onda = "color=black:s=320x180:r=24:d=2,format=gray,geq=lum='128+100*sin(2*PI*(X/320+{}))'"
    video("bien.mp4", onda.format("T/2")); video("mal.mp4", onda.format("T/5"))
    def zipea(n, v, extra):
        with zipfile.ZipFile(t / n, "w") as z:
            z.write(t / v, "p/loop.mp4")
            for k, c in extra.items(): z.writestr(k, c)
        return t / n
    c, s = corre(f, zipea("ok.zip", "bien.mp4", {"p/Licencia.txt": "uso", "p/a.html": "<h1>hola</h1><a href='https://example.com'>x</a>"}), "--abrir")
    assert c == 0 and "el bucle cierra" in s and "abre sin red ni errores" in s, s
    c, s = corre(f, zipea("mal.zip", "mal.mp4", {"__MACOSX/x": "x", "p/a.py": "def (", "p/b.txt": "/Users/alguien/x", "p/a.html": "<script src='https://cdn.example.com/x.js'></script><script>falla()</script><img src='no.png'>"}), "--abrir")
    for e in ("Licencia: hay 0", "Sobran 1", "error de Python", "ruta de tu computadora", "carga algo de internet", "posible salto", "falla is not defined", "no encuentra no.png"): assert e in s, (e, s)
    assert c == 1
    c, s = corre(f, zipea("ruta.zip", "bien.mp4", {"../fuera": "x"})); assert c == 1 and "peligrosos" in s
    (t / "roto.zip").write_text("no"); c, s = corre(f, t / "roto.zip"); assert c == 1 and "no abre" in s
print("Pruebas correctas")
