import gradio as gr
import requests
import json
import pandas as pd
from datetime import datetime, timedelta
import html
import os
import tempfile

# --- Configuration & Constants ---
HOSTS = {
    "Prod": "https://api.address.gov.ua",
    "Stage": "https://apiedrastage.e-construction.gov.ua",
    "Custom": ""
}

NS_OPTIONS = [
    "UA.ATU.U (Україна)", "UA.ATU.O (Область)", "UA.ATU.R (Район)", 
    "UA.ATU.H (Громада)", "UA.ATU.M (Місто/НП)", "UA.ATU.NP (Нас. пункт)", 
    "UA.ATU.D (Район у місті)", "UA.ADR.S (Вулиця)", "UA.ADR.B (Будинок)"
]

MAX_PARAMS = 10

# --- EdraHistory parameter hints (label, placeholder) ---
HISTORY_PARAM_HINTS = {
    "id":       ("id — КАТОТТГ (5 цифр)",  "напр. 30626 або 00000 для всієї України"),
    "depth":    ("depth — Глибина",         "atu | streets | address"),
    "from":     ("from — Дата від",         "напр. 2022  (рік або YYYY-MM-DD)"),
    "to":       ("to — Дата до",            "напр. 2026  (рік або YYYY-MM-DD)"),
    "reload":   ("reload — Скинути кеш",   "1 — ігнорувати кеш (обережно!)"),
    "dateType": ("dateType — Тип дати",    "залиште порожнім або вкажіть тип"),
}

