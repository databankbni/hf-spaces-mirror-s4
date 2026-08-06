const fs = require('fs');

const cssPath = 'client/src/index.css';
let css = fs.readFileSync(cssPath, 'utf8');

const replacements = {
  'home-channel-main': 'portfolio-showcase-main',
  'home-watch-layout': 'portfolio-showcase-layout',
  'home-video-player': 'showcase-display-canvas',
  'home-up-next': 'showcase-interactive-index',
  'home-up-next-head': 'showcase-index-head',
  'home-video-frame': 'showcase-display-frame',
  'home-video-slide': 'showcase-slide',
  'home-video-scrim': 'showcase-scrim',
  'home-video-copy': 'showcase-copy',
  'home-video-actions': 'showcase-actions',
  'home-video-title-row': 'showcase-title-row',
  'home-subscribe-btn': 'showcase-subscribe-btn',
  'home-thumb': 'showcase-index-thumb'
};

for (const [oldClass, newClass] of Object.entries(replacements)) {
  css = css.split(oldClass).join(newClass);
}

// Now flip the layout order in the CSS.
// Originally: .home-watch-layout{display:grid;grid-template-columns:1fr 340px;gap:1.5rem}
// New: .portfolio-showcase-layout{display:grid;grid-template-columns:300px 1fr;gap:1.5rem}
css = css.replace('grid-template-columns:1fr 340px', 'grid-template-columns:300px 1fr');
// Adjust the interactive index styling
css = css.replace('.showcase-interactive-index{display:flex;flex-direction:column;gap:9px}', '.showcase-interactive-index{display:flex;flex-direction:column;gap:12px;background:var(--bg1);padding:1.5rem;border-radius:var(--r3);border:1px solid var(--border);backdrop-filter:blur(10px)}');
// Update the dots styling (we added showcase-dots)
css += `
.showcase-dots { position: absolute; bottom: 2rem; left: 4rem; z-index: 10; display: flex; gap: 8px; }
.showcase-dot { width: 8px; height: 8px; border-radius: 50%; background: rgba(255,255,255,0.3); border: none; cursor: pointer; transition: all 0.3s; }
.showcase-dot.active { width: 24px; border-radius: 4px; background: rgba(255,255,255,0.9); }
.showcase-btn-primary { padding: 10px 22px; border-radius: var(--r); background: var(--accent); color: #fff; font-size: 13px; font-weight: 600; text-decoration: none; display: inline-block; transition: all 0.25s; }
.showcase-btn-primary:hover { background: var(--accent2); transform: translateY(-2px); box-shadow: 0 8px 24px var(--glow); }
.showcase-btn-secondary { padding: 10px 22px; border-radius: var(--r); background: rgba(255,255,255,0.05); color: rgba(255,255,255,0.7); font-size: 13px; text-decoration: none; display: inline-block; border: 1px solid rgba(255,255,255,0.13); transition: all 0.25s; }
.showcase-btn-secondary:hover { background: rgba(255,255,255,0.09); color: #fff; }
`;

fs.writeFileSync(cssPath, css, 'utf8');
console.log('CSS updated successfully.');
