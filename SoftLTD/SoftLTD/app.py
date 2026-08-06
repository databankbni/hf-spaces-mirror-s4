from flask import Flask, jsonify, render_template_string
from flask_cors import CORS
import requests
import re
import socket
from concurrent.futures import ThreadPoolExecutor

app = Flask(__name__)
CORS(app)

SOURCES = [
    "https://raw.githubusercontent.com/Grim1313/mtproto-for-telegram/master/all_proxies.txt",
    "https://raw.githubusercontent.com/chelaxian/freetelemt/refs/heads/main/proxies.txt",
    "https://raw.githubusercontent.com/FLAT447/v2ray-lists/refs/heads/main/whitelist.txt"
    "https://raw.githubusercontent.com/FLAT447/v2ray-lists/refs/heads/main/blacklist.txt"
    "https://raw.githubusercontent.com/whitegramseo/mtproxy-list/refs/heads/main/mtproto_proxies.json"
    "https://raw.githubusercontent.com/weltimistar777-crypto/MTProxy/refs/heads/main/proxy.txt"
    "https://raw.githubusercontent.com/weltimistar777-crypto/MTProxy/refs/heads/main/proxy.txt"
]

HTML_TEMPLATE = """
<html lang="ru">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>MTProto Proxy Finder SoftLTD</title>
    <script src="https://cdn.jsdelivr.net/npm/@tailwindcss/browser@4"></script>
</head>
<body class="bg-slate-900 text-slate-100 min-h-screen font-sans">
    <div class="container mx-auto px-4 py-8 max-w-4xl min-h-screen flex flex-col justify-between">
        <div>
            <header class="text-center mb-10">
                <h1 class="text-4xl font-extrabold text-sky-400 mb-2">MTProto Proxy Finder SoftLTD(soft01.ru)</h1>
                <p class="text-slate-400">Только проверенные и активные прокси с серверным пингом</p>
                <button id="refreshBtn" class="mt-6 bg-sky-500 hover:bg-sky-600 text-white font-medium py-2.5 px-6 rounded-lg shadow-lg transition-all duration-200 cursor-pointer">
                    Найти рабочие прокси
                
            </header>

            <div id="loadingStatus" class="hidden text-center py-12">
                <div class="animate-spin inline-block w-8 h-8 border-4 border-sky-500 border-t-transparent rounded-full mb-4"></div>
                <p class="text-slate-400">Тестируем каналы связи на стороне сервера...</p>
            </div>

            <main id="proxyContainer" class="grid gap-4 grid-cols-1 sm:grid-cols-2"></main>
            
            <div id="emptyStatus" class="text-center py-12 text-slate-500">
                Нажмите кнопку, чтобы запустить сканирование сети.
            </div>
        </div>
        
        <footer class="mt-12 text-center text-xs text-slate-500 border-t border-slate-800/60 pt-4">
            &copy; 2026 <a href="https://soft01.ru" target="_blank" class="text-sky-400 hover:underline font-semibold">SoftLTD(soft01.ru)</a>
        </footer>
    </div>

    <script>
        const refreshBtn = document.getElementById('refreshBtn');
        const loadingStatus = document.getElementById('loadingStatus');
        const proxyContainer = document.getElementById('proxyContainer');
        const emptyStatus = document.getElementById('emptyStatus');

        async function fetchProxies() {
            loadingStatus.classList.remove('hidden');
            proxyContainer.innerHTML = '';
            emptyStatus.classList.add('hidden');
            refreshBtn.disabled = true;
            refreshBtn.classList.add('opacity-50');

            try {
                const response = await fetch('/api/proxies');
                const data = await response.json();
                
                if (data.proxies && data.proxies.length > 0) {
                    renderProxies(data.proxies);
                } else {
                    emptyStatus.textContent = 'В данный момент нет доступных прокси, прошедших проверку. Попробуйте еще раз через минуту.';
                    emptyStatus.classList.remove('hidden');
                }
            } catch (error) {
                alert('Ошибка при связи с сервером');
            } finally {
                loadingStatus.classList.add('hidden');
                refreshBtn.disabled = false;
                refreshBtn.classList.remove('opacity-50');
            }
        }

        function renderProxies(proxies) {
            proxyContainer.innerHTML = '';
            proxies.forEach(proxy => {
                const card = document.createElement('div');
                card.className = 'bg-slate-800 border border-slate-700/50 p-5 rounded-xl flex flex-col justify-between hover:border-emerald-500/40 transition-all shadow-md';
                card.innerHTML = `
                    <div class="mb-4">
                        <div class="flex items-center justify-between mb-2">
                            <span class="text-xs font-semibold uppercase tracking-wider text-emerald-400 bg-emerald-500/10 px-2 py-0.5 rounded">Рабочий</span>
                            <span class="text-xs text-slate-500">Порт: ${proxy.port}</span>
                        </div>
                        <p class="text-sm font-mono text-slate-300 truncate" title="${proxy.server}">
                            <span class="text-slate-500">Хост:</span> ${proxy.server}
                        </p>
                    </div>
                    <a href="${proxy.original_link}" class="w-full text-center bg-emerald-600 hover:bg-emerald-500 text-white font-medium py-2 rounded-lg block transition-colors shadow">
                        Подключить в Telegram
                    </a>
                `;
                proxyContainer.appendChild(card);
            });
        }
        refreshBtn.addEventListener('click', fetchProxies);
    </script>
</body>
</html>
"""

