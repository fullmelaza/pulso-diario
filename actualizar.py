import os
import json
import feedparser
import requests

# Get API key
api_key = os.getenv('OPENROUTER_API_KEY')
if not api_key:
    raise EnvironmentError('OPENROUTER_API_KEY environment variable not set')

# RSS URLs for Spanish sections
RSS_URLS = {
    'business': 'https://news.google.com/rss/search?q=section:business+language:es?hl=es&gl=ES&ceid=es%3AES',
    'technology': 'https://news.google.com/rss/search?q=section:technology+language:es?hl=es&gl=ES&ceid=es%3AES'
}

def generate_article(title):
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
    response = requests.post(url, headers=headers, json=payload)
    response.raise_for_status()
    data = response.json()
    return data['choices'][0]['message']['content'].strip()

def main():
    items = []
    for section, url in RSS_URLS.items():
        feed = feedparser.parse(url)
        for entry in feed.entries[:2]:  # take up to 2 items per section
            title = entry.title
            summary = entry.summary if 'summary' in entry else ''
            # Generate article content
            content = generate_article(title)
            # Extract image URL if available
            image = ""
            # Try to find an image link
            if 'links' in entry:
                for l in entry.links:
                    if l.get('type', '').startswith('image/'):
                        image = l['href']
                        break
            if not image:
                # fallback placeholder
                image = "https://via.placeholder.com/600x400?text=Imagen+Predeterminada"
            items.append({
                'id': len(items) + 1,
                'categoria': section,
                'fecha': 'Hoy',
                'titulo': title,
                'resumen': summary,
                'imagen': image,
                'contenido': content
            })
    # Validate JSON
    json_str = json.dumps(items, ensure_ascii=False, indent=2)
    _ = json.loads(json_str)  # will raise if invalid
    # Write to noticias.js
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

if __name__ == '__main__':
    main()
