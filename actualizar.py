import json
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone, timedelta

DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

def formatear_fecha_es(raw_fecha):
    if not raw_fecha:
        return "Hoy"
    try:
        dt = parsedate_to_datetime(raw_fecha)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        # Convertir a hora local de Venezuela (-04:00)
        dt_local = dt.astimezone(timezone(timedelta(hours=-4)))
        dia_sem = DIAS_ES[dt_local.weekday()]
        mes = MESES_ES[dt_local.month - 1]
        return f"{dia_sem}, {dt_local.day} {mes} {dt_local.year} · {dt_local.strftime('%H:%M')}"
    except Exception:
        return raw_fecha

import re
import html
import urllib.parse
import requests
import feedparser

FEEDS = [
    ("Finanzas", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=es-419&gl=US&ceid=US:es-419"),
    ("Actualidad", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=es-419&gl=US&ceid=US:es-419"),
]

FOTOS = [
    "https://images.unsplash.com/photo-1611974789855-9c2a0a7236a3?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1550751827-4bd374c3f58b?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1526304640581-d334cdbbf45e?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1677442136019-21780ecad995?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1559526324-4b87b5e36e44?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1518770660439-4636190af475?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1579621970563-ebec7560ff3e?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1563986768609-322da13575f3?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1504384308090-c894fdcc538d?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1451187580459-43490279c0fa?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1526628953301-3e589a6a8b74?auto=format&fit=crop&w=900&q=80",
    "https://images.unsplash.com/photo-1460925895917-afdab827c52f?auto=format&fit=crop&w=900&q=80",
]

def limpiar(txt):
    if not txt:
        return ""
    s = html.unescape(str(txt))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def extraer_medio(titulo):
    m = re.search(r"\s-\s([^-]+)$", titulo)
    if m:
        return m.group(1).strip(), re.sub(r"\s-\s[^-]+$", "", titulo).strip()
    return "Prensa especializada", titulo.strip()

def buscar_matices(consulta):
    palabras = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{4,}", consulta) if p.lower() not in {"para", "como", "sobre", "tras", "entre", "este", "esta", "unos", "unas", "del", "las", "los"}]
    if not palabras:
        return []
    q = urllib.parse.quote(" ".join(palabras[:4]))
    url = f"https://news.google.com/rss/search?q={q}&hl=es-419&gl=US&ceid=US:es-419"
    matices = []
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        d = feedparser.parse(r.text)
        for e in getattr(d, "entries", [])[:4]:
            t = limpiar(getattr(e, "title", ""))
            medio, titular_c = extraer_medio(t)
            if titular_c and titular_c.lower() not in consulta.lower():
                matices.append((medio, titular_c))
            if len(matices) >= 2:
                break
    except Exception:
        pass
    return matices

def armar_nota(titulo, resumen_rss, categoria, idx):
    medio_ppal, titular_limpio = extraer_medio(titulo)
    matices = buscar_matices(titular_limpio)

    p1 = f"{titular_limpio}. El reporte difundido por {medio_ppal} coloca este tema en el radar de {categoria.lower()} y abre el debate sobre qué viene ahora."

    if resumen_rss and resumen_rss.lower() != titulo.lower():
        p2 = f"Contexto clave: {resumen_rss}."
    else:
        p2 = f"Contexto clave: el caso pone atención sobre \"{titular_limpio}\" y sus efectos directos en decisiones, costos o hábitos cotidianos."

    if matices:
        angulos = " ; ".join([f"{m} apunta a: {tc}" for m, tc in matices])
        p3 = f"Otras miradas del tema: al cruzar cobertura relacionada, {angulos}."
    else:
        p3 = f"Qué vigilar: la evolución de este anuncio y las respuestas del sector marcarán si se trata de un giro puntual o de una tendencia sostenida en {categoria.lower()}."

    return f"{p1}\n\n{p2}\n\n{p3}", p1

def main():
    articulos = []
    usadas = set()

    for cat, url in FEEDS:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            d = feedparser.parse(r.text)
        except Exception as e:
            print(f"[RSS] Error en {cat}: {e}")
            continue

        for e in getattr(d, "entries", [])[:4]:
            titulo = limpiar(getattr(e, "title", ""))
            if not titulo:
                continue
            resumen_rss = limpiar(getattr(e, "summary", ""))
            enlace = limpiar(getattr(e, "link", "")) or "https://news.google.com"
            fecha = formatear_fecha_es(limpiar(getattr(e, "published", "")))

            foto = None
            for f_url in FOTOS:
                if f_url not in usadas:
                    foto = f_url
                    usadas.add(f_url)
                    break
            if not foto:
                foto = FOTOS[len(articulos) % len(FOTOS)]

            idx_act = len(articulos)
            cuerpo, bajada = armar_nota(titulo, resumen_rss, cat, idx_act)

            articulos.append({
                "id": idx_act + 1,
                "categoria": cat,
                "titulo": titulo,
                "resumen": bajada,
                "contenido": cuerpo,
                "imagen": foto,
                "enlace": enlace,
                "fecha": fecha,
            })

    with open("noticias.js", "w", encoding="utf-8") as f:
        f.write("const NOTICIAS = " + json.dumps(articulos, ensure_ascii=False, indent=2) + ";\n")

    print(f"[OK] {len(articulos)} artículos con cruce de fuentes e imágenes únicas.")

if __name__ == "__main__":
    main()