def extract_proxy_links(text):
    pattern = r'(?:tg://proxy\?|https://t\.me/proxy\?)[a-zA-Z0-9&?=\._%\-\+:]+'
    return list(set(re.findall(pattern, text)))

def check_tcp(server, port, timeout=1.5):
    try:
        with socket.create_connection((server, int(port)), timeout=timeout):
            return True
    except Exception:
        return False

def parse_proxy_link(link):
    server = re.search(r'server=([^&]+)', link)
    port = re.search(r'port=([^&]+)', link)
    secret = re.search(r'secret=([^&]+)', link)
    if server and port and secret:
        return {
            "server": server.group(1),
            "port": port.group(1),
            "secret": secret.group(1),
            "original_link": link.replace('https://t.me/proxy?', 'tg://proxy?')
        }
    return None

def validate_proxy(proxy_info):
    if check_tcp(proxy_info["server"], proxy_info["port"]):
        return proxy_info
    return None

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/api/proxies', methods=['GET'])
def get_proxies():
    all_links = []
    print("[LOG] Запуск процесса активного сбора...", flush=True)
    
    for url in SOURCES:
        try:
            headers = {'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'}
            response = requests.get(url, headers=headers, timeout=20)
            if response.status_code == 200:
                links = extract_proxy_links(response.text)
                all_links.extend(links)
                print(f"[LOG] Успешно прочитан: {url}. Найдено ссылок: {len(links)}", flush=True)
            else:
                print(f"[LOG] Предупреждение по источнику {url}, статус: {response.status_code}", flush=True)
        except Exception as e:
            print(f"[LOG] Источник временно недоступен {url}: {e}", flush=True)
            
    parsed_proxies = []
    for link in all_links:
        parsed = parse_proxy_link(link)
        if parsed and parsed not in parsed_proxies:
            parsed_proxies.append(parsed)
            
    print(f"[LOG] Найдено уникальных конфигураций для проверки: {len(parsed_proxies)}", flush=True)
            
    valid_proxies = []
    # Запуск 50 параллельных потоков для мгновенной валидации
    with ThreadPoolExecutor(max_workers=50) as executor:
        results = executor.map(validate_proxy, parsed_proxies)
        for res in results:
            if res:
                valid_proxies.append(res)
                
    print(f"[LOG] Успешно прошли проверку связи: {len(valid_proxies)}", flush=True)
    return jsonify({"status": "success", "count": len(valid_proxies), "proxies": valid_proxies})

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=7860, debug=False)