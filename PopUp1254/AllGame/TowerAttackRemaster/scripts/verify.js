'use strict';

const fs = require('fs');
const path = require('path');
const { spawnSync } = require('child_process');

const root = path.resolve(__dirname, '..');
const publicDir = path.join(root, 'public');
const moduleFiles = [
    'src/main.js',
    'src/ui.js',
    'src/state.js',
    'src/network.js',
    'src/renderer.js',
    'src/game.worker.js',
];

function fail(message) {
    console.error(`FAIL: ${message}`);
    process.exitCode = 1;
}

function checkSyntax(relativePath, moduleMode) {
    const fullPath = path.join(moduleMode ? publicDir : root, relativePath);
    const source = fs.readFileSync(fullPath, 'utf8');
    const args = moduleMode ? ['--input-type=module', '--check'] : ['--check', fullPath];
    const result = spawnSync(process.execPath, args, {
        input: moduleMode ? source : undefined,
        encoding: 'utf8',
    });
    if (result.status !== 0) {
        fail(`${relativePath} has invalid JavaScript:\n${result.stderr.trim()}`);
    } else {
        console.log(`OK: ${relativePath}`);
    }
}

checkSyntax('server.js', false);
checkSyntax('cleaner.js', false);
checkSyntax('sw.js', true);
for (const file of moduleFiles) checkSyntax(file, true);

const indexHtml = fs.readFileSync(path.join(publicDir, 'index.html'), 'utf8');
for (const required of ['src/main.js', 'socket.io/socket.io.js', 'sw.js', 'id="loadScreen"']) {
    if (!indexHtml.includes(required)) fail(`index.html is missing ${required}`);
}

const uiSource = fs.readFileSync(path.join(publicDir, 'src/ui.js'), 'utf8');
const templateStart = uiSource.indexOf('function _buildHTML()');
const templateEnd = uiSource.indexOf('</div>`;', templateStart);
const buffModal = uiSource.indexOf('<!-- Buff Log Modal -->', templateStart);
if (templateStart < 0 || templateEnd < 0 || buffModal < templateStart || buffModal > templateEnd) {
    fail('ui.js HTML template closes before the Buff Log modal');
}

const packageJson = JSON.parse(fs.readFileSync(path.join(root, 'package.json'), 'utf8'));
for (const dependency of ['express', 'socket.io']) {
    if (!packageJson.dependencies || !packageJson.dependencies[dependency]) {
        fail(`package.json is missing dependency ${dependency}`);
    }
}

if (process.exitCode) process.exit(process.exitCode);
console.log('All project checks passed.');
