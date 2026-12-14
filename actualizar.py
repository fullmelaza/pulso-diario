"""
Pulso Diario - generador de noticias.

Cada ejecución:
  1. Lee los RSS de Google News.
  2. Agrega solo las noticias NUEVAS a articulos.json (archivo histórico).
  3. Genera una página HTML por noticia en noticias/<slug>.html
  4. Genera noticias/index.html (listado), noticias.js (portada) y sitemap.xml

Análisis propio (recomendado): crea un archivo analisis/<slug>.txt con tu texto
(párrafos separados por una línea en blanco) y aparecerá en esa noticia.
"""
import hashlib
import html
import json
import os
import re
import unicodedata
import urllib.parse
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime

import feedparser
import requests

BASE_URL = "https://fullmelaza.github.io/pulso-diario"
SITE = "Pulso Diario"
MAX_ARCHIVO = 500      # máximo de noticias guardadas
MAX_HOME = 12          # noticias que salen en la portada (noticias.js)
POR_FEED = 4           # noticias nuevas a leer por feed en cada ejecución
TZ = timezone(timedelta(hours=-4))

FEEDS = [
    ("Finanzas", "https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=es-419&gl=US&ceid=US:es-419"),
    ("Actualidad", "https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=es-419&gl=US&ceid=US:es-419"),
]

FOTO_IDS = [
    "photo-1611974789855-9c2a0a7236a3", "photo-1550751827-4bd374c3f58b",
    "photo-1526304640581-d334cdbbf45e", "photo-1677442136019-21780ecad995",
    "photo-1559526324-4b87b5e36e44", "photo-1518770660439-4636190af475",
    "photo-1579621970563-ebec7560ff3e", "photo-1563986768609-322da13575f3",
    "photo-1504384308090-c894fdcc538d", "photo-1451187580459-43490279c0fa",
    "photo-1526628953301-3e589a6a8b74", "photo-1460925895917-afdab827c52f",
]

DIAS_ES = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES_ES = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"]
PALABRAS_VACIAS = {"para", "como", "sobre", "tras", "entre", "este", "esta", "unos", "unas",
                   "del", "las", "los", "pueden", "podrían", "con", "por", "que", "una", "más"}

# Banner nativo de Adsterra (déjalo como "" si no quieres anuncios en las noticias)
ADS_HTML = (
    '<div style="margin:24px 0;text-align:center">'
    '<small style="color:#777">Publicidad</small>'
    '<script async fetchpriority="high" data-cfasync="false" '
    'src="https://bauval.org/21/f83705d8cb38cc0e326fa0fd05d78184"></script>'
    '<div id="container-f83705d8cb38cc0e326fa0fd05d78184"></div></div>'
)

CSS = """
*{box-sizing:border-box;margin:0;padding:0}
body{background:#f7f6f2;color:#18181b;font-family:system-ui,-apple-system,"Segoe UI",Roboto,sans-serif;line-height:1.7}
header{background:#111317;border-bottom:3px solid #c81e1e;padding:14px 18px}
header a{color:#fff;font-weight:900;font-size:1.3rem;text-decoration:none;letter-spacing:.5px}
main{max-width:760px;margin:0 auto;padding:24px 18px}
h1{font-size:1.9rem;line-height:1.25;margin-bottom:8px}
h2{font-size:1.3rem;margin:26px 0 8px}
.meta{color:#666;font-size:.9rem;margin-bottom:16px}
img.hero{width:100%;max-height:380px;object-fit:cover;border-radius:8px;margin:12px 0}
p{margin-bottom:14px}
ul{margin:0 0 14px 22px}
a{color:#b91c1c}
.nav{margin:26px 0}
.nav a{margin-right:16px;font-weight:700}
footer{border-top:1px solid #ddd;padding:22px 18px;text-align:center;color:#666;font-size:.85rem}
"""


# ---------- utilidades ----------
def esc(s):
    return html.escape(str(s or ""), quote=True)


def limpiar(txt):
    if not txt:
        return ""
    s = html.unescape(str(txt))
    s = re.sub(r"<[^>]+>", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def slugify(titular):
    s = unicodedata.normalize("NFKD", titular).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:70].strip("-")
    h = hashlib.md5(titular.encode("utf-8")).hexdigest()[:6]
    return f"{s}-{h}" if s else h


def foto_para(slug):
    i = int(hashlib.md5(slug.encode()).hexdigest(), 16) % len(FOTO_IDS)
    return f"https://images.unsplash.com/{FOTO_IDS[i]}?auto=format&fit=crop&w=900&q=80"


