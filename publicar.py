#!/usr/bin/env python3
"""Publica en Instagram los reels de calendario.json cuya hora ya llegó.

Usa la API oficial de Instagram (Instagram API with Instagram Login,
host graph.instagram.com). Flujo por reel:
  1. POST /<IG_ID>/media        media_type=REELS, video_url, caption
  2. GET  /<CONTENEDOR>?fields=status_code   hasta que diga FINISHED
  3. POST /<IG_ID>/media_publish  creation_id=<CONTENEDOR>
Lo publicado se guarda en publicados.json para no repetirlo nunca.

Uso:
  python3 publicar.py            publica lo que ya toca
  python3 publicar.py --prueba   revisa token, videos y calendario sin publicar
  python3 publicar.py --revisar  solo revisa el calendario (no usa internet)

Variables de entorno:
  IG_TOKEN        token de Instagram (secreto de GitHub, nunca en el código)
  VIDEO_BASE_URL  URL pública donde viven los videos (GitHub Pages)
  API_VERSION     versión de la API (por defecto v25.0)
  GRAPH_HOST      por defecto https://graph.instagram.com
"""

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent
CALENDARIO = RAIZ / "calendario.json"
PUBLICADOS = RAIZ / "publicados.json"
ZONA = ZoneInfo("America/Mexico_City")

GRAPH_HOST = os.environ.get("GRAPH_HOST", "https://graph.instagram.com").rstrip("/")
API_VERSION = os.environ.get("API_VERSION", "v25.0")
VIDEO_BASE_URL = os.environ.get("VIDEO_BASE_URL", "").rstrip("/")

# Si un reel se quedó atrás más de esto (por ejemplo, el token venció),
# no se publica solo: hay que cambiarle la fecha en el calendario.
MAX_RETRASO = timedelta(hours=int(os.environ.get("MAX_RETRASO_HORAS", "24")))
ESPERA_ESTADO = int(os.environ.get("ESPERA_ESTADO_SEG", "30"))
INTENTOS_ESTADO = int(os.environ.get("INTENTOS_ESTADO", "20"))
# Tras estos intentos fallidos el reel se marca como fallido y se deja en paz
# (así no te llega un correo de error cada 15 minutos).
MAX_INTENTOS = 3


def terminado(publicados, ident):
    """True si el reel ya se publicó o ya agotó sus intentos."""
    r = publicados.get(ident, {})
    return bool(r.get("media_id")) or r.get("intentos", 0) >= MAX_INTENTOS


def aviso(texto):
    """Mensaje que GitHub Actions muestra resaltado en el resumen."""
    if os.environ.get("GITHUB_ACTIONS"):
        print(f"::warning::{texto}")
    else:
        print(f"⚠️  {texto}")


class ErrorApi(Exception):
    pass


# ---------------------------------------------------------------- calendario

def leer_json(ruta, defecto):
    if not ruta.exists():
        return defecto
    texto = ruta.read_text(encoding="utf-8").strip()
    return json.loads(texto) if texto else defecto


