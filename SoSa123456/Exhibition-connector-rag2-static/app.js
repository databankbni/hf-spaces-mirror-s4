const OFFICIAL_MAP = 'https://iranfair.com/map';
const GOOGLE_DIRECTIONS = 'https://maps.google.com/maps/dir//Tehran+International+Exhibition+Centre+Tehran+Namayeshgah/@35.79098,51.4031144,15z/data=!4m5!4m4!1m0!1m2!1m1!1s0x3f8e07c1a830b423:0x174950c4652907ae';
const ADDRESS = 'تهران، بزرگراه شهید چمران، خیابان سئول، محل دائمی نمایشگاه‌های بین‌المللی تهران';
const DATA_VERSION = '20260802-5';
const REMOTE_API_BASE = 'https://rag2.exhibition2world.ir';
const STORAGE_USERS = 'exhibition_users_v1';
const STORAGE_USER = 'exhibition_current_user_v1';
const STORAGE_CUSTOM_DATA = 'exhibition_custom_companies_v1';
const STORAGE_RAG_HISTORY = 'exhibition_rag_update_history_v1';
const STORAGE_RAG_UPDATE_COUNT = 'exhibition_rag_update_count_v1';
const RAG_RETRAIN_THRESHOLD = 100;

const HALL_COORDS = {
  '1':[13,78], '1A':[17,78], '2':[25,78], '18':[22,30], '19':[18,30], '20':[23,44], '21':[18,45], '22':[22,53],
  '31A':[52,35], '31B':[48,45], '35':[39,62], '37':[34,60], '38':[43,50], '38A':[30,51],
  '40':[42,32], '40F':[43,29], '40G':[42,36], '41':[35,31], '41A':[35,34], '41B':[35,27],
  '44':[49,32], '44A':[49,29], '44B':[49,35], '8':[67,77], '8-9':[67,77], '9':[67,77],
  '10':[84,67], '10-11':[84,67], '11':[84,67], '12':[93,42], '12-15':[93,42], '14':[83,37], '14-15':[83,37], '15':[89,39],
  '25':[72,56], '25C':[72,56], '25-26':[72,56], '26':[73,56], '27':[60,65], '59':[88,19]
};

let companies = [];
let dataReadyPromise = null;
let dataSource = 'default';
let currentUser = null;
let authMode = 'login';

const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => Array.from(document.querySelectorAll(sel));
const chat = $('#chat');
const sideResults = $('#sideResults');
const pins = $('#pins');
$('#googleDirectionsTop').href = GOOGLE_DIRECTIONS;
$('#googleDirectionsTransport').href = GOOGLE_DIRECTIONS;
if ($('#footerDirections')) $('#footerDirections').href = GOOGLE_DIRECTIONS;
if ($('#blogDirectionLink')) $('#blogDirectionLink').href = GOOGLE_DIRECTIONS;

