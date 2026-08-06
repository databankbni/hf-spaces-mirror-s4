import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List, Optional
from datetime import datetime
import random

app = FastAPI(title="Betriebs-Portal")

# --- BACKEND DATENSTRUKTUREN ---
class Shift(BaseModel):
    host: str
    cohost: Optional[str] = "-"
    start: str
    ende: str
    type: str
    staffjoin: Optional[str] = "-"
    link: str

class DigitalOrder(BaseModel):
    id: int
    issued_by: str
    issued_to: str  # Zugnummer / Tf-Name
    timestamp: str
    order_type: str  # "Ril 301 (Standard)" oder "Befehl 10"
    access_code: str  # Generierter 2FA-Code für die Quittierung
    
    # Spezifische Felder für Befehl 10
    bahnhof: Optional[str] = ""
    start_bahnsteig: Optional[str] = ""
    rangiergleis: Optional[str] = ""
    durchfahrts_bahnsteig: Optional[str] = ""
    
    # Inhalt / Freitext
    content: str
    status: str = "Ausgestellt"  # "Ausgestellt" oder "Quittiert"
    quittiert_von: Optional[str] = "-"

# In-Memory Speicher
shift_db: List[Shift] = []
order_db: List[DigitalOrder] = []
order_counter = 1

# --- API ENDPUNKTE ---
@app.get("/", response_class=HTMLResponse)
async def get_portal():
    return HTML_TEMPLATE

@app.get("/api/shifts", response_model=List[Shift])
async def get_shifts():
    return shift_db

@app.post("/api/shifts", response_model=Shift)
async def add_shift(shift: Shift):
    shift_db.append(shift)
    return shift

@app.get("/api/orders", response_model=List[DigitalOrder])
async def get_orders():
    return order_db

@app.post("/api/orders", response_model=DigitalOrder)
async def add_order(order_data: dict):
    global order_counter
    generated_code = str(random.randint(100000, 999999))
    
    order = DigitalOrder(
        id=order_counter,
        issued_by=order_data.get("issued_by"),
        issued_to=order_data.get("issued_to"),
        timestamp=datetime.now().strftime("%H:%M:%S"),
        order_type=order_data.get("order_type"),
        access_code=generated_code,
        bahnhof=order_data.get("bahnhof", ""),
        start_bahnsteig=order_data.get("start_bahnsteig", ""),
        rangiergleis=order_data.get("rangiergleis", ""),
        durchfahrts_bahnsteig=order_data.get("durchfahrts_bahnsteig", ""),
        content=order_data.get("content"),
        status="Ausgestellt"
    )
    order_db.append(order)
    order_counter += 1
    return order

@app.post("/api/orders/{order_id}/ack")
async def acknowledge_order(order_id: int, data: dict):
    provided_code = data.get("access_code", "").strip()
    provided_train = data.get("train_number", "").strip().lower()

    for order in order_db:
        if order.id == order_id:
            if order.access_code != provided_code:
                return {"error": "Ungültiger Zugriffscode! Übermittlung fehlgeschlagen."}
            if order.issued_to.lower() != provided_train:
                return {"error": "Zugnummer stimmt nicht mit Befehlsempfänger überein!"}
                
            order.status = "Quittiert"
            order.quittiert_von = data.get("username", "Tf")
            return order
            
    return {"error": "Befehl nicht gefunden"}