def guardar_publicados(publicados):
    PUBLICADOS.write_text(
        json.dumps(publicados, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


def id_de(entrada):
    return entrada.get("id") or Path(entrada["video"]).stem


def fecha_de(entrada):
    return datetime.strptime(entrada["fecha"], "%Y-%m-%d %H:%M").replace(tzinfo=ZONA)


def revisar_calendario(calendario):
    """Devuelve una lista de problemas (vacía si todo está bien)."""
    problemas = []
    vistos = set()
    if not isinstance(calendario, list):
        return ["calendario.json debe ser una lista [ ... ]"]
    for n, e in enumerate(calendario, 1):
        donde = f"Entrada {n}"
        for campo in ("fecha", "video", "descripcion"):
            if not e.get(campo):
                problemas.append(f"{donde}: falta \"{campo}\"")
        if not e.get("fecha") or not e.get("video"):
            continue
        donde = f"Entrada {n} ({id_de(e)})"
        try:
            fecha_de(e)
        except ValueError:
            problemas.append(f"{donde}: la fecha debe ser \"AAAA-MM-DD HH:MM\", por ejemplo \"2026-12-14 19:30\"")
        if not (RAIZ / e["video"]).is_file():
            problemas.append(f"{donde}: no existe el archivo {e['video']}")
        elif not e["video"].lower().endswith((".mp4", ".mov")):
            problemas.append(f"{donde}: el video debe ser .mp4 o .mov")
        desc = e.get("descripcion", "")
        if len(desc) > 2200:
            problemas.append(f"{donde}: la descripción tiene {len(desc)} caracteres (máximo 2200)")
        if desc.count("#") > 30:
            problemas.append(f"{donde}: más de 30 hashtags")
        if desc.count("@") > 20:
            problemas.append(f"{donde}: más de 20 menciones con @")
        if id_de(e) in vistos:
            problemas.append(f"{donde}: id repetido; cada reel necesita un id o video distinto")
        vistos.add(id_de(e))
    return problemas


def pendientes(calendario, publicados, ahora):
    """Reels cuya hora ya llegó y que no se han publicado."""
    listos, atrasados = [], []
    for e in sorted(calendario, key=fecha_de):
        if terminado(publicados, id_de(e)) or fecha_de(e) > ahora:
            continue
        (atrasados if ahora - fecha_de(e) > MAX_RETRASO else listos).append(e)
    return listos, atrasados


# ---------------------------------------------------------------------- API

def llamar(metodo, ruta, token, datos=None, host=None):
    url = f"{host or GRAPH_HOST}/{API_VERSION}/{ruta.lstrip('/')}"
    cuerpo = None
    cabeceras = {"Authorization": f"Bearer {token}"}
    if metodo == "GET" and datos:
        url += "?" + urllib.parse.urlencode(datos)
    elif datos is not None:
        cuerpo = json.dumps(datos).encode()
        cabeceras["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=cuerpo, method=metodo, headers=cabeceras)
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read()).get("error", {})
            msg = err.get("error_user_msg") or err.get("message") or str(err)
            codigo = err.get("code")
        except Exception:
            msg, codigo = e.reason, e.code
        raise ErrorApi(f"{metodo} {ruta} → HTTP {e.code} (código {codigo}): {msg}") from None
    except urllib.error.URLError as e:
        raise ErrorApi(f"{metodo} {ruta} → sin conexión: {e.reason}") from None


def url_video(entrada):
    if not VIDEO_BASE_URL:
        raise ErrorApi("Falta VIDEO_BASE_URL (la dirección pública de los videos)")
    partes = [urllib.parse.quote(p) for p in Path(entrada["video"]).parts]
    return VIDEO_BASE_URL + "/" + "/".join(partes)


def video_accesible(url):
    """Comprueba que Instagram podrá descargar el video (URL pública)."""
    req = urllib.request.Request(url, method="HEAD")
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return r.status == 200, r.headers.get("Content-Type", "")
    except Exception as e:
        return False, str(e)


def cuenta(token):
    datos = llamar("GET", "me", token, {"fields": "user_id,username"})
    return str(datos.get("user_id") or datos["id"]), datos.get("username", "?")


def publicar_reel(token, ig_id, entrada):
    params = {
        "media_type": "REELS",
        "video_url": url_video(entrada),
        "caption": entrada["descripcion"],
    }
    params.update(entrada.get("opciones", {}))  # p. ej. {"share_to_feed": true, "thumb_offset": 2000}

    contenedor = llamar("POST", f"{ig_id}/media", token, params)["id"]
    print(f"   contenedor {contenedor} creado; Instagram está procesando el video…")

    for intento in range(INTENTOS_ESTADO):
        estado = llamar("GET", contenedor, token, {"fields": "status_code,status"})
        codigo = estado.get("status_code")
        if codigo == "FINISHED":
            break
        if codigo in ("ERROR", "EXPIRED"):
            raise ErrorApi(f"Instagram rechazó el video: {estado.get('status') or codigo}")
        time.sleep(ESPERA_ESTADO)
    else:
        raise ErrorApi("Instagram tardó demasiado en procesar el video; se reintenta en la siguiente corrida")

    media_id = llamar("POST", f"{ig_id}/media_publish", token, {"creation_id": contenedor})["id"]
    enlace = ""
    try:
        enlace = llamar("GET", media_id, token, {"fields": "permalink"}).get("permalink", "")
    except ErrorApi:
        pass
    return media_id, enlace


# --------------------------------------------------------------------- main

def main(args):
    calendario = leer_json(CALENDARIO, [])
    publicados = leer_json(PUBLICADOS, {})
    problemas = revisar_calendario(calendario)
    if problemas:
        print("❌ El calendario tiene problemas:")
        for p in problemas:
            print("   - " + p)
        return 1

    if "--revisar" in args:
        futuros = [e for e in calendario if not terminado(publicados, id_de(e))]
        print(f"✅ Calendario correcto: {len(calendario)} reels, {len(futuros)} sin publicar.")
        for e in sorted(futuros, key=fecha_de):
            print(f"   {e['fecha']}  {e['video']}")
        return 0

    prueba = "--prueba" in args
    ahora = datetime.now(ZONA)
    listos, atrasados = pendientes(calendario, publicados, ahora)
    for e in atrasados:
        aviso(f"{id_de(e)} debía salir el {e['fecha']} y ya pasaron más de "
              f"{MAX_RETRASO}. No lo publico solo: cámbiale la fecha en calendario.json.")

    if prueba:
        return modo_prueba(calendario, publicados, listos)

    if not listos:
        print(f"Nada que publicar a las {ahora:%Y-%m-%d %H:%M} (hora CDMX).")
        return 0

    token = os.environ.get("IG_TOKEN", "").strip()
    if not token:
        print("❌ Falta el secreto IG_TOKEN. Revisa el paso 4 de LEEME.md.")
        return 1

    ig_id, usuario = cuenta(token)
    print(f"Cuenta: @{usuario}")
    fallos = 0
    for e in listos:
        url = url_video(e)
        ok, info = video_accesible(url)
        if not ok:
            aviso(f"{id_de(e)}: el video aún no está en línea en {url} ({info}). Se reintenta en 15 min.")
            continue
        print(f"▶️  Publicando {id_de(e)} (programado {e['fecha']})")
        try:
            media_id, enlace = publicar_reel(token, ig_id, e)
        except ErrorApi as err:
            registro = publicados.setdefault(id_de(e), {})
            registro["intentos"] = registro.get("intentos", 0) + 1
            registro["ultimo_error"] = str(err)
            guardar_publicados(publicados)
            print(f"❌ {id_de(e)} (intento {registro['intentos']} de {MAX_INTENTOS}): {err}")
            if registro["intentos"] >= MAX_INTENTOS:
                print(f"   Ya no lo reintento. Para reintentar, borra \"{id_de(e)}\" de publicados.json.")
            fallos += 1
            continue
        publicados[id_de(e)] = {
            "media_id": media_id,
            "enlace": enlace,
            "programado": e["fecha"],
            "publicado": datetime.now(ZONA).strftime("%Y-%m-%d %H:%M"),
        }
        guardar_publicados(publicados)
        print(f"✅ Publicado: {enlace or media_id}")
    return 1 if fallos else 0


def modo_prueba(calendario, publicados, listos):
    print("🧪 Modo prueba: no se publica nada.\n")
    token = os.environ.get("IG_TOKEN", "").strip()
    bien = True
    if not token:
        print("❌ Falta el secreto IG_TOKEN.")
        bien = False
    else:
        try:
            ig_id, usuario = cuenta(token)
            print(f"✅ Token válido para @{usuario} (id {ig_id})")
            lim = llamar("GET", f"{ig_id}/content_publishing_limit", token,
                         {"fields": "quota_usage,config"})
            d = (lim.get("data") or [{}])[0]
            total = d.get("config", {}).get("quota_total", "?")
            print(f"✅ Publicaciones por API en las últimas 24 h: {d.get('quota_usage', '?')} de {total}")
        except ErrorApi as err:
            print(f"❌ El token no funciona: {err}")
            bien = False

    futuros = sorted((e for e in calendario if not terminado(publicados, id_de(e))), key=fecha_de)
    if not futuros:
        print("ℹ️  No hay reels pendientes en el calendario.")
    for e in futuros:
        ok, info = video_accesible(url_video(e))
        marca = "✅" if ok else "❌"
        print(f"{marca} {e['fecha']}  {e['video']}  → {url_video(e)}  ({info})")
        bien = bien and ok
    if listos:
        print(f"\nEn una corrida normal se publicarían ahora: {', '.join(id_de(e) for e in listos)}")
    return 0 if bien else 1


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except ErrorApi as err:
        print(f"❌ {err}")
        sys.exit(1)
