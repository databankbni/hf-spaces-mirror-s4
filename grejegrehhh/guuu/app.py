from flask import Flask, request, Response
import requests
import random
from curl_cffi import requests as requests_cffi 

app = Flask(__name__)
port = 7860

def proxy_handler(subpath, target_base, additional_headers=None, use_curl_cffi=False):
    target = f"{target_base}/{subpath}"
    
    # Копируем заголовки, но чистим host
    headers = {k: v for k, v in request.headers if k.lower() not in ['host', 'content-length']}
    
    # Список заголовков, которые мы НЕ отдаем клиенту обратно
    excluded_headers = [
        'content-encoding', 
        'content-length', 
        'transfer-encoding', 
        'connection', 
        'keep-alive',
        'public-key-pins-report-only'
    ]
    
    if additional_headers:
        headers.update(additional_headers)
    
    data = request.get_data()

    try:
        if use_curl_cffi:
            # ВАЖНО: impersonate="chrome" позволяет обойти многие защиты
            # Увеличен timeout до 240 секунд
            session = requests_cffi.Session(impersonate="chrome120") 

            req_method = request.method
            
            try:
                response = session.request(
                    method=req_method,
                    url=target,
                    headers=headers,
                    params=request.args,
                    data=data,
                    stream=True,
                    timeout=240, # <-- Увеличили таймаут!
                    allow_redirects=True
                )
                
                # Если целевой сервер сразу вернул ошибку, рейзим её, чтобы вернуть честный статус
                response.raise_for_status()
                
            except requests_cffi.RequestsError as e:
                return f"Upstream Connection Error: {e}", 502
            except Exception as e:
                return f"Upstream Generic Error: {e}", 500

            # Фильтрация заголовков ответа
            response_headers = [
                (name, value)
                for (name, value) in response.headers.items()
                if name.lower() not in excluded_headers
            ]

            def generate():
                try:
                    # chunk_size чуть меньше, чтобы быстрее отдавать пакеты
                    for chunk in response.iter_content(chunk_size=4096): 
                        if chunk:
                            yield chunk
                except Exception as e:
                    # Эта ошибка появится в логах HuggingFace
                    print(f"!!! STREAMING ERROR on {target}: {e}")
                    # Мы не можем изменить статус код на 500, так как заголовки уже ушли.
                    # Мы просто обрываем соединение.
                finally:
                    # Важно закрыть ответ curl_cffi
                    response.close()
                    # session.close() # Можно закрыть сессию, если она создается на каждый запрос

            return Response(generate(), status=response.status_code, headers=response_headers)

        else:
            # Стандартный requests (для простых API)
            try:
                resp = requests.request(
                    method=request.method,
                    url=target,
                    headers=headers,
                    params=request.args,
                    data=data,
                    stream=True,
                    timeout=240 # Тоже увеличиваем таймаут
                )
            except requests.exceptions.RequestException as e:
                 return f"Proxy Request Failed: {e}", 502

            excluded_headers_req = ['content-encoding', 'content-length', 'transfer-encoding', 'connection']
            headers_out = [(name, value) for (name, value) in resp.raw.headers.items()
                           if name.lower() not in excluded_headers_req]
            
            # Используем Response с генератором для standard requests тоже
            def generate_standard():
                try:
                    for chunk in resp.iter_content(chunk_size=4096):
                        if chunk:
                            yield chunk
                except Exception as e:
                    print(f"Standard Streaming Error: {e}")
                finally:
                    resp.close()

            return Response(generate_standard(), status=resp.status_code, headers=headers_out)

    except Exception as e:
        return f"Proxy Critical Error: {e}", 500


@app.route("/bingrp/<path:subpath>", methods=['GET', 'POST'])
def bing_proxy(subpath):
    IP = "51.81.93.84"
    additional_headers = {
        'x-forwarded-for': IP,
        'x-forwarded-proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
        'via': '1.1 example-proxy',
        'forwarded': f'for={IP};proto=https',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
        'referer': 'https://www.bing.com/images/create'
    }
    return proxy_handler(subpath, "https://www.bing.com", additional_headers)

