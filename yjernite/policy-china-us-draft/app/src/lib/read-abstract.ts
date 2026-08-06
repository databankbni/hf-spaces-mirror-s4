import { existsSync, readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

function resolveAbstractJsonPath(): string | null {
  const candidates = [
    join(process.cwd(), 'src/content/abstract.json'),
    join(dirname(fileURLToPath(import.meta.url)), '../content/abstract.json'),
  ];
  for (const path of candidates) {
    if (existsSync(path)) return path;
  }
  return null;
}

/** Paragraphs from content-sync (source: markdown/abstract.md). */
export function readAbstractParagraphs(): string[] {
  const path = resolveAbstractJsonPath();
  if (!path) return [];
  try {
    const data = JSON.parse(readFileSync(path, 'utf8')) as { paragraphs?: string[] };
    return Array.isArray(data.paragraphs) ? data.paragraphs : [];
  } catch {
    return [];
  }
}