function escapeHtml(s='') { return String(s ?? '').replace(/[&<>"]/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c])); }
function normalizeFa(text='') {
  const map = {'ي':'ی','ك':'ک','ۀ':'ه','ة':'ه','أ':'ا','إ':'ا','ؤ':'و','‌':' ','‏':' ','﻿':' '};
  return String(text ?? '').replace(/[يكۀةأإؤ‌‏﻿]/g, c => map[c] || c)
    .replace(/[۰-۹]/g, d => '۰۱۲۳۴۵۶۷۸۹'.indexOf(d))
    .replace(/[٠-٩]/g, d => '٠١٢٣٤٥٦٧٨٩'.indexOf(d))
    .replace(/[؟?!.،,؛;:'"()\[\]{}<>«»]/g, ' ')
    .replace(/\s+/g,' ').trim().toLowerCase();
}
function normalizeHall(value='') {
  return normalizeFa(value).toUpperCase().replace(/سالن|HALL/g,'').replace(/[^0-9A-Z\-]/g,'');
}
function clean(value='') { return String(value ?? '').trim(); }
function safeUrl(url='') { url = clean(url); if (!url || url === '—') return ''; url = url.replace(/^http:\/\/https?:\/\//i, 'https://').replace(/^https:\/\/https?:\/\//i, 'https://'); return /^https?:\/\//i.test(url) ? url : 'https://' + url; }
function googleHallSearch(hall='', booth='') { const q = `Tehran International Exhibition Hall ${hall||''} ${booth||''}`.trim(); return `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(q)}`; }
function shareLinks(text) { const t = encodeURIComponent(String(text).slice(0, 1400)); return {whatsapp:`https://wa.me/?text=${t}`, telegram:`https://t.me/share/url?url=${encodeURIComponent(OFFICIAL_MAP)}&text=${t}`}; }
const STOP_WORDS = new Set(['شرکت','شرکتهای','شرکت‌های','مرتبط','کدامند','کدام','چیست','چیه','وب','وبسایت','سایت','آدرس','ادرس','لینک','اطلاعات','نشان','بده','را','رو','در','با','به','از','و','یا','های','ها','برای','لطفا','لطفاً']);
function tokens(q) { return normalizeFa(q).split(/\s+/).filter(t => t.length > 1); }
function importantTokens(q) { return tokens(q).filter(t => t.length > 2 && !STOP_WORDS.has(t)); }
function bigrams(s) { s = normalizeFa(s).replace(/\s+/g,''); const out=[]; for(let i=0;i<s.length-1;i++) out.push(s.slice(i,i+2)); return out; }
function recordFields(r) { return r.fields && typeof r.fields === 'object' ? r.fields : makeFields(r); }
function makeFields(r) { return {'اسم شرکت':r.company||'', 'وب سایت':r.website||'', 'زمینه فعالیت':r.activity||'', 'زمینه کاری':r.category||'', 'شماره سالن':r.hall||'', 'شماره غرفه':r.booth||''}; }
function standardizeRecord(r, index=0) {
  const fields = recordFields(r);
  const rec = {
    company: clean(r.company || fields['اسم شرکت'] || fields['شرکت'] || 'بدون نام'),
    website: clean(r.website || fields['وب سایت'] || fields['وبسایت'] || ''),
    activity: clean(r.activity || fields['زمینه فعالیت'] || ''),
    category: clean(r.category || fields['زمینه کاری'] || ''),
    hall: clean(r.hall || fields['شماره سالن'] || ''),
    booth: clean(r.booth || fields['شماره غرفه'] || ''),
    sheet: r.sheet || '', row: r.row || index + 1, fields,
  };
  rec.text = clean(r.text || Object.entries(fields).map(([k,v]) => `${k}: ${v}`).join('\n'));
  rec._norm = normalizeFa(`${rec.company}\n${rec.website}\n${rec.activity}\n${rec.category}\n${rec.hall}\n${rec.booth}\n${rec.text}\n${Object.values(fields).join('\n')}`);
  return rec;
}
function preprocess(data) { return (data || []).map(standardizeRecord); }
function hallCoord(hall) {
  const id = normalizeHall(hall); if (!id) return null;
  if (HALL_COORDS[id]) return [id, HALL_COORDS[id]];
  const keys = Object.keys(HALL_COORDS).sort((a,b)=>b.length-a.length);
  for (const k of keys) if (id.startsWith(k) || k.startsWith(id)) return [k, HALL_COORDS[k]];
  const m = id.match(/^(\d{1,2})/); if (m && HALL_COORDS[m[1]]) return [m[1], HALL_COORDS[m[1]]];
  return null;
}
function allFieldNames(data=companies) { const set = new Set(['اسم شرکت','وب سایت','زمینه فعالیت','زمینه کاری','شماره سالن','شماره غرفه']); data.forEach(r => Object.keys(recordFields(r)).forEach(k => set.add(k))); return [...set]; }

async function fetchJsonWithTimeout(url, ms=25000) {
  const controller = new AbortController(); const timeout = setTimeout(() => controller.abort(), ms);
  try {
    const sep = url.includes('?') ? '&' : '?';
    const res = await fetch(url + sep + 'v=' + DATA_VERSION, {cache:'no-store', signal:controller.signal, headers:{Accept:'application/json'}});
    if (!res.ok) throw new Error(`HTTP ${res.status} for ${url}`);
    return await res.json();
  } finally { clearTimeout(timeout); }
}
async function loadCompanies(force=false) {
  if (!force && companies.length) return companies;
  if (!force && dataReadyPromise) return dataReadyPromise;
  const status = $('#loadStatus'); if (status) status.textContent = 'در حال بارگذاری داده‌ها...';
  dataReadyPromise = (async () => {
    try {
      const custom = localStorage.getItem(STORAGE_CUSTOM_DATA);
      if (custom && !force) {
        const parsed = JSON.parse(custom);
        if (Array.isArray(parsed) && parsed.length) {
          companies = preprocess(parsed); dataSource = 'admin-localStorage';
          if (status) status.textContent = `آماده — ${companies.length.toLocaleString('fa-IR')} شرکت (داده ادمین)`;
          afterDataLoaded(); return companies;
        }
      }
    } catch (e) { console.warn('custom data ignored', e); }
    const candidates = [
      new URL('data/companies.json', window.location.href).href,
      './data/companies.json', '/data/companies.json',
      'https://huggingface.co/spaces/SoSa123456/Exhibition-connector-rag2-static/resolve/main/data/companies.json'
    ];
    const errors=[];
    for (const url of candidates) {
      try {
        const data = await fetchJsonWithTimeout(url);
        if (!Array.isArray(data) || !data.length) throw new Error('JSON empty/not array');
        companies = preprocess(data); dataSource = 'default-json';
        if (status) status.textContent = `آماده — ${companies.length.toLocaleString('fa-IR')} شرکت بارگذاری شد`;
        console.log('Companies loaded:', companies.length, 'from', url);
        afterDataLoaded(); return companies;
      } catch (err) { errors.push(`${url}: ${err.message}`); console.warn('Data load failed:', url, err); }
    }
    dataReadyPromise = null; if (status) status.textContent = 'خطا در بارگذاری داده‌ها';
    throw new Error(errors.join(' | '));
  })();
  return dataReadyPromise;
}
function afterDataLoaded() { populateHallFilter(); renderStats(); renderHomeStats(); renderMapGallery(); renderDetails(); renderCompanies(); updateAdminPanel(); renderDashboard(); bindNavShortcuts(); }

function scoreRecord(r, q) {
  const nq = normalizeFa(q);
  const text = r._norm || '';
  const companyNorm = normalizeFa(r.company);
  const activityNorm = normalizeFa(r.activity);
  const categoryNorm = normalizeFa(r.category);
  let score = 0;
  if (!nq) return 0;

  // Strong phrase matches.
  if (text.includes(nq)) score += 80;
  if (companyNorm.includes(nq)) score += 350;
  if (activityNorm.includes(nq)) score += 170;
  if (categoryNorm.includes(nq)) score += 120;

  // Hall/booth exact matching.
  const qHall = normalizeHall(q);
  if (qHall && (normalizeHall(r.hall) === qHall || normalizeHall(r.booth) === qHall || normalizeHall(r.booth).startsWith(qHall))) score += 220;

  const allTokens = tokens(q);
  const keyTokens = importantTokens(q);

  // Company-name intent: if a meaningful query token is in company name, boost it heavily.
  let companyTokenMatches = 0;
  for (const t of keyTokens) {
    if (companyNorm.includes(t)) { score += 140; companyTokenMatches++; }
    if (activityNorm.includes(t)) score += 28;
    if (categoryNorm.includes(t)) score += 20;
    if (normalizeFa(r.hall).includes(t) || normalizeFa(r.booth).includes(t)) score += 35;
    if (text.includes(t)) score += 7;
  }
  if (keyTokens.length && companyTokenMatches === keyTokens.length) score += 260;
  if (keyTokens.length >= 2 && keyTokens.every(t => activityNorm.includes(t))) score += 130;

  // Low-weight support for all tokens including generic ones.
  for (const t of allTokens) {
    if (companyNorm.includes(t)) score += 18;
    if (activityNorm.includes(t)) score += 8;
    if (categoryNorm.includes(t)) score += 6;
    if (text.includes(t)) score += 2;
  }

  // Character n-gram fuzzy support.
  const grams = bigrams(q);
  let matches = 0;
  for (const g of grams.slice(0,100)) if (text.includes(g)) matches++;
  score += matches / Math.max(1, grams.length) * 20;
  return score;
}

function search(q, k=10, source=companies) {
  if (!source.length) return [];
  return source.map(r => ({...r, score: scoreRecord(r, q)})).filter(r=>r.score>0).sort((a,b)=>b.score-a.score).slice(0,k);
}
async function remoteSearch(q, k=10) {
  if (!REMOTE_API_BASE) return null;
  const url = `${REMOTE_API_BASE}/api/search?q=${encodeURIComponent(q)}&limit=${encodeURIComponent(k)}&ts=${Date.now()}`;
  const res = await fetch(url, { cache: 'no-store', headers: { Accept: 'application/json' } });
  if (!res.ok) throw new Error(`Vercel API HTTP ${res.status}`);
  const data = await res.json();
  if (!data || !data.ok || !Array.isArray(data.results)) throw new Error('Vercel API returned invalid payload');
  return data;
}

function isMapQuestion(q) { const n=normalizeFa(q); return ['نقشه','مسیر','مترو','brt','بی ار تی','سالن','غرفه','آدرس','ادرس','لوکیشن','مکان','درب','پارکینگ','ورودی'].some(w=>n.includes(w)); }
function isCompanyQuestion(q) { const n=normalizeFa(q); return ['شرکت','کمپانی','سایت','زمینه','فعالیت','کدام','لیست','تولید','پتروشیمی','ابزار'].some(w=>n.includes(w)); }
function mapSection() { return `## 🗺️ نقشه و مسیر دسترسی\n- 📌 **نقشه رسمی:** [iranfair.com/map](${OFFICIAL_MAP})\n- 🚕 **مسیریابی:** [باز کردن مسیر](${GOOGLE_DIRECTIONS})\n- 🚪 **درب‌ها:** شمالی، جنوبی، غربی و جنوب‌غربی/ورودی پارکینگ\n- 🅿️ **پارکینگ:** پارکینگ غربی و ورودی جنوب‌غربی\n- 📍 **آدرس:** ${ADDRESS}`; }
function recordShareText(r) { return `شرکت: ${r.company}\nزمینه فعالیت: ${r.activity||'—'}\nزمینه کاری: ${r.category||'—'}\nوب‌سایت: ${r.website||'—'}\nسالن/غرفه: ${r.hall||'—'} / ${r.booth||'—'}\nنقشه رسمی: ${OFFICIAL_MAP}`; }
function resultMarkdown(r, i) {
  const website = safeUrl(r.website); const w = website ? `[باز کردن سایت](${website})` : '—';
  const hallMap = r.hall ? googleHallSearch(r.hall, r.booth) : GOOGLE_DIRECTIONS; const shares = shareLinks(recordShareText(r));
  return `### ${i}. 🏢 ${r.company}\n- 🛠️ **زمینه فعالیت:** ${r.activity||'—'}\n- 🧩 **زمینه کاری:** ${r.category||'—'}\n- 🌐 **وب‌سایت:** ${w}\n- 📍 **سالن / غرفه:** \`${r.hall||'—'}\` / \`${r.booth||'—'}\`\n- 🧭 **امتیاز ارتباط:** \`${r.score.toFixed(1)}\`\n- 🗺️ [نقشه رسمی](${OFFICIAL_MAP}) | [مسیریابی](${GOOGLE_DIRECTIONS}) | [جستجوی سالن](${hallMap})\n- 📤 [WhatsApp](${shares.whatsapp}) | [Telegram](${shares.telegram})`;
}
function answer(q, results) {
  const sections = [`# ✅ پاسخ RAG\n🔎 **پرسش:** ${q}`];
  if (isMapQuestion(q)) sections.push(mapSection());
  if (results.length && (!isMapQuestion(q) || isCompanyQuestion(q))) {
    sections.push('## 🏢 نتایج شرکت‌ها'); results.slice(0,5).forEach((r,i)=>sections.push(resultMarkdown(r,i+1)));
    const summary = [`پرسش: ${q}`, 'نتایج برتر:'].concat(results.slice(0,3).map((r,i)=>`${i+1}) ${r.company} | سالن/غرفه: ${r.hall||'—'}/${r.booth||'—'} | ${r.website||'—'}`)).join('\n') + `\nنقشه رسمی: ${OFFICIAL_MAP}`;
    const shares = shareLinks(summary); sections.push(`## 📤 اشتراک کل پاسخ\n[ارسال در WhatsApp](${shares.whatsapp}) | [ارسال در Telegram](${shares.telegram})`);
  }
  if (!results.length) sections.push('⚠️ نتیجه مرتبطی پیدا نشد. لطفاً نام شرکت، سالن، غرفه یا کلیدواژه محصول را دقیق‌تر وارد کنید.');
  sections.push('---\n✨ پین‌های سالن روی نقشه تقریبی هستند چون مختصات دقیق غرفه‌ها در فایل داده موجود نیست.'); return sections.join('\n\n');
}
function markdownToHtml(md) {
  let html = escapeHtml(md);
  html = html.replace(/^### (.*)$/gm, '<h3>$1</h3>').replace(/^## (.*)$/gm, '<h2>$1</h2>').replace(/^# (.*)$/gm, '<h2>$1</h2>');
  html = html.replace(/\*\*(.*?)\*\*/g, '<b>$1</b>').replace(/`(.*?)`/g, '<code>$1</code>');
  html = html.replace(/\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g, '<a href="$2" target="_blank">$1</a>');
  return html.replace(/\n/g, '<br>');
}
function addMessage(role, content) { const div=document.createElement('div'); div.className=`msg ${role}`; div.innerHTML=role==='bot'?markdownToHtml(content):escapeHtml(content); chat.appendChild(div); chat.scrollTop=chat.scrollHeight; return div; }
async function ask(q) {
  q = (q || '').trim();
  if (!q) return;
  addMessage('user', q);
  const botDiv = addMessage('bot', '⏳ در حال اتصال به Vercel API و جستجو در RAG...');
  try {
    await loadCompanies();
    let backend = 'local-browser';
    let results = search(q);
    try {
      const remote = await remoteSearch(q, 10);
      if (remote && Array.isArray(remote.results)) {
        results = remote.results;
        backend = 'vercel-api';
      }
    } catch (apiError) {
      console.warn('Vercel API unavailable; using local fallback', apiError);
    }
    const prefix = backend === 'vercel-api' ? '🔌 **Backend:** Vercel API فعال است\n\n' : '💻 **Backend:** جستجوی لوکال مرورگر فعال است\n\n';
    botDiv.innerHTML = markdownToHtml(prefix + answer(q, results));
    updateSide(q, results);
    addChatMapCard(results, q);
    backgroundScrapeForTopResult(results);
  } catch(e) {
    botDiv.innerHTML = markdownToHtml(`⚠️ خطا در بارگذاری داده‌ها\n\n${e.message}\n\nلطفاً صفحه را Refresh کنید.`);
    updateSide(q, []);
  }
  chat.scrollTop = chat.scrollHeight;
}


function resultCard(r, i) {
  const website=safeUrl(r.website); const shares=shareLinks(recordShareText(r)); const hallMap=r.hall?googleHallSearch(r.hall,r.booth):GOOGLE_DIRECTIONS;
  return `<div class="result-card"><h3>${i}. 🏢 ${escapeHtml(r.company)}</h3><div><span class="badge">📍 ${r.hall ? 'سالن '+escapeHtml(r.hall) : 'مکان ثبت نشده در Excel'}</span><span class="badge">🎯 غرفه ${escapeHtml(r.booth||'—')}</span><span class="badge">🧭 ${r.score ? r.score.toFixed(1) : '—'}</span></div><p><b>🛠️ فعالیت:</b> ${escapeHtml(r.activity||'—')}</p><p><b>🧩 دسته:</b> ${escapeHtml(r.category||'—')}</p><p><b>🌐 سایت:</b> ${website?`<a target="_blank" href="${website}">${escapeHtml(r.website)}</a>`:'—'}</p><div class="actions"><a class="btn small" target="_blank" href="${OFFICIAL_MAP}">🗺️ نقشه</a><a class="btn small gray" target="_blank" href="${GOOGLE_DIRECTIONS}">🚕 مسیر</a><a class="btn small cyan" target="_blank" href="${hallMap}">🔎 سالن</a><a class="btn small green" target="_blank" href="${shares.whatsapp}">WhatsApp</a><a class="btn small cyan" target="_blank" href="${shares.telegram}">Telegram</a></div></div>`;
}
function updatePins(results, target=pins) { if (!target) return; target.innerHTML=''; const seen=new Set(); for (const r of results.filter(r=>r.hall||r.booth)) { const hc=hallCoord(r.hall||r.booth); if(!hc) continue; const [id,[left,top]]=hc; if(seen.has(id)) continue; seen.add(id); const pin=document.createElement('div'); pin.className='hall-pin'; pin.style.left=left+'%'; pin.style.top=top+'%'; pin.textContent=id; pin.title=`سالن ${id}`; target.appendChild(pin); } }
function updateSide(q, results) { sideResults.innerHTML = results.length ? results.slice(0,5).map(resultCard).join('') : '<div class="empty">نتیجه‌ای پیدا نشد.</div>'; updatePins(results, pins); updatePins(results, $('#transportPins')); }

function getRagHistory(){ try { return JSON.parse(localStorage.getItem(STORAGE_RAG_HISTORY) || '[]'); } catch { return []; } }
function saveRagHistory(history){ localStorage.setItem(STORAGE_RAG_HISTORY, JSON.stringify(history.slice(-250))); }
function getRagUpdateCount(){ return Number(localStorage.getItem(STORAGE_RAG_UPDATE_COUNT) || '0'); }
function setRagUpdateCount(n){ localStorage.setItem(STORAGE_RAG_UPDATE_COUNT, String(n)); }
function recordRagEvent(type, detail, countDelta=0){
  const history=getRagHistory();
  const current=getRagUpdateCount()+countDelta;
  setRagUpdateCount(current);
  history.push({ts:new Date().toISOString(), type, detail, count: current, totalCompanies: companies.length});
  saveRagHistory(history);
  renderRagHistory();
  if(current >= RAG_RETRAIN_THRESHOLD) retrainLocalRag('auto-threshold-100');
}
function retrainLocalRag(reason='manual'){
  companies=preprocess(companies);
  try{ localStorage.setItem(STORAGE_CUSTOM_DATA, JSON.stringify(companies.map(({_norm,score,...r})=>r))); }catch(e){ console.warn('local save failed', e); }
  const history=getRagHistory();
  history.push({ts:new Date().toISOString(), type:'retrain', detail:reason, count:getRagUpdateCount(), totalCompanies:companies.length});
  saveRagHistory(history);
  setRagUpdateCount(0);
  dataSource='admin-localStorage';
  afterDataLoaded();
  const status=$('#ragUpdateStatus'); if(status) status.innerHTML='<div class="success">RAG دوباره بازسازی شد و شمارنده آپدیت صفر شد.</div>';
}
function mergeScrapedData(target, scraped){
  if(!target || !scraped || scraped.error) return false;
  const key=normalizeFa(target.company || '');
  const urlKey=normalizeFa(target.website || '');
  let idx=companies.findIndex(r=>normalizeFa(r.company)===key);
  if(idx<0 && urlKey) idx=companies.findIndex(r=>normalizeFa(r.website||'')===urlKey);
  if(idx<0) idx=companies.findIndex(r=>normalizeFa(r.company||'').includes(key) || key.includes(normalizeFa(r.company||'')));
  if(idx<0) return false;
  const r=companies[idx];
  const fields={...(r.fields||{})};
  fields['Scraped Title']=scraped.title||'';
  fields['Scraped Description']=scraped.description||'';
  fields['Scraped Emails']=(scraped.emails||[]).join(', ');
  fields['Scraped Phones']=(scraped.phones||[]).join(', ');
  fields['Scraped Headings']=(scraped.headings||[]).join(' | ');
  fields['Scraped URL']=scraped.finalUrl||scraped.url||'';
  fields['Scraped Updated At']=scraped.scrapedAt||new Date().toISOString();
  fields['Scraped Text']=(scraped.textSnippet||'').slice(0,1800);
  companies[idx]=standardizeRecord({...r, fields, text:`${r.text||''}\n\nScraped Web Data:\n${scraped.title||''}\n${scraped.description||''}\n${(scraped.headings||[]).join(' | ')}\n${scraped.textSnippet||''}`}, idx);
  try{ localStorage.setItem(STORAGE_CUSTOM_DATA, JSON.stringify(companies.map(({_norm,score,...x})=>x))); }catch(e){ console.warn('save scraped data failed', e); }
  recordRagEvent('scrape-update', `${companies[idx].company} از ${scraped.finalUrl||scraped.url}`, 1);
  return true;
}
async function scrapeViaVercel({company='', url=''}){
  if(!REMOTE_API_BASE) throw new Error('REMOTE_API_BASE تنظیم نشده است');
  const res=await fetch(`${REMOTE_API_BASE}/api/scrape`, {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify({company, url})});
  const data=await res.json();
  if(!res.ok || !data.ok) throw new Error(data.error || `Scrape HTTP ${res.status}`);
  return data;
}
async function backgroundScrapeForTopResult(results){
  const top=(results||[]).find(r=>r && r.website);
  if(!top) return;
  try{
    const data=await scrapeViaVercel({company:top.company, url:top.website});
    mergeScrapedData(top, data.scraped);
  }catch(e){
    const history=getRagHistory();
    history.push({ts:new Date().toISOString(), type:'scrape-failed', detail:`${top.company}: ${e.message}`, count:getRagUpdateCount(), totalCompanies:companies.length});
    saveRagHistory(history);
    renderRagHistory();
  }
}
function renderRagHistory(){
  const box=$('#ragHistoryChart'); if(!box) return;
  const history=getRagHistory(); const count=getRagUpdateCount();
  if(!history.length){ box.innerHTML=`<div class="empty">هنوز تاریخچه‌ای ثبت نشده. شمارنده فعلی: ${count}/${RAG_RETRAIN_THRESHOLD}</div>`; return; }
  const last=history.slice(-30);
  const max=Math.max(1,...last.map(e=>Number(e.count||0)));
  const bars=last.map(e=>`<div class="chart-bar" style="height:${Math.max(6,Number(e.count||0)/max*140)}px"><span>${e.type}</span></div>`).join('');
  const rows=last.slice().reverse().map(e=>`<div class="event-row"><span>${new Date(e.ts).toLocaleString('fa-IR')}</span><b>${escapeHtml(e.type)}</b><span>${escapeHtml(e.count||0)}/${RAG_RETRAIN_THRESHOLD}</span><small>${escapeHtml(e.detail||'')}</small></div>`).join('');
  box.innerHTML=`<h3>📈 تاریخچه آپدیت RAG</h3><p class="muted">آپدیت‌ها تا retrain بعدی: ${count}/${RAG_RETRAIN_THRESHOLD}</p><div class="chart-bars">${bars}</div><div class="chart-legend"><span>scrape-update = داده جدید از وب</span><span>retrain = بازسازی RAG</span><span>scrape-failed = خطای اسکرپ</span></div><div class="event-list">${rows}</div>`;
}
async function loadWandbHistory(){
  const box=$('#wandbHistoryBox'); if(!box) return;
  box.innerHTML='<div class="notice">در حال خواندن W&B از Vercel API...</div>';
  try{
    const res=await fetch(`${REMOTE_API_BASE}/api/wandb/history?ts=${Date.now()}`, {cache:'no-store'});
    const data=await res.json();
    if(!data.configured){ box.innerHTML='<div class="warning">W&B روی Vercel تنظیم نشده است. WANDB_API_KEY باید فقط در Vercel Env باشد، نه داخل فرانت.</div>'; return; }
    if(!data.ok){ box.innerHTML=`<div class="warning">خطای W&B: ${escapeHtml(JSON.stringify(data.errors||data.error||data).slice(0,500))}</div>`; return; }
    const runs=data.runs||[];
    if(!runs.length){ box.innerHTML='<div class="empty">W&B متصل است ولی run/history برای این پروژه پیدا نشد.</div>'; return; }
    const rows=runs.map((r,i)=>`<div class="event-row"><span>${new Date(r.createdAt).toLocaleString('fa-IR')}</span><b>${escapeHtml(r.displayName||r.name||r.id)}</b><span>#${i+1}</span><small>${escapeHtml(JSON.stringify(r.summaryMetrics||{}).slice(0,180))}</small></div>`).join('');
    box.innerHTML=`<h3>📊 W&B Training History</h3><div class="event-list">${rows}</div>`;
  }catch(e){ box.innerHTML=`<div class="warning">خطا در خواندن W&B: ${escapeHtml(e.message)}</div>`; }
}

function hallZone(hall) {
  const h = normalizeHall(hall);
  if (!h) return 'نامشخص';
  if (/^(31|35|37|38)/.test(h)) return 'مرکزی / غربی نزدیک پارکینگ غربی';
  if (/^(18|19|20|21|22|40|41|44)/.test(h)) return 'غربی / شمال‌غربی';
  if (/^(8|9|10|11|12|14|15|25|26|27|59)/.test(h)) return 'شرقی / محوطه دایره‌ای';
  return 'روی نقشه سالن بررسی شود';
}
function gateSuggestion(hall) {
  const z = hallZone(hall);
  if (z.includes('غربی')) return 'درب غربی یا درب جنوب‌غربی/پارکینگ';
  if (z.includes('شرقی')) return 'درب شمالی یا درب جنوبی، بسته به مسیر شما';
  return 'نزدیک‌ترین درب را روی نقشه رسمی بررسی کنید';
}
function info15Html(r) {
  const shares = shareLinks(recordShareText(r));
  const website = safeUrl(r.website);
  const items = [
    ['🏢 نام شرکت', r.company || '—'],
    ['🌐 وب‌سایت', website ? `<a target="_blank" href="${website}">${escapeHtml(r.website)}</a>` : '—'],
    ['🛠️ زمینه فعالیت', r.activity || '—'],
    ['🧩 زمینه کاری', r.category || '—'],
    ['📍 سالن', r.hall || '—'],
    ['🎯 غرفه', r.booth || '—'],
    ['🚪 درب پیشنهادی', gateSuggestion(r.hall)],
    ['🗺️ محدوده نقشه', hallZone(r.hall)],
    ['🚕 مسیر نمایشگاه', `<a target="_blank" href="${GOOGLE_DIRECTIONS}">Google Directions</a>`],
    ['🔎 جستجوی سالن', `<a target="_blank" href="${r.hall ? googleHallSearch(r.hall,r.booth) : GOOGLE_DIRECTIONS}">باز کردن</a>`],
    ['📌 نقشه رسمی', `<a target="_blank" href="${OFFICIAL_MAP}">iranfair.com/map</a>`],
    ['📄 شیت Excel', r.sheet || '—'],
    ['#️⃣ ردیف Excel', r.row || '—'],
    ['📤 واتساپ', `<a target="_blank" href="${shares.whatsapp}">ارسال</a>`],
    ['📨 تلگرام', `<a target="_blank" href="${shares.telegram}">ارسال</a>`],
  ];
  return `<div class="info15">${items.map(([k,v])=>`<div><b>${k}</b><br>${typeof v === 'string' && v.includes('<a ') ? v : escapeHtml(v)}</div>`).join('')}</div>`;
}
function addChatMapCard(results, q) {
  const show = results.length || isMapQuestion(q);
  if (!show) return;
  const div = document.createElement('div');
  div.className = 'msg bot chat-map-card';
  const top = results.slice(0,3).map((r,i)=>`<div class="mini-info"><b>${i+1}. ${escapeHtml(r.company)}</b><br>📍 ${escapeHtml(r.hall||'—')} / ${escapeHtml(r.booth||'—')}<br>${escapeHtml(hallZone(r.hall))}</div>`).join('') || '<div class="mini-info">برای سوال نقشه، تصویر سالن‌ها و درب‌ها اینجاست.</div>';
  div.innerHTML = `<h3>🗺️ نقشه داخل چت</h3><div class="mini-info-grid">${top}</div><div class="map-wrap"><img src="assets/tehran_exhibition_hall_map.jpg" class="map-img" alt="نقشه سالن‌ها"><div class="chatPins"></div></div><p class="muted">پین قرمز جای تقریبی سالن شرکت‌های پیدا شده را نشان می‌دهد.</p>`;
  chat.appendChild(div);
  updatePins(results, div.querySelector('.chatPins'));
  chat.scrollTop = chat.scrollHeight;
}

function fullFieldsHtml(r) { const fields=recordFields(r); return `<details><summary>نمایش همه فیلدهای Excel</summary><table class="field-table"><tbody>${Object.entries(fields).map(([k,v])=>`<tr><th>${escapeHtml(k)}</th><td>${escapeHtml(v)}</td></tr>`).join('')}</tbody></table></details>`; }
function companyCard(r, i) {
  const encodedName = encodeURIComponent(r.company || '');
  return `<div class="company-card"><h3>${i}. ${escapeHtml(r.company)}</h3>
    <div class="company-meta">
      <span class="badge">سالن ${escapeHtml(r.hall||'—')}</span>
      <span class="badge">غرفه ${escapeHtml(r.booth||'—')}</span>
      <span class="badge">${escapeHtml(r.category||'—')}</span>
      <span class="badge">${escapeHtml(hallZone(r.hall))}</span>
    </div>
    <p>${escapeHtml(r.activity||'—')}</p>
    <div class="actions">
      <button class="btn small" onclick="ask(decodeURIComponent('${encodedName}'))">پرسش در چت</button>
      ${safeUrl(r.website)?`<a class="btn small cyan" target="_blank" href="${safeUrl(r.website)}">وب‌سایت</a>`:''}
      <a class="btn small gray" target="_blank" href="${r.hall?googleHallSearch(r.hall,r.booth):GOOGLE_DIRECTIONS}">نقشه</a>
    </div>
    <details><summary>۱۵ اطلاعات کاربردی شرکت</summary>${info15Html(r)}</details>
    ${fullFieldsHtml(r)}
  </div>`;
}

function renderCompanies() { const box=$('#companyList'); if(!box || !companies.length) return; const q=$('#companySearch')?.value||''; const hall=$('#hallFilter')?.value||''; let list=q?search(q,200):companies.slice(0,200); if(hall) list=list.filter(r=>normalizeHall(r.hall)===normalizeHall(hall)); $('#companyStats').innerHTML=`<div class="stat-box"><b>${companies.length.toLocaleString('fa-IR')}</b><br/>کل شرکت‌ها</div><div class="stat-box"><b>${list.length.toLocaleString('fa-IR')}</b><br/>نتایج نمایش داده‌شده</div><div class="stat-box"><b>${allFieldNames().length.toLocaleString('fa-IR')}</b><br/>فیلدهای Excel</div>`; box.innerHTML=list.slice(0,100).map(companyCard).join('') || '<div class="empty">نتیجه‌ای نیست.</div>'; }
function populateHallFilter() { const sel=$('#hallFilter'); if(!sel) return; const cur=sel.value; const halls=[...new Set(companies.map(r=>normalizeHall(r.hall)).filter(Boolean))].sort((a,b)=>a.localeCompare(b)); sel.innerHTML='<option value="">همه سالن‌ها</option>'+halls.map(h=>`<option value="${h}">${h}</option>`).join(''); sel.value=cur; }
function renderStats() { const halls=new Set(companies.map(r=>normalizeHall(r.hall)).filter(Boolean)); const websites=companies.filter(r=>safeUrl(r.website)).length; const stats=`<div class="stat-box"><b>${companies.length.toLocaleString('fa-IR')}</b><br/>شرکت</div><div class="stat-box"><b>${halls.size.toLocaleString('fa-IR')}</b><br/>سالن</div><div class="stat-box"><b>${websites.toLocaleString('fa-IR')}</b><br/>وب‌سایت</div>`; if($('#adminStatsDash')) $('#adminStatsDash').innerHTML=stats; }
function renderHomeStats(){
  const box=$('#homeStats'); if(!box) return;
  const halls=new Set(companies.map(r=>normalizeHall(r.hall)).filter(Boolean));
  const websites=companies.filter(r=>safeUrl(r.website)).length;
  const fields=allFieldNames().length;
  box.innerHTML=`<div class="stat-box"><b>${companies.length.toLocaleString('fa-IR')}</b><br/>شرکت در دیتاست</div><div class="stat-box"><b>${halls.size.toLocaleString('fa-IR')}</b><br/>سالن شناسایی‌شده</div><div class="stat-box"><b>${websites.toLocaleString('fa-IR')}</b><br/>لینک وب‌سایت</div><div class="stat-box"><b>${fields.toLocaleString('fa-IR')}</b><br/>فیلد Excel</div>`;
}
function renderMapGallery() { const html=`<h2>🗺️ نقشه‌های نمایشگاه</h2><h3>🏛️ نقشه سالن‌ها</h3><img src="assets/tehran_exhibition_hall_map.jpg" class="map-img"><h3>🛰️ نقشه ماهواره‌ای دسترسی</h3><img src="assets/tehran_exhibition_satellite_access.jpg" class="map-img"><p><a class="btn" target="_blank" href="${OFFICIAL_MAP}">باز کردن نقشه رسمی iranfair.com</a></p>`; const g=$('.map-gallery'); if(g) g.innerHTML=html; }
function renderDetails() { const html=`<h2>📌 جزئیات کاربردی</h2><div class="detail-grid"><div class="detail-box"><b>🚪 درب‌ها</b><br/>شمالی، جنوبی، غربی و جنوب‌غربی/ورودی پارکینگ.</div><div class="detail-box"><b>🅿️ پارکینگ</b><br/>پارکینگ غربی و ورودی جنوب‌غربی.</div><div class="detail-box"><b>🏛️ سالن‌های مرکزی</b><br/>35، 37، 38، 38A، 31A، 31B</div><div class="detail-box"><b>🏢 شرق/دایره‌ای</b><br/>8-9، 10-11، 12-15، 14-15، 25-26، 27، 59</div></div><p class="warning">⚠️ پین‌ها تقریبی هستند؛ داده Excel مختصات دقیق غرفه ندارد.</p>`; const d=$('.details-content'); if(d) d.innerHTML=html; }

function seedUsers() { let users=[]; try{ users=JSON.parse(localStorage.getItem(STORAGE_USERS)||'[]'); }catch{} const demos=[{username:'visitor',password:'visitor123',role:'visitor'},{username:'company',password:'company123',role:'company'},{username:'admin',password:'admin',role:'admin'}]; let changed=false; for(const d of demos){ if(!users.some(u=>u.username===d.username)){ users.push(d); changed=true; } } if(changed) localStorage.setItem(STORAGE_USERS, JSON.stringify(users)); }
function loadCurrentUser() { try{ currentUser=JSON.parse(localStorage.getItem(STORAGE_USER)||'null'); }catch{ currentUser=null; } updateAuthUI(); }
function updateAuthUI() { $('#authBadge').textContent=currentUser?`${roleLabel(currentUser.role)}: ${currentUser.username}`:'مهمان'; $('#logoutBtn').classList.toggle('hidden',!currentUser); $('#loginBtn').classList.toggle('hidden',!!currentUser); $('#registerBtn').classList.toggle('hidden',!!currentUser); updateAdminPanel(); renderDashboard(); updateCompanyDashboardHint(); bindDemoButtons(); }
function roleLabel(r){ return ({admin:'ادمین',company:'شرکت',visitor:'بازدیدکننده'}[r]||r); }
function updateCompanyDashboardHint(){
  const box = $('#companyDashboardHint'); if(!box) return;
  if(currentUser && currentUser.role==='company') box.innerHTML='<div class="success">داشبورد شرکت فعال است. نام شرکت را جستجو کنید تا پروفایل، ۱۵ اطلاعات کاربردی، همه فیلدهای Excel، نقشه و لینک اشتراک نمایش داده شود.</div>';
  else if(currentUser && currentUser.role==='admin') box.innerHTML='<div class="notice">شما ادمین هستید؛ می‌توانید برای بررسی شرکت‌ها از این پنل هم استفاده کنید.</div>';
  else box.innerHTML='<div class="warning">برای تجربه پنل شرکت، روی «ورود سریع شرکت دمو» بزنید یا با نقش شرکت ثبت‌نام کنید.</div>';
}
function showAuth(mode){ authMode=mode; $('#authPanel').classList.remove('hidden'); $('#authTitle').textContent=mode==='login'?'ورود':'ثبت‌نام'; $('#authRoleWrap').classList.toggle('hidden', mode==='login'); $('#authMessage').textContent=''; }
function submitAuth(){ const username=clean($('#authUsername').value); const password=clean($('#authPassword').value); const role=$('#authRole').value; let users=JSON.parse(localStorage.getItem(STORAGE_USERS)||'[]'); if(!username||!password){$('#authMessage').textContent='نام کاربری و رمز لازم است.';return;} if(authMode==='login'){ const u=users.find(x=>x.username===username && x.password===password); if(!u){$('#authMessage').textContent='کاربر یا رمز اشتباه است.';return;} currentUser={username:u.username, role:u.role}; localStorage.setItem(STORAGE_USER, JSON.stringify(currentUser)); $('#authPanel').classList.add('hidden'); updateAuthUI(); } else { if(users.some(x=>x.username===username)){ $('#authMessage').textContent='این نام کاربری وجود دارد.'; return; } users.push({username,password,role}); localStorage.setItem(STORAGE_USERS, JSON.stringify(users)); currentUser={username,role}; localStorage.setItem(STORAGE_USER, JSON.stringify(currentUser)); $('#authPanel').classList.add('hidden'); updateAuthUI(); } }
function logout(){ currentUser=null; localStorage.removeItem(STORAGE_USER); updateAuthUI(); }
function updateAdminPanel(){ const ok=currentUser && currentUser.role==='admin'; $('#adminGate')?.classList.toggle('hidden', ok); $('#adminContent')?.classList.toggle('hidden', !ok); if(ok){ renderStats(); const fields=allFieldNames(); $('#fieldPreview').innerHTML=`<div class="admin-table-wrap"><table class="field-table"><thead><tr><th>فیلدهای شناسایی‌شده از Excel</th></tr></thead><tbody>${fields.map(f=>`<tr><td>${escapeHtml(f)}</td></tr>`).join('')}</tbody></table></div>`; } }

function renderDashboard(){
  const cards=$('#dashboardCards'); const active=$('#activeDashboard'); if(!cards||!active) return;
  const roles=[
    {role:'visitor',title:'👤 بازدیدکننده',user:'visitor',pass:'visitor123',items:['چت RAG و جستجوی شرکت','دیدن نقشه و پین سالن','اشتراک واتساپ/تلگرام','مسیر حمل‌ونقل']},
    {role:'company',title:'🏢 شرکت',user:'company',pass:'company123',items:['یافتن پروفایل شرکت','نمایش ۱۵ اطلاعات کاربردی','لینک وب‌سایت و نقشه','اشتراک پروفایل شرکت']},
    {role:'admin',title:'🛠️ ادمین',user:'admin',pass:'admin',items:['آپلود Excel جدید','بازسازی/بازآموزی RAG محلی','مشاهده همه فیلدهای Excel','خروجی JSON و آمار']},
  ];
  cards.innerHTML=roles.map(r=>`<div class="dashboard-card ${currentUser&&currentUser.role!==r.role?'role-locked':''}"><h3>${r.title}</h3><p class="muted">Demo: <code>${r.user}</code> / <code>••••</code></p><ul>${r.items.map(x=>`<li>${x}</li>`).join('')}</ul><div class="quick-login-row"><button class="btn small demo-login" data-user="${r.user}" data-pass="${r.pass}">ورود سریع</button><button class="btn small gray" onclick="showAuth('register')">ثبت‌نام</button></div></div>`).join('');
  if(!currentUser){ active.innerHTML='<div class="warning">برای دیدن داشبورد نقش‌ها، ورود سریع یکی از نقش‌های دمو را بزنید یا ثبت‌نام کنید.</div>'; bindDemoButtons(); return; }
  if(currentUser.role==='admin') active.innerHTML='<div class="success"><b>داشبورد ادمین فعال است.</b> از منوی «ادمین / بازآموزی RAG» برای آپلود Excel و دیدن فیلدها استفاده کنید.</div>';
  else if(currentUser.role==='company') active.innerHTML='<div class="success"><b>داشبورد شرکت فعال است.</b> از «پنل شرکت» نام شرکت را پیدا کنید و اطلاعات کامل/نقشه/اشتراک را ببینید.</div>';
  else active.innerHTML='<div class="success"><b>داشبورد بازدیدکننده فعال است.</b> از چت RAG یا بخش حمل‌ونقل برای پیدا کردن شرکت و مسیر استفاده کنید.</div>';
  bindDemoButtons();
}
function bindDemoButtons(){ $$('.demo-login').forEach(btn=>{ btn.onclick=()=>quickLogin(btn.dataset.user, btn.dataset.pass); }); }
function quickLogin(username,password){ const users=JSON.parse(localStorage.getItem(STORAGE_USERS)||'[]'); const u=users.find(x=>x.username===username&&x.password===password); if(!u) return; currentUser={username:u.username,role:u.role}; localStorage.setItem(STORAGE_USER,JSON.stringify(currentUser)); $('#authPanel').classList.add('hidden'); updateAuthUI(); showView('dashboardView'); }

function bindNavShortcuts(){
  $$('.nav-shortcut').forEach(btn=>{ btn.onclick=()=>showView(btn.dataset.view); });
}
// ===========================================================================
// 🛒 Marketplace Logic (DigiExpo Inspired)
// ===========================================================================
const MARKET_PRODUCTS = [
  { id: '1', icon: '🤖', title: 'پنل حرفه‌ای هوش مصنوعی — لید و تحلیل', vendor: 'AIX Labs', rating: 4.9, oldPrice: '۱۴,۰۰۰,۰۰۰', price: '۱۰,۰۰۰,۰۰۰', discount: '۲۹٪', tag: 'هوش مصنوعی', isExpress: true, isAmazing: true },
  { id: '2', icon: '🗺️', title: 'تبلیغ ویژه در نقشه هوشمند AIX', vendor: 'AIX Labs', rating: 4.7, oldPrice: '۳۱,۰۰۰,۰۰۰', price: '۲۵,۰۰۰,۰۰۰', discount: '۱۹٪', tag: 'بازاریابی', isAmazing: true },
  { id: '3', icon: '🏛️', title: 'غرفه ۱۲ متری پیش‌ساخته، فول دکور', vendor: 'Pars Booth', rating: 4.7, oldPrice: '۱۸۹,۰۰۰,۰۰۰', price: '۱۴۵,۰۰۰,۰۰۰', discount: '۲۳٪', tag: 'غرفه‌سازی', isExpress: true, isAmazing: true },
  { id: '4', icon: '☕', title: 'کافه بار اختصاصی غرفه با باریستا', vendor: 'Event Café', rating: 4.7, oldPrice: '۳۸,۰۰۰,۰۰۰', price: '۳۲,۰۰۰,۰۰۰', discount: '۱۶٪', tag: 'پذیرایی', isAmazing: true },
  { id: '5', icon: '📺', title: 'اجاره ویدیو وال ۳×۲ (P2.5)', vendor: 'Vision Media', rating: 4.8, oldPrice: '۸۲,۰۰۰,۰۰۰', price: '۶۸,۰۰۰,۰۰۰', discount: '۱۷٪', tag: 'تجهیزات', isAmazing: true },
  { id: '6', icon: '📱', title: 'اجاره تبلت + استند جمع‌آوری لید', vendor: 'AIX TechRent', rating: 4.3, oldPrice: '۳,۸۰۰,۰۰۰', price: '۳,۰۰۰,۰۰۰', discount: '۲۱٪', tag: 'تجهیزات', isExpress: true, isAmazing: true },
  { id: '7', icon: '🎟️', title: 'کارت ورود ۴ روزه بازدیدکننده', vendor: 'Tehran Expo HQ', rating: 4.6, oldPrice: '۵۰۰,۰۰۰', price: '۳۵۰,۰۰۰', discount: '۳۰٪', tag: 'بلیت', isExpress: true, isAmazing: true },
  { id: '8', icon: '🧱', title: 'کف‌سازی و موکت آنتی‌استاتیک', vendor: 'Tehran Stand', rating: 4.4, price: '۱,۸۵۰,۰۰۰', tag: 'غرفه‌سازی', isExpress: true },
  { id: '9', icon: '🙋‍♀️', title: 'نیروی میزبانی و کانتر غرفه', vendor: 'Event Staff', rating: 4.5, price: '۴,۲۰۰,۰۰۰', tag: 'نیروی انسانی', isExpress: true },
  { id: '10', icon: '📚', title: '۱۰۰۰ عدد کاتالوگ گلاسه ۱۶ صفحه', vendor: 'Aryan Print', rating: 4.4, oldPrice: '۱۰,۴۰۰,۰۰۰', price: '۸,۷۰۰,۰۰۰', discount: '۱۶٪', tag: 'چاپ', isExpress: true },
];

const MARKET_CATS = [
  { icon: '🏗️', label: 'غرفه‌سازی' },
  { icon: '🖥️', label: 'تجهیزات' },
  { icon: '🤖', label: 'هوش مصنوعی' },
  { icon: '📣', label: 'بازاریابی' },
  { icon: '🖨️', label: 'چاپ' },
  { icon: '☕', label: 'پذیرایی' },
  { icon: '👥', label: 'نیروی انسانی' },
  { icon: '🎫', label: 'بلیت' },
];

function renderMarketplace() {
  const grid = $('#marketplaceGrid'), cats = $('#marketplaceCats'), offers = $('#amazingOfferBox'), stores = $('#topExhibitorStores');
  const homeCats = $('#homeMarketCats'), homeOffers = $('#amazingOfferBoxHome');
  
  if(cats) cats.innerHTML = `<button class="chip active">همه دسته‌ها</button>` + MARKET_CATS.map(c => `<button class="chip"><span>${c.icon}</span> ${c.label}</button>`).join('');
  if(homeCats) homeCats.innerHTML = MARKET_CATS.map(c => `<button class="category-card-home" onclick="showView('moduleMarketplaceView')"><div class="icon">${c.icon}</div><span class="label">${c.label}</span></button>`).join('');

  const amazingItems = MARKET_PRODUCTS.filter(p => p.isAmazing).slice(0, 5);
  const offerHtml = amazingItems.map(p => `
    <div class="mini-offer">
      <span>${p.icon}</span>
      <div class="info"><b>${p.title}</b><small>${p.vendor}</small></div>
      <div class="price"><del>${p.oldPrice}</del><b>${p.price}</b></div>
    </div>
  `).join('');

  if(offers) offers.innerHTML = offerHtml;
  if(homeOffers) homeOffers.innerHTML = MARKET_PRODUCTS.slice(0, 5).map(p => `
    <article class="market-card-compact">
      <div class="img-box"><span class="main-icon">${p.icon}</span></div>
      <div class="card-body">
        <h4>${p.title}</h4>
        <div class="price-row"><del>${p.oldPrice || ''}</del><b>${p.price}</b></div>
      </div>
    </article>
  `).join('');

  if(grid) grid.innerHTML = MARKET_PRODUCTS.map(p => `
    <article class="market-card">
      <div class="img-box">
        <span class="main-icon">${p.icon}</span>
        <div class="badges">
          ${p.isExpress ? '<span class="badge blue">⚡ Express</span>' : ''}
          ${p.isAmazing ? '<span class="badge red">🔥 Amazing</span>' : ''}
        </div>
      </div>
      <div class="card-body">
        <div class="meta"><span>${p.vendor}</span><span>★ ${p.rating}</span></div>
        <h3>${p.title}</h3>
        <div class="price-row">
          ${p.oldPrice ? `<div class="old"><del>${p.oldPrice}</del><span class="discount">${p.discount}</span></div>` : ''}
          <div class="current"><b>${p.price}</b> <small>تومان</small></div>
        </div>
        <button class="btn primary small full">افزودن به سبد</button>
      </div>
    </article>
  `).join('');

  if(stores) stores.innerHTML = ['AIX Labs','Pars Booth','Vision Media','Aryan Print','Event Café','Event Staff'].map((name, i) => `
    <div class="store-card">
      <span class="icon">${['🤖','🏗️','📺','🖨️','☕','👥'][i]}</span>
      <div class="info"><b>${name}</b><small>سالن ${['۲۷','۸-۹','۳۵','۱۸','۵','۲۲'][i]}</small></div>
      <div class="rating">★ ${[4.9, 4.7, 4.8, 4.4, 4.7, 4.5][i]}</div>
    </div>
  `).join('');
}

function showView(id){ $$('.nav-btn').forEach(b=>b.classList.toggle('active', b.dataset.view===id)); $$('.view').forEach(v=>v.classList.toggle('active', v.id===id)); if(id==='homeView') renderHomeStats(); if(id==='dashboardView') renderDashboard(); if(id==='companiesView') renderCompanies(); if(id==='adminView') updateAdminPanel(); if(id==='nextExhibitionView') renderNextView(); if(id==='moduleMarketplaceView') renderMarketplace(); if(id==='blogView'){ if($('#blogDirectionLink')) $('#blogDirectionLink').href=GOOGLE_DIRECTIONS; } }
function setupTransport(){
  $('#originDirections').href=GOOGLE_DIRECTIONS;
  $('#originInput').addEventListener('input', e=>{ const origin=clean(e.target.value); $('#originDirections').href=origin?`https://www.google.com/maps/dir/?api=1&origin=${encodeURIComponent(origin)}&destination=${encodeURIComponent('Tehran International Exhibition Centre')}`:GOOGLE_DIRECTIONS; });
  const run=async()=>{ await loadCompanies(); const q=$('#transportCompanySearch').value; const res=search(q,8); $('#transportCompanyResult').innerHTML=res.length?`<div class="position-banner">${res.length} نتیجه پیدا شد. پین سالن روی نقشه پایین فعال شد.</div>`+res.slice(0,5).map(companyCard).join(''):'<div class="empty">شرکت/سالن پیدا نشد.</div>'; updatePins(res,$('#transportPins')); };
  $('#transportCompanyBtn').addEventListener('click',run);
  $('#transportCompanySearch').addEventListener('keydown',e=>{ if(e.key==='Enter') run(); });
}
function setupCompanyPanel(){ $('#companyPanelBtn').addEventListener('click',async()=>{ await loadCompanies(); const q=$('#companyPanelSearch').value; const res=search(q,5); $('#companyPanelResult').innerHTML=res.length?res.map(companyCard).join(''):'<div class="empty">شرکتی پیدا نشد.</div>'; updatePins(res,$('#transportPins')); }); }
function parseWorkbookToRecords(workbook){ const out=[]; workbook.SheetNames.forEach(sheetName=>{ const ws=workbook.Sheets[sheetName]; const rows=XLSX.utils.sheet_to_json(ws,{header:1,defval:''}); if(!rows.length) return; const headers=rows[0].map((h,i)=>clean(h)||`ستون ${i+1}`); rows.slice(1).forEach((row,idx)=>{ const fields={}; headers.forEach((h,i)=>{ const v=clean(row[i]); if(v) fields[h]=v; }); if(!Object.keys(fields).length) return; out.push(standardizeRecord({fields,sheet:sheetName,row:idx+2},out.length)); }); }); return out; }
function setupAdmin(){
  $('#loadWandbBtnDash')?.addEventListener('click', loadWandbHistory);
  $('#renderRagHistoryBtnDash')?.addEventListener('click', renderRagHistory);
  $('#excelUpload').addEventListener('change', async e=>{
    const file=e.target.files[0]; if(!file) return;
    if(!window.XLSX){ $('#adminMessage').innerHTML='<div class="warning">کتابخانه XLSX هنوز لود نشده است. چند ثانیه بعد دوباره امتحان کنید.</div>'; return; }
    const buf=await file.arrayBuffer(); const wb=XLSX.read(buf,{type:'array'}); const parsed=parseWorkbookToRecords(wb);
    if(!parsed.length){ $('#adminMessage').innerHTML='<div class="warning">هیچ ردیفی در Excel پیدا نشد.</div>'; return; }
    companies=preprocess(parsed); dataSource='uploaded-excel-not-saved-yet'; afterDataLoaded();
    $('#adminMessage').innerHTML=`<div class="success">${companies.length.toLocaleString('fa-IR')} ردیف از Excel خوانده شد. برای ذخیره محلی، بازآموزی را بزنید.</div>`;
  });
  $('#retrainBtn').addEventListener('click',()=>{
    try{ companies=preprocess(companies); localStorage.setItem(STORAGE_CUSTOM_DATA, JSON.stringify(companies.map(({_norm,score,...r})=>r))); dataSource='admin-localStorage'; afterDataLoaded(); $('#adminMessage').innerHTML='<div class="success">ایندکس RAG بازسازی و داده در مرورگر ذخیره شد.</div>'; }
    catch(e){ $('#adminMessage').innerHTML=`<div class="warning">خطا در ذخیره: ${escapeHtml(e.message)}. شاید localStorage پر شده باشد.</div>`; }
  });
  $('#exportJsonBtn').addEventListener('click',()=>{ const blob=new Blob([JSON.stringify(companies.map(({_norm,score,...r})=>r),null,2)],{type:'application/json'}); const a=document.createElement('a'); a.href=URL.createObjectURL(blob); a.download='companies-rag-data.json'; a.click(); URL.revokeObjectURL(a.href); });
  $('#resetDataBtn').addEventListener('click',async()=>{ localStorage.removeItem(STORAGE_CUSTOM_DATA); companies=[]; dataReadyPromise=null; await loadCompanies(true); $('#adminMessage').innerHTML='<div class="success">داده اصلی دوباره بارگذاری شد.</div>'; });
  $('#demoAdminTourBtn')?.addEventListener('click',()=>{ $('#adminDemoBox').innerHTML='<div class="success"><b>راهنمای سریع ادمین:</b><ol><li>فایل Excel را آپلود کنید.</li><li>بازآموزی/بازسازی RAG را بزنید.</li><li>در بخش فهرست شرکت‌ها همه فیلدها را بررسی کنید.</li><li>برای انتشار دائمی، خروجی JSON را دانلود و در repo جایگزین کنید.</li></ol></div>'; });
  $('#demoSearchBtn')?.addEventListener('click',async()=>{ showView('searchView'); await ask('مواد شیمیایی تصفیه آب'); });
  $('#demoFieldsBtn')?.addEventListener('click',()=>{ updateAdminPanel(); $('#adminDemoBox').innerHTML='<div class="notice">فهرست فیلدهای Excel در بخش «پیش‌نمایش فیلدهای Excel» پایین همین صفحه نمایش داده شده است.</div>'; });
  $('#scrapeCompanyBtn')?.addEventListener('click', async()=>{
    const status=$('#ragUpdateStatus'); if(status) status.innerHTML='<div class="notice">در حال اسکرپ از Vercel API...</div>';
    try{
      await loadCompanies();
      const company=$('#scrapeCompanyInput')?.value||'';
      const url=$('#scrapeUrlInput')?.value||'';
      const data=await scrapeViaVercel({company, url});
      const target=data.company || search(company||url,1)[0] || {company:company||url, website:url};
      const ok=mergeScrapedData(target, data.scraped);
      if(status) status.innerHTML=ok?`<div class="success">اطلاعات وب برای ${escapeHtml(target.company||url)} اضافه شد.</div>`:'<div class="warning">اسکرپ انجام شد ولی شرکت متناظر برای merge پیدا نشد.</div>';
      renderCompanies(); updateAdminPanel();
    }catch(e){ if(status) status.innerHTML=`<div class="warning">خطای اسکرپ: ${escapeHtml(e.message)}</div>`; }
  });
  $('#renderRagHistoryBtn')?.addEventListener('click', renderRagHistory);
  $('#clearRagHistoryBtn')?.addEventListener('click', ()=>{ localStorage.removeItem(STORAGE_RAG_HISTORY); setRagUpdateCount(0); renderRagHistory(); });
  $('#saveManualInfoBtn')?.addEventListener('click', async()=>{
    await loadCompanies();
    const company=clean($('#manualCompany')?.value||'');
    if(!company){ $('#manualInfoStatus').innerHTML='<div class="warning">نام شرکت لازم است.</div>'; return; }
    const fields={
      'اسم شرکت': company,
      'وب سایت': clean($('#manualWebsite')?.value||''),
      'زمینه فعالیت': clean($('#manualActivity')?.value||''),
      'زمینه کاری': clean($('#manualCategory')?.value||''),
      'شماره سالن': clean($('#manualHall')?.value||''),
      'شماره غرفه': clean($('#manualBooth')?.value||''),
      'Manual Updated At': new Date().toISOString(),
    };
    const idx=companies.findIndex(r=>normalizeFa(r.company)===normalizeFa(company));
    const rec=standardizeRecord({fields, sheet:'manual-admin', row: idx>=0 ? companies[idx].row : companies.length+1}, idx>=0?idx:companies.length);
    if(idx>=0) companies[idx]={...companies[idx], ...rec, fields:{...(companies[idx].fields||{}), ...fields}}; else companies.unshift(rec);
    try{ localStorage.setItem(STORAGE_CUSTOM_DATA, JSON.stringify(companies.map(({_norm,score,...r})=>r))); }catch(e){ console.warn(e); }
    recordRagEvent('manual-update', company, 1);
    afterDataLoaded();
    $('#manualInfoStatus').innerHTML='<div class="success">اطلاعات دستی ذخیره و RAG محلی آپدیت شد.</div>';
  });
  $('#loadWandbBtn')?.addEventListener('click', loadWandbHistory);
  renderRagHistory();
}


async function runLabTest(name){
  const box=$('#labResults'); if(!box) return;
  box.classList.remove('empty');
  const titleMap={health:'API Health', prismatech:'پریسماتک', water:'مواد شیمیایی تصفیه آب', tools:'ابزار دقیق', hall31b:'سالن 31B', scrape:'Scraper'};
  const block=document.createElement('div'); block.className='test-block'; block.innerHTML=`<h3>⏳ ${titleMap[name]||name}</h3><p>در حال تست...</p>`; box.prepend(block);
  try{
    let html='';
    if(name==='health'){
      const d=await (await fetch(`${REMOTE_API_BASE}/api/health?ts=${Date.now()}`)).json();
      html=`<h3>✅ API Health</h3><p>companies: ${d.stats?.companies} | halls: ${d.stats?.halls} | websites: ${d.stats?.websites} | fields: ${d.stats?.fields}</p>`;
    } else if(name==='scrape'){
      const d=await (await fetch(`${REMOTE_API_BASE}/api/scrape?url=${encodeURIComponent('https://prismatech.ir/')}&ts=${Date.now()}`)).json();
      if(!d.ok) throw new Error(d.error||'scrape failed');
      html=`<h3>✅ Scraper</h3><p><b>title:</b> ${escapeHtml(d.scraped?.title||'')}</p><p><b>emails:</b> ${escapeHtml((d.scraped?.emails||[]).join(', '))}</p><p><b>phones:</b> ${escapeHtml((d.scraped?.phones||[]).slice(0,3).join(', '))}</p>`;
    } else {
      const queries={prismatech:'وب‌سایت شرکت پریسماتک چیست؟', water:'مواد شیمیایی تصفیه آب', tools:'شرکت‌های مرتبط با ابزار دقیق کدامند؟', hall31b:'سالن 31B'};
      const q=queries[name]||name;
      const d=await (await fetch(`${REMOTE_API_BASE}/api/search?q=${encodeURIComponent(q)}&limit=5&ts=${Date.now()}`)).json();
      if(!d.ok) throw new Error(d.error||'search failed');
      const rows=(d.results||[]).slice(0,5).map((r,i)=>`<tr><td>${i+1}</td><td>${escapeHtml(r.company||'')}</td><td>${escapeHtml(r.hall||'—')}</td><td>${escapeHtml(r.booth||'—')}</td><td>${Number(r.score||0).toFixed(1)}</td></tr>`).join('');
      html=`<h3>✅ ${escapeHtml(q)}</h3><table class="test-table"><thead><tr><th>#</th><th>شرکت</th><th>سالن</th><th>غرفه</th><th>score</th></tr></thead><tbody>${rows}</tbody></table>`;
    }
    block.className='test-block test-ok'; block.innerHTML=html;
  }catch(e){ block.className='test-block test-fail'; block.innerHTML=`<h3>❌ ${escapeHtml(titleMap[name]||name)}</h3><p>${escapeHtml(e.message)}</p>`; }
}
function setupLab(){
  $$('.lab-test-card').forEach(btn=>btn.addEventListener('click',()=>runLabTest(btn.dataset.test)));
  $('#runAllLabTests')?.addEventListener('click',async()=>{ $('#labResults').innerHTML=''; for(const t of ['health','prismatech','water','tools','hall31b','scrape']) await runLabTest(t); });
  $('#clearLabResults')?.addEventListener('click',()=>{ const box=$('#labResults'); if(box){ box.className='lab-results empty'; box.innerHTML='هنوز تستی اجرا نشده است.'; } });
}


// ===========================================================================
// 🔮 Next Exhibition Prediction (بر اساس داده دوره قبل + سایت نمایشگاه تهران)
// ===========================================================================
const PREDICT_SAMPLES = [
  'کدام شرکت‌ها در سالن 31B دوره بعد هستند؟',
  'پیش‌بینی شرکت پریسماتک',
  'چند شرکت برای دوره بعد پیش‌بینی می‌شود؟',
  'شرکت‌های ابزار دقیق در نمایشگاه بعدی',
  'بهترین شرکت‌های تجهیزات صنعت نفت',
  'نمایشگاه بعدی کجا برگزار می‌شود؟',
];
const PREDICT_STOP = new Set([...STOP_WORDS, 'نمایشگاه‌های','بعدی','بعد','سال','سال‌های','دوره','دوره‌ی','آینده','چند','چندتا','تعداد','آمار','خواهد','خواهند','بود','دارد','هست','هستند','پیش‌بینی','پیش‌بینی','بازگشت','برمی‌گردد','برمی‌گردد','برگردد','برگرده','آیا','برتر','بهترین','لیست','فهرست','همه','کل','پیش','بینی','می','شود','میشه','برمی','گردد','گرددد','گرده','گروه','دسته','زمینه','فعالیت','صنعت','کالا','کالایی','خدمات','تجهیزات','ابزار','دقیق','نفت','مواد','محصول','محصولات','گازی','پتروشیمی','فرآورده','فراورده','پالایش']);
let nextData = null;

async function loadNextData(force=false){
  if(nextData && !force) return nextData;
  const candidates=[
    new URL('data/next_exhibition.json', window.location.href).href,
    './data/next_exhibition.json','/data/next_exhibition.json',
    'https://huggingface.co/spaces/SoSa123456/Exhibition-connector-rag2-static/resolve/main/data/next_exhibition.json'
  ];
  for(const url of candidates){
    try{ const d=await fetchJsonWithTimeout(url); if(d && d.predictedCompanies && Array.isArray(d.predictedCompanies)){ nextData=d; return d; } }catch(e){}
  }
  nextData={predictedCompanies:[],categories:[],hallForecast:[],insights:[],stats:{},site:{},edition:'',methodNote:''};
  return nextData;
}
function nextImpTokens(q){ return normalizeFa(q).split(/\s+/).filter(t=>t.length>2 && !PREDICT_STOP.has(t)); }
function nextFindCompany(q){
  const n=normalizeFa(q); if(!n||!nextData) return undefined;
  const exact=nextData.predictedCompanies.find(r=>normalizeFa(r.company||'')===n); if(exact) return exact;
  const strong=nextImpTokens(q).filter(t=>t.length>=4); if(!strong.length) return undefined;
  let best=null,bestScore=0;
  for(const r of nextData.predictedCompanies){
    const cn=normalizeFa(r.company||''); let s=0,hits=0;
    for(const t of strong){ if(cn.includes(t)){ s+=t.length; hits++; } }
    if(hits>0 && hits>=Math.ceil(strong.length/2) && s>bestScore){ bestScore=s; best=r; }
  }
  return best;
}
function nextMatchCategory(q){
  const nq=normalizeFa(q); if(!nextData) return undefined;
  for(const c of nextData.categories||[]){
    const cn=normalizeFa(c.name||''); if(!cn) continue;
    if(cn.length>=6 && nq.includes(cn)) return c;
    if(nq.includes(cn)) return c;
    const gs=[]; const comp=cn.replace(/\s+/g,'');
    for(let i=0;i<comp.length-1;i++) gs.push(comp.slice(i,i+2));
    if(gs.length>=2){ let hits=0; for(const g of gs) if(nq.includes(g)) hits++; if(hits>=gs.length*0.6) return c; }
  }
  return undefined;
}
function nextCompaniesForHall(hall,limit=20){
  const h=normalizeFa(hall).replace(/سالن|هال|hall/g,'').replace(/[^0-9a-z\-]/g,'').toUpperCase();
  if(!h||!nextData) return [];
  return nextData.predictedCompanies.filter(r=>normalizeFa(r.predictedHall||'').replace(/[^0-9a-z\-]/g,'').toUpperCase()===h)
    .sort((a,b)=>(b.returnScore||0)-(a.returnScore||0)).slice(0,limit);
}
function nextFa(n){ return String(n||0).replace(/\d/g,d=>'۰۱۲۳۴۵۶۷۸۹'[+d]); }
function nextPct(r){ return Math.round((r.returnScore||0)*100); }
function nextAnswer(q,limit=10){
  const nq=normalizeFa(q); const out={intent:'general',companies:[],category:null,hall:null,answer:''};
  const S=[];
  const siteQ=['آدرس','ادرس','کجا','موقعیت','مترو','brt','پارکینگ','درب','نقشه','محل','زمان','تاریخ','کی','مسیر','کجاست'].some(w=>nq.includes(w));
  const hallQ=/سالن|هال|hall/.test(nq);
  const countQ=['چند','تعداد','چقدر','آمار','چندتا'].some(w=>nq.includes(w));
  if(siteQ && !hallQ && !countQ && !nextFindCompany(q)){
    out.intent='site'; const s=nextData.site||{};
    S.push(`📍 **${s.name||'محل دائمی نمایشگاه‌های بین‌المللی تهران'}**`);
    S.push(`آدرس: ${s.address||'تهران، بزرگراه شهید چمران، خیابان سئول'}`);
    S.push(`🚇 مترو: ${s.metro||'—'}`); S.push(`🚌 BRT: ${s.brt||'—'}`);
    if(s.gates&&s.gates.length) S.push(`🚪 درب‌ها: ${s.gates.join('، ')}`);
    if(s.parking&&s.parking.length) S.push(`🅿️ پارکینگ: ${s.parking.join('، ')}`);
    S.push(`🗺️ نقشه رسمی: ${s.mapUrl||'https://iranfair.com/map'}`); S.push(`🚕 مسیریابی: ${s.directionsUrl||''}`);
    out.answer=S.join('\n'); return out;
  }
  const m=nq.match(/(\d{1,2}[a-z]{0,2})/i); const qHall=m?m[1].toUpperCase():'';
  if(qHall && hallQ){
    const fc=(nextData.hallForecast||[]).find(h=>normalizeFa(h.hall).toUpperCase().includes(qHall)||qHall.includes(normalizeFa(h.hall).toUpperCase()));
    const hallName=fc?fc.hall:qHall; const list=nextCompaniesForHall(hallName,limit);
    out.hall=hallName; out.intent='hall';
    if(countQ){ S.push(`📊 پیش‌بینی: در **سالن ${hallName}** حدود **${fc?fc.predictedCompanies:list.length} شرکت** برای دوره بعد پیش‌بینی می‌شود.`); if(fc&&fc.topCategories&&fc.topCategories.length) S.push(`گروه‌های کالایی غالب: ${fc.topCategories.join('، ')}`); }
    else { S.push(`🏢 پیش‌بینی شرکت‌های **سالن ${hallName}** برای دوره بعد (بر اساس دوره قبل و وابستگی دسته→سالن):`);
      list.slice(0,Math.min(8,limit)).forEach((r,i)=>S.push(`${nextFa(i+1)}. ${r.company} — ${r.category||'—'} — اطمینان: ${r.returnLevel||'—'} (${nextPct(r)}٪)`)); out.companies=list; }
    S.push('⚠️ این پیش‌بینی آماری است؛ چیدمان رسمی سالن‌ها در دوره بعد ممکن است متفاوت باشد.');
    out.answer=S.join('\n'); return out;
  }
  if(countQ && !nextFindCompany(q)){
    const cat=nextMatchCategory(q);
    if(cat){
      out.intent='stats'; out.category=cat;
      const members=nextData.predictedCompanies.filter(p=>normalizeFa(p.category||'')===normalizeFa(cat.name||''));
      S.push(`📊 **آمار پیش‌بینی گروه «${cat.name}»** برای دوره بعد:`);
      S.push(`• شرکت‌های دوره قبل: ${nextFa(cat.currentCount??members.length)}`);
      S.push(`• روند پیش‌بینی‌شده: ${cat.growth||'—'}`);
      if(cat.topHalls&&cat.topHalls.length) S.push(`• سالن‌های غالب: ${cat.topHalls.join('، ')}`);
      S.push(`• بازگشت «بسیار محتمل» در این گروه: ${nextFa(members.filter(x=>(x.returnScore||0)>=0.85).length)} شرکت`);
      S.push(`\n🧩 شرکت‌های برتر این گروه (دوره بعد):`);
      (cat.topCompanies||[]).slice(0,Math.min(5,limit)).forEach((r,i)=>S.push(`${nextFa(i+1)}. ${r.company} — سالن پیش‌بینی: ${r.predictedHall||'—'} — ${r.returnLevel||'—'}`));
      out.companies=(cat.topCompanies||[]).slice(0,Math.min(8,limit));
      out.answer=S.join('\n'); return out;
    }
    out.intent='stats'; const st=nextData.stats||{};
    S.push(`📊 **آمار پیش‌بینی دوره بعد** (بر اساس ${nextData.basedOn&&nextData.basedOn.companies?nextData.basedOn.companies:st.totalCompanies||0} شرکت دوره قبل):`);
    if(st.totalCompanies) S.push(`• کل شرکت‌های پیش‌بینی‌شده: ${nextFa(st.totalCompanies)}`);
    if(st.highConfidence) S.push(`• بازگشت «بسیار محتمل» (پرونده کامل): ${nextFa(st.highConfidence)}`);
    if(st.mediumConfidence) S.push(`• بازگشت «محتمل/متوسط»: ${nextFa(st.mediumConfidence)}`);
    if(st.lowConfidence) S.push(`• اطلاعات ناقص (نیاز به تکمیل داده): ${nextFa(st.lowConfidence)}`);
    if(st.halls) S.push(`• سالن‌های درگیر: ${nextFa(st.halls)} · گروه‌های کالایی: ${nextFa(st.categories)}`);
    (nextData.insights||[]).slice(0,3).forEach(i=>S.push(`• ${i}`));
    out.answer=S.join('\n'); return out;
  }
  const cat=nextMatchCategory(q);
  if(cat){
    out.intent='category'; out.category=cat;
    S.push(`🧩 **پیش‌بینی گروه: ${cat.name}**`);
    S.push(`• شرکت‌های دوره قبل: ${nextFa(cat.currentCount??0)} · روند پیش‌بینی‌شده: ${cat.growth||'—'}`);
    if(cat.topHalls&&cat.topHalls.length) S.push(`• سالن‌های غالب: ${cat.topHalls.join('، ')}`);
    S.push(`🏢 شرکت‌های برتر پیش‌بینی‌شده برای بازگشت:`);
    (cat.topCompanies||[]).slice(0,Math.min(8,limit)).forEach((r,i)=>S.push(`${nextFa(i+1)}. ${r.company} — سالن پیش‌بینی: ${r.predictedHall||'—'} — ${r.returnLevel||'—'} (${nextPct(r)}٪)`));
    out.companies=(cat.topCompanies||[]).slice(0,Math.min(8,limit));
    out.answer=S.join('\n'); return out;
  }
  const co=nextFindCompany(q);
  if(co){
    out.intent='company'; out.companies=[co];
    S.push(`🔮 **پیش‌بینی بازگشت: ${co.company}**`);
    S.push(`• اطمینان بازگشت: ${co.returnLevel||'—'} (${nextPct(co)}٪)`);
    if(co.activity) S.push(`• زمینه فعالیت: ${co.activity}`);
    if(co.category) S.push(`• گروه کالایی: ${co.category}`);
    S.push(`• سالن دوره قبل: ${co.currentHall||'ثبت نشده'} / غرفه: ${co.currentBooth||'ثبت نشده'}`);
    if(co.predictedHall) S.push(`• 🏛️ سالن پیش‌بینی‌شده برای دوره بعد: **${co.predictedHall}**`);
    if(co.website) S.push(`• وب‌سایت: ${safeUrl(co.website)}`);
    if(co.evidence&&co.evidence.length) S.push(`• دلایل: ${co.evidence.join('؛ ')}`);
    S.push('⚠️ پیش‌بینی آماری بر اساس داده دوره قبل؛ برای ثبت رسمی با برگزارکننده هماهنگ کنید.');
    out.answer=S.join('\n'); return out;
  }
  out.intent='general';
  const top=nextData.predictedCompanies.slice(0,Math.min(8,limit));
  S.push(`🔮 **پیش‌بینی نمایشگاه بعدی** — بر اساس ${nextData.basedOn&&nextData.basedOn.companies?nextData.basedOn.companies:'—'} شرکت دوره قبل:`);
  top.forEach((r,i)=>S.push(`${nextFa(i+1)}. ${r.company} — ${r.category||'—'} — سالن پیش‌بینی: ${r.predictedHall||'—'} — ${r.returnLevel||'—'}`));
  S.push(`\n💡 نکات کلیدی:`); (nextData.insights||[]).slice(0,4).forEach(i=>S.push(`• ${i}`));
  out.companies=top; out.answer=S.join('\n'); return out;
}
function predictionCompanyCard(r,i){
  const website=safeUrl(r.website); const pct=nextPct(r);
  return `<article class="predict-company-card"><h3>${nextFa(i+1)}. 🔮 ${escapeHtml(r.company)}</h3><div class="company-meta"><span class="badge fuchsia">${escapeHtml(r.returnLevel||'—')} · ${pct}٪</span><span class="badge">${escapeHtml(r.category||'—')}</span></div><div class="predict-comparison"><span class="badge gray">دوره قبل (۱۴۰۳): سالن ${escapeHtml(r.currentHall||'ثبت نشده')}</span><span class="badge green">پیش‌بینی (۱۴۰۶): سالن ${escapeHtml(r.predictedHall||'—')}</span></div><p>${escapeHtml(r.activity||'—')}</p>${(r.evidence&&r.evidence.length)?`<ul class="evidence-list">${r.evidence.slice(0,3).map(e=>`<li>✓ ${escapeHtml(e)}</li>`).join('')}</ul>`:''}${website?`<a class="btn small cyan" target="_blank" href="${website}">🌐 وب‌سایت</a>`:''}<button class="btn small gray" onclick="askNextPrediction(decodeURIComponent('${encodeURIComponent('پیش‌بینی شرکت '+r.company)}'))">پرسش پیش‌بینی</button></article>`;
}
async function askNextPrediction(q){
  q=(q||'').trim(); if(!q) return;
  const box=$('#predictAnswer'); if(!box) return;
  box.className='predict-answer'; box.innerHTML='<div class="notice">🔮 در حال پیش‌بینی بر اساس دوره قبل...</div>';
  try{
    await loadNextData();
    let out=null;
    try{
      const res=await fetch(`${REMOTE_API_BASE}/api/next-exhibition?q=${encodeURIComponent(q)}&limit=10&ts=${Date.now()}`,{cache:'no-store',headers:{Accept:'application/json'}});
      const d=await res.json(); if(d&&d.ok) out=d;
    }catch(e){ console.warn('predict remote failed, using local', e); }
    const local=nextAnswer(q,10);
    if(!out){ out={answer:local.answer, companies:local.companies}; }
    const cards=(out.companies||[]).length?`<div class="predict-card-grid">${out.companies.slice(0,8).map((r,i)=>predictionCompanyCard(r,i)).join('')}</div>`:'';
    const srcTag='<div class="predict-tag">🔌 '+(out.intent?'Vercel API':'local')+' · intent='+escapeHtml(out.intent||local.intent)+'</div>';
    let extraSite='';
    if((out.intent==='site'||local.intent==='site') && nextData.site){
      const s = nextData.site;
      extraSite = `<div class="detail-grid" style="margin-top:15px">
        <div class="detail-box"><b>📍 مکان</b><br>${escapeHtml(s.name)}</div>
        <div class="detail-box"><b>🗓️ سال هدف</b><br>${escapeHtml(nextData.year)}</div>
        <div class="detail-box"><b>🚪 درب‌ها</b><br>${(s.gates||[]).join('، ')}</div>
        <div class="detail-box"><b>🚇 مترو</b><br>${escapeHtml(s.metro)}</div>
      </div>`;
    }
    box.innerHTML=`<h3>${srcTag}</h3><div class="answer-box">${markdownToHtml(out.answer||local.answer)}</div>${extraSite}${cards}`;
  }catch(e){ box.innerHTML=`<div class="warning">خطا در پیش‌بینی: ${escapeHtml(e.message)}</div>`; }
}
function growthClass(g){ return g==='بالا'?'badge green':(g==='متوسط'?'badge amber':'badge'); }
async function renderNextView(){
  const statsBox=$('#predictStats'), chipsBox=$('#predictChips'), hallsBox=$('#predictHalls'), catsBox=$('#predictCategories'), insBox=$('#predictInsights');
  if(!statsBox) return;
  try{ await loadNextData(); }catch(e){ return; }
  const st=nextData.stats||{};
  const edition=nextData.edition||'پیش‌بینی دوره بعد';
  const sLabel=$('#predictSub'); if(sLabel) sLabel.textContent=(nextData.basedOn&&nextData.basedOn.label?`مبنای تحلیل: ${nextData.basedOn.label} (${nextFa(nextData.basedOn.companies)} شرکت) — `:'')+(nextData.methodNote||'');
  statsBox.innerHTML=`<div class="stat-box"><b>${nextFa(st.totalCompanies)}</b><br/>کل پیش‌بینی</div><div class="stat-box"><b>${nextFa(st.highConfidence)}</b><br/>بازگشت بسیار محتمل</div><div class="stat-box"><b>${nextFa(st.lowConfidence)}</b><br/>نیاز به تکمیل داده</div><div class="stat-box"><b>${nextFa(st.halls)}</b><br/>سالن</div><div class="stat-box"><b>${nextFa(st.categories)}</b><br/>گروه کالایی</div><div class="stat-box"><b>${escapeHtml(edition)}</b><br/>نسخه پیش‌بینی</div>`;
  chipsBox.innerHTML=PREDICT_SAMPLES.map(s=>`<button class="chip" data-pq="${encodeURIComponent(s)}">${escapeHtml(s)}</button>`).join('');
  chipsBox.querySelectorAll('.chip').forEach(b=>b.addEventListener('click',()=>askNextPrediction(decodeURIComponent(b.dataset.pq))));
  hallsBox.innerHTML=(nextData.hallForecast||[]).slice(0,18).map(h=>`<button class="predict-card" data-pq="${encodeURIComponent('کدام شرکت‌ها در سالن '+h.hall+' دوره بعد هستند؟')}"><b>سالن ${escapeHtml(h.hall)}</b><span>${nextFa(h.predictedCompanies)} شرکت پیش‌بینی</span><small>${escapeHtml((h.topCategories||[]).slice(0,3).join(' · '))}</small></button>`).join('')||'<div class="empty">داده سالن ندارد.</div>';
  hallsBox.querySelectorAll('.predict-card').forEach(b=>b.addEventListener('click',()=>askNextPrediction(decodeURIComponent(b.dataset.pq))));
  catsBox.innerHTML=(nextData.categories||[]).slice(0,18).map(c=>`<button class="predict-card" data-pq="${encodeURIComponent('شرکت‌های '+c.name+' در نمایشگاه بعدی')}"><b>${escapeHtml(c.name)}</b><span class="${growthClass(c.growth)}">${escapeHtml(c.growth||'—')}</span><small>${nextFa(c.currentCount)} شرکت دوره قبل · سالن‌ها: ${escapeHtml((c.topHalls||[]).slice(0,4).join('، '))}</small></button>`).join('')||'<div class="empty">داده گروه ندارد.</div>';
  catsBox.querySelectorAll('.predict-card').forEach(b=>b.addEventListener('click',()=>askNextPrediction(decodeURIComponent(b.dataset.pq))));
  insBox.innerHTML=(nextData.insights||[]).map(i=>`<div class="detail-box">${escapeHtml(i)}</div>`).join('')||'';
}
function setupNextPrediction(){
  $('#predictForm')?.addEventListener('submit',e=>{ e.preventDefault(); askNextPrediction($('#predictQuestion').value); });
  $('#predictQuestion')?.addEventListener('keydown',e=>{ if(e.key==='Enter'){ e.preventDefault(); askNextPrediction($('#predictQuestion').value); } });
}

async function init() {
  seedUsers(); loadCurrentUser(); setupTransport(); setupCompanyPanel(); setupAdmin(); setupLab(); setupNextPrediction(); renderMapGallery(); renderDetails();
  $$('.nav-btn').forEach(btn=>btn.addEventListener('click',()=>showView(btn.dataset.view))); bindNavShortcuts();
  $$('.tab').forEach(btn=>btn.addEventListener('click',()=>{ $$('.tab').forEach(b=>b.classList.remove('active')); btn.classList.add('active'); $$('.tab-content').forEach(c=>c.classList.remove('active')); $('#' + btn.dataset.tab + 'Tab').classList.add('active'); }));
  $('#loginBtn').addEventListener('click',()=>showAuth('login')); $('#registerBtn').addEventListener('click',()=>showAuth('register')); $('#logoutBtn').addEventListener('click',logout); $('#authCancel').addEventListener('click',()=>$('#authPanel').classList.add('hidden')); $('#authSubmit').addEventListener('click',submitAuth); bindDemoButtons();
  $('#askForm').addEventListener('submit', e=>{ e.preventDefault(); const q=$('#question').value; $('#question').value=''; ask(q); }); $('#clearBtn').addEventListener('click',()=>{ chat.innerHTML=''; pins.innerHTML=''; sideResults.innerHTML='<div class="empty">یک سوال بپرسید تا نتایج و پین سالن‌ها اینجا نمایش داده شود.</div>'; }); $$('.chip').forEach(btn=>btn.addEventListener('click',()=>ask(btn.dataset.q)));
  $('#renderCompaniesBtn').addEventListener('click',renderCompanies); $('#companySearch').addEventListener('keydown',e=>{ if(e.key==='Enter') renderCompanies(); }); $('#hallFilter').addEventListener('change',renderCompanies);
  try { await loadCompanies(); addMessage('bot','سلام! داده‌ها آماده است. نام شرکت، محصول، سالن یا مسیر نمایشگاه را بپرسید. مثلا: «مواد شیمیایی تصفیه آب» یا «شرکت‌های سالن 31B».'); }
  catch(e) { addMessage('bot','⚠️ خطا در بارگذاری داده‌ها: '+e.message+'\nاگر لینک را داخل iframe باز کرده‌اید، لینک مستقیم app را باز کنید.'); }
}
init();


// Simple multi-language switch for the static Hugging Face UI.
const SITE_LANG_TEXT = {
  fa: {
    dir: 'rtl',
    title: 'اتصال‌گر هوشمند نمایشگاه',
    subtitle: 'جستجوی هوشمند، نقشه، شرکت‌ها و داشبورد ادمین',
  },
  en: {
    dir: 'ltr',
    title: 'DigiFair AI Exhibition Assistant',
    subtitle: 'Smart search, maps, exhibitors and admin dashboard',
  },
  ar: {
    dir: 'rtl',
    title: 'مساعد المعرض الذكي',
    subtitle: 'بحث ذكي وخرائط وشركات ولوحة إدارة',
  }
};
function setSiteLang(lang){
  const t = SITE_LANG_TEXT[lang] || SITE_LANG_TEXT.fa;
  document.documentElement.lang = lang;
  document.documentElement.dir = t.dir;
  const h1 = document.querySelector('.brand h1');
  if(h1) h1.textContent = lang === 'fa' ? 'دیجی‌اکسپو' : (lang === 'en' ? 'DigiExpo' : 'ديجي إكسبو');
  const p = document.querySelector('.brand p');
  if(p) p.textContent = t.subtitle;
  localStorage.setItem('site_lang', lang);
}
try{ setSiteLang(localStorage.getItem('site_lang') || 'fa'); }catch{}