@app.route("/grp/<path:subpath>", methods=['GET', 'POST'])
def grp_proxy(subpath):
    return proxy_handler(subpath, "https://generativelanguage.googleapis.com")

@app.route("/mconv/<path:subpath>", methods=['GET', 'POST'])
def mconv_proxy(subpath):
    return proxy_handler(subpath, "https://api.mconverter.eu")

@app.route("/tavily/<path:subpath>", methods=['GET', 'POST'])
def tavily_proxy(subpath):
    return proxy_handler(subpath, "https://api.tavily.com")    

@app.route("/or/<path:subpath>", methods=['GET', 'POST'])
def or_proxy(subpath):
    return proxy_handler(subpath, "https://openrouter.ai")    

@app.route("/warp/<path:subpath>", methods=['GET', 'POST'])
def warp_proxy(subpath):
    IP = "148.113.165.150"
    additional_headers = {
        'x-forwarded-for': IP,
        'x-forwarded-proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
        'via': '1.1 example-proxy',
        'forwarded': f'for={IP};proto=https',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
        'referer': 'https://www.bing.com/images/create'
    }
    return proxy_handler(subpath, "https://api.wolframalpha.com", additional_headers)

@app.route("/eleven/<path:subpath>", methods=['GET', 'POST', 'PUT', 'DELETE'])
def eleven_proxy(subpath):
    IP = "207.244.71.81"
    additional_headers = {
        'x-forwarded-for': IP,
        'x-forwarded-proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
        'via': '1.1 example-proxy',
        'forwarded': f'for={IP};proto=https',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36',
    }
    return proxy_handler(subpath, "https://api.elevenlabs.io", additional_headers)
	
@app.route("/xrp/<path:subpath>", methods=['GET', 'POST'])
def xrp_proxy(subpath):
    return proxy_handler(subpath, "https://api.x.ai")

@app.route("/airforce/<path:subpath>", methods=['GET', 'POST'])
def airforce_proxy(subpath):
    IP = f"{random.choice([69, 71, 73, 98, 104])}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
    additional_headers = {
        'x-forwarded-for': IP
    }
    return proxy_handler(subpath, "https://api.airforce", additional_headers)    

@app.route("/genapi/<path:subpath>", methods=['GET', 'POST'])
def genapi_proxy(subpath):
    return proxy_handler(subpath, "https://api.gen-api.ru")

@app.route("/apiframe/<path:subpath>", methods=['GET', 'POST'])
def apiframe_proxy(subpath):
    IP = "68.169.37.22"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP
    }
    return proxy_handler(subpath, "https://api.apiframe.ai", additional_headers)

@app.route("/telegraph/<path:subpath>", methods=['GET', 'POST'])
def telegraph_proxy(subpath):
    return proxy_handler(subpath, "https://api.telegra.ph")

@app.route("/martini/<path:subpath>", methods=['GET', 'POST'])
def martini_proxy(subpath):
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0'
    }
    return proxy_handler(subpath, "https://martini.art", additional_headers)

@app.route("/sora/<path:subpath>", methods=['GET', 'POST'])
def sora_proxy(subpath):
    IP = "68.169.37.22"
    cookies_str = str(request.cookies)
    if 'oai-sc' in cookies_str:
        target_base_url = "https://sora.chatgpt.com"
    else:
        target_base_url = "https://sora.com"
        
    additional_headers = {
        'x-forwarded-for': IP
    }
    return proxy_handler(subpath, target_base_url, additional_headers)   

    
@app.route("/soravid/<path:subpath>", methods=['GET', 'POST'])
def soravid_proxy(subpath):
    return proxy_handler(subpath, "https://videos.openai.com")   

@app.route("/mindvideo/<path:subpath>", methods=['GET', 'POST'])
def mindvideo_proxy(subpath):
    IP = "68.169.37.22"
    additional_headers = {
        'x-forwarded-for': IP
    }
    return proxy_handler(subpath, "https://api.mindvideo.ai", additional_headers)       

