"""
Pulso Diario - generador de noticias.

Cada ejecución:
  1. Lee los RSS de Google News.
  2. Agrega solo las noticias NUEVAS a articulos.json (archivo histórico).
  3. Genera una página HTML por noticia en noticias/<slug>.html
  4. Genera index.html (portada), categorías, páginas legales, noticias/ (archivo) y sitemap.xml

Análisis propio (recomendado): crea un archivo analisis/<slug>.txt con tu texto
(párrafos separados por una línea en blanco) y aparecerá en esa noticia.
"""
import hashlib
import time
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


CSS += """
header .bar{max-width:1100px;margin:0 auto;display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:10px}
header .logo{color:#fff;font-weight:900;font-size:1.3rem;text-decoration:none}
header nav a{color:#d4d4d8;margin-left:18px;text-decoration:none;font-weight:600;font-size:.95rem;letter-spacing:0}
header nav a:hover{color:#fff}
main.wide{max-width:1100px}
.destacada{display:grid;grid-template-columns:1.3fr 1fr;gap:0;background:#fff;border-radius:10px;overflow:hidden;margin-bottom:28px;box-shadow:0 1px 4px rgba(0,0,0,.08)}
.destacada img{width:100%;height:100%;object-fit:cover;min-height:240px;display:block}
.destacada .txt{padding:24px}
.destacada h2{font-size:1.7rem;line-height:1.25;margin:6px 0 10px}
.destacada h2 a,.card h3 a{color:#18181b;text-decoration:none}
.destacada h2 a:hover,.card h3 a:hover{color:#b91c1c}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:20px}
.card{background:#fff;border-radius:10px;overflow:hidden;box-shadow:0 1px 4px rgba(0,0,0,.08)}
.card img{width:100%;height:150px;object-fit:cover;display:block}
.card .txt{padding:14px}
.card h3{font-size:1.02rem;line-height:1.35;margin:4px 0}
.tag{color:#c81e1e;font-weight:800;font-size:.75rem;text-transform:uppercase;letter-spacing:.5px}
.seccion{font-size:1.3rem;border-left:4px solid #c81e1e;padding-left:10px;margin:30px 0 14px}
footer a{color:#666;margin:0 8px}
@media(max-width:700px){.destacada{grid-template-columns:1fr}header nav a{margin:0 12px 0 0}}
"""

NAV = (f'<a href="{BASE_URL}/">Inicio</a><a href="{BASE_URL}/categoria/finanzas.html">Finanzas</a>'
       f'<a href="{BASE_URL}/categoria/actualidad.html">Actualidad</a><a href="{BASE_URL}/noticias/">Archivo</a>')
FOOT = "".join(f'<a href="{BASE_URL}/{k}.html">{t}</a>' for k, t in
               [("sobre-nosotros", "Sobre nosotros"), ("contacto", "Contacto"),
                ("privacidad", "Privacidad"), ("aviso-legal", "Aviso legal")])

CORREO = "pulso-diario@gmail.com"   # <-- CAMBIA ESTO por tu correo real

MAIL = f'<a href="mailto:{CORREO}">{CORREO}</a>' if "ejemplo.com" not in CORREO else "nuestras redes sociales"
X_URL = ""    # <-- pega aquí la URL de tu cuenta de X cuando la crees (ej. https://x.com/PulsoDiarioNews)
FB_URL = ""   # <-- pega aquí la URL de tu página de Facebook
FOOT += (f'<a href="{X_URL}" target="_blank" rel="noopener me">X</a>' if X_URL else "")
FOOT += (f'<a href="{FB_URL}" target="_blank" rel="noopener me">Facebook</a>' if FB_URL else "")

ICONO = ('<rect width="64" height="64" rx="14" fill="#111317"/><polyline points="6,35 20,35 27,19 35,50 41,27 45,35 58,35" '
         'fill="none" stroke="#c81e1e" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
FAVICON_SVG = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64">{ICONO}</svg>'
LOGO_SVG = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 250 44" width="250" height="44">'
            f'<g transform="scale(0.6875)">{ICONO}</g>'
            f'<text x="54" y="30" font-family="Arial,Helvetica,sans-serif" font-weight="900" font-size="22" '
            f'letter-spacing="1" fill="#ffffff">PULSO <tspan fill="#c81e1e">DIARIO</tspan></text></svg>')
