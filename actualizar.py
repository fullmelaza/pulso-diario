import os
import json
import feedparser
import requests
import time

def main():
    api_key = os.getenv('OPENROUTER_API_KEY')
    RSS_URLS = {
        'business': 'https://news.google.com/rss/search?q=section:business+language:es?hl=es&gl=ES&ceid=es%3AES',
        'technology': 'https://news.google.com/rss/search?q=section:technology+language:es?hl=es&gl=ES&ceid=es%3AES'
    }

    items = []

    # --- Step 1: Download RSS ---
    print("=== Descargando feeds RSS de Google News (secciones: BUSINESS, TECHNOLOGY) ===")
    all_entries = []
    for section, url in RSS_URLS.items():
        feed = feedparser.parse(url)
        print(f"  - Sección '{section}': {len(feed.entries)} entradas encontradas")
        all_entries.extend(feed.entries[:2])
    print(f"Total de entradas RSS: {len(all_entries)}")

    # --- Step 2: Try OpenRouter for each title, with retry and fallback ---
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
                content = data['choices'][0]['message']['content'].strip()
                if content:
                    return content
            # Non-200 or empty content
            if attempt < 3:
                print(f"  [OpenRouter] Intento {attention} fallido. Reintentando en 2s...")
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
