#!/usr/bin/env python3
"""Prueba revisar.py con un ZIP correcto y otro con fallos conocidos."""
import json, subprocess, sys, tempfile, zipfile
from pathlib import Path
AQUI = Path(__file__).parent

def corre(ficha, z, *x):
    r = subprocess.run([sys.executable, AQUI / "revisar.py", ficha, z, *x], capture_output=True, text=True, encoding="utf-8")
    assert not r.stderr, r.stderr
    return r.returncode, r.stdout

with tempfile.TemporaryDirectory() as t:
    t = Path(t); f = t / "f.json"
    f.write_text(json.dumps({"producto": "Prueba", "sin_internet": True, "contenido": [
        {"nombre": "Loops", "patrones": ["*.mp4"], "cantidad": 1, "resoluciones": {"320x180": 1}, "medios": {"ancho": 320, "alto": 180, "fps": 24, "duracion": 2, "codec": "h264", "audio": False, "bucle": True}},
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

    # reunir.py: elige por tamaño exacto, no toca los originales y no pisa copias
    casa, dest, fichas = t / "casa", t / "dest", t / "fichas"
    (casa / "viejo").mkdir(parents=True); fichas.mkdir()
    (casa / "Prueba 1.0.zip").write_bytes((t / "ok.zip").read_bytes()); (casa / "viejo/prueba-1.0.zip").write_bytes(b"x")
    d = json.loads(f.read_text()); d.update(bytes_en_gumroad=(t / "ok.zip").stat().st_size, buscar=["prueba"], extensiones=[".zip"], a_mano=["Abrirlo"])
    (fichas / "prueba.json").write_text(json.dumps(d)); (fichas / "otro.json").write_text(json.dumps({"producto": "Otro", "buscar": ["otro"], "extensiones": [".tox"]}))
    def reune():
        r = subprocess.run([sys.executable, AQUI / "reunir.py", "--fichas", fichas, "--en", casa, "--destino", dest], capture_output=True, text=True, encoding="utf-8")
        assert r.returncode == 0 and not r.stderr, r.stderr
        return r.stdout
    s = reune(); assert "ENCONTRADO  Prueba" in s and "mismo peso" in s and "FALTA       Otro" in s, s
    assert "LISTO PARA PROBAR" in (dest / "prueba/revision.txt").read_text("utf-8")
    hoja = dest / "PRUEBAS.csv"; assert "Abrirlo" in hoja.read_text("utf-8-sig"); hoja.write_text("mis notas", "utf-8")
    reune(); assert hoja.read_text("utf-8") == "mis notas" and len(list((dest / "prueba").glob("*.zip"))) == 1
    assert len(list(casa.rglob("*.zip"))) == 2
print("Pruebas correctas")