@app.route("/aace/<path:subpath>", methods=['GET', 'POST'])
def aace_proxy(subpath):
    IP = f"{random.choice([69, 71, 73, 98, 104])}.{random.randint(0, 255)}.{random.randint(0, 255)}.{random.randint(1, 254)}"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP,
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Forwarded': f'for={IP};proto=https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20300101 Firefox/116.0',
        'X-Forwarded-For': IP,
        'X-Forwarded-Proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
    }
    return proxy_handler(subpath, "https://auth.acedata.cloud", additional_headers)  

@app.route("/ace/<path:subpath>", methods=['GET', 'POST'])
def ace_proxy(subpath):
    return proxy_handler(subpath, "https://api.acedata.cloud")     

@app.route("/aiml/<path:subpath>", methods=['GET', 'POST'])
def aiml_proxy(subpath):
    IP = "15.204.73.229"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP,
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Forwarded': f'for={IP};proto=https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20300101 Firefox/116.0',
        'X-Forwarded-For': IP,
        'X-Forwarded-Proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
    }
    return proxy_handler(subpath, "https://api.aimlapi.com", additional_headers)       

@app.route("/grok/<path:subpath>", methods=['GET', 'POST'])
def grok_proxy(subpath):
    IP = "15.204.73.223"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP,
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Forwarded': f'for={IP};proto=https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20300101 Firefox/116.0',
        'X-Forwarded-For': IP,
        'X-Forwarded-Proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
    }
    return proxy_handler(subpath, "https://grok.com", additional_headers)

@app.route("/assgrok/<path:subpath>", methods=['GET', 'POST'])
def assgrok_proxy(subpath):
    return proxy_handler(subpath, "https://assets.grok.com")

@app.route("/together/<path:subpath>", methods=['GET', 'POST'])
def together_proxy(subpath):
    return proxy_handler(subpath, "https://api.together.xyz")

@app.route("/stability/<path:subpath>", methods=['GET', 'POST'])
def stability_proxy(subpath):
    return proxy_handler(subpath, "https://api.stability.ai")

@app.route("/cgpt/<path:subpath>", methods=['GET', 'POST'])
def cgpt_proxy(subpath):
    return proxy_handler(subpath, "https://chatgpt.com")

@app.route("/rapid/<path:subpath>", methods=['GET', 'POST'])
def rapid_proxy(subpath):
    IP = "15.204.73.229"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP,
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Forwarded': f'for={IP};proto=https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20300101 Firefox/116.0',
        'X-Forwarded-For': IP,
        'X-Forwarded-Proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
    }
    return proxy_handler(subpath, "https://youtube-mp36.p.rapidapi.com", additional_headers)

@app.route("/riff/<path:subpath>", methods=['GET', 'POST'])
def riff_proxy(subpath):
    IP = "207.244.71.81"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP,
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Forwarded': f'for={IP};proto=https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20300101 Firefox/116.0',
        'X-Forwarded-For': IP,
        'X-Forwarded-Proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
    }
    return proxy_handler(subpath, "https://www.riffusion.com", additional_headers)

@app.route("/reve/<path:subpath>", methods=['GET', 'POST'])
def reve_proxy(subpath):
    IP = "15.204.73.229"
    additional_headers = {
        'accept-encoding': '*;q=1,gzip=0',
        'x-forwarded-for': IP,
        'Accept-Language': 'en-US,en;q=0.5',
        'Connection': 'keep-alive',
        'Forwarded': f'for={IP};proto=https',
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:111.0) Gecko/20300101 Firefox/116.0',
        'X-Forwarded-For': IP,
        'X-Forwarded-Proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
    }
    return proxy_handler(subpath, "https://preview.reve.art", additional_headers)
    
@app.route("/cnv/<path:subpath>", methods=['GET', 'POST'])
def cnv_proxy(subpath):
    IP = "135.148.100.143"
    additional_headers = {
        'x-forwarded-for': IP,
        'x-forwarded-proto': 'https',
        'x-forwarded-host': request.headers.get('Host', ''),
        'via': '1.1 example-proxy',
        'forwarded': f'for={IP};proto=https',
        'user-agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/127.0.0.0 Safari/537.36'
    }
    return proxy_handler(subpath, "https://cnvmp3.com", additional_headers)    

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=port)