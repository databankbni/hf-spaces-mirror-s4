const products = [
  { id: 1, name: 'Metal spider base 45×49×85', price: 289, code: 'FR-X45', category: 'Table legs', height: 45, dimensions: '45 × 49 × 85 cm', shape: 'spider', featured: true, description: 'Low radial frame for coffee tables, finished in textured graphite.' },
  { id: 2, name: 'U-frame pair 70×72', price: 219, code: 'FR-U70', category: 'Table legs', height: 72, dimensions: '70 × 12 × 72 cm', shape: 'u', featured: true, description: 'Balanced rectangular supports for dining and studio surfaces.' },
  { id: 3, name: 'Twin desk frame 110×60', price: 429, code: 'FR-D76', category: 'Desk legs', height: 76, dimensions: '110 × 60 × 76 cm', shape: 'desk', featured: true, description: 'Complete powder-coated base prepared for a compact desktop.' },
  { id: 4, name: 'Bench rectangle set 40×30', price: 189, code: 'FR-R36', category: 'Table legs', height: 36, dimensions: '40 × 30 × 36 cm', shape: 'frame', featured: true, description: 'Two clean rectangular frames for benches and low furniture.' },
  { id: 5, name: 'V dining supports 75×70', price: 349, code: 'FR-V72', category: 'Table legs', height: 72, dimensions: '75 × 70 × 72 cm', shape: 'v', description: 'Angled pair with an architectural stance and stable mounting plates.' },
  { id: 6, name: 'A-line studio frame 60×55', price: 329, code: 'FR-A71', category: 'Desk legs', height: 71, dimensions: '60 × 55 × 71 cm', shape: 'a', description: 'A slim trestle-inspired base for creative workspaces.' },
  { id: 7, name: 'Under-desk cable rail 55', price: 79, code: 'FR-C08', category: 'Decor', height: 8, dimensions: '55 × 10 × 8 cm', shape: 'rail', description: 'Minimal steel channel that keeps leads clear of the floor.' },
  { id: 8, name: 'Linear wall shelf 70', price: 159, code: 'FR-S18', category: 'Decor', height: 18, dimensions: '70 × 20 × 18 cm', shape: 'shelf', description: 'Floating display ledge with a restrained folded-metal profile.' },
  { id: 9, name: 'Tall plant stand 30×80', price: 199, code: 'FR-P80', category: 'Stands', height: 80, dimensions: '30 × 30 × 80 cm', shape: 'stand', description: 'Tall geometric pedestal for greenery in bright interior corners.' },
  { id: 10, name: 'Shelf bracket pair 25', price: 69, code: 'FR-B25', category: 'Brackets', height: 20, dimensions: '25 × 20 × 4 cm', shape: 'bracket', description: 'Compact right-angle supports with concealed mounting points.' },
  { id: 11, name: 'Garden bench base 120', price: 379, code: 'FR-G42', category: 'Outdoor', height: 42, dimensions: '120 × 55 × 42 cm', shape: 'garden', description: 'Weather-ready frame for a timber garden seat or planter bench.' },
  { id: 12, name: 'Star dining pedestal 85', price: 499, code: 'FR-S72', category: 'Table legs', height: 72, dimensions: '85 × 85 × 72 cm', shape: 'star', description: 'Central statement base with four precise, outward-reaching arms.' }
];

const money = value => new Intl.NumberFormat('pl-PL', { style: 'currency', currency: 'PLN' }).format(value);
const asset = path => path;
let cart = JSON.parse(localStorage.getItem('ferroCart') || '{}');

function headerTemplate() {
  return `
    <div class="notice">Darmowa dostawa demonstracyjna od 300 zł</div>
    <header class="site-header">
      <a class="brand" href="index.html" aria-label="FERRO — strona główna">
        <span>FERRO</span><small>STEEL / FORM / HOME</small>
      </a>
      <button class="menu-toggle icon-button" aria-label="Otwórz menu" aria-expanded="false">☰</button>
      <nav class="main-nav" aria-label="Główna nawigacja">
        <a href="shop.html?category=Desk%20legs">Nogi biurkowe</a>
        <a href="shop.html?category=Table%20legs">Nogi stołowe</a>
        <a href="shop.html?category=Decor">Dekor</a>
        <a href="shop.html?category=Outdoor">Ogród</a>
        <a href="business.html">Dla biznesu</a>
        <a href="blog.html">Journal</a>
      </nav>
      <div class="header-actions">
        <a class="icon-button" href="shop.html" aria-label="Szukaj produktów">⌕</a>
        <button class="icon-button cart-toggle" aria-label="Otwórz koszyk">Torba <span class="cart-count">0</span></button>
      </div>
    </header>`;
}

