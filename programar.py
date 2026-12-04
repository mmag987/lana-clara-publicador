#!/usr/bin/env python3
"""Agrega un reel al calendario y lo sube a GitHub. Se usa en tu Mac.

Ejemplos:
  python3 programar.py ~/Desktop/reels/salida/mi-reel.mp4 --guion ~/Desktop/reels/guion.json
  python3 programar.py video.mp4 --fecha "2026-12-14 19:30" --descripcion "Texto #lanaclara"
  python3 programar.py video.mp4 --descripcion-archivo descripcion.txt

Sin --fecha, el reel va al siguiente día libre del calendario a las 19:30.
La descripción y la fecha también se pueden poner en el guion.json de la
plantilla con los campos "descripcion" y "publicar" ("AAAA-MM-DD HH:MM").
"""

import argparse
import json
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent
CALENDARIO = RAIZ / "calendario.json"
ZONA = ZoneInfo("America/Mexico_City")
HORA_DEFECTO = "19:30"
# Del 4 al 13 de dic de 2026 ya hay reels programados a mano en Meta Business
# Suite; el calendario automático empieza después para no encimarse.
PRIMER_DIA = datetime(2026, 12, 14).date()


def slug(texto):
    texto = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", texto.lower()).strip("-") or "reel"


def siguiente_dia_libre(calendario, hora):
    hoy = datetime.now(ZONA).date()
    ocupados = {e["fecha"][:10] for e in calendario}
    dia = max(hoy + timedelta(days=1), PRIMER_DIA)
    if ocupados:
        dia = max(dia, max(datetime.strptime(d, "%Y-%m-%d").date() for d in ocupados) + timedelta(days=1))
    return f"{dia:%Y-%m-%d} {hora}"


def git(*args):
    return subprocess.run(["git", "-C", str(RAIZ), *args], check=True)


def main():
    ap = argparse.ArgumentParser(description="Programa un reel para que se publique solo.")
    ap.add_argument("video", help="ruta al .mp4 que hizo la plantilla")
    ap.add_argument("--fecha", help='"AAAA-MM-DD HH:MM" en hora de CDMX')
    ap.add_argument("--hora", default=HORA_DEFECTO, help="hora si no das --fecha (por defecto 19:30)")
    ap.add_argument("--descripcion", help="texto del post")
    ap.add_argument("--descripcion-archivo", help="archivo .txt con el texto del post")
    ap.add_argument("--guion", help="guion.json de la plantilla (usa sus campos descripcion y publicar)")
    ap.add_argument("--sin-subir", action="store_true", help="no hacer git push")
    a = ap.parse_args()

    video = Path(a.video).expanduser()
    if not video.is_file():
        sys.exit(f"❌ No encuentro el video {video}")

    guion = {}
    if a.guion:
        guion = json.loads(Path(a.guion).expanduser().read_text(encoding="utf-8"))

    descripcion = a.descripcion or guion.get("descripcion")
    if a.descripcion_archivo:
        descripcion = Path(a.descripcion_archivo).expanduser().read_text(encoding="utf-8")
    if not descripcion or not descripcion.strip():
        sys.exit("❌ Falta la descripción: usa --descripcion, --descripcion-archivo o pon \"descripcion\" en el guion.json")

    calendario = json.loads(CALENDARIO.read_text(encoding="utf-8")) if CALENDARIO.exists() else []
    fecha = a.fecha or guion.get("publicar") or siguiente_dia_libre(calendario, a.hora)
    try:
        cuando = datetime.strptime(fecha, "%Y-%m-%d %H:%M").replace(tzinfo=ZONA)
    except ValueError:
        sys.exit('❌ La fecha debe ser "AAAA-MM-DD HH:MM", por ejemplo "2026-12-14 19:30"')
    if cuando < datetime.now(ZONA):
        sys.exit(f"❌ La fecha {fecha} ya pasó.")

    nombre = f"{fecha[:10]}-{slug(guion.get('titulo') or video.stem)}"[:80]
    destino = RAIZ / "videos" / f"{nombre}{video.suffix.lower()}"
    destino.parent.mkdir(exist_ok=True)
    shutil.copy2(video, destino)

    calendario.append({
        "fecha": fecha,
        "video": destino.relative_to(RAIZ).as_posix(),
        "descripcion": descripcion.strip(),
    })
    calendario.sort(key=lambda e: e["fecha"])
    CALENDARIO.write_text(json.dumps(calendario, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    revision = subprocess.run([sys.executable, str(RAIZ / "publicar.py"), "--revisar"])
    if revision.returncode != 0:
        sys.exit("❌ Corrige el calendario antes de subirlo.")

    print(f"\n📅 {nombre} queda programado para el {fecha} (hora CDMX).")
    if a.sin_subir:
        print("No lo subí a GitHub (--sin-subir). Cuando quieras: git add -A && git commit && git push")
        return
    git("add", "calendario.json", destino.relative_to(RAIZ).as_posix())
    git("commit", "-m", f"Programar {nombre} para {fecha}")
    git("pull", "--rebase", "--autostash")
    git("push")
    print("☁️  Subido. GitHub lo publicará solo a esa hora.")


if __name__ == "__main__":
    main()
