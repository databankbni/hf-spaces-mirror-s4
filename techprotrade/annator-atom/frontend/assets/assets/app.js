
function qs(sel, root=document){ return root.querySelector(sel); }
function qsa(sel, root=document){ return Array.from(root.querySelectorAll(sel)); }
function setActiveButton(button){
  qsa('.sideNav button').forEach(b => b.classList.remove('active'));
  if(button) button.classList.add('active');
}
function jumpToSection(id, button){
  const target = document.getElementById(id);
  if(target){ target.scrollIntoView({behavior:'smooth', block:'start'}); }
  setActiveButton(button);
}
function safeValue(form, name){
  const el = form.elements[name];
  if(!el) return '';
  if(el.type === 'file') return el.files && el.files.length ? el.files[0].name : '';
  if(el.type === 'checkbox') return el.checked ? 'yes' : '';
  return el.value || '';
}
function collectCase(form){
  const type = form.dataset.type || safeValue(form, 'applicationType') || 'personal';
  const bankNames = ['swedbank','seb','lhv','coop','luminor','citadele'];
  const banks = bankNames.map(name => ({
    name,
    account: !!form.elements[name + 'Account']?.checked,
    iban: safeValue(form, name + 'Iban'),
    statement: safeValue(form, name + 'Statement')
  }));
  return {
    applicationType: type,
    firstName: safeValue(form, 'firstName'),
    lastName: safeValue(form, 'lastName'),
    companyName: safeValue(form, 'companyName'),
    companyRegCode: safeValue(form, 'companyRegCode'),
    vatNo: safeValue(form, 'vatNo'),
    businessActivity: safeValue(form, 'businessActivity'),
    companyTurnover: safeValue(form, 'companyTurnover'),
    companyProfit: safeValue(form, 'companyProfit'),
    employees: safeValue(form, 'employees'),
    companyMainBank: safeValue(form, 'companyMainBank'),
    loanAmount: safeValue(form, 'loanAmount'),
    loanProduct: safeValue(form, 'loanProduct'),
    loanPurpose: safeValue(form, 'loanPurpose') || safeValue(form, 'companyLoanPurpose'),
    netIncome: safeValue(form, 'netIncome'),
    submittedAt: new Date().toISOString(),
    banks
  };
}
function setupApplicationForm(){
  const form = qs('#applicationForm');
  if(!form) return;
  qsa('[data-jump]').forEach(btn => btn.addEventListener('click', () => jumpToSection(btn.dataset.jump, btn)));
  form.addEventListener('submit', (event) => {
    const errorBox = qs('#formError');
    if(!form.reportValidity()){
      event.preventDefault();
      if(errorBox){ errorBox.textContent = 'Täida enne kohustuslikud väljad ja kinnita nõusolek.'; errorBox.classList.add('show'); }
      return;
    }
    const data = collectCase(form);
    localStorage.setItem('aimoneyflowCase', JSON.stringify(data));
    const isLocal = ['localhost', '127.0.0.1', ''].includes(window.location.hostname) || window.location.protocol === 'file:';
    if(isLocal){
      event.preventDefault();
      window.location.href = 'submitted.html?type=' + encodeURIComponent(data.applicationType);
    }
  });
}
function getCase(){
  try { return JSON.parse(localStorage.getItem('aimoneyflowCase') || '{}'); }
  catch(e){ return {}; }
}
function setupSubmitted(){
  const box = qs('[data-submitted-summary]');
  if(!box) return;
  const data = getCase();
  const type = data.applicationType === 'company' ? 'Ettevõtte taotlus' : 'Eraisiku taotlus';
  const name = data.applicationType === 'company' ? (data.companyName || 'Ettevõte') : ([data.firstName, data.lastName].filter(Boolean).join(' ') || 'Klient');
  box.innerHTML = `<strong>${type}</strong><span>${name}</span><span>${data.loanAmount || 'Summa täpsustamisel'}</span>`;
}
function setupDashboard(){
  const data = getCase();
  const title = qs('[data-case-title]');
  const amount = qs('[data-case-amount]');
  const type = qs('[data-case-type]');
  const task = qs('[data-dynamic-task]');
  const name = data.applicationType === 'company' ? (data.companyName || 'Demo Ettevõte OÜ') : ([data.firstName, data.lastName].filter(Boolean).join(' ') || 'Demo Klient');
  if(title) title.textContent = name;
  if(amount) amount.textContent = data.loanAmount || '50 000 €';
  if(type) type.textContent = data.applicationType === 'company' ? 'Ettevõtte taotlus' : 'Eraisiku taotlus';
  if(task && data.loanPurpose) task.textContent = 'Eesmärk: ' + data.loanPurpose;
  const detail = qs('[data-case-detail]');
  if(detail){
    if(data.applicationType === 'company'){
      const parts = [data.companyRegCode && `registrikood ${data.companyRegCode}`, data.companyTurnover && `12 kuu käive ${data.companyTurnover}`, data.companyMainBank && `põhipank ${data.companyMainBank}`].filter(Boolean);
      detail.textContent = parts.length ? parts.join(' · ') : 'Ettevõtte rahastuse case';
    } else {
      const parts = [data.loanProduct, data.netIncome && `netosissetulek ${data.netIncome}`].filter(Boolean);
      detail.textContent = parts.length ? parts.join(' · ') : 'Eraisiku laenuteekond';
    }
  }
  qsa('.bottom-nav button').forEach(btn => btn.addEventListener('click', () => {
    qsa('.bottom-nav button').forEach(b => b.classList.remove('active'));
    btn.classList.add('active');
  }));
  setupBackendHealth();
}

async function setupBackendHealth(){
  const badge = qs('[data-backend-health]');
  const demoBadge = qs('[data-demo-mode]');
  const cfg = window.AIMONEYFLOW_CONFIG;
  const base = cfg && cfg.getApiBase ? cfg.getApiBase() : '/atom-api';
  if(demoBadge){
    const demo = !cfg || cfg.isDemoMode();
    demoBadge.textContent = demo ? 'Režiim: demo + localStorage' : 'Režiim: API';
  }
  if(!badge) return;
  badge.textContent = 'API: kontrollin…';
  try{
    const res = await fetch(base.replace(/\/$/, '') + '/healthz', { headers: { Accept: 'application/json' } });
    if(!res.ok) throw new Error('HTTP ' + res.status);
    const data = await res.json();
    const ok = !!(data && (data.ok || data.status === 'healthy' || data.status === 'ok'));
    badge.textContent = ok ? 'API: töös (:4490)' : 'API: vastus ebaselge';
    badge.classList.toggle('ok', ok);
    badge.title = JSON.stringify(data);
  }catch(err){
    badge.textContent = 'API: offline';
    badge.classList.add('warn');
    badge.title = String(err && err.message ? err.message : err) + ' · base=' + base;
  }
}

document.addEventListener('DOMContentLoaded', () => {
  setupApplicationForm();
  setupSubmitted();
  setupDashboard();
});