OG_DEFAULT = (f'<meta property="og:image" content="{BASE_URL}/og.png">'
              f'<meta name="twitter:card" content="summary_large_image">')

CSS += """
h1,h2,.destacada h2{font-family:Georgia,"Times New Roman",serif}
.logo img{display:block}
.franja{background:#c81e1e;color:#fff;text-align:center;font-size:.72rem;padding:5px;letter-spacing:1.5px;font-weight:700}
.card{transition:transform .15s,box-shadow .15s}
.card:hover{transform:translateY(-3px);box-shadow:0 8px 18px rgba(0,0,0,.14)}
article p,article li{font-size:1.07rem}
.share{margin:22px 0}
.share a{display:inline-block;background:#111317;color:#fff;padding:7px 16px;border-radius:20px;margin:0 8px 8px 0;text-decoration:none;font-size:.85rem;font-weight:700}
.share a:hover{background:#c81e1e}
"""

LEGALES = {
    "sobre-nosotros": ("Sobre nosotros", f"""
<p>{SITE} reúne y organiza noticias de finanzas, mercados y actualidad en español. Cada nota enlaza a la fuente original e incluye otras coberturas del mismo tema para que el lector pueda contrastar.</p>
<h2>Cómo trabajamos</h2>
<p>La selección de titulares se realiza de forma automática a partir de fuentes públicas (Google News). El contenido marcado como "Análisis de {SITE}" es redacción propia. No publicamos recomendaciones de inversión.</p>
<h2>Fuentes y derechos</h2>
<p>Los titulares y marcas pertenecen a sus respectivos medios. Si eres titular de contenidos y quieres que se modifique o retire algo, escríbenos.</p>"""),
    "contacto": ("Contacto", f"""
<p>Para sugerencias, correcciones o solicitudes de retiro de contenido, escríbenos a {MAIL}.</p>
<p>Respondemos lo antes posible.</p>"""),
    "privacidad": ("Política de privacidad", f"""
<p>En {SITE} respetamos tu privacidad. No pedimos registro ni recopilamos datos personales de forma directa.</p>
<h2>Registros y cookies</h2>
<p>El sitio se aloja en GitHub Pages, que puede registrar datos técnicos de acceso (dirección IP, navegador) según su propia política. Los anuncios de redes publicitarias externas, como Adsterra, pueden usar cookies o identificadores para mostrar y medir anuncios según las políticas de cada proveedor.</p>
<h2>Enlaces externos</h2>
<p>Nuestras notas enlazan a sitios de terceros sobre cuyas prácticas de privacidad no tenemos control.</p>
<h2>Contacto</h2>
<p>Para cualquier consulta sobre privacidad: {MAIL}.</p>"""),
    "aviso-legal": ("Aviso legal", f"""
<h2>Contenido informativo</h2>
<p>La información publicada en {SITE} tiene fines exclusivamente informativos y educativos. No constituye asesoría financiera, legal ni de inversión.</p>
<h2>Riesgo</h2>
<p>Invertir implica riesgos, incluida la pérdida del capital. Consulta con un profesional antes de tomar decisiones financieras.</p>
<h2>Responsabilidad</h2>
<p>Procuramos que la información sea correcta, pero no garantizamos su exactitud ni actualización. Las marcas y contenidos de terceros pertenecen a sus propietarios.</p>"""),
}


# ---- IA: se configura con secretos de GitHub (LLM_API_KEY, opcional LLM_MODEL / LLM_API_URL) ----
LLM_URL = os.environ.get("LLM_API_URL", "")   # vacío = API nativa de Gemini
LLM_KEY = os.environ.get("LLM_API_KEY", "")
LLM_MODEL = os.environ.get("LLM_MODEL", "")   # vacío = se elige solo un modelo disponible
MAX_IA = 4        # artículos con IA por ejecución (cuida el límite gratuito)
ADS_MID = ""      # anuncio extra a mitad del artículo (pega otro código de Adsterra)
ADS_EXTRA = ""    # scripts globales de Adsterra (social bar, etc.), van antes de </body>
ARCHIVO_REF = []  # noticias visibles (se llena en main)

CSS += """
.nota-ia{font-size:.85rem;color:#555;background:#efeee8;padding:10px 12px;border-radius:6px;margin:16px 0}
.fuentes{font-size:.8rem;color:#666;margin-top:18px}
"""

