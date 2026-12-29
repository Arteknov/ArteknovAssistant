#!/usr/bin/env python3
"""Compara el ZIP de un producto con su ficha antes de subirlo a Gumroad.

python3 revisar.py ficha.json producto.zip [--portada portada.png] [--abrir]
python3 revisar.py --inventario producto.zip

No ejecuta programas del ZIP. Con --abrir, carga los HTML en Chromium sin red.
Termina con código 1 si hay algo que corregir.
"""
import argparse, ast, fnmatch, json, re, shutil, stat, subprocess, sys, tempfile, zipfile
from fractions import Fraction
from pathlib import Path, PurePosixPath

BASURA = ("__MACOSX", ".DS_Store", "Thumbs.db", "desktop.ini", ".git", "__pycache__", ".env", "node_modules")
TEXTO = {".txt", ".md", ".html", ".htm", ".js", ".mjs", ".css", ".py", ".json", ".csv", ".fs", ".glsl", ".sh", ".command", ".toml", ".yaml", ".yml"}
SECRETOS = re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----|\bsk-[A-Za-z0-9_-]{20,}|\bgh[pousr]_[A-Za-z0-9]{30,}|\bAKIA[0-9A-Z]{16}\b|\bAIza[0-9A-Za-z_-]{35}")
RUTA = re.compile(r"/Users/(?!Shared\b)[A-Za-z0-9._-]+|[A-Z]:\\Users\\[A-Za-z0-9._-]+")
REMOTO = re.compile(r"""<(?:script|img|video|audio|source|iframe)\b[^>]*\bsrc\s*=\s*["']?(?:https?:)?//[^"'\s>]+|<link\b[^>]*\bhref\s*=\s*["']?(?:https?:)?//[^"'\s>]+|url\(\s*["']?(?:https?:)?//[^)"']+|@import\s+["'](?:https?:)?//[^"']+|\bfetch\(\s*["'`]https?://[^"'`]+|\bfrom\s+["']https?://[^"']+""", re.I)
LIMITE = 20 * 1024**3


class Informe:
    def __init__(self): self.filas = []
    def bien(self, t): self.filas.append(("BIEN", t))
    def aviso(self, t): self.filas.append(("REVISAR", t))
    def mal(self, t): self.filas.append(("CORREGIR", t))
    def comprueba(self, ok, si, no): self.bien(si) if ok else self.mal(no)
    def cierra(self):
        for nivel in ("CORREGIR", "REVISAR", "BIEN"):
            for n, t in self.filas:
                if n == nivel: print(f"{n:9} {t}")
        c = sum(n == "CORREGIR" for n, _ in self.filas); a = sum(n == "REVISAR" for n, _ in self.filas)
        print(f"\n{'NO SUBIR' if c else 'LISTO PARA PROBAR A MANO'}: {c} por corregir, {a} por revisar")
        return 1 if c else 0


def lista(z):
    return [i for i in z.infolist() if not i.is_dir() and not any(p in BASURA for p in PurePosixPath(i.filename).parts)]


def coincide(nombre, patrones):
    n = nombre.lower()
    return any(fnmatch.fnmatch(n, p.lower()) or fnmatch.fnmatch(PurePosixPath(n).name, p.lower()) for p in patrones)


def sonda(f):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", str(f)], capture_output=True, text=True, encoding="utf-8")
    return json.loads(r.stdout) if r.returncode == 0 and r.stdout.strip() else None


def tamano(f):
    s = sonda(f)
    v = next((x for x in s["streams"] if x["codec_type"] == "video"), None) if s else None
    return f"{v['width']}x{v['height']}" if v else None