# --- Reference dictionaries shown as info cards ---
EDRA_DICTS_HTML = """
<div style='font-family:Inter,sans-serif; font-size:0.85em; line-height:1.5;'>

<details open>
  <summary style='cursor:pointer; font-weight:700; color:#0369a1; padding:6px 0; font-size:1em;'>📐 depth — Глибина запиту</summary>
  <table style='width:100%; border-collapse:collapse; margin:6px 0 12px 0;'>
    <tr style='background:#e0f2fe;'><th style='padding:5px 8px; text-align:left;'>Значення</th><th style='padding:5px 8px; text-align:left;'>Опис</th></tr>
    <tr><td style='padding:4px 8px;'><code>atu</code></td><td style='padding:4px 8px;'>Лише структура АТУ (Область → Район → Громада → НП)</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px;'><code>streets</code></td><td style='padding:4px 8px;'>АТУ + усі вулиці у населених пунктах</td></tr>
    <tr><td style='padding:4px 8px;'><code>address</code></td><td style='padding:4px 8px;'>АТУ + Вулиці + Адреси (повний граф)</td></tr>
  </table>
</details>

<details>
  <summary style='cursor:pointer; font-weight:700; color:#0369a1; padding:6px 0; font-size:1em;'>🏠 Типи вулиць (streetType)</summary>
  <table style='width:100%; border-collapse:collapse; margin:6px 0 12px 0;'>
    <tr style='background:#e0f2fe;'><th style='padding:5px 8px;'>Код</th><th style='padding:5px 8px; text-align:left;'>Назва</th></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>1</td><td style='padding:4px 8px;'>Вулиця</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>2</td><td style='padding:4px 8px;'>Провулок</td></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>3</td><td style='padding:4px 8px;'>Проспект</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>4</td><td style='padding:4px 8px;'>Площа</td></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>5</td><td style='padding:4px 8px;'>Бульвар</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>10</td><td style='padding:4px 8px;'>Тупик</td></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>18</td><td style='padding:4px 8px;'>Завулок</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>102</td><td style='padding:4px 8px;'>Квартал</td></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>103</td><td style='padding:4px 8px;'>Жилий масив</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>105</td><td style='padding:4px 8px;'>Урочище</td></tr>
  </table>
</details>

<details>
  <summary style='cursor:pointer; font-weight:700; color:#0369a1; padding:6px 0; font-size:1em;'>🏗️ Типи адрес (addrType)</summary>
  <table style='width:100%; border-collapse:collapse; margin:6px 0 12px 0;'>
    <tr style='background:#e0f2fe;'><th style='padding:5px 8px;'>Код</th><th style='padding:5px 8px; text-align:left;'>Назва</th></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>1</td><td style='padding:4px 8px;'>Будівля / Споруда</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>2</td><td style='padding:4px 8px;'>Садиба</td></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>3</td><td style='padding:4px 8px;'>Земельна ділянка</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center;'>4</td><td style='padding:4px 8px;'>Комплекс будівель і споруд</td></tr>
    <tr><td style='padding:4px 8px; text-align:center;'>5</td><td style='padding:4px 8px;'>Підземний об'єкт</td></tr>
  </table>
</details>

<details>
  <summary style='cursor:pointer; font-weight:700; color:#0369a1; padding:6px 0; font-size:1em;'>🗺️ Рівні АТУ (КАТОТТГ)</summary>
  <table style='width:100%; border-collapse:collapse; margin:6px 0 12px 0;'>
    <tr style='background:#e0f2fe;'><th style='padding:5px 8px; text-align:left;'>Префікс NS</th><th style='padding:5px 8px; text-align:left;'>Рівень</th><th style='padding:5px 8px; text-align:left;'>id (5 цифр)</th></tr>
    <tr><td style='padding:4px 8px;'><code>UA.ATU.U</code></td><td style='padding:4px 8px;'>Країна (Україна)</td><td style='padding:4px 8px;'><code>00000</code></td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px;'><code>UA.ATU.O</code></td><td style='padding:4px 8px;'>Область</td><td style='padding:4px 8px;'>напр. 24379</td></tr>
    <tr><td style='padding:4px 8px;'><code>UA.ATU.R</code></td><td style='padding:4px 8px;'>Район</td><td style='padding:4px 8px;'>—</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px;'><code>UA.ATU.H</code></td><td style='padding:4px 8px;'>Громада</td><td style='padding:4px 8px;'>напр. 53519</td></tr>
    <tr><td style='padding:4px 8px;'><code>UA.ATU.M</code></td><td style='padding:4px 8px;'>Місто / НП</td><td style='padding:4px 8px;'>напр. 93317 (Київ)</td></tr>
  </table>
  <p style='margin:2px 8px 10px; color:#64748b;'>💡 <b>id</b> для EdraHistory = останні 5 цифр КАТОТТГ коду об'єкта.</p>
</details>

<details>
  <summary style='cursor:pointer; font-weight:700; color:#0369a1; padding:6px 0; font-size:1em;'>🔢 HTTP статуси відповідей</summary>
  <table style='width:100%; border-collapse:collapse; margin:6px 0 12px 0;'>
    <tr style='background:#e0f2fe;'><th style='padding:5px 8px;'>Код</th><th style='padding:5px 8px; text-align:left;'>Значення</th></tr>
    <tr><td style='padding:4px 8px; text-align:center; color:#16a34a; font-weight:bold;'>200</td><td style='padding:4px 8px;'>✅ Успішний запит</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center; color:#d97706; font-weight:bold;'>400</td><td style='padding:4px 8px;'>⚠️ Неправильний запит (перевірте параметри, формат дат YYYY-MM-DD)</td></tr>
    <tr><td style='padding:4px 8px; text-align:center; color:#dc2626; font-weight:bold;'>401</td><td style='padding:4px 8px;'>🔐 Помилка авторизації (токен відсутній або застарів)</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center; color:#dc2626; font-weight:bold;'>403</td><td style='padding:4px 8px;'>🚫 Доступ заборонено (client_id не має прав)</td></tr>
    <tr><td style='padding:4px 8px; text-align:center; color:#6b7280; font-weight:bold;'>404</td><td style='padding:4px 8px;'>🔍 Дані не знайдено за вказаними фільтрами</td></tr>
    <tr style='background:#f0f9ff;'><td style='padding:4px 8px; text-align:center; color:#dc2626; font-weight:bold;'>500/503</td><td style='padding:4px 8px;'>💥 Помилка сервера або тимчасово недоступний</td></tr>
  </table>
</details>

</div>
"""