SISTEMA = ("Eres redactor de un medio de finanzas y actualidad en español neutro. Escribe una nota original y clara "
           "usando SOLO hechos presentes en las fuentes. Reglas: no inventes cifras, fechas, citas ni nombres; "
           "no copies frases literales (parafrasea); si las fuentes difieren, dilo; atribuye con 'según [medio]'; "
           "no des recomendaciones de compra/venta ni predicciones; tono informativo. "
           "Si las fuentes no tratan de la noticia indicada, devuelve titulo vacío y parrafos vacío. "
           'Devuelve SOLO JSON: {"titulo": "titular propio, máx 90 caracteres", "descripcion": "máx 150 caracteres", '
           '"parrafos": ["..."]}. Entre 5 y 8 elementos en "parrafos" (uno puede ser subtítulo si empieza con "## "), '
           "entre 300 y 500 palabras en total.")


UA = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Safari/537.36"}


def texto_directo(url):
    """Descarga una nota y extrae solo el texto del artículo."""
    try:
        import trafilatura
        if not url or "news.google.com" in url:
            return ""
        bajado = trafilatura.fetch_url(url)
        if not bajado:
            bajado = requests.get(url, headers=UA, timeout=12).text
        return (trafilatura.extract(bajado) or "")[:3500]
    except Exception as e:
        print(f"[IA] no se pudo leer {url[:60]}: {e}")
        return ""


def texto_fuente(enlace):
    """Enlace de Google News -> enlace real del medio -> texto."""
    url = enlace
    try:
        from googlenewsdecoder import gnewsdecoder
        r = gnewsdecoder(enlace, interval=1)
        if r.get("status"):
            url = r["decoded_url"]
        else:
            print(f"[IA] decodificador: {r.get('message')}")
    except Exception as e:
        print(f"[IA] decodificador: {e}")
    return texto_directo(url)


def fuentes_bing(titular, maximo=6):
    """Respaldo: enlaces directos a otros medios desde Bing Noticias (RSS)."""
    palabras = [p for p in re.findall(r"[A-Za-zÁÉÍÓÚáéíóúñÑ0-9]{4,}", titular) if p.lower() not in PALABRAS_VACIAS]
    q = urllib.parse.quote(" ".join(palabras[:6]))
    salida = []
    try:
        r = requests.get(f"https://www.bing.com/news/search?q={q}&format=rss&setlang=es", headers=UA, timeout=12)
        for e in feedparser.parse(r.text).entries[:15]:
            link = getattr(e, "link", "")
            m = re.search(r"[?&]url=([^&]+)", link)
            real = urllib.parse.unquote(m.group(1)) if m else link
            medio = urllib.parse.urlparse(real).netloc.replace("www.", "")
            if real and medio and medio not in {x["medio"] for x in salida}:
                salida.append({"medio": medio, "enlace": real})
            if len(salida) >= maximo:
                break
    except Exception as e:
        print(f"[IA] bing: {e}")
    print(f"[IA] bing devolvió {len(salida)} enlaces")
    return salida


API_FALLO = {"v": False}
_MODELOS_CANDIDATOS = []
_INDICE_MODELO = 0


def _obtener_candidatos():
    """Construye una lista ordenada de modelos candidatos disponibles en la API de Gemini."""
    global _MODELOS_CANDIDATOS
    if _MODELOS_CANDIDATOS:
        return _MODELOS_CANDIDATOS

    if LLM_MODEL:
        _MODELOS_CANDIDATOS = [m.strip() for m in LLM_MODEL.split(",") if m.strip()]
        print("[IA] modelos configurados:", ", ".join(_MODELOS_CANDIDATOS))
        return _MODELOS_CANDIDATOS

    preferidos = [
        "gemini-3.5-flash-lite",
        "gemini-3.5-flash",
        "gemini-2.5-flash-lite",
        "gemini-3.1-flash-lite",
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
    ]
    excluidos = ("image", "tts", "live", "audio", "embed", "robotics", "computer", "gemma", "transcribe", "nano-banana")

    try:
        r = requests.get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            params={"pageSize": 200},
            headers={"x-goog-api-key": LLM_KEY},
            timeout=20,
        )
        r.raise_for_status()
        disponibles = [
            m["name"].split("/")[-1]
            for m in r.json().get("models", [])
            if "generateContent" in m.get("supportedGenerationMethods", [])
        ]
        print("[IA] modelos disponibles:", ", ".join(disponibles[:30]))

        ordenados = [m for m in preferidos if m in disponibles]
        extras = [
            m for m in disponibles
            if m not in ordenados and m != "gemini-2.5-flash" and not any(bad in m for bad in excluidos)
        ]
        _MODELOS_CANDIDATOS = ordenados + extras
    except Exception as e:
        print(f"[IA] no se pudo listar modelos: {e}")
        _MODELOS_CANDIDATOS = preferidos

    if not _MODELOS_CANDIDATOS:
        _MODELOS_CANDIDATOS = ["gemini-3.5-flash-lite"]

    print("[IA] candidatos:", ", ".join(_MODELOS_CANDIDATOS[:6]))
    return _MODELOS_CANDIDATOS


def llamar_llm(usuario):
    global _INDICE_MODELO
    candidatos = _obtener_candidatos()

    if LLM_URL:   # modo opcional compatible con OpenAI (otros proveedores)
        modelo = candidatos[_INDICE_MODELO % len(candidatos)]
        r = requests.post(
            LLM_URL,
            headers={"Authorization": f"Bearer {LLM_KEY}"},
            timeout=90,
            json={
                "model": modelo,
                "temperature": 0.3,
                "messages": [{"role": "system", "content": SISTEMA}, {"role": "user", "content": usuario}],
            },
        )
        if r.status_code != 200:
            raise RuntimeError(f"{r.status_code} {r.text[:300]}")
        txt = r.json()["choices"][0]["message"]["content"]
        return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])

    # API nativa de Gemini con reintentos y rotación automática ante 404/429/500/503
    ultimo_error = None
    total_modelos = len(candidatos)

    for offset in range(total_modelos):
        idx = (_INDICE_MODELO + offset) % total_modelos
        modelo = candidatos[idx]
        for intento in range(2):
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{modelo}:generateContent",
                    headers={"x-goog-api-key": LLM_KEY},
                    timeout=90,
                    json={
                        "systemInstruction": {"parts": [{"text": SISTEMA}]},
                        "contents": [{"role": "user", "parts": [{"text": usuario}]}],
                        "generationConfig": {"temperature": 0.3, "responseMimeType": "application/json"},
                    },
                )
                if r.status_code == 404:
                    ultimo_error = RuntimeError(f"[{modelo}] 404 {r.text[:250]}")
                    print(f"[IA] {modelo} no disponible (404), saltando al siguiente...")
                    break
                if r.status_code in (503, 429, 500):
                    ultimo_error = RuntimeError(f"[{modelo}] {r.status_code} {r.text[:250]}")
                    print(f"[IA] {modelo} respondió {r.status_code} (intento {intento + 1}/2)")
                    time.sleep(3 * (intento + 1))
                    continue
                if r.status_code != 200:
                    raise RuntimeError(f"[{modelo}] {r.status_code} {r.text[:300]}")

                _INDICE_MODELO = idx
                txt = "".join(p.get("text", "") for p in r.json()["candidates"][0]["content"]["parts"])
                return json.loads(txt[txt.find("{"): txt.rfind("}") + 1])
            except requests.Timeout as e:
                ultimo_error = RuntimeError(f"[{modelo}] timeout: {e}")
                print(f"[IA] {modelo} tuvo timeout (intento {intento + 1}/2)")
                time.sleep(2)

        print(f"[IA] cambiando de modelo tras fallo en {modelo}...")

    raise ultimo_error or RuntimeError("Ningún modelo candidato respondió")


def _normalizar_numeros(txt):
    """Extrae números normalizados (sin separadores de miles/decimales) para evitar falsos descartes."""
    nums = set()
    for m in re.findall(r"\d[\d.,]*\d|\d+", txt):
        limpio = re.sub(r"[.,]", "", m)
        if len(limpio) >= 2:
            nums.add(limpio)
    return nums


