import os
import json
import feedparser
import requests
import time

def main():
    api_key = os.getenv('OPENROUTER_API_KEY')
    # Updated RSS URLs for Spanish (es-419) and US region, with proper section topics
    RSS_URLS = {
        'business': 'https://news.google.com/rss/headlines/section/topic/BUSINESS?hl=es-419&gl=US&ceid=US:es-419',
        'technology': 'https://news.google.com/rss/headlines/section/topic/TECHNOLOGY?hl=es-419&gl=US&ceid=US:es-419'
    }

    items = []

    # --- Define generate_article (with retry) before any usage ---
    def generate_article(title, attempt=1):
        if not api_key:
            print(f"  [Fallback] Sin OPENROUTER_API_KEY. Usando resumen RSS para: {title}")
            return f"Resumen automático sobre: {title}. (Sin API key configurada)"
        url = "https://openrouter.ai/api/v1/chat/completions"
        headers = {
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": "openrouter/free",
            "temperature": 0.3,
            "messages": [
                {"role": "system", "content": "You are a serious journalist. Write a concise, factual article about the given topic. Do not invent data or use clickbait. Keep it realistic and informative."},
                {"role": "user", "content": f"Write a serious article about: {title}"}
            ],
            "max_tokens": 500
        }
        try:
            response = requests.post(url, headers=headers, json=payload, timeout=15)
            print(f"  [OpenRouter] Intento {attempt}: Status {response.status_code}")
            if response.status_code == 200:
                data = response.json()
                # Safely extract content
                content = data.get('choices', [{}])[0].get('message', {}).get('content')
                if isinstance(content, str) and content.strip():
                    return content.strip()
                else:
                    print(f"  [OpenRouter] Contenido vacío o no válido en intento {attempt}")
            # Non-200 or empty content
            if attempt < 3:
                print(f"  [OpenRouter] Intento {attempt} fallido. Reintentando en 2s...")
                time.sleep(2)
                return generate_article(title, attempt + 1)
            else:
                print(f"  [Fallback] OpenRouter falló después de 3 intentos. Usando RSS: {title}")
                return f"Artículo sobre: {title}. (Fuente: Google News RSS)"
        except Exception as e:
            print(f"  [OpenRouter] Excepción en intento {attempt}: {e}")
            if attempt < 3:
                time.sleep(2)
                return generate_article(title, attempt + 1)
            return f"Artículo sobre: {title}. (Error: {str(e)})"

    # --- Step 1: Download RSS ---
    print("=== Descargando feeds RSS de Google News (secciones: BUSINESS, TECHNOLOGY) ===")
    all_entries = []
    # User-Agent to mimic a browser
    headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'}
    for section, url in RSS_URLS.items():
        feed = feedparser.parse(url, request_headers=headers)
        print(f"  - Sección '{section}': {len(feed.entries)} entradas encontradas")
        all_entries.extend(feed.entries[:2])
    print(f"Total de entradas RSS: {len(all_entries)}")

    # Fallback if no entries from RSS
    if len(all_entries) == 0:
        print("  [Fallback] RSS devolvió 0 entradas. Usando artículos de respaldo.")
        # Create 4 fallback articles (2 business, 2 technology)
        fallback_articles = [
            {
                'title': 'La inflación en la eurozona cae al 2,4% en marzo, su nivel más bajo desde 2021',
                'summary': 'El IPC interanual se modera tres décimas respecto a febrero, impulsado por la bajada de la energía y los alimentos.',
                'category': 'Business',
                'image': 'https://via.placeholder.com/600x400?text=Inflación+Eurozona'
            },
            {
                'title': 'El BCE mantiene los tipos de interés en el 4,5% y avisa de que la inflación sigue siendo alta',
                'summary': 'Christine Lagarde señala que la inflación subyacente sigue siendo elevada y que las decisiones futuras dependerán de los datos.',
                'category': 'Business',
                'image': 'https://via.placeholder.com/600x400?text=BCE+Tipos+Interés'
            },
            {
                'title': 'Apple presenta el iPhone 16 con mejoras en IA y cámara, pero sin cambios de diseño radicales',
                'summary': 'El nuevo modelo integra el chip A18 y funciones de inteligencia artificial generativa en iOS 18.',
                'category': 'Technology',
                'image': 'https://via.placeholder.com/600x400?text=iPhone+16+IA'
            },
            {
                'title': 'Microsoft y OpenAI amplían su alianza con una inversión de 10.000 millones en supercomputación',
                'summary': 'La asociación busca acelerar la investigación en IA y desplegar modelos más grandes en Azure.',
                'category': 'Technology',
                'image': 'https://via.placeholder.com/600x400?text=Microsoft+OpenAI'
            }
        ]
        for i, art in enumerate(fallback_articles):
            content = generate_article(art['title'])
            items.append({
                'id': i + 1,
                'categoria': art['category'],
                'fecha': 'Hoy',
                'titulo': art['title'],
                'resumen': art['summary'],
                'imagen': art['image'],
                'contenido': content
            })
    else:
        # --- Step 2: Try OpenRouter for each title, with retry and fallback ---
        print("\n=== Generando artículos con OpenRouter (temperatura 0.3) ===")
        for i, entry in enumerate(all_entries[:4]):
            title = entry.title
            print(f"  [{i+1}/{min(4, len(all_entries))}] Procesando: {title}")
            content = generate_article(title)
            summary = entry.summary if 'summary' in entry else ''
            image = ""
            if 'links' in entry:
                for l in entry.links:
                    if l.get('type', '').startswith('image/'):
                        image = l['href']
                        break
            if not image:
                image = "https://via.placeholder.com/600x400?text=Imagen+Predeterminada"
            items.append({
                'id': i + 1,
                'categoria': 'Business' if i < 2 else 'Technology',
                'fecha': 'Hoy',
                'titulo': title,
                'resumen': summary,
                'imagen': image,
                'contenido': content
            })

    # --- Step 3: Validate JSON ---
    print("\n=== Validando JSON de salida ===")
    json_str = json.dumps(items, ensure_ascii=False, indent=2)
    try:
        validated = json.loads(json_str)
        print(f"  JSON válido. Total de artículos: {len(validated)}")
    except json.JSONDecodeError as e:
        print(f"  ERROR: JSON inválido: {e}")
        items = []

    # --- Step 4: Save noticias.js ---
    print("\n=== Guardando noticias.js ===")
    with open('noticias.js', 'w', encoding='utf-8') as f:
        f.write('const NOTICIAS = [\n')
        for i, item in enumerate(items):
            item_json = json.dumps(item, ensure_ascii=False)
            f.write(f'  {item_json}')
            if i < len(items) - 1:
                f.write(',\n')
            else:
                f.write('\n')
        f.write('];\n')
    print(f"  Archivo guardado con {len(items)} artículos.")

if __name__ == '__main__':
    main()