METHODS = {
    "EdratoREST": {
        "group": "REST", "endpoint": "/api-user/rest/edrato/json",
        "params": ["id"], "desc": "Інформація про об’єкт АТУ.",
        "examples": "**Приклад:** `UA.ATU.O.24379` (Волинська)"
    },
    "EdratoListREST": {
        "group": "REST", "endpoint": "/api-user/rest/edratoList/json",
        "params": ["parent", "bbox", "point"], "desc": "Список підпорядкованих об’єктів.",
        "examples": "**Приклад:** `UA.ATU.O.24379` (райони області)"
    },
    "EdraREST": {
        "group": "REST", "endpoint": "/api-user/rest/edra/json",
        "params": ["id", "date"], "desc": "Універсальний метод: АТУ, Вулиця або Будівля.",
        "examples": "**Приклад:** `UA.ADR.B.527255205271`"
    },
    "AddressREST": {
        "group": "REST", "endpoint": "/api-user/rest/address/json",
        "params": ["id", "parent", "bbox", "point"], 
        "desc": "Пошук адрес за ID, вулицею (parent) або координатами.",
        "examples": "**Приклад:** `UA.ADR.S.4746901` (Верхня)"
    },
    "StreetListREST": {
        "group": "REST", "endpoint": "/api-user/rest/street/json",
        "params": ["parent", "bbox", "point"], "desc": "Список вулиць населеного пункту.",
        "examples": "**Приклад:** `UA.ATU.M.93317` (Київ)"
    },
    # UPDATED: Added similarity and limit parameters
    "SearchAddressREST": {
        "group": "REST", "endpoint": "/api-user/rest/geocoding/json",
        "params": ["searchtext", "city", "limit", "similarity", "bbox"],
        "desc": "Геокодинг: Пошук вулиць та адрес за назвою.",
        "examples": "**Пошук:** `Шевченка 4` | **City:** `Бровари`"
    },
    "SearchEdratoREST": {
        "group": "REST", "endpoint": "/api-user/rest/geocodingEdrato/json",
        "params": ["searchtext", "limit", "similarity", "level"],
        "desc": "Пошук об'єктів АТУ за назвою.",
        "examples": "**Пошук:** `Вишневе Бучанський` | **Level:** `5`"
    },
    "soapEdrato": {
        "group": "SOAP", "method": "edrato", "endpoint": "/api-user/edra/soap",
        "params": ["id", "bbox", "point"], "desc": "SOAP: Інформація про АТУ.",
        "examples": "**Приклад:** `UA.ATU.U.00000`"
    },
    "soapEdratoList": {
        "group": "SOAP", "method": "edratoList", "endpoint": "/api-user/edra/soap",
        "params": ["parent", "bbox", "point"], "desc": "SOAP: Список підпорядкованих АТУ.",
        "examples": "**Parent:** `UA.ATU.H.53519`"
    },
    "soapStreetList": {
        "group": "SOAP", "method": "streetList", "endpoint": "/api-user/edra/soap",
        "params": ["parent", "bbox", "point"], "desc": "SOAP: Список вулиць/доріг.",
        "examples": "**Parent:** `UA.ATU.H.53519`"
    },
    "soapAddress": {
        "group": "SOAP", "method": "address", "endpoint": "/api-user/edra/soap",
        "params": ["id", "parent", "bbox", "point"], "desc": "SOAP: Пошук адрес.",
        "examples": "**ID:** `UA.ADR.B.314732250567`"
    },
    "soapEdra": {
        "group": "SOAP", "method": "edra", "endpoint": "/api-user/edra/soap",
        "params": ["id", "date"], "desc": "SOAP: Детальна інформація.",
        "examples": "**ID:** `UA.ADR.S.0167093`"
    },
    "EdraHistoryREST": {
        "group": "History", "endpoint": "/api-user/edraHistory/json",
        "params": ["id", "depth", "from", "to", "reload", "dateType"],
        "desc": "Вивантаження історії АТУ/вулиць/адрес у вигляді ZIP-архіву.\n\n**Логіка роботи:**\n1️⃣ Натисніть **Формувати архів** — сервер розпочне генерацію (може тривати до 2 годин).\n2️⃣ Дочекайтеся повідомлення `Finish: Zip is complete. Press F5 to download`.\n3️⃣ Натисніть **Завантажити архів** для збереження ZIP.",
        "examples": "**id** — останні 5 цифр КАТОТТГ (або `00000` для всієї України)\n**depth**: `atu` | `streets` | `address`\n**from/to**: діапазон дат, напр. `2022` – `2026`\n**reload=1** — ігнорувати кеш (⚠️ обережно)\n**dateType** — залиште порожнім або вкажіть тип дати\n\n**Приклад:** id=`30626`, depth=`streets`"
    }
}

