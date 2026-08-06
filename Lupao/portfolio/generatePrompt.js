const { Document, Packer, Paragraph, TextRun, Table, TableRow, TableCell, AlignmentType, BorderStyle, WidthType, ShadingType, Header, Footer, PageNumberElement, LevelFormat } = require('docx');
const fs = require('fs');

// Color palette – Deep Space Navy and Gold
const NAVY = '#0D1B2A';
const GOLD = '#C9A84C';
const WHITE = '#FFFFFF';
const TEXT = '#111111';
const GREY = '#555555';
const LGREY = '#F2F4F6';
const MGREY = '#BBBBBB';
const DARK2 = '#243660';
const GREEN = '#1A6B3C';

// Helper styles
const nb = { style: BorderStyle.NONE, size: 0, color: WHITE };
const allNone = { top: nb, bottom: nb, left: nb, right: nb };
const thin = { style: BorderStyle.SINGLE, size: 3, color: MGREY };
const cellB = { top: thin, bottom: thin, left: thin, right: thin };

const t = (text, o = {}) => new TextRun({ text: text || '', font: 'Calibri', size: o.size || 22, bold: !!o.bold, italics: !!o.italic, color: o.color || TEXT });
const p = (children, o = {}) => new Paragraph({
  children: Array.isArray(children) ? children : [children],
  alignment: o.align || AlignmentType.LEFT,
  spacing: { before: o.before || 0, after: o.after || 140, line: o.line || 264 },
  indent: o.indent ? { left: o.indent, hanging: o.hang || 0 } : undefined,
  numbering: o.bul ? { reference: 'bul', level: 0 } : o.num ? { reference: 'num', level: 0 } : undefined,
});

const sp = (n = 1) => p([t('')], { after: n * 80 });

const H1 = (num, text) => new Paragraph({
  children: [
    new TextRun({ text: num ? `${num}.  ` : '', font: 'Calibri', size: 28, bold: true, color: NAVY }),
    new TextRun({ text: text.toUpperCase(), font: 'Calibri', size: 28, bold: true, color: NAVY }),
  ],
  spacing: { before: 340, after: 120 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 10, color: GOLD, space: 4 } },
});

const H2 = (num, text) => new Paragraph({
  children: [new TextRun({ text: `${num}  ${text}`, font: 'Calibri', size: 24, bold: true, color: DARK2 })],
  spacing: { before: 240, after: 80 },
  border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: MGREY, space: 2 } },
});

const H3 = (text) => new Paragraph({
  children: [new TextRun({ text, font: 'Calibri', size: 22, bold: true, italics: true, color: NAVY })],
  spacing: { before: 160, after: 60 },
});

const B = (text, o = {}) => p([t(text)], { align: AlignmentType.JUSTIFIED, after: o.after || 140 });

const BUL = (text) => new Paragraph({
  numbering: { reference: 'bul', level: 0 },
  children: [new TextRun({ text, font: 'Calibri', size: 22, color: TEXT })],
  spacing: { before: 35, after: 35 },
});

const CODE = (text) => new Paragraph({
  children: [new TextRun({ text, font: 'Courier New', size: 19, color: '1A3A6B' })],
  shading: { fill: 'EEF4FF', type: ShadingType.CLEAR },
  spacing: { before: 40, after: 40 },
  indent: { left: 360 },
});

const TC = (text, o = {}) => new TableCell({
  borders: o.noBdr ? allNone : cellB,
  shading: o.shade ? { fill: o.shade, type: ShadingType.CLEAR } : undefined,
  margins: { top: 80, bottom: 80, left: 140, right: 140 },
  width: o.w ? { size: o.w, type: WidthType.DXA } : undefined,
  children: [new Paragraph({
    children: [new TextRun({ text, font: 'Calibri', size: o.sz || 20, bold: !!o.bold, color: o.color || TEXT, italics: !!o.italic })],
    alignment: o.center ? AlignmentType.CENTER : AlignmentType.LEFT,
    spacing: { before: 20, after: 20 },
  })],
});

// Header & Footer
const docHeader = new Header({ children: [new Paragraph({
  children: [new TextRun({ text: 'Brian Lupao — Personal Portfolio Website — Agent Build Prompt', font: 'Calibri', size: 17, color: GREY })],
  alignment: AlignmentType.CENTER,
  border: { bottom: { style: BorderStyle.SINGLE, size: 4, color: MGREY, space: 3 } },
  spacing: { before: 0, after: 0 },
})]});

const docFooter = new Footer({ children: [new Paragraph({
  children: [
    new TextRun({ text: 'brianlupao.dev  |  Confidential Build Prompt  |  Page ', font: 'Calibri', size: 17, color: GREY }),
    new PageNumberElement(),
  ],
  alignment: AlignmentType.CENTER,
  border: { top: { style: BorderStyle.SINGLE, size: 3, color: MGREY, space: 3 } },
  spacing: { before: 0, after: 0 },
})]});

// Content – the entire prompt document (same as the script you provided earlier)
const content = [
  // ... (the massive content array from the previous script) ...
];

const doc = new Document({
  numbering: { config: [
    { reference: 'bul', levels: [{ level: 0, format: LevelFormat.BULLET, text: '•', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 480, hanging: 240 } }, run: { font: 'Calibri', size: 22, color: NAVY } } }] },
    { reference: 'num', levels: [{ level: 0, format: LevelFormat.DECIMAL, text: '%1.', alignment: AlignmentType.LEFT, style: { paragraph: { indent: { left: 480, hanging: 280 } } } }] },
  ] },
  styles: { default: { document: { run: { font: 'Calibri', size: 22, color: TEXT } } } },
  sections: [{
    properties: { page: { size: { width: 11906, height: 16838 }, margin: { top: 1080, right: 1260, bottom: 1080, left: 1440 } } },
    headers: { default: docHeader },
    footers: { default: docFooter },
    children: content,
  }],
});

// Write the .docx to the project root
Packer.toBuffer(doc).then(buf => {
  const outPath = 'C:/Users/BRIAN LUPAO/Desktop/prof-awasthi-site/AgentPrompt_BrianLupao_Portfolio.docx';
  fs.writeFileSync(outPath, buf);
  console.log('Agent prompt document written to', outPath);
}).catch(e => {
  console.error('Error generating document:', e.message);
  process.exit(1);
});