def fechas(raw):
    try:
        dt = parsedate_to_datetime(raw)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
    except Exception:
        dt = datetime.now(timezone.utc)
    loc = dt.astimezone(TZ)
    texto = f"{DIAS_ES[loc.weekday()]}, {loc.day} {MESES_ES[loc.month - 1]} {loc.year} · {loc.strftime('%H:%M')}"
    return texto, dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def extraer_medio(titulo):
    m = re.search(r"\s-\s([^-]+)$", titulo)
    if m:
        return m.group(1).strip(), re.sub(r"\s-\s[^-]+$", "", titulo).strip()
    return "Prensa especializada", titulo.strip()


def otras_coberturas(titular, maximo=3):
    """Busca otras notas sobre el mismo tema (datos reales del RSS, con enlace)."""
    palabras = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ]{4,}", titular)
                if p.lower() not in PALABRAS_VACIAS]
    if not palabras:
        return []
    q = urllib.parse.quote(" ".join(palabras[:3]))
    url = f"https://news.google.com/rss/search?q={q}&hl=es-419&gl=US&ceid=US:es-419"
    salida, medios = [], set()
    try:
        r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=10)
        d = feedparser.parse(r.text)
        for e in getattr(d, "entries", [])[:8]:
            medio, tc = extraer_medio(limpiar(getattr(e, "title", "")))
            enlace = getattr(e, "link", "")
            if (tc and tc.lower() != titular.lower() and len(tc.split()) >= 5
                    and enlace and medio not in medios):
                medios.add(medio)
                salida.append({"medio": medio, "titulo": tc, "enlace": enlace})
            if len(salida) >= maximo:
                break
    except Exception:
        pass
    return salida


def leer_analisis(slug):
    ruta = os.path.join("analisis", f"{slug}.txt")
    if not os.path.exists(ruta):
        return []
    with open(ruta, "r", encoding="utf-8") as f:
        return [p.strip() for p in f.read().split("\n\n") if p.strip()]


# ---------- HTML ----------
def cuerpo_html(a):
    """Contenido central de la noticia (se usa en la página y en noticias.js)."""
    partes = [f"<h2>La noticia</h2><p>{esc(a['medio'])} informa: {esc(a['titular'])}.</p>"]
    analisis = leer_analisis(a["slug"])
    if analisis:
        partes.append("<h2>Análisis de Pulso Diario</h2>")
        partes += [f"<p>{esc(p)}</p>" for p in analisis]
    if a.get("otras"):
        partes.append("<h2>Otras coberturas</h2><ul>")
        for o in a["otras"]:
            partes.append(
                f'<li><a href="{esc(o["enlace"])}" target="_blank" rel="noopener nofollow">'
                f'{esc(o["titulo"])}</a> — {esc(o["medio"])}</li>')
        partes.append("</ul>")
    return "".join(partes)


def pagina_html(titulo_pagina, descripcion, canonical, cuerpo, extra_head=""):
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(titulo_pagina)}</title>
<meta name="description" content="{esc(descripcion)}">
<link rel="canonical" href="{esc(canonical)}">
<meta property="og:title" content="{esc(titulo_pagina)}">
<meta property="og:description" content="{esc(descripcion)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{esc(canonical)}">
{extra_head}
<style>{CSS}</style>
</head>
<body>
<header><a href="{BASE_URL}/">PULSO DIARIO</a></header>
<main>
{cuerpo}
</main>
<footer>{SITE} · Contenido informativo, no constituye asesoría financiera ni de inversión.</footer>
</body>
</html>
"""


def pagina_noticia(a):
    url = f"{BASE_URL}/noticias/{a['slug']}.html"
    desc = f"{a['titular']} Resumen y otras coberturas. Fuente: {a['medio']}."[:160]
    schema = {
        "@context": "https://schema.org",
        "@type": "NewsArticle",
        "headline": a["titular"][:110],
        "datePublished": a["fecha_iso"],
        "dateModified": a["fecha_iso"],
        "image": [a["imagen"]],
        "mainEntityOfPage": url,
        "publisher": {"@type": "Organization", "name": SITE},
    }
    extra = '<script type="application/ld+json">' + \
        json.dumps(schema, ensure_ascii=False).replace("</", "<\\/") + "</script>"
    cuerpo = f"""<article>
<h1>{esc(a['titular'])}</h1>
<p class="meta">{esc(a['fecha'])} · {esc(a['categoria'])} · Fuente: {esc(a['medio'])}</p>
<img class="hero" src="{esc(a['imagen'])}" alt="Imagen ilustrativa: {esc(a['categoria'])}" loading="lazy">
{cuerpo_html(a)}
<p><a href="{esc(a['enlace'])}" target="_blank" rel="noopener nofollow">Leer la nota completa en {esc(a['medio'])} ↗</a></p>
</article>
{ADS_HTML}
<p class="nav"><a href="{BASE_URL}/">← Inicio</a><a href="{BASE_URL}/noticias/">Más noticias</a></p>"""
    return pagina_html(f"{a['titular']} | {SITE}", desc, url, cuerpo, extra)


def pagina_listado(archivo):
    items = "".join(
        f'<li><a href="{BASE_URL}/noticias/{a["slug"]}.html">{esc(a["titular"])}</a>'
        f' <small>— {esc(a["categoria"])} · {esc(a["fecha"])}</small></li>'
        for a in archivo)
    cuerpo = f"<h1>Todas las noticias</h1><ul>{items}</ul>" \
             f'<p class="nav"><a href="{BASE_URL}/">← Inicio</a></p>'
    return pagina_html(f"Todas las noticias | {SITE}",
                       "Archivo de noticias de finanzas y actualidad de Pulso Diario.",
                       f"{BASE_URL}/noticias/", cuerpo)


# ---------- principal ----------
def cargar_archivo():
    if os.path.exists("articulos.json"):
        try:
            with open("articulos.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return []


def main():
    archivo = cargar_archivo()
    existentes = {a["slug"] for a in archivo}
    nuevos = 0

    for cat, url in FEEDS:
        try:
            r = requests.get(url, headers={"User-Agent": "Mozilla/5.0"}, timeout=15)
            d = feedparser.parse(r.text)
        except Exception as e:
            print(f"[RSS] Error en {cat}: {e}")
            continue

        for e in getattr(d, "entries", [])[:POR_FEED]:
            titulo = limpiar(getattr(e, "title", ""))
            if not titulo:
                continue
            medio, titular = extraer_medio(titulo)
            slug = slugify(titular)
            if slug in existentes:
                continue
            fecha, fecha_iso = fechas(limpiar(getattr(e, "published", "")))
            archivo.append({
                "slug": slug,
                "categoria": cat,
                "titular": titular,
                "medio": medio,
                "enlace": getattr(e, "link", "") or BASE_URL,
                "fecha": fecha,
                "fecha_iso": fecha_iso,
                "imagen": foto_para(slug),
                "otras": otras_coberturas(titular),
            })
            existentes.add(slug)
            nuevos += 1

    archivo.sort(key=lambda a: a["fecha_iso"], reverse=True)
    archivo = archivo[:MAX_ARCHIVO]

    with open("articulos.json", "w", encoding="utf-8") as f:
        json.dump(archivo, f, ensure_ascii=False, indent=1)

    os.makedirs("noticias", exist_ok=True)
    for a in archivo:
        with open(os.path.join("noticias", f"{a['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(pagina_noticia(a))
    with open(os.path.join("noticias", "index.html"), "w", encoding="utf-8") as f:
        f.write(pagina_listado(archivo))

    # Portada (compatible con tu index.html actual)
    home = []
    for i, a in enumerate(archivo[:MAX_HOME], start=1):
        home.append({
            "id": i,
            "categoria": a["categoria"],
            "titulo": a["titular"],
            "resumen": f"{a['titular']} — {a['medio']}.",
            "contenido": cuerpo_html(a),
            "imagen": a["imagen"],
            "fecha": a["fecha"],
            "enlace": a["enlace"],
            "url": f"{BASE_URL}/noticias/{a['slug']}.html",
        })
    with open("noticias.js", "w", encoding="utf-8") as f:
        f.write("const NOTICIAS = " + json.dumps(home, ensure_ascii=False, indent=2) + ";\n")

    # Sitemap
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = [f"  <url><loc>{BASE_URL}/</loc><lastmod>{hoy}</lastmod><changefreq>hourly</changefreq><priority>1.0</priority></url>",
            f"  <url><loc>{BASE_URL}/noticias/</loc><lastmod>{hoy}</lastmod><changefreq>hourly</changefreq><priority>0.8</priority></url>"]
    for a in archivo:
        urls.append(f"  <url><loc>{BASE_URL}/noticias/{a['slug']}.html</loc>"
                    f"<lastmod>{a['fecha_iso'][:10]}</lastmod><priority>0.6</priority></url>")
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(urls) + "\n</urlset>\n")

    print(f"[OK] {nuevos} noticias nuevas · {len(archivo)} en el archivo · sitemap con {len(urls)} URLs.")


if __name__ == "__main__":
    main()