class EdraService:
    def __init__(self):
        self.token = ""
        self.base_url = ""

    def authenticate(self, host_key, custom_host, client_id, client_secret, remember):
        try:
            base = custom_host.rstrip('/') if host_key == "Custom" else HOSTS[host_key].rstrip('/')
            self.base_url = base
            self.host_key = host_key
            payload = {"clientId": client_id, "clientSecret": client_secret, "grant_type": "client_credentials"}
            resp = requests.post(f"{base}/api-user/oauth/token", json=payload, timeout=10)
            if resp.status_code == 200:
                data = resp.json()
                self.token = data.get("access_token", "")
                return f"✅ Авторизовано", self.token, gr.update(visible=False), gr.update(visible=True), data.get("lifetime", 3600)
            return f"❌ Помилка: {resp.text}", "", gr.update(visible=True), gr.update(visible=False), 0
        except Exception as e:
            return f"❌ Збій: {str(e)}", "", gr.update(visible=True), gr.update(visible=False), 0

    def generate_html_view(self, items):
        if not items: return "<div style='color:gray'>Даних не знайдено</div>"
        if not isinstance(items, list): items = [items]
        res = ""
        for i in items:
            display_name = ""
            details_str = ""
            
            # --- Logic 1: Geocoding Result (SearchAddressREST) ---
            if 'Location' in i:
                loc = i.get('Location', {})
                addr = loc.get('Address', {})
                street = addr.get('Street', '')
                num = addr.get('HouseNumber', '')
                
                # Try to build nice string
                parts = []
                if street: parts.append(street)
                if num: parts.append(num)
                
                display_name = ", ".join(parts) if parts else "Невідома адреса"
                
                # Add extra context from AdditionalData (City, Region)
                extras = [d.get('name') for d in addr.get('AdditionalData', []) if d.get('name')]
                if extras:
                    details_str = ", ".join(extras[:2]) # First 2 items (usually City, Region)
                
                obj_id = addr.get('ExternalId') or i.get('id') or "N/A"

            # --- Logic 2: Standard Object (EdraREST, AddressREST) ---
            else:
                # Try to find street name in parents for nice display
                street_name = ""
                if 'atu_tree_upper' in i and isinstance(i['atu_tree_upper'], list) and i['atu_tree_upper']:
                    first_parent = i['atu_tree_upper'][0]
                    street_name = first_parent.get('name_full', '') or first_parent.get('name', '')
                
                addr_num = i.get('addr_num')
                
                if street_name and addr_num:
                    display_name = f"{street_name}, {addr_num}"
                else:
                    display_name = i.get('name_full') or i.get('name') or "Об'єкт"
                    if addr_num: display_name += f", {addr_num}"
                
                korp = i.get('korp_num')
                if korp and str(korp).lower() != 'none': display_name += f" (корп. {korp})"
                
                obj_id = i.get('id') or i.get('external_id') or "N/A"

            # Clean ID for copying (remove namespace if dots exist)
            copy_val = obj_id.split('.')[-1] if '.' in str(obj_id) else str(obj_id)

            # --- HTML Card ---
            res += f"""
            <details style='border:1px solid #cbd5e1; margin-bottom:10px; border-radius:8px; background:#fff; overflow:hidden;'>
                <summary style='padding:12px; cursor:pointer; font-weight:bold; background:#f8fafc; display:flex; justify-content:space-between; align-items:center;'>
                    <div style='display:flex; flex-direction:column;'>
                        <span style='color: #1e293b;'>🏠 {display_name}</span>
                        {f"<span style='font-size:0.8em; color:#64748b; font-weight:normal'>{details_str}</span>" if details_str else ""}
                    </div>
                    <div style="display:flex; align-items:center; gap:8px;">
                        <code style='color:#2563eb; background:#dbeafe; padding:4px 8px; border-radius:4px; font-size:0.9em'>{obj_id}</code>
                        <button onclick="navigator.clipboard.writeText('{copy_val}'); event.preventDefault(); event.stopPropagation(); alert('ID copied: {copy_val}');" 
                                style="cursor:pointer; border:1px solid #ccc; background:#fff; border-radius:4px; padding:2px 6px; font-size:1.1em;" 
                                title="Copy ID: {copy_val}">📋</button>
                    </div>
                </summary>
                <div style='padding:15px; border-top:1px solid #eee; background:#fff;'>
                    <pre style='white-space: pre-wrap; font-size: 0.85em; color:#334155; max-height:300px; overflow-y:auto;'>{json.dumps(i, indent=2, ensure_ascii=False)}</pre>
                </div>
            </details>
            """
        return res

    def send_request(self, method_name, token, *vals):
        if not token: return "Немає токена", {}, pd.DataFrame(), "Авторизуйтесь!", None, ""
        conf = METHODS[method_name]
        url = f"{self.base_url}{conf['endpoint']}"
        
        processed_params = {}
        for i, p_name in enumerate(conf['params']):
            ns_raw = vals[i*2]
            val = vals[i*2 + 1]
            
            # Logic: If namespace-supported param (id/parent)
            if p_name in ["id", "parent"] and val:
                if method_name == "EdraHistoryREST":
                    processed_params[p_name] = val.strip()
                elif "." in val: # User pasted full ID
                    processed_params[p_name] = val.strip()
                else: # User typed number, use dropdown namespace
                    prefix = ns_raw.split(" ")[0] if ns_raw else ""
                    processed_params[p_name] = f"{prefix}.{val.strip()}" if prefix else val.strip()
            # Logic: Normal params (searchtext, city, limit, similarity)
            elif val:
                processed_params[p_name] = val

        try:
            headers = {"Authorization": f"Bearer {token}"}
            if conf['group'] == "SOAP":
                headers["Content-Type"] = "text/xml; charset=utf-8"
                inner = "".join([f"<{k}>{v}</{k}>" for k,v in processed_params.items()])
                xml_body = f"""<?xml version="1.0" encoding="utf-8"?><soap:Envelope xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/"><soap:Body><{conf['method']} xmlns="http://www.dataaccess.com/webservicesserver/">{inner}</{conf['method']}></soap:Body></soap:Envelope>"""
                resp = requests.post(url, data=xml_body.encode('utf-8'), headers=headers, timeout=30)
                if not resp.ok:
                    return f"Error {resp.status_code}", {}, pd.DataFrame(), f"<div style='color:red'>Request Failed: {resp.text}</div>", None, url
                data = resp.json() if resp.headers.get('Content-Type','').startswith('application/json') else {"raw": resp.text}
                items = data.get('data', data) if isinstance(data, dict) else data
                return f"Статус: {resp.status_code}", data, pd.json_normalize(items) if isinstance(items, list) else pd.DataFrame(), self.generate_html_view(items if isinstance(items, list) else [items]), None, url

            elif method_name == "EdraHistoryREST":
                # Step 1: Initiate archive generation (server streams progress text)
                try:
                    resp = requests.get(url, params=processed_params, headers=headers, timeout=7200, stream=True)
                    log_lines = []
                    finish_found = False
                    for chunk in resp.iter_content(chunk_size=None):
                        if chunk:
                            text = chunk.decode('utf-8', errors='replace')
                            log_lines.append(text)
                            if 'Finish' in text or 'complete' in text.lower():
                                finish_found = True
                    full_log = "".join(log_lines)
                    status_msg = "✅ Архів сформовано! Натисніть ⬇️ Завантажити архів" if finish_found else f"⏳ Статус: {resp.status_code}"
                    log_data = {"log": full_log, "params": processed_params, "finish": finish_found}
                    return status_msg, log_data, pd.DataFrame(), None, None, url
                except requests.exceptions.Timeout:
                    return "⏱️ Timeout — сервер формує архів у фоні. Спробуйте завантажити пізніше.", {"params": processed_params}, pd.DataFrame(), None, None, url

            else:
                resp = requests.get(url, params=processed_params, headers=headers, timeout=60)
                if not resp.ok:
                    return f"Error {resp.status_code}", {}, pd.DataFrame(), f"<div style='color:red'>Request Failed: {resp.text}</div>", None, url
                data = resp.json()
                items = data.get('data', data) if isinstance(data, dict) else data
                return f"Статус: {resp.status_code}", data, pd.json_normalize(items) if isinstance(items, list) else pd.DataFrame(), self.generate_html_view(items if isinstance(items, list) else [items]), None, url
        except Exception as e: return "Збій", {}, pd.DataFrame(), str(e), None, url

