import json
import re
import html
import urllib.parse
from email.utils import parsedate_to_datetime
from datetime import timezone, timedelta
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

DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]

def limpiar(txt):
    if not txt:
        return ""
    s = html.unescape(str(txt))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()

def formatear_fecha_es(raw_fecha):
    if not raw_fecha:
        return "Hoy"
    try:
        dt = parsedate_to_datetime(raw_fecha)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        dt_local = dt.astimezone(timezone(timedelta(hours=-4)))
        return f"{DIAS_ES[dt_local.weekday()]}, {dt_local.day} {MESES_ES[dt_local.month - 1]} {dt_local.year} · {dt_local.strftime('%H:%M')}"
    except Exception:
        return raw_fecha

def extraer_medio(titulo):
    m = re.search(r"\s-\s([^-]+)$", titulo)
    if m:
        return m.group(1).strip(), re.sub(r"\s-\s[^-]+$", "", titulo).strip()
    return "Prensa especializada", titulo.strip()

def obtener_angulo_secundario(consulta, titular_actual):
    palabras = [
        p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{4,}", consulta)
        if p.lower() not in {"para", "como", "sobre", "tras", "entre", "este", "esta", "unos", "unas", "del", "las", "los", "pueden", "podrían"}
    ]
    if not palabras:
        return ""
    q = urllib.parse.quote(" ".join(palabras[:3]))
    url = f"https://news.google.com/rss/search?q={q}&hl=es-419&gl=US&ceid=US:es-419"
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        d = feedparser.parse(r.text)
        for e in getattr(d, "entries", [])[:5]:
            t = limpiar(getattr(e, "title", ""))
            medio, tc = extraer_medio(t)
            if tc and tc.lower() != titular_actual.lower() and len(tc.split()) >= 5:
                return f"En coberturas relacionadas, {medio} también destaca el debate en torno a \"{tc.lower()}\"."
    except Exception:
        pass
    return ""

def armar_articulo(titulo, categoria, idx):
    medio, titular_limpio = extraer_medio(titulo)
    angulo = obtener_angulo_secundario(titular_limpio, titular_limpio)

    p1 = f"{titular_limpio}. De acuerdo con el reporte difundido por {medio}, el asunto gana peso en la agenda de {categoria.lower()} y despierta atención por su impacto práctico."

    p2 = (
        f"Más allá del titular inicial, este tipo de novedades suele mover decisiones de usuarios, empresas y mercados a corto plazo, "
        f"ya sea por cambios en los costos, en los niveles de seguridad o en las reglas del sector."
    )

    if angulo:
        p3 = f"{angulo} Contrastar estos puntos ayuda a distinguir entre el impacto inmediato de la noticia y sus efectos de fondo."
    else:
        p3 = (
            f"Los próximos días serán clave para comprobar el alcance real de este hecho en {categoria.lower()}, "
            f"a medida que surjan confirmaciones, cifras o respuestas oficiales."
        )

    resumen_corto = f"{titular_limpio}. Reporte de {medio} en {categoria.lower()}."
    cuerpo = f"<p>{p1}</p>\n\n<h2>Por qué importa</h2>\n<p>{p2}</p>\n\n<h2>Qué observar</h2>\n<p>{p3}</p>"
    return cuerpo, resumen_corto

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
            fecha = formatear_fecha_es(limpiar(getattr(e, "published", "")))

            foto = None
            for f_url in FOTOS:
                if f_url not in usadas:
                    foto = f_url
                    usadas.add(f_url)
                    break
            if not foto:
                foto = FOTOS[len(articulos) % len(FOTOS)]

            cuerpo, resumen = armar_articulo(titulo, cat, len(articulos))
            articulos.append({
                "id": len(articulos) + 1,
                "categoria": cat,
                "titulo": titulo,
                "resumen": resumen,
                "contenido": cuerpo,
                "imagen": foto,
                "fecha": fecha,
            })

    with open("noticias.js", "w", encoding="utf-8") as f:
        f.write("const NOTICIAS = " + json.dumps(articulos, ensure_ascii=False, indent=2) + ";\n")

    print(f"[OK] {len(articulos)} artículos redactados con mayor fluidez.")

if __name__ == "__main__":
    main()