# --- HTML/JS INTERFACE ---
HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Betriebs-Portal</title>
    <style>
        :root {
            --bg-primary: #121214;
            --bg-secondary: #1a1a1e;
            --bg-card: #222228;
            --accent-color: #007acc;
            --text-main: #f5f5f5;
            --text-muted: #aaaaaa;
            --border-color: #2f2f38;
            --success: #2e7d32;
            --error: #d32f2f;
            --warning: #f57c00;
        }
        * { box-sizing: border-box; margin: 0; padding: 0; font-family: 'Segoe UI', sans-serif; }
        body { background-color: var(--bg-primary); color: var(--text-main); min-height: 100vh; display: flex; flex-direction: column; }
        
        .login-container { max-width: 400px; width: 90%; margin: 100px auto; background: var(--bg-secondary); border: 1px solid var(--border-color); padding: 30px; border-radius: 8px; box-shadow: 0 4px 12px rgba(0,0,0,0.5); }
        .login-title { text-align: center; margin-bottom: 25px; font-size: 24px; color: #fff; font-weight: bold; }
        .form-group { margin-bottom: 18px; }
        .form-group label { display: block; margin-bottom: 6px; color: var(--text-muted); font-size: 14px; }
        .form-control { width: 100%; padding: 10px; background: var(--bg-primary); border: 1px solid var(--border-color); color: #fff; border-radius: 4px; font-size: 15px; }
        .btn-login { width: 100%; padding: 12px; background: var(--accent-color); border: none; color: white; font-weight: bold; border-radius: 4px; cursor: pointer; font-size: 16px; }
        
        #app-interface { display: none; flex-direction: column; min-height: 100vh; }
        header { background: var(--bg-secondary); padding: 15px 20px; border-bottom: 1px solid var(--border-color); display: flex; justify-content: space-between; align-items: center; }
        header h2 { font-size: 20px; color: #fff; }
        .user-info { display: flex; align-items: center; gap: 15px; font-size: 14px; }
        .badge { padding: 4px 8px; border-radius: 4px; font-weight: bold; font-size: 12px; text-transform: uppercase; }
        .badge-teamleitung { background: #b71c1c; }
        .badge-shifthost { background: #e65100; }
        .badge-fdl { background: #0d47a1; }
        .badge-tf { background: #1b5e20; }
        .badge-azubi { background: #4a148c; }
        .btn-logout { background: none; border: 1px solid var(--border-color); color: var(--text-muted); padding: 6px 12px; cursor: pointer; border-radius: 4px; }
        .btn-logout:hover { background: var(--error); color: white; }
        .wrapper { display: flex; flex: 1; }
        .sidebar { width: 240px; background: var(--bg-secondary); border-right: 1px solid var(--border-color); padding: 20px 10px; display: flex; flex-direction: column; gap: 8px; }
        .nav-btn { width: 100%; text-align: left; padding: 12px 15px; background: none; border: none; color: var(--text-muted); cursor: pointer; border-radius: 4px; font-size: 15px; }
        .nav-btn:hover, .nav-btn.active { background: rgba(0,122,204,0.15); color: #007acc; font-weight: bold; }
        .main-content { flex: 1; padding: 30px; overflow-y: auto; }
        
        .panel { display: none; }
        .panel.active { display: block; }
        .card { background: var(--bg-card); border: 1px solid var(--border-color); padding: 20px; border-radius: 6px; margin-bottom: 20px; }
        table { width: 100%; border-collapse: collapse; margin-top: 15px; }
        th, td { padding: 12px; text-align: left; border-bottom: 1px solid var(--border-color); }
        th { background: rgba(255,255,255,0.02); color: #fff; }
        
        .befehl-paper { background: #fffdf0; color: #111; border: 2px solid #d4af37; padding: 25px; border-radius: 4px; font-family: 'Courier New', monospace; box-shadow: 0 4px 10px rgba(0,0,0,0.3); margin-top: 15px; }
        .befehl-header { border-bottom: 2px solid #111; padding-bottom: 10px; margin-bottom: 15px; text-align: center; }
        .befehl-line { margin-bottom: 10px; font-size: 14px; line-height: 1.6; }
        .befehl-box { border: 1px solid #333; padding: 10px; background: #fff; margin-top: 5px; font-family: sans-serif; }
        
        .btn-action { padding: 8px 15px; background: var(--accent-color); color: white; border: none; border-radius: 4px; cursor: pointer; font-weight: bold; }
        .btn-success { background: var(--success); }
        .link-button { display: inline-block; padding: 8px 12px; background: var(--bg-primary); border: 1px solid var(--border-color); color: var(--accent-color); text-decoration: none; border-radius: 4px; margin-right: 10px; font-weight: bold; }
        
        .code-display { background: #222; color: #00ff00; padding: 5px 10px; border-radius: 4px; font-family: monospace; font-size: 16px; font-weight: bold; border: 1px solid #444; }
        .box-2fa { background: rgba(0, 0, 0, 0.05); border: 1px dashed #777; padding: 12px; margin-top: 15px; border-radius: 4px; }
    </style>
</head>
<body>
    <!-- ANMELDESEITE -->
    <div id="login-screen" class="login-container">
        <div class="login-title">Betriebs-Portal Login</div>
        <div id="login-error" style="color: var(--error); font-size: 14px; margin-bottom: 12px; text-align: center; display: none;">Ungültige Anmeldedaten!</div>
        <div class="form-group">
            <label>Benutzername</label>
            <input type="text" id="username" class="form-control" placeholder="Benutzername eingeben">
        </div>
        <div class="form-group">
            <label>Passwort</label>
            <input type="password" id="password" class="form-control" placeholder="••••••••">
        </div>
        <button class="btn-login" onclick="handleLogin()">Einloggen</button>
    </div>

    <!-- INTERNAL PORTAL INTERFACE -->
    <div id="app-interface">
        <header>
            <h2>Betriebssteuerung & Portalverwaltung</h2>
            <div class="user-info">
                <span id="display-user">Name</span>
                <span id="display-role" class="badge">Rang</span>
                <button class="btn-logout" onclick="handleLogout()">Abmelden</button>
            </div>
        </header>
        <div class="wrapper">
            <div class="sidebar" id="app-sidebar"></div>
            <main class="main-content">
                
                <!-- PANELS: MITARBEITERAKTE -->
                <div id="p-mitarbeiter" class="panel">
                    <h2>👥 Mitarbeiterakte</h2>
                    <div id="view-tl-mitarbeiter" style="display: none;" class="card">
                        <h3>Mitarbeiterübersicht (Vollständiger Zugriff)</h3>
                        <table>
                            <tr><th>Mitarbeiter</th><th>Rang</th><th>Status</th></tr>
                            <tr><td>Max_Fdl</td><td>FDL</td><td><span style="color:var(--success)">Aktiv</span></td></tr>
                            <tr><td>Felix (Azubi EiB L/T)</td><td>Azubi TF</td><td><span style="color:var(--success)">Aktiv</span></td></tr>
                        </table>
                    </div>
                    <div id="view-sh-mitarbeiter" style="display: none;" class="card">
                        <h3>Aktivitätseinträge & Schrankenwärter</h3>
                        <table>
                            <tr><th>Zeit</th><th>Ereignis</th></tr>
                            <tr><td>XX:XX</td><td>Schrankenwärter Posten X besetzt</td></tr>
                        </table>
                    </div>
                    <div id="view-self-mitarbeiter" style="display: none;" class="card">
                        <h3>Eigene Mitarbeiterakte</h3>
                        <p><strong>Status:</strong> Betriebstauglich zertifiziert.</p>
                    </div>
                </div>

                <!-- PANEL: SHIFT PLAN -->
                <div id="p-shifts" class="panel">
                    <h2>📅 Schichtplan & Einsätze</h2>
                    <div id="shift-management-box" class="card" style="display: none;">
                        <h3>➕ Neue Shift planen</h3>
                    </div>
                    <div class="card">
                        <h3>Aktuelle Shifts</h3>
                        <table>
                            <thead>
                                <tr><th>Host</th><th>Co-Host</th><th>Beginn</th><th>Ende</th><th>Typ</th><th>Staffjoin</th><th>Kanal</th></tr>
                            </thead>
                            <tbody id="shift-table-body"></tbody>
                        </table>
                    </div>
                </div>

                <!-- PANELS: DIGITALER BEFEHL -->
                <div id="p-befehl" class="panel">
                    <h2>📟 Digitales Befehlssystem</h2>
                    <p style="color: var(--text-muted); margin-bottom: 20px;">Sicherheitsrelevante Betriebsaufträge elektronisch mit 2FA-Zugriffscode übermitteln.</p>
                    
                    <!-- FDL / DISPO EINGABEBEREICH -->
                    <div id="befehl-fdl-box" class="card" style="display: none; border-left: 4px solid var(--warning);">
                        <h3>✍️ Neuen Befehl ausgeben</h3>
                        <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 15px; margin-top: 15px;">
                            <div class="form-group">
                                <label>An Zugnummer</label>
                                <input type="text" id="order-to" class="form-control" placeholder="Genaue Zugnummer eintragen">
                            </div>
                            <div class="form-group">
                                <label>Befehls-Typ</label>
                                <select id="order-type" class="form-control" onchange="toggleOrderFormFields()">
                                    <option value="Befehl 10">Befehl 10 - Rangierfahrt mit Bahnsteigsdurchfahrt (Zusätzlicher Befehl, Fortbildung benötigt!)</option>
                                    <option value="Ril 301 Standard">Ril 301 Standardbefehl (1-14)</option>
                                </select>
                            </div>
                        </div>

                        <!-- Spezifische Felder für Befehl 10 -->
                        <div id="order-10-fields" style="display: grid; grid-template-columns: repeat(2, 1fr); gap: 15px; background: rgba(0,0,0,0.2); padding: 15px; border-radius: 4px; margin-bottom: 15px;">
                            <div class="form-group">
                                <label>Bahnhof / Betriebsstelle</label>
                                <input type="text" id="order-bf" class="form-control" placeholder="z.B. Troisdorf">
                            </div>
                            <div class="form-group">
                                <label>Aktueller Standplatz (Bahnsteig)</label>
                                <input type="text" id="order-start-track" class="form-control" placeholder="z.B. Gleis 2">
                            </div>
                            <div class="form-group">
                                <label>Über Rangiergleis</label>
                                <input type="text" id="order-shunting-track" class="form-control" placeholder="z.B. Gleis 104">
                            </div>
                            <div class="form-group">
                                <label>Durchfahrts-Bahnsteig / Ziel</label>
                                <input type="text" id="order-target-track" class="form-control" placeholder="z.B. Gleis 5">
                            </div>
                        </div>

                        <div class="form-group">
                            <label>Anweisungen / Zusatzinfos (Freitext)</label>
                            <textarea id="order-content" class="form-control" rows="3" placeholder="Zusätzliche betriebliche Hinweise..."></textarea>
                        </div>
                        <button class="btn-action" onclick="submitDigitalOrder()">Befehl diktieren & Code generieren</button>
                    </div>

                    <!-- ARCHIV / GEGEBENE BEFEHLE -->
                    <div class="card">
                        <h3>📋 Laufende & Archivierte Befehle</h3>
                        <div id="order-logs-container" style="margin-top: 15px; display: flex; flex-direction: column; gap: 15px;"></div>
                    </div>
                </div>

                <!-- PANELS: AUSBILDUNG -->
                <div id="p-ausbildung" class="panel">
                    <h2>🎓 Ausbildungssysteme</h2>
                    <div class="card">
                        <h3>Lernmaterialien</h3>
                        <a href="https://www.tf-ausbildung.de/SignalbuchOnline/signalbuchonline.htm" target="_blank" class="link-button">Ril 301 (Signalbuch)</a>
                    </div>
                </div>
            </main>
        </div>
    </div>

    <script>
        const users = {
            'tl': { name: 'S. Betriebsleitung', role: 'Teamleitung' },
            'eliyas986': { name: 'BV Eliyas986', role: 'Teamleitung' },
            'nuss3482': { name: 'BV Nuss3482', role: 'Teamleitung'},
            'sonnemond09': { name: 'ATL EiB ZVS SaftigerRentner', role: 'Teamleitung'},
            'hamsti_ghg': { name: 'ATL KS Knoppers', role: 'Teamleitung'},
            'sh': { name: 'Disponent (Shift Host)', role: 'Shift Host' },
            'fdl': { name: 'S. Kasten (FDL)', role: 'FDL' },
            'tf': { name: 'M. Schulz (TF)', role: 'TF' },
            'azubi': { name: 'L. Lehrling (Azubi)', role: 'Azubi' },
            '78dsa': { name: '78dsa', role: 'Azubi'},
            'upstart190113': { name: 'Upstart190113', role: 'Azubi'},
            'luca_traindriver': { name: 'luca_traindriver', role: 'Azubi'},
            'kailolooopp': { name: 'Kailolooopp', role: 'Azubi'},
            'alpineguy': { name: 'AlpineGuy', role: 'Azubi'},
            'bigmaxb2': { name: 'BigMaxB2', role: 'Azubi'}
        };

        let currentUser = null;

        function handleLogin() {
            const u = document.getElementById('username').value.trim().toLowerCase();
            const p = document.getElementById('password').value.trim().toLowerCase(); // Case-Insensitive gemacht
            
            if (users[u] && p === u) {
                currentUser = users[u];
                document.getElementById('login-screen').style.display = 'none';
                document.getElementById('app-interface').style.display = 'flex';
                
                document.getElementById('display-user').innerText = currentUser.name;
                document.getElementById('display-role').innerText = currentUser.role;
                document.getElementById('display-role').className = 'badge badge-' + currentUser.role.replace(' ', '').toLowerCase();
                
                buildInterfacePermissions();
            } else {
                document.getElementById('login-error').style.display = 'block';
            }
        }

        function handleLogout() { location.reload(); }

        function toggleOrderFormFields() {
            const type = document.getElementById('order-type').value;
            const fields10 = document.getElementById('order-10-fields');
            fields10.style.display = (type === 'Befehl 10') ? 'grid' : 'none';
        }

        function buildInterfacePermissions() {
            const sidebar = document.getElementById('app-sidebar');
            const role = currentUser.role;
            sidebar.innerHTML = '';
            
            document.getElementById('view-tl-mitarbeiter').style.display = 'none';
            document.getElementById('view-sh-mitarbeiter').style.display = 'none';
            document.getElementById('view-self-mitarbeiter').style.display = 'none';
            document.getElementById('befehl-fdl-box').style.display = 'none';

            let tabs = [];

            if (role === 'Teamleitung' || role === 'Shift Host') {
                tabs = [
                    { id: 'mitarbeiter', label: '👥 Mitarbeiterakte' },
                    { id: 'shifts', label: '📅 Shift Plan' },
                    { id: 'befehl', label: '📟 Digitaler Befehl (FDL/TF)' },
                    { id: 'ausbildung', label: '🎓 Ausbildung' }
                ];
                if(role === 'Teamleitung') document.getElementById('view-tl-mitarbeiter').style.display = 'block';
                document.getElementById('view-sh-mitarbeiter').style.display = 'block';
                document.getElementById('befehl-fdl-box').style.display = 'block';
            } 
            else if (role === 'FDL') {
                tabs = [
                    { id: 'mitarbeiter', label: '👤 Meine Akte' },
                    { id: 'shifts', label: '📅 Shift-Ansicht' },
                    { id: 'befehl', label: '📟 Befehlsstelle FDL' }
                ];
                document.getElementById('view-self-mitarbeiter').style.display = 'block';
                document.getElementById('befehl-fdl-box').style.display = 'block';
            }
            else if (role === 'TF') {
                tabs = [
                    { id: 'mitarbeiter', label: '👤 Meine Akte' },
                    { id: 'shifts', label: '📅 Shift-Ansicht' },
                    { id: 'befehl', label: '📟 Funkbude TF' }
                ];
                document.getElementById('view-self-mitarbeiter').style.display = 'block';
            }
            else if (role === 'Azubi') {
                tabs = [{ id: 'ausbildung', label: '🎓 Ausbildungssystem' }];
            }
            
            tabs.forEach((tab, index) => {
                const btn = document.createElement('button');
                btn.className = 'nav-btn';
                btn.innerText = tab.label;
                btn.onclick = () => switchPanel(tab.id, btn);
                sidebar.appendChild(btn);
                if (index === 0) switchPanel(tab.id, btn);
            });
        }

        function switchPanel(panelId, btnElement) {
            document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));
            document.querySelectorAll('.nav-btn').forEach(b => b.classList.remove('active'));
            
            document.getElementById('p-' + panelId).classList.add('active');
            if (btnElement) btnElement.classList.add('active');
            
            if (panelId === 'befehl') {
                loadDigitalOrders();
            }
        }

        // --- DIGITAL ORDERS API LOGIC ---
        async function loadDigitalOrders() {
            try {
                const response = await fetch('/api/orders');
                if (response.ok) {
                    const orders = await response.json();
                    renderOrders(orders);
                }
            } catch (error) {
                console.error("Fehler beim Laden der Befehle:", error);
            }
        }

        function renderOrders(orders) {
            const container = document.getElementById('order-logs-container');
            container.innerHTML = '';
            
            if (orders.length === 0) {
                container.innerHTML = '<p style="color: var(--text-muted)">Keine Befehle im aktuellen Systemlauf verzeichnet.</p>';
                return;
            }
            
            orders.forEach(order => {
                const div = document.createElement('div');
                const isFdlOrTl = currentUser.role === 'FDL' || currentUser.role === 'Teamleitung' || currentUser.role === 'Shift Host';
                const isTf = currentUser.role === 'TF';
                
                const showAckForm = (isTf || currentUser.role === 'Teamleitung' || currentUser.role === 'Shift Host') && order.status === 'Ausgestellt';
                
                let orderLayout = '';
                if (order.status === 'Quittiert' || isFdlOrTl) {
                    if (order.order_type === 'Befehl 10') {
                        orderLayout = `
                            <div class="befehl-line"><strong>An Zugnummer:</strong> <u>${order.issued_to}</u></div>
                            <div class="befehl-line"><strong>Bahnhof:</strong> <u>${order.bahnhof}</u></div>
                            <div class="befehl-line"><strong>Gleis/Plattform (Start):</strong> <u>${order.start_bahnsteig}</u></div>
                            <div class="befehl-line"><strong>Fahrt führt über Rangiergleis:</strong> <u>${order.rangiergleis || '-'}</u></div>
                            <div class="befehl-line"><strong>Ziel-Durchfahrtsbahnsteig:</strong> <u>${order.durchfahrts_bahnsteig}</u></div>
                            <div class="befehl-box">
                                <strong>Betriebliche Zusatzanweisungen:</strong><br>
                                ${order.content || 'Keine weiteren Zusätze.'}
                            </div>
                        `;
                    } else {
                        orderLayout = `
                            <div class="befehl-line"><strong>An Zugnummer:</strong> <u>${order.issued_to}</u></div>
                            <div class="befehl-box">${order.content}</div>
                        `;
                    }
                } else {
                    orderLayout = `
                        <div style="background: rgba(211, 47, 47, 0.1); padding: 15px; border-radius: 4px; border: 1px solid var(--error); margin: 10px 0;">
                            <strong>⚠️ INHALT GESPERRT:</strong> Dieser Befehl ist elektronisch versiegelt. Zur Freischaltung und Ansicht des Befehlstextes ist die 2FA-Verifizierung (Eingabe von Zugnummer + Zugriffscode aus dem Funkgespräch) zwingend erforderlich.
                        </div>
                    `;
                }
                
                let fdlCodeBadge = '';
                if (isFdlOrTl) {
                    fdlCodeBadge = `<div style="margin-bottom: 10px;">🔑 <strong>Freigabecode für Tf:</strong> <span class="code-display">${order.access_code}</span></div>`;
                }
                
                div.innerHTML = `
                    <div class="befehl-paper">
                        <div class="befehl-header">
                            <h3>Rhein-Sieg-Bahn — ${order.order_type}</h3>
                            <small>ID: #${order.id} | Übermittelt um: ${order.timestamp} von ${order.issued_by}</small>
                        </div>
                        ${fdlCodeBadge}
                        ${orderLayout}
                        
                        ${showAckForm ? `
                            <div class="box-2fa">
                                <h4>🔐 Befehlsfreigabe & Quittierung (2FA-Verfahren)</h4>
                                <div style="display: flex; gap: 10px; margin-top: 8px;">
                                    <input type="text" id="ack-train-${order.id}" class="form-control" style="background:#fff; color:#000;" placeholder="Deine Zugnummer">
                                    <input type="text" id="ack-code-${order.id}" class="form-control" style="background:#fff; color:#000; font-family:monospace;" placeholder="6-stelliger Code">
                                    <button class="btn-action btn-success" onclick="ackOrder(${order.id})">Prüfen & Quittieren</button>
                                </div>
                            </div>
                        ` : ''}

                        <div style="margin-top: 15px; border-top: 1px dashed #999; padding-top: 10px; display:flex; justify-content:space-between; align-items:center;">
                            <div>Status: <strong style="color: ${order.status === 'Quittiert' ? 'green' : 'red'}">${order.status}</strong></div>
                            <div>Quittung von: <i>${order.quittiert_von}</i></div>
                        </div>
                    </div>
                `;
                container.appendChild(div);
            });
        }

        async function ackOrder(orderId) {
            const trainNum = document.getElementById(`ack-train-${orderId}`).value.trim();
            const code = document.getElementById(`ack-code-${orderId}`).value.trim();
            
            if(!trainNum || !code) return alert("Bitte Zugnummer und 2FA-Code eingeben!");
            
            try {
                const response = await fetch(`/api/orders/${orderId}/ack`, {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify({
                        train_number: trainNum,
                        access_code: code,
                        username: currentUser.name
                    })
                });
                
                const result = await response.json();
                if(result.error) {
                    alert(result.error);
                } else {
                    loadDigitalOrders();
                }
            } catch(e) {
                console.error("Fehler bei Quittierung:", e);
            }
        }

        async function submitDigitalOrder() {
            const to = document.getElementById('order-to').value.trim();
            const type = document.getElementById('order-type').value;
            const content = document.getElementById('order-content').value.trim();
            
            if (!to) { return alert("Bitte empfangende Zugnummer eintragen!"); }
            
            let payload = {
                issued_by: currentUser.name,
                issued_to: to,
                order_type: type,
                content: content
            };
            
            if (type === 'Befehl 10') {
                payload.bahnhof = document.getElementById('order-bf').value.trim();
                payload.start_bahnsteig = document.getElementById('order-start-track').value.trim();
                payload.rangiergleis = document.getElementById('order-shunting-track').value.trim();
                payload.durchfahrts_bahnsteig = document.getElementById('order-target-track').value.trim();
            }
            
            try {
                const response = await fetch('/api/orders', {
                    method: 'POST',
                    headers: { 'Content-Type': 'application/json' },
                    body: JSON.stringify(payload)
                });
                if (response.ok) {
                    document.getElementById('order-to').value = '';
                    document.getElementById('order-content').value = '';
                    if(type === 'Befehl 10') {
                        document.getElementById('order-bf').value = '';
                        document.getElementById('order-start-track').value = '';
                        document.getElementById('order-shunting-track').value = '';
                        document.getElementById('order-target-track').value = '';
                    }
                    loadDigitalOrders();
                }
            } catch (error) {
                console.error("Fehler beim Senden des Befehls:", error);
            }
        }
    </script>
</body>
</html>
"""

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=7860)