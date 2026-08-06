/**
 * Convert comparison SVGs to high-res PNG and vector PDF for LaTeX.
 */
import { readFileSync, writeFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';
import { spawn, execSync } from 'node:child_process';
import { getFigureFontConfig, FIGURE_RASTER_WIDTH } from './detect-figure-fonts.mjs';

/**
 * @param {string} command
 * @param {string[]} args
 */
function run(command, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, args, { stdio: ['ignore', 'pipe', 'pipe'] });
    let err = '';
    child.stderr?.on('data', (d) => {
      err += d.toString();
    });
    child.on('error', reject);
    child.on('exit', (code) => {
      if (code === 0) resolve();
      else reject(new Error(`${command} exited ${code}: ${err.trim()}`));
    });
  });
}

/**
 * @param {string} command
 */
function commandExists(command) {
  try {
    execSync(`command -v ${command}`, { stdio: 'ignore' });
    return true;
  } catch {
    return false;
  }
}

/**
 * @param {string} figuresDir
 * @returns {Promise<{ png: number; pdf: number; pdfTool?: string }>}
 */
export async function convertSvgsInDirToPdf(figuresDir) {
  const { Resvg } = await import('@resvg/resvg-js');
  const fonts = getFigureFontConfig();
  const files = readdirSync(figuresDir).filter((f) => f.endsWith('.svg'));

  if (!files.length) {
    throw new Error(`No SVG files in ${figuresDir}`);
  }

  const hasRsvgConvert = commandExists('rsvg-convert');
  let pdfTool;
  let pdfCount = 0;

  for (const name of files) {
    const svgPath = join(figuresDir, name);
    const base = name.replace(/\.svg$/, '');
    const pngPath = join(figuresDir, `${base}.png`);
    const pdfPath = join(figuresDir, `${base}.pdf`);
    const svg = readFileSync(svgPath, 'utf8');

    const resvg = new Resvg(svg, {
      fitTo: { mode: 'width', value: FIGURE_RASTER_WIDTH },
      font: fonts.resvgFont,
      dpi: 144,
    });

    const pngData = resvg.render();
    writeFileSync(pngPath, pngData.asPng());

    if (hasRsvgConvert) {
      try {
        await run('rsvg-convert', [
          '-f',
          'pdf',
          '-w',
          String(FIGURE_RASTER_WIDTH),
          '-o',
          pdfPath,
          svgPath,
        ]);
        pdfCount += 1;
        pdfTool = 'rsvg-convert';
      } catch (err) {
        console.warn(`  rsvg-convert failed for ${name}: ${err.message}`);
      }
    }
  }

  if (!hasRsvgConvert) {
    console.warn(
      '  rsvg-convert not found — only PNG figures written. Install: sudo apt-get install librsvg2-bin',
    );
  } else {
    console.log(`  wrote ${pdfCount} PDF figure(s) via rsvg-convert`);
  }

  console.log(`  wrote ${files.length} PNG figure(s) at ${FIGURE_RASTER_WIDTH}px width`);

  return { png: files.length, pdf: pdfCount, pdfTool };
}