function footerTemplate() {
  return `
    <section class="trust-strip" aria-label="Korzyści">
      <div><b>5–7 dni</b><span>sprawna wysyłka</span></div>
      <div><b>30 dni</b><span>czas na decyzję</span></div>
      <div><b>Wsparcie</b><span>pomoc przed zakupem</span></div>
      <div><b>Polska stal</b><span>lokalna produkcja</span></div>
    </section>
    <footer class="site-footer">
      <div class="footer-brand"><a class="brand brand-light" href="index.html"><span>FERRO</span><small>STEEL / FORM / HOME</small></a><p>Proste stalowe formy do współczesnych wnętrz. To demonstracja sklepu, nie aktywna oferta handlowa.</p></div>
      <div><h3>Oferta</h3><a href="shop.html">Wszystkie produkty</a><a href="shop.html?category=Table%20legs">Nogi stołowe</a><a href="shop.html?category=Decor">Dodatki</a><a href="business.html">Współpraca B2B</a></div>
      <div><h3>Informacje</h3><a href="terms.html">Warunki demo</a><a href="contact.html">Kontakt</a><a href="blog.html">Journal</a><a href="terms.html#privacy">Prywatność</a></div>
      <div><h3>Kontakt demo</h3><p>ul. Warsztatowa 12<br>00-001 Warszawa</p><a href="mailto:studio@example.com">studio@example.com</a><a href="tel:+48000000000">+48 000 000 000</a></div>
      <div class="footer-bottom"><span>© 2026 FERRO demo</span><span>Projekt edukacyjny · brak płatności</span></div>
    </footer>`;
}

function cartTemplate() {
  return `
    <div class="cart-backdrop" hidden></div>
    <aside class="cart-drawer" aria-label="Koszyk" aria-hidden="true">
      <div class="drawer-head"><div><span class="eyebrow">Twoje wybory</span><h2>Koszyk</h2></div><button class="cart-close icon-button" aria-label="Zamknij koszyk">×</button></div>
      <div class="cart-lines"></div>
      <div class="cart-summary"><span>Razem</span><strong class="cart-total">0 zł</strong></div>
      <button class="button button-dark checkout-demo">Przejdź dalej</button>
      <small>Płatność jest wyłączona w tej demonstracji.</small>
    </aside>
    <div class="toast" role="status" aria-live="polite"></div>`;
}

function productArt(product, modifier = '') {
  const bars = Array.from({ length: 6 }, (_, i) => `<span style="--i:${i}"></span>`).join('');
  return `<div class="product-art ${product.shape} ${modifier}" role="img" aria-label="Geometryczna wizualizacja: ${product.name}">${bars}<i></i></div>`;
}

function productCard(product) {
  return `<article class="product-card" data-category="${product.category}">
    <a class="product-visual" href="product.html?id=${product.id}">${productArt(product)}</a>
    <div class="product-card-body">
      <div class="product-meta"><span>${product.category}</span><span>${product.code}</span></div>
      <h3><a href="product.html?id=${product.id}">${product.name}</a></h3>
      <p>${product.description}</p>
      <div class="dimensions">${product.dimensions} · wys. ${product.height} cm</div>
      <div class="product-card-foot"><strong>${money(product.price)}</strong><button class="round-add" data-add="${product.id}" aria-label="Dodaj ${product.name} do koszyka">+</button></div>
    </div>
  </article>`;
}

function saveCart() {
  localStorage.setItem('ferroCart', JSON.stringify(cart));
  renderCart();
}

function cartQuantity() {
  return Object.values(cart).reduce((sum, qty) => sum + qty, 0);
}

