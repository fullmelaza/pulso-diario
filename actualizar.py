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

APERTURAS = [
    "{titular}. {medio} informa sobre un movimiento que ya concentra miradas en {cat}.",
    "El foco en {cat} pasa hoy por: {titular}, según datos reportados por {medio}.",
    "{medio} difunde una novedad relevante: {titular}, un tema con lectura directa en {cat}.",
    "Atención en {cat}: {titular}. Así lo recoge el seguimiento publicado por {medio}.",
]

CONTEXTOS = [
    "Cuando ocurre un episodio así, el efecto inmediato suele notarse en las expectativas del sector, en la toma de decisiones y en la forma en que los usuarios evalúan riesgos.",
    "Más allá del impacto del primer momento, conviene revisar cómo se acomodan los actores involucrados y qué implicaciones prácticas deja para quienes siguen de cerca {cat}.",
    "Este tipo de reportes ayuda a medir el pulso del momento: separa el ruido inicial de los factores que sí pueden alterar precios, servicios o hábitos.",
]

CIERRES = [
    "La evolución en las próximas jornadas y las reacciones oficiales darán pistas claras sobre su alcance real.",
    "Seguir las actualizaciones vinculadas a este caso permitirá confirmar si se trata de un episodio puntual o de un cambio de tendencia.",
    "Las próximas confirmaciones y cifras asociadas serán determinantes para evaluar el peso de esta noticia en el mediano plazo.",
]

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
                return f"En otras notas vinculadas, {medio} aborda un ángulo cercano: \"{tc.lower()}\"."
    except Exception:
        pass
    return ""

def armar_articulo(titulo, categoria, idx):
    medio, titular_limpio = extraer_medio(titulo)
    cat_min = categoria.lower()
    angulo = obtener_angulo_secundario(titular_limpio, titular_limpio)

    p1 = APERTURAS[idx % len(APERTURAS)].format(titular=titular_limpio, medio=medio, cat=cat_min)
    p2 = CONTEXTOS[(idx + 1) % len(CONTEXTOS)].format(cat=cat_min)
    p3 = CIERRES[(idx + 2) % len(CIERRES)].format(cat=cat_min)
    if angulo:
        p3 = f"{angulo} {p3}"

    resumen_corto = f"{titular_limpio} — {medio}."
    cuerpo = f"<p>{p1}</p>\n\n<h2>Claves del tema</h2>\n<p>{p2}</p>\n\n<h2>Qué seguir de cerca</h2>\n<p>{p3}</p>"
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

    print(f"[OK] {len(articulos)} artículos generados con redacción variada.")

if __name__ == "__main__":
    main()