def validar_ia(art, base):
    """Filtros automáticos: valida formato, longitud mínima y coherencia sin bloquear por formato numérico."""
    try:
        ps = [p.strip() for p in art["parrafos"] if isinstance(p, str) and p.strip()]
        tit, desc = art["titulo"].strip(), art["descripcion"].strip()
    except Exception:
        print("[IA] descartado: respuesta sin el formato esperado")
        return None
    texto = " ".join(ps)
    if not tit or len(texto.split()) < 180:
        print(f"[IA] descartado: muy corto ({len(texto.split())} palabras)")
        return None
    if re.search(r"(?i)garantizad|\b(compra|vende|invierte)\s+(ahora|ya)\b", texto):
        print("[IA] descartado: lenguaje de recomendación")
        return None
    nums_base = _normalizar_numeros(base)
    nums_art = _normalizar_numeros(texto)
    malas = [n for n in nums_art if n not in nums_base]
    # Solo descarta si hay múltiples cifras completamente ajenas a las fuentes
    if len(malas) > 3:
        print(f"[IA] descartado: demasiadas cifras ajenas a las fuentes {malas[:5]}")
        return None
    return {"titulo": tit[:110], "descripcion": desc[:160], "parrafos": ps}


def generar_articulo_ia(a):
    consulta = a.get("titular_orig", a["titular"])
    fuentes = []
    for f in fuentes_bing(consulta, maximo=8):      # enlaces directos a varios medios
        if len(fuentes) >= 4:
            break
        t = texto_directo(f["enlace"])[:2200]
        if len(t) > 350:
            fuentes.append({"medio": f["medio"], "enlace": f["enlace"], "texto": t})
    print(f"[IA] {len(fuentes)} fuentes con texto para: {consulta[:60]}")
    if len(fuentes) < 2:          # sin al menos 2 fuentes con texto real, no se escribe nada
        return None
    usuario = (f"NOTICIA: {consulta}\n\nFUENTES:\n\n"
               + "\n\n".join(f"[{f['medio']}]\n{f['texto']}" for f in fuentes))
    time.sleep(5)                 # respeta el límite por minuto del plan gratuito
    try:
        art = llamar_llm(usuario)
    except Exception as e:
        API_FALLO["v"] = True
        print(f"[IA] error al llamar a la IA: {e}")
        return None
    base = " ".join(f["texto"] for f in fuentes) + " " + a["fecha_iso"]
    ok = validar_ia(art, base)
    if ok:
        ok["fuentes"] = [{"medio": f["medio"], "enlace": f["enlace"]} for f in fuentes]
    return ok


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


def otras_coberturas(titular, maximo=4):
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
    ia = a.get("ia")
    if ia:
        out = []
        for i, p in enumerate(ia["parrafos"]):
            out.append(f"<h2>{esc(p[3:])}</h2>" if p.startswith("## ") else f"<p>{esc(p)}</p>")
            if i == 1 and ADS_MID:
                out.append(ADS_MID)
        rel = [x for x in ARCHIVO_REF if x["slug"] != a["slug"] and x["categoria"] == a["categoria"]][:4]
        if rel:
            out.append("<h2>Te puede interesar</h2><ul>" + "".join(
                f'<li><a href="{BASE_URL}/noticias/{x["slug"]}.html">{esc(x["titular"])}</a></li>' for x in rel) + "</ul>")
        out.append('<p class="nota-ia">Resumen elaborado con asistencia de inteligencia artificial a partir de varias '
                   'fuentes. Información de carácter general; no constituye asesoría financiera.</p>')
        out.append('<p class="fuentes">Fuentes consultadas: ' + " · ".join(
            f'<a href="{esc(f["enlace"])}" target="_blank" rel="noopener nofollow">{esc(f["medio"])}</a>'
            for f in ia["fuentes"]) + "</p>")
        return "".join(out)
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


def pagina_html(titulo_pagina, descripcion, canonical, cuerpo, extra_head="", clase=""):
    return f"""<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{esc(titulo_pagina)}</title>
<meta name="description" content="{esc(descripcion)}">
<link rel="canonical" href="{esc(canonical)}">
<link rel="icon" type="image/svg+xml" href="{BASE_URL}/favicon.svg">
{'' if 'og:image' in extra_head else OG_DEFAULT}
<meta property="og:title" content="{esc(titulo_pagina)}">
<meta property="og:description" content="{esc(descripcion)}">
<meta property="og:type" content="article">
<meta property="og:url" content="{esc(canonical)}">
{extra_head}
<style>{CSS}</style>
</head>
<body>
<div class="franja">FINANZAS · MERCADOS · ACTUALIDAD</div>
<header><div class="bar"><a class="logo" href="{BASE_URL}/"><img src="{BASE_URL}/logo.svg" alt="Pulso Diario" height="38"></a><nav>{NAV}</nav></div></header>
<main class="{clase}">
{cuerpo}
</main>
<footer><p>{FOOT}</p>{SITE} · Contenido informativo, no constituye asesoría financiera ni de inversión.</footer>
{ADS_EXTRA}</body>
</html>
"""