function renderCart() {
  document.querySelectorAll('.cart-count').forEach(node => node.textContent = cartQuantity());
  const lines = document.querySelector('.cart-lines');
  if (!lines) return;
  const entries = Object.entries(cart).filter(([, qty]) => qty > 0);
  if (!entries.length) {
    lines.innerHTML = '<div class="empty-cart"><span>∅</span><h3>Torba jest pusta</h3><p>Wybierz stalową formę, aby zobaczyć ją tutaj.</p><a class="text-link" href="shop.html">Przejdź do katalogu</a></div>';
  } else {
    lines.innerHTML = entries.map(([id, qty]) => {
      const product = products.find(item => item.id === Number(id));
      return `<div class="cart-line">${productArt(product, 'mini')}<div><h3>${product.name}</h3><span>${money(product.price)}</span><div class="mini-qty"><button data-cart-dec="${id}" aria-label="Zmniejsz ilość">−</button><b>${qty}</b><button data-cart-inc="${id}" aria-label="Zwiększ ilość">+</button><button class="remove" data-cart-remove="${id}">Usuń</button></div></div></div>`;
    }).join('');
  }
  const total = entries.reduce((sum, [id, qty]) => sum + products.find(item => item.id === Number(id)).price * qty, 0);
  document.querySelector('.cart-total').textContent = money(total);
}

function openCart(force) {
  const drawer = document.querySelector('.cart-drawer');
  const backdrop = document.querySelector('.cart-backdrop');
  const shouldOpen = force ?? drawer.getAttribute('aria-hidden') === 'true';
  drawer.setAttribute('aria-hidden', String(!shouldOpen));
  backdrop.hidden = !shouldOpen;
  document.body.classList.toggle('no-scroll', shouldOpen);
  if (shouldOpen) drawer.querySelector('.cart-close').focus();
}

function toast(message) {
  const node = document.querySelector('.toast');
  node.textContent = message;
  node.classList.add('show');
  clearTimeout(window.toastTimer);
  window.toastTimer = setTimeout(() => node.classList.remove('show'), 2400);
}

function addToCart(id, qty = 1) {
  cart[id] = (cart[id] || 0) + qty;
  saveCart();
  toast('Produkt dodany do koszyka');
}

function renderHome() {
  const node = document.querySelector('#featured-grid');
  if (node) node.innerHTML = products.filter(product => product.featured).map(productCard).join('');
}

let currentShopPage = 1;
function renderShop() {
  const grid = document.querySelector('#shop-grid');
  if (!grid) return;
  const category = document.querySelector('#category-filter').value;
  const maxPrice = Number(document.querySelector('#price-filter').value);
  const minHeight = Number(document.querySelector('#height-filter').value);
  const sort = document.querySelector('#sort-filter').value;
  let result = products.filter(p => (!category || p.category === category) && p.price <= maxPrice && p.height >= minHeight);
  result.sort((a, b) => sort === 'price-asc' ? a.price - b.price : sort === 'price-desc' ? b.price - a.price : sort === 'name' ? a.name.localeCompare(b.name) : Number(b.featured) - Number(a.featured));
  const perPage = 6;
  const pages = Math.max(1, Math.ceil(result.length / perPage));
  currentShopPage = Math.min(currentShopPage, pages);
  const visible = result.slice((currentShopPage - 1) * perPage, currentShopPage * perPage);
  grid.innerHTML = visible.length ? visible.map(productCard).join('') : '<div class="no-results"><h2>Brak dopasowań</h2><p>Zmień zakres ceny, wysokości lub kategorię.</p></div>';
  document.querySelector('#result-count').textContent = `${result.length} produktów`;
  document.querySelector('#price-value').textContent = `do ${money(maxPrice)}`;
  document.querySelector('#height-value').textContent = `od ${minHeight} cm`;
  const pager = document.querySelector('#pagination');
  pager.innerHTML = Array.from({ length: pages }, (_, index) => `<button class="page-button ${index + 1 === currentShopPage ? 'active' : ''}" data-page-number="${index + 1}">${index + 1}</button>`).join('');
}