def salto(f):
    """Cuánto cambia del último cuadro al primero, frente al cambio normal entre cuadros."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(f), "-vf", "scale=96:54,format=gray", "-f", "rawvideo", "-"], capture_output=True)
    d, t = r.stdout, 96 * 54
    c = [d[i:i + t] for i in range(0, len(d) - t + 1, t)]
    if r.returncode or len(c) < 3: return None
    dif = lambda a, b: sum(abs(x - y) for x, y in zip(a, b)) / t
    pasos = sorted(dif(a, b) for a, b in zip(c, c[1:]))
    return dif(c[-1], c[0]), pasos[int(len(pasos) * .95)]


def medios(inf, f, nombre, q):
    s = sonda(f)
    if not s: return inf.mal(f"{nombre}: no se puede leer")
    v = next((x for x in s["streams"] if x["codec_type"] == "video"), None)
    audio = any(x["codec_type"] == "audio" for x in s["streams"])
    m = []
    if v:
        for clave, campo in (("ancho", "width"), ("alto", "height"), ("codec", "codec_name")):
            if clave in q and v.get(campo) != q[clave]: m.append(f"{clave} {v.get(campo)}, la ficha dice {q[clave]}")
        if "fps" in q:
            fps = float(Fraction(v["avg_frame_rate"])) if not v["avg_frame_rate"].endswith("/0") else 0
            if abs(fps - q["fps"]) > .05: m.append(f"{fps:.2f} fps, la ficha dice {q['fps']}")
    elif {"ancho", "alto", "fps"} & q.keys(): m.append("no contiene video")
    if "duracion" in q:
        d = float(s["format"].get("duration", 0))
        if abs(d - q["duracion"]) > q.get("tolerancia", .1): m.append(f"dura {d:.2f} s, la ficha dice {q['duracion']}")
    if "audio" in q and audio != q["audio"]: m.append("tiene audio y la ficha dice que no" if audio else "no tiene audio")
    inf.comprueba(not m, f"{nombre}: formato correcto", f"{nombre}: {'; '.join(m)}")
    if q.get("bucle") and v:
        x = salto(f)
        if not x: inf.aviso(f"{nombre}: no se pudo medir el bucle")
        elif x[0] > max(2, 1.5 * x[1]): inf.aviso(f"{nombre}: posible salto al repetir (cambio {x[0]:.1f}, normal hasta {x[1]:.1f})")
        else: inf.bien(f"{nombre}: el bucle cierra")


def portada(inf, f):
    s = sonda(f)
    if not s: return inf.mal("Portada: no se puede leer")
    w, h = s["streams"][0]["width"], s["streams"][0]["height"]
    inf.comprueba(w >= 1280 and h >= 720 and abs(w / h - 16 / 9) < .01, f"Portada {w}×{h}", f"Portada {w}×{h}: debe ser 16:9 y medir al menos 1280×720")


def extrae(z, infos, dest):
    for i in infos:
        d = dest / i.filename
        d.parent.mkdir(parents=True, exist_ok=True)
        with z.open(i) as a, open(d, "wb") as b: shutil.copyfileobj(a, b)


def revisa(a, ficha, inf):
    try: z = zipfile.ZipFile(a.zip)
    except (OSError, zipfile.BadZipFile) as e: return inf.mal(f"El ZIP no abre: {e}")
    with z:
        todo = z.infolist()
        malas = [i.filename for i in todo if i.filename.startswith(("/", "\\")) or "\\" in i.filename or ".." in PurePosixPath(i.filename).parts or stat.S_ISLNK(i.external_attr >> 16)]
        if malas: return inf.mal(f"Rutas o enlaces peligrosos: {', '.join(malas[:5])}")
        if any(i.flag_bits & 1 for i in todo): return inf.mal("El ZIP pide contraseña")
        if sum(i.file_size for i in todo) > LIMITE: return inf.mal("Pesa más de 20 GB descomprimido")
        roto = z.testzip()
        if roto: return inf.mal(f"Archivo dañado dentro del ZIP: {roto}")
        inf.bien("El ZIP abre y está completo")
        if ficha.get("bytes_en_gumroad"):
            b = Path(a.zip).stat().st_size
            (inf.bien if b == ficha["bytes_en_gumroad"] else inf.aviso)(f"Pesa {b:,} bytes; el que está en Gumroad pesa {ficha['bytes_en_gumroad']:,}")
        archivos = lista(z)
        sobra = sorted({i.filename for i in todo if not i.is_dir()} - {i.filename for i in archivos})
        inf.comprueba(not sobra, "Sin archivos sobrantes", f"Sobran {len(sobra)} archivos, como {', '.join(sobra[:8])}")
        vacios = [i.filename for i in archivos if not i.file_size]
        if vacios: inf.aviso(f"Archivos vacíos: {', '.join(vacios[:5])}")

        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp); extrae(z, archivos, raiz)
            for g in ficha.get("contenido", []):
                hay = [i.filename for i in archivos if coincide(i.filename, g["patrones"])]
                n, minimo = g.get("cantidad"), g.get("minimo", 1)
                ok = len(hay) == n if n is not None else len(hay) >= minimo
                pide = n if n is not None else f"al menos {minimo}"
                inf.comprueba(ok, f"{g['nombre']}: {len(hay)}", f"{g['nombre']}: hay {len(hay)}, la ficha promete {pide}")
                for res, pide in g.get("resoluciones", {}).items():
                    n = sum(tamano(raiz / h) == res for h in hay)
                    inf.comprueba(n == pide, f"{g['nombre']} en {res}: {n}", f"{g['nombre']} en {res}: hay {n}, la ficha promete {pide}")
                if g.get("medios"):
                    for h in hay: medios(inf, raiz / h, h, g["medios"])
            for i in archivos:
                f, ext = raiz / i.filename, Path(i.filename).suffix.lower()
                if ext not in TEXTO or i.file_size > 20_000_000: continue
                t = f.read_text("utf-8", "replace")
                if SECRETOS.search(t): inf.mal(f"{i.filename}: parece contener una clave privada")
                if RUTA.search(t): inf.aviso(f"{i.filename}: contiene una ruta de tu computadora")
                if ficha.get("sin_internet") and ext in {".html", ".htm", ".js", ".mjs", ".css"}:
                    r = REMOTO.search(t)
                    if r: inf.mal(f"{i.filename}: carga algo de internet: {r[0][:90]}")
                if re.search(r"\bultralytics\b", t, re.I): inf.aviso(f"{i.filename}: menciona Ultralytics (AGPL-3.0); revisar la licencia")
                if ext == ".py":
                    try: ast.parse(t)
                    except (SyntaxError, ValueError) as e: inf.mal(f"{i.filename}: error de Python: {e}")
            for i in archivos:
                if i.filename.lower().endswith(".pdf") and shutil.which("pdfinfo"):
                    if subprocess.run(["pdfinfo", str(raiz / i.filename)], capture_output=True).returncode: inf.mal(f"{i.filename}: el PDF no abre")
            if a.abrir:
                paginas = [i.filename for i in archivos if i.filename.lower().endswith((".html", ".htm"))]
                r = subprocess.run(["node", str(Path(__file__).with_name("abrir.js")), str(raiz), *paginas], capture_output=True, text=True, encoding="utf-8")
                if r.returncode: inf.mal(f"No se pudieron abrir los HTML: {r.stderr.strip()[-200:]}")
                else:
                    for p in json.loads(r.stdout):
                        inf.comprueba(not p["errores"], f"{p['pagina']}: abre sin red ni errores", f"{p['pagina']}: {'; '.join(p['errores'][:8])}")
        for h in ficha.get("a_mano", []): inf.aviso(f"A mano: {h}")


def main():
    if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("ficha", nargs="?"); p.add_argument("zip")
    p.add_argument("--portada"); p.add_argument("--abrir", action="store_true"); p.add_argument("--inventario", action="store_true")
    a = p.parse_args()
    if a.inventario:
        with zipfile.ZipFile(a.zip) as z:
            for i in z.infolist(): print(f"{i.file_size:>13,}  {i.filename}")
        return 0
    if not a.ficha: p.error("falta la ficha")
    faltan = [x for x in ("ffmpeg", "ffprobe") if not shutil.which(x)]
    if faltan: p.error(f"instala {' y '.join(faltan)}")
    ficha = json.loads(Path(a.ficha).read_text("utf-8")); inf = Informe()
    print(f"{ficha['producto']}\n")
    revisa(a, ficha, inf)
    if a.portada: portada(inf, a.portada)
    else: inf.aviso("Portada sin revisar: usa --portada")
    return inf.cierra()


if __name__ == "__main__": sys.exit(main())
