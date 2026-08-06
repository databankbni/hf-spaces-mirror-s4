const fs = require('fs');

console.log('Starting project verification...\n');

let issues = 0;

function ok(message) {
  console.log(`OK  ${message}`);
}

function warn(message) {
  console.warn(`WARN ${message}`);
}

function fail(message) {
  issues += 1;
  console.error(`FAIL ${message}`);
}

function exists(path, required = true) {
  const present = fs.existsSync(path);
  if (present) ok(path);
  else if (required) fail(`Missing ${path}`);
  else warn(`Optional file missing: ${path}`);
  return present;
}

function contains(path, text, label) {
  if (!exists(path)) return;
  const file = fs.readFileSync(path, 'utf8');
  if (file.includes(text)) ok(label || `${path} contains ${text}`);
  else fail(label || `${path} does not contain ${text}`);
}

console.log('Architecture');
['client', 'client/src', 'server', 'server/models', 'server/routes', 'tests'].forEach((dir) => exists(dir));

console.log('\nCore files');
[
  'client/src/App.jsx',
  'client/src/index.css',
  'client/src/data/fallbackPortfolioData.js',
  'server/index.js',
  'server/seedData.js',
  'server/data/fallbackPortfolioData.js',
  'server/.env.local',
  'client/vite.config.js',
].forEach((file) => exists(file));

console.log('\nExpected wiring');
contains('client/src/index.css', '@tailwind utilities;', 'Tailwind utilities enabled');
contains('client/vite.config.js', 'localhost:5003', 'Vite proxies API to backend port 5003');
contains('server/index.js', '/api/site-settings', 'Site settings endpoint registered');
contains('server/index.js', '/api/posts', 'Posts alias endpoint registered');
contains('server/index.js', "CONNECT_MONGO !== 'false'", 'Mongo can be skipped for local development');
contains('server/seedData.js', 'fallbackSettings', 'Full seed script uses fallback settings');
contains('tests/playwright.test.js', '127.0.0.1:5176', 'E2E tests target frontend dev server');

console.log('\nSummary');
if (issues === 0) {
  console.log('Verification passed.');
  process.exit(0);
}

console.error(`Verification failed with ${issues} issue(s).`);
process.exit(1);