function renderProductPage() {
  const shell = document.querySelector('#product-shell');
  if (!shell) return;
  const id = Number(new URLSearchParams(location.search).get('id')) || 1;
  const product = products.find(item => item.id === id) || products[0];
  document.title = `${product.name} — FERRO`;
  shell.innerHTML = `
    <div class="product-gallery">
      <div class="gallery-main">${productArt(product, 'hero-art')}<button class="gallery-zoom" aria-label="Powiększ wizualizację">↗</button></div>
      <div class="thumb-row"><button class="thumb active">${productArt(product, 'mini')}</button><button class="thumb">${productArt({...product, shape: product.shape === 'spider' ? 'star' : product.shape}, 'mini')}</button><button class="thumb lifestyle-thumb" aria-label="Widok w aranżacji"></button></div>
    </div>
    <div class="product-info">
      <nav class="breadcrumbs"><a href="index.html">Start</a><span>/</span><a href="shop.html">Sklep</a><span>/</span>${product.category}</nav>
      <span class="eyebrow">${product.code} · ${product.category}</span>
      <h1>${product.name}</h1>
      <div class="detail-price">${money(product.price)}</div>
      <p class="lead">${product.description} Solidna konstrukcja pozostawia pierwszoplanową rolę blatowi i przestrzeni.</p>
      <div class="spec-row"><span>Wymiary</span><strong>${product.dimensions}</strong></div>
      <div class="spec-row"><span>Wykończenie</span><strong>grafit strukturalny</strong></div>
      <div class="purchase-row"><div class="qty"><button data-qty="minus">−</button><input id="product-qty" value="1" inputmode="numeric" aria-label="Ilość"><button data-qty="plus">+</button></div><button class="button button-olive add-detail" data-add="${product.id}">Dodaj do koszyka</button></div>
      <a class="button button-dark full" href="business.html">Zapytaj o serię dla biznesu</a>
      <p class="microcopy">Wysyłka demonstracyjna 5–7 dni · darmowa od 300 zł</p>
    </div>`;
  document.querySelector('#product-title-secondary').textContent = product.name;
  const related = document.querySelector('#related-grid');
  related.innerHTML = products.filter(item => item.id !== product.id && item.category === product.category).slice(0, 3).concat(products.filter(item => item.id !== product.id && item.category !== product.category).slice(0, 3)).slice(0, 3).map(productCard).join('');
}

function init() {
  const header = document.querySelector('#site-header');
  const footer = document.querySelector('#site-footer');
  if (header) header.innerHTML = headerTemplate();
  if (footer) footer.innerHTML = footerTemplate();
  document.body.insertAdjacentHTML('beforeend', cartTemplate());
  renderHome();
  renderProductPage();

  const params = new URLSearchParams(location.search);
  if (document.querySelector('#category-filter') && params.get('category')) document.querySelector('#category-filter').value = params.get('category');
  renderShop();
  renderCart();

  document.addEventListener('click', event => {
    const add = event.target.closest('[data-add]');
    if (add) {
      const qty = add.classList.contains('add-detail') ? Math.max(1, Number(document.querySelector('#product-qty')?.value) || 1) : 1;
      addToCart(add.dataset.add, qty);
    }
    if (event.target.closest('.cart-toggle')) openCart(true);
    if (event.target.closest('.cart-close') || event.target.matches('.cart-backdrop')) openCart(false);
    const inc = event.target.closest('[data-cart-inc]');
    if (inc) { cart[inc.dataset.cartInc]++; saveCart(); }
    const dec = event.target.closest('[data-cart-dec]');
    if (dec) { cart[dec.dataset.cartDec]--; if (cart[dec.dataset.cartDec] <= 0) delete cart[dec.dataset.cartDec]; saveCart(); }
    const remove = event.target.closest('[data-cart-remove]');
    if (remove) { delete cart[remove.dataset.cartRemove]; saveCart(); }
    if (event.target.closest('.checkout-demo')) toast('Checkout jest wyłączony w demonstracji');
    const page = event.target.closest('[data-page-number]');
    if (page) { currentShopPage = Number(page.dataset.pageNumber); renderShop(); document.querySelector('.catalog-toolbar').scrollIntoView({ behavior: 'smooth' }); }
    const menu = event.target.closest('.menu-toggle');
    if (menu) { const open = document.body.classList.toggle('menu-open'); menu.setAttribute('aria-expanded', String(open)); }
    const qtyButton = event.target.closest('[data-qty]');
    if (qtyButton) { const input = document.querySelector('#product-qty'); input.value = Math.max(1, (Number(input.value) || 1) + (qtyButton.dataset.qty === 'plus' ? 1 : -1)); }
    const tab = event.target.closest('[data-tab]');
    if (tab) {
      document.querySelectorAll('[data-tab]').forEach(button => button.classList.toggle('active', button === tab));
      document.querySelectorAll('.tab-panel').forEach(panel => panel.hidden = panel.id !== tab.dataset.tab);
    }
  });

  document.querySelectorAll('#category-filter,#price-filter,#height-filter,#sort-filter').forEach(control => control.addEventListener('input', () => { currentShopPage = 1; renderShop(); }));
  document.querySelectorAll('.demo-form').forEach(form => form.addEventListener('submit', event => { event.preventDefault(); form.reset(); toast('Dziękujemy — formularz działa tylko lokalnie'); }));
  document.addEventListener('keydown', event => { if (event.key === 'Escape') openCart(false); });
}

document.addEventListener('DOMContentLoaded', init);
