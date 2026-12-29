#!/usr/bin/env python3
"""Busca los productos en esta computadora y copia todos en una sola carpeta para probarlos.

python3 reunir.py [--fichas privado] [--en CARPETA ...] [--destino ~/Desktop/Arteknov-Pruebas]

Busca en tu carpeta personal y en los discos conectados. Solo copia: no mueve, cambia ni borra originales.
Si están instalados ffmpeg y ffprobe, revisa cada ZIP y deja el resultado en revision.txt.
"""
import argparse, csv, json, os, re, shutil, subprocess, sys, unicodedata
from datetime import datetime
from pathlib import Path

AQUI = Path(__file__).resolve().parent
OMITE = {"library", "node_modules", "applications", "system", "backups.backupdb", "appdata", "windows", "program files", "program files (x86)"}
simple = lambda t: re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode())


def recorre(raices, destino):
    vistas = set()
    for raiz in raices:
        for d, subs, archivos in os.walk(raiz):
            real = os.path.realpath(d)
            if real in vistas: subs[:] = []; continue
            vistas.add(real)
            subs[:] = [s for s in subs if not s.startswith(".") and s.lower() not in OMITE and Path(d, s).resolve() != destino]
            for a in archivos:
                if not a.startswith("."): yield Path(d, a)


def copia(f, carpeta):
    carpeta.mkdir(parents=True, exist_ok=True)
    d, s = carpeta / f.name, f.stat()
    if d.exists():
        if d.stat().st_size == s.st_size and abs(d.stat().st_mtime - s.st_mtime) < 3: return d
        d = carpeta / f"{f.stem}-{datetime.now():%Y%m%d-%H%M%S}{f.suffix}"
    shutil.copy2(f, d)
    return d


def main():
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--fichas", type=Path, default=AQUI / "privado"); p.add_argument("--en", type=Path, nargs="+")
    p.add_argument("--destino", type=Path, default=Path.home() / "Desktop/Arteknov-Pruebas")
    a = p.parse_args(); destino = a.destino.expanduser().resolve()
    fichas = {f: json.loads(f.read_text("utf-8")) for f in sorted(a.fichas.glob("*.json"))}
    fichas = {f: q for f, q in fichas.items() if q.get("buscar")}
    if not fichas: p.error(f"no hay fichas en {a.fichas}")
    raices = a.en or [Path.home(), *([Path("/Volumes")] if Path("/Volumes").is_dir() else [])]
    print("Buscando. Con discos grandes puede tardar varios minutos.\n", flush=True)
    hallados = {f: [] for f in fichas}
    for x in recorre(raices, destino):
        ext, nombre = x.suffix.lower(), simple(x.stem)
        for f, q in fichas.items():
            if ext in q["extensiones"] and any(simple(b) in nombre for b in q["buscar"]):
                try: s = x.stat()
                except OSError: continue
                hallados[f].append((s.st_size == q.get("bytes_en_gumroad"), s.st_mtime, x))
    destino.mkdir(parents=True, exist_ok=True); revisa = all(map(shutil.which, ("ffmpeg", "ffprobe"))); faltan = 0
    for f, q in fichas.items():
        c = sorted(hallados[f], reverse=True)
        if not c: faltan += 1; print(f"FALTA       {q['producto']}"); continue
        igual, _, x = c[0]
        try: d = copia(x, destino / f.stem)
        except OSError as e: faltan += 1; print(f"NO COPIADO  {q['producto']}: {e}"); continue
        nota = "mismo peso que en Gumroad" if igual else "distinto peso que en Gumroad; confirma que sea la versión buena" if q.get("bytes_en_gumroad") else "el más reciente; confirma que sea la versión buena"
        print(f"ENCONTRADO  {q['producto']}: {x}\n            {nota}")
        for _, _, o in c[1:4]: print(f"            también existe: {o}")
        if d.suffix.lower() == ".zip" and revisa:
            r = subprocess.run([sys.executable, str(AQUI / "revisar.py"), str(f), str(d)], capture_output=True, text=True, encoding="utf-8")
            (destino / f.stem / "revision.txt").write_text(r.stdout + r.stderr, "utf-8")
            print(f"            revisión: {(r.stdout.strip() or 'falló').splitlines()[-1]}")
    hoja = destino / "PRUEBAS.csv"
    if not hoja.exists():
        with open(hoja, "w", newline="", encoding="utf-8-sig") as h:
            w = csv.writer(h); w.writerow(["Producto", "Prueba", "Mac", "Windows", "Notas"])
            for q in fichas.values():
                for t in ["Descomprimir y seguir la guía desde cero", *q.get("a_mano", [])]: w.writerow([q["producto"], t, "", q.get("windows", ""), ""])
    if not revisa: print("\nSin revisión automática: falta ffmpeg (brew install ffmpeg)")
    print(f"\n{len(fichas) - faltan} de {len(fichas)} productos en {destino}")
    return 0


if __name__ == "__main__": sys.exit(main())
