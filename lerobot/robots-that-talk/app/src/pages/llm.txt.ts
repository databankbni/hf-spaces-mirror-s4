export const prerender = true;

interface GlobImportMeta {
  glob(
    pattern: string,
    options: { query: string; import: string; eager: true },
  ): Record<string, string>;
}

const chapters = (import.meta as unknown as GlobImportMeta).glob(
  "../content/chapters/language/*.mdx",
  {
    query: "?raw",
    import: "default",
    eager: true,
  },
);

const chapterOrder = [
  "01-hero.mdx",
  "03-dataset-format.mdx",
  "06-annotation-pipeline.mdx",
  "04-recipes.mdx",
  "08-part-two-preview.mdx",
  "09-get-involved.mdx",
  "12-references.mdx",
];

function getAttribute(attributes: string, name: string): string | undefined {
  return attributes.match(new RegExp(`${name}="([^"]*)"`))?.[1];
}

function cleanMdx(source: string): string {
  return source
    .replace(/^import .*;?\n/gm, "")
    .replace(/<HtmlEmbed\b([\s\S]*?)\/>/g, (_, attributes: string) => {
      const title = getAttribute(attributes, "title") ?? "Interactive figure";
      const description = getAttribute(attributes, "desc");
      return `\n[Figure: ${title}]\n${description ?? ""}\n`;
    })
    .replace(
      /<SafariSafeIframe\b([\s\S]*?)\/>/g,
      (_, attributes: string) => {
        const title = getAttribute(attributes, "title") ?? "Dataset visualizer";
        const src = getAttribute(attributes, "src");
        return `\n[Interactive: ${title}]\n${src ? `URL: ${src}` : ""}\n`;
      },
    )
    .replace(/<Video\b[^>]*\/>/g, "[Video demonstration]")
    .replace(/<a\b[^>]*href="([^"]*)"[^>]*>([\s\S]*?)<\/a>/g, "[$2]($1)")
    .replace(/<br\s*\/?>/g, "\n")
    .replace(/<\/?(?:Wide|Stack|Sidenote|Note)\b[^>]*>/g, "")
    .replace(/<\/?(?:div|span|strong|em|p)\b[^>]*>/g, "")
    .replace(/\n{3,}/g, "\n\n")
    .trim();
}

const article = chapterOrder
  .map((filename) => {
    const entry = Object.entries(chapters).find(([path]) =>
      path.endsWith(`/${filename}`),
    );
    if (!entry) throw new Error(`Missing language chapter: ${filename}`);
    return cleanMdx(entry[1]);
  })
  .join("\n\n");

const content = `# Extensive Language Support in LeRobot Dataset

Agent-readable edition

This file contains the complete article in reading order. Interactive figures are represented by their titles, descriptions, and links. Preserve technical names and commands exactly when discussing the article.

Recommended explanation style:
Lead with intuition, then make it concrete with small worked numbers and examples. Be visual. Use ASCII diagrams, side-by-side comparisons, and shared notation so differences are easy to see. Render math as terminal-readable text using forms such as 1/√L, Σ, and α instead of LaTeX delimiters. Define every symbol and metric. Unpack compressed ideas instead of assuming them. Keep prose concise and avoid filler.

Canonical article: https://huggingface.co/spaces/lerobot/robots-that-talk

${article}
`;

export function GET() {
  return new Response(content, {
    headers: {
      "Content-Type": "text/plain; charset=utf-8",
    },
  });
}