def pagina_noticia(a):
    url = f"{BASE_URL}/noticias/{a['slug']}.html"
    desc = ((a.get("ia") or {}).get("descripcion") or f"{a['titular']} Resumen y otras coberturas. Fuente: {a['medio']}.")[:160]
    leer_mas = "" if a.get("ia") else (f'<p><a href="{esc(a["enlace"])}" target="_blank" rel="noopener nofollow">'
                                       f'Leer la nota completa en {esc(a["medio"])} ↗</a></p>')
    q = urllib.parse.quote
    share = (f'<p class="share">Compartir: '
             f'<a href="https://twitter.com/intent/tweet?text={q(a["titular"])}&url={q(url)}" target="_blank" rel="noopener">X</a>'
             f'<a href="https://www.facebook.com/sharer/sharer.php?u={q(url)}" target="_blank" rel="noopener">Facebook</a>'
             f'<a href="https://wa.me/?text={q(a["titular"] + " " + url)}" target="_blank" rel="noopener">WhatsApp</a></p>')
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
{leer_mas}
</article>
{share}
{ADS_HTML}
<p class="nav"><a href="{BASE_URL}/">← Inicio</a><a href="{BASE_URL}/noticias/">Más noticias</a></p>"""
    extra += f'<meta property="og:image" content="{esc(a["imagen"])}"><meta name="twitter:card" content="summary_large_image">'
    if not a.get("ia"):          # sin artículo IA válido: página fina, no se indexa
        extra += '<meta name="robots" content="noindex,follow">'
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


def tarjeta(a):
    u = f"{BASE_URL}/noticias/{a['slug']}.html"
    return (f'<div class="card"><a href="{u}"><img src="{esc(a["imagen"])}" alt="" loading="lazy"></a>'
            f'<div class="txt"><span class="tag">{esc(a["categoria"])}</span>'
            f'<h3><a href="{u}">{esc(a["titular"])}</a></h3>'
            f'<small>{esc(a["medio"])} · {esc(a["fecha"])}</small></div></div>')


def pagina_home(archivo):
    desc = "Noticias de finanzas, mercados y actualidad en español, con fuentes y otras coberturas."
    if not archivo:
        cuerpo = f"<h1>{SITE}</h1><p>Pronto publicaremos las primeras noticias.</p>"
    else:
        d = archivo[0]
        u = f"{BASE_URL}/noticias/{d['slug']}.html"
        cuerpo = (f'<h1 class="seccion">Últimas noticias de finanzas y actualidad</h1>'
                  f'<div class="destacada"><a href="{u}"><img src="{esc(d["imagen"])}" alt=""></a>'
                  f'<div class="txt"><span class="tag">{esc(d["categoria"])}</span>'
                  f'<h2><a href="{u}">{esc(d["titular"])}</a></h2>'
                  f'<p>{esc(d["medio"])} informa sobre este tema. Lee el resumen y otras coberturas.</p>'
                  f'<small>{esc(d["fecha"])}</small></div></div>'
                  f'<div class="grid">{"".join(tarjeta(a) for a in archivo[1:13])}</div>'
                  f'{ADS_HTML}'
                  f'<p class="nav"><a href="{BASE_URL}/noticias/">Ver todas las noticias →</a></p>')
    return pagina_html(f"{SITE} — Finanzas, Mercados y Actualidad", desc, f"{BASE_URL}/", cuerpo, clase="wide")


def pagina_categoria(cat, archivo):
    items = [a for a in archivo if a["categoria"] == cat][:60]
    cuerpo = (f'<h1 class="seccion">{esc(cat)}</h1><div class="grid">{"".join(tarjeta(a) for a in items)}</div>'
              f'<p class="nav"><a href="{BASE_URL}/">← Inicio</a></p>')
    return pagina_html(f"{cat} | {SITE}", f"Últimas noticias de {cat.lower()} en {SITE}.",
                       f"{BASE_URL}/categoria/{cat.lower()}.html", cuerpo, clase="wide")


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

    if LLM_KEY:
        hechos = 0
        for a in sorted(archivo, key=lambda x: x["fecha_iso"], reverse=True):
            if hechos >= MAX_IA:
                break
            if a.get("ia") or a.get("ia_intentos", 0) >= 8:
                continue
            hechos += 1
            a["ia_intentos"] = a.get("ia_intentos", 0) + 1
            a["ia"] = generar_articulo_ia(a)
            if API_FALLO["v"]:
                a["ia_intentos"] -= 1
                print("[IA] la IA no respondió; se detiene esta ejecución (no se gastan intentos)")
                break
            if a["ia"]:
                a["titular_orig"] = a.get("titular_orig", a["titular"])
                a["titular"] = a["ia"]["titulo"]
            print(f"[IA] {'OK' if a['ia'] else 'sin artículo'}: {a.get('titular_orig', a['titular'])[:60]}")

    archivo.sort(key=lambda a: a["fecha_iso"], reverse=True)
    archivo = archivo[:MAX_ARCHIVO]
    visibles = [a for a in archivo if a.get("ia")] or archivo   # solo se muestran/indexan los artículos IA válidos
    ARCHIVO_REF[:] = visibles

    with open("articulos.json", "w", encoding="utf-8") as f:
        json.dump(archivo, f, ensure_ascii=False, indent=1)

    with open("logo.svg", "w", encoding="utf-8") as f:
        f.write(LOGO_SVG)
    with open("favicon.svg", "w", encoding="utf-8") as f:
        f.write(FAVICON_SVG)
    with open("redes.txt", "w", encoding="utf-8") as f:     # textos listos para copiar y pegar en X / Facebook
        for a in visibles[:10]:
            f.write(f"{a['titular']}\n{BASE_URL}/noticias/{a['slug']}.html\n#Finanzas #Economía #Mercados\n\n---\n\n")
    os.makedirs("noticias", exist_ok=True)
    for a in archivo:
        with open(os.path.join("noticias", f"{a['slug']}.html"), "w", encoding="utf-8") as f:
            f.write(pagina_noticia(a))
    with open(os.path.join("noticias", "index.html"), "w", encoding="utf-8") as f:
        f.write(pagina_listado(visibles))

    # Portada, categorías y páginas legales (HTML estático)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(pagina_home(visibles))
    os.makedirs("categoria", exist_ok=True)
    for cat, _ in FEEDS:
        with open(os.path.join("categoria", f"{cat.lower()}.html"), "w", encoding="utf-8") as f:
            f.write(pagina_categoria(cat, visibles))
    for clave, (t, cuerpo) in LEGALES.items():
        with open(f"{clave}.html", "w", encoding="utf-8") as f:
            f.write(pagina_html(f"{t} | {SITE}", f"{t} de {SITE}.", f"{BASE_URL}/{clave}.html", f"<h1>{t}</h1>{cuerpo}"))

    # Sitemap
    hoy = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    urls = [f"  <url><loc>{BASE_URL}/</loc><lastmod>{hoy}</lastmod><changefreq>hourly</changefreq><priority>1.0</priority></url>",
            f"  <url><loc>{BASE_URL}/noticias/</loc><lastmod>{hoy}</lastmod><changefreq>hourly</changefreq><priority>0.8</priority></url>"]
    for a in [x for x in visibles if x.get("ia")]:
        urls.append(f"  <url><loc>{BASE_URL}/noticias/{a['slug']}.html</loc>"
                    f"<lastmod>{a['fecha_iso'][:10]}</lastmod><priority>0.6</priority></url>")
    for cat, _ in FEEDS:
        urls.append(f"  <url><loc>{BASE_URL}/categoria/{cat.lower()}.html</loc><lastmod>{hoy}</lastmod><priority>0.7</priority></url>")
    for clave in LEGALES:
        urls.append(f"  <url><loc>{BASE_URL}/{clave}.html</loc><priority>0.3</priority></url>")
    with open("sitemap.xml", "w", encoding="utf-8") as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
                + "\n".join(urls) + "\n</urlset>\n")

    print(f"[OK] {nuevos} noticias nuevas · {len(archivo)} en el archivo · sitemap con {len(urls)} URLs.")


if __name__ == "__main__":
    main()