service = EdraService()

# --- JavaScript ---
js_load_env = "function(h){return [localStorage.getItem('cid_'+h)||'', localStorage.getItem('sec_'+h)||'', localStorage.getItem('rem')==='true'];}"
js_save_env = "function(h,cu,cid,sec,rem){if(rem){localStorage.setItem('cid_'+h,cid);localStorage.setItem('sec_'+h,sec);localStorage.setItem('rem','true');}}"
js_timer = """function(lifetime){if(lifetime<=0)return;let timer=lifetime;let display=document.getElementById('session_timer_html');let interval=setInterval(function(){let m=parseInt(timer/60,10);let s=parseInt(timer%60,10);display.innerHTML="⏳ Токен діє: "+(m<10?"0"+m:m)+":"+(s<10?"0"+s:s);if(--timer<0){clearInterval(interval);display.innerHTML="❌ Сесія завершена"}},1000);}"""

with gr.Blocks(title="Edra API Explorer 2026", theme=gr.themes.Soft(primary_hue="blue")) as app:
    with gr.Column(visible=True) as login_view:
        gr.Markdown("# 🇺🇦 ЄДРА API Explorer Pro")
        with gr.Row():
            host = gr.Dropdown(["Prod", "Stage", "Custom"], value="Prod", label="Середовище")
            cust_url = gr.Textbox(label="Власний URL", visible=False)
        cid = gr.Textbox(label="Client ID")
        csec = gr.Textbox(label="Client Secret", type="password")
        remember = gr.Checkbox(label="Запам'ятати локально", value=True)
        login_btn = gr.Button("🚀 Авторизуватися", variant="primary")
        login_status = gr.HTML()

    with gr.Column(visible=False) as main_view:
        with gr.Row():
            timer_html = gr.HTML("⏳ Токен діє: 00:00", elem_id="session_timer_html")
            token_box = gr.Textbox(label="Session Token", interactive=False, scale=3)
            logout_btn = gr.Button("Вийти", scale=1)

        with gr.Row():
            with gr.Column(scale=1, variant="panel"):
                with gr.Tabs() as tabs:
                    with gr.Tab("REST API", id="REST"):
                        rest_sel = gr.Radio([k for k,v in METHODS.items() if v['group']=="REST"], label="Метод", value="EdratoREST")
                    with gr.Tab("SOAP API", id="SOAP"):
                        soap_sel = gr.Radio([k for k,v in METHODS.items() if v['group']=="SOAP"], label="Метод")
                    with gr.Tab("History", id="History"):
                        hist_sel = gr.Radio([k for k,v in METHODS.items() if v['group']=="History"], label="Метод")
                
                method_name = gr.State("EdratoREST")
                examples_area = gr.Markdown()
                
                # Dynamic Input Fields
                input_rows = []
                input_components = []
                for i in range(MAX_PARAMS):
                    with gr.Row(visible=False) as r:
                        ns = gr.Dropdown(choices=NS_OPTIONS, label="Namespace", scale=1)
                        # We use scale=2 for the main input to give it space
                        val = gr.Textbox(label="Value", scale=2)
                    input_rows.append(r)
                    input_components.extend([ns, val])

                exec_btn = gr.Button("🚀 Виконати", variant="primary")
                download_btn = gr.Button("⬇️ Завантажити архів", variant="secondary", visible=False, interactive=False)

                # Reference dictionary panel (visible only in History mode)
                dict_panel = gr.HTML(
                    value=f"""<div style='margin-top:12px; padding:12px; background:#f0f9ff; border:1px solid #bae6fd; border-radius:10px;'>
                        <h4 style='margin:0 0 8px 0; color:#0369a1; font-family:Inter,sans-serif;'>📚 Довідник кодів ЄДРА</h4>
                        {EDRA_DICTS_HTML}
                    </div>""",
                    visible=False
                )

            with gr.Column(scale=2):
                req_url = gr.Textbox(label="Останній запит", interactive=False)
                with gr.Tabs():
                    with gr.Tab("Результат"):
                        html_res = gr.HTML("<div style='color:gray'>Результати запиту...</div>")
                        file_out = gr.File(label="Завантажити ZIP", visible=False)
                    with gr.Tab("Таблиця"):
                        table_res = gr.DataFrame()
                    with gr.Tab("Raw JSON"):
                        raw_json = gr.Textbox(label="JSON", lines=20)

    # --- Interaction Logic ---
    host.change(fn=None, inputs=[host], outputs=[cid, csec, remember], js=js_load_env)
    host.change(lambda x: gr.update(visible=(x=="Custom")), host, cust_url)
    app.load(fn=None, inputs=[host], outputs=[cid, csec, remember], js=js_load_env)

    def on_method_change(m):
        if not m: return [gr.update()]* (2 * MAX_PARAMS + 4) + [gr.update()]
        c = METHODS[m]
        res = [m, f"### {m}\n{c['desc']}\n\n{c.get('examples', '')}"]
        
        is_history = (m == "EdraHistoryREST")

        for i in range(MAX_PARAMS):
            if i < len(c['params']):
                p = c['params'][i]
                is_combo = p in ["id", "parent"] and not is_history
                
                res.append(gr.update(visible=True)) # Row visible
                
                # Namespace Dropdown: Visible only for non-history ID/Parent
                res.append(gr.update(visible=is_combo, choices=NS_OPTIONS, value=NS_OPTIONS[0] if is_combo else None))
                
                # Value Input — use rich hints for History params
                if is_history and p in HISTORY_PARAM_HINTS:
                    lbl, placeholder = HISTORY_PARAM_HINTS[p]
                    res.append(gr.update(label=lbl, placeholder=placeholder, value=""))
                else:
                    label_text = f"{p} ID (manual)" if is_combo else p
                    res.append(gr.update(label=label_text, placeholder="", value=""))
            else:
                res.extend([gr.update(visible=False), gr.update(visible=False), gr.update(visible=False)])
                
        res.append(gr.update(value="⚙️ Формувати архів" if is_history else "🚀 Виконати", interactive=True))
        res.append(gr.update(visible=is_history, interactive=False))
        # Show/hide the reference dictionary panel
        res.append(gr.update(visible=is_history))
        return res

    output_targets = [method_name, examples_area]
    for i in range(MAX_PARAMS):
        output_targets.extend([input_rows[i], input_components[i*2], input_components[i*2+1]])
    
    output_targets.extend([exec_btn, download_btn, dict_panel])

    for r in [rest_sel, soap_sel, hist_sel]:
        r.change(on_method_change, r, output_targets)

    login_btn.click(service.authenticate, [host, cust_url, cid, csec, remember], 
                   [login_status, token_box, login_view, main_view, gr.Number(visible=False)]).then(
                   fn=None, inputs=[host, cust_url, cid, csec, remember], js=js_save_env).then(
                   fn=None, inputs=[gr.Number(visible=False)], js=js_timer)

    def handle_exec(method_name, token, *vals):
        status, data, df, html_v, file_out, url = service.send_request(method_name, token, *vals)
        
        exec_bt = gr.update()
        dl_bt = gr.update()
        
        if method_name == "EdraHistoryREST":
            log_text = data.get("log", "") if isinstance(data, dict) else ""
            finish_found = data.get("finish", False) if isinstance(data, dict) else False
            params_used = data.get("params", {}) if isinstance(data, dict) else {}

            finish_badge = "<span style='color:green;font-weight:bold'>✅ Finish: Zip is complete!</span>" if finish_found else "<span style='color:orange'>⏳ В процесі або завершено з timeout — спробуйте завантажити</span>"
            html_v = f"""
            <div style='font-family:monospace; padding:12px; background:#0f172a; color:#e2e8f0; border-radius:10px;'>
                <h3 style='color:#38bdf8; margin-top:0'>📦 EdraHistory — Лог генерації архіву</h3>
                <p>{finish_badge}</p>
                <details open><summary style='cursor:pointer; color:#94a3b8'>Параметри запиту</summary>
                    <pre style='color:#a5f3fc'>{json.dumps(params_used, indent=2, ensure_ascii=False)}</pre>
                </details>
                <details {'open' if log_text else ''}><summary style='cursor:pointer; color:#94a3b8'>Лог сервера</summary>
                    <pre style='white-space:pre-wrap; color:#86efac; max-height:300px; overflow-y:auto'>{html.escape(log_text) if log_text else '(порожньо — сервер не повернув текстовий лог або з\'єднання закрито)'}</pre>
                </details>
                <p style='color:#fbbf24; font-size:0.85em'>ℹ️ Якщо архів сформовано — натисніть ⬇️ <b>Завантажити архів</b>. Якщо timeout — зачекайте та спробуйте знову.</p>
            </div>"""
            if "Збій" not in status and "Failed" not in status:
                exec_bt = gr.update(interactive=True)
                dl_bt = gr.update(interactive=True)
                
        return status, data, df, html_v, file_out, url, exec_bt, dl_bt

    def download_archive(method_name, token, raw_json_str, *vals):
        # The same endpoint with same params returns the ZIP on the second call (cached)
        conf = METHODS[method_name]
        dl_url = f"{service.base_url}{conf['endpoint']}"

        processed_params = {}
        try:
            data = json.loads(raw_json_str) if raw_json_str else {}
            stored_params = data.get("params", {}) if isinstance(data, dict) else {}
            if stored_params:
                processed_params = stored_params
        except:
            pass

        # Fallback: rebuild from UI vals
        if not processed_params:
            for i, p_name in enumerate(METHODS[method_name]['params']):
                val = vals[i*2 + 1]
                if val: processed_params[p_name] = val.strip()

        # Remove reload so we get the cached file, not re-trigger generation
        processed_params.pop("reload", None)

        try:
            resp = requests.get(dl_url, params=processed_params,
                                headers={"Authorization": f"Bearer {token}"},
                                timeout=300, stream=True)
            if resp.ok:
                content_type = resp.headers.get('Content-Type', '')
                suffix = ".zip" if 'zip' in content_type or 'octet' in content_type else ".zip"
                fd, path = tempfile.mkstemp(suffix=suffix, prefix="edra_history_")
                with os.fdopen(fd, 'wb') as f:
                    for chunk in resp.iter_content(chunk_size=8192):
                        f.write(chunk)
                return gr.update(value=path, visible=True)
        except Exception as e:
            pass
        return gr.update(visible=True)

    logout_btn.click(lambda: (gr.update(visible=True), gr.update(visible=False)), None, [login_view, main_view])
    exec_btn.click(handle_exec, [method_name, token_box] + input_components, 
                  [login_status, raw_json, table_res, html_res, file_out, req_url, exec_btn, download_btn])
    download_btn.click(download_archive, [method_name, token_box, raw_json] + input_components, [file_out])

if __name__ == "__main__":
    app.launch()