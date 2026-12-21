// Renderizado propio de Markdown (sin librerías externas).
// Todo el texto se entrega a React como nodos, nunca como HTML crudo.
import { createElement as h, Fragment } from 'react';

const ALLOWED_SCHEMES = new Set(['http', 'https', 'mailto']);

// Orden: primero código y enlaces; el énfasis exige texto pegado a los delimitadores
// para no deformar identificadores (size_t) ni punteros (int *p, *q).
const INLINE_PATTERN =
  /(`[^`]+`|\[[^\]]*\]\((?:[^()]|\([^()]*\))*\)|\*\*(?!\s).+?(?<!\s)\*\*|(?<!\w)__(?!\s).+?(?<!\s)__(?!\w)|\*(?![\s*]).*?(?<![\s*])\*|(?<!\w)_(?![\s_]).*?(?<![\s_])_(?!\w))/g;

/** Devuelve la URL si es segura; en caso contrario, null. */
export function sanitizeUrl(url) {
  if (typeof url !== 'string') return null;
  // El navegador ignora espacios y caracteres de control dentro del esquema.
  // eslint-disable-next-line no-control-regex -- se eliminan caracteres de control a propósito
  const compact = url.replace(/[\u0000- \u007f-\u009f]/g, '');
  if (!compact) return null;

  const scheme = /^([a-z][a-z0-9+.-]*):/i.exec(compact);
  if (scheme) {
    return ALLOWED_SCHEMES.has(scheme[1].toLowerCase()) ? url.trim() : null;
  }

  // "//host" y sus variantes con "\" apuntan a otro dominio: no son rutas relativas.
  if (/^[\\/]{2}/.test(compact)) return null;
  return url.trim();
}

function renderToken(token, key) {
  if (token.startsWith('`')) {
    return h('code', { key, className: 'inline-code' }, token.slice(1, -1));
  }

  if (token.startsWith('[')) {
    const split = token.indexOf('](');
    const label = renderInlineMarkdown(token.slice(1, split));
    const href = sanitizeUrl(token.slice(split + 2, -1));
    if (!href) return h(Fragment, { key }, label);
    return h('a', { key, href, target: '_blank', rel: 'noopener noreferrer' }, label);
  }

  if (token.startsWith('**') || token.startsWith('__')) {
    return h('strong', { key }, renderInlineMarkdown(token.slice(2, -2)));
  }

  return h('em', { key }, renderInlineMarkdown(token.slice(1, -1)));
}

export function renderInlineMarkdown(text) {
  if (!text) return null;

  // split() con grupo de captura deja los tokens en las posiciones impares.
  const parts = text.split(INLINE_PATTERN);
  return h(
    Fragment,
    null,
    ...parts.map((part, index) => {
      if (index % 2 === 1) return renderToken(part, `token-${index}`);
      return part ? h(Fragment, { key: `text-${index}` }, part) : null;
    })
  );
}

const TABLE_SEPARATOR = /^\|?\s*:?-{3,}:?\s*(\|\s*:?-{3,}:?\s*)+\|?$/;

function splitRow(row) {
  return row
    .replace(/^\|/, '')
    .replace(/\|$/, '')
    .split('|')
    .map((cell) => cell.trim());
}

function parseBlocks(content) {
  const lines = content.split(/\r?\n/);
  const blocks = [];
  let paragraph = [];
  let list = [];
  let ordered = [];
  let code = null;

  const flush = () => {
    if (paragraph.length) blocks.push({ type: 'paragraph', value: paragraph.join(' ') });
    if (list.length) blocks.push({ type: 'list', items: list });
    if (ordered.length) blocks.push({ type: 'ordered-list', items: ordered });
    paragraph = [];
    list = [];
    ordered = [];
  };

  for (let index = 0; index < lines.length; index += 1) {
    const line = lines[index];
    const trimmed = line.trim();

    if (code) {
      if (trimmed.startsWith('```')) {
        blocks.push({ type: 'code', value: code.join('\n') });
        code = null;
      } else {
        code.push(line);
      }
      continue;
    }

    if (trimmed.startsWith('```')) {
      flush();
      code = [];
      continue;
    }

    if (trimmed.startsWith('|') && TABLE_SEPARATOR.test(lines[index + 1]?.trim() || '')) {
      flush();
      const header = splitRow(trimmed);
      const rows = [];
      index += 2;
      while (index < lines.length && lines[index].trim().startsWith('|')) {
        rows.push(splitRow(lines[index].trim()));
        index += 1;
      }
      index -= 1;
      blocks.push({ type: 'table', header, rows });
      continue;
    }

    if (!trimmed) {
      flush();
    } else if (/^\s*[-*]\s+/.test(line)) {
      if (paragraph.length || ordered.length) flush();
      list.push(line.replace(/^\s*[-*]\s+/, '').trim());
    } else if (/^\s*\d+\.\s+/.test(line)) {
      if (paragraph.length || list.length) flush();
      ordered.push(line.replace(/^\s*\d+\.\s+/, '').trim());
    } else if (/^\s*#+\s+/.test(line)) {
      flush();
      blocks.push({ type: 'heading', value: line.replace(/^\s*#+\s+/, '').trim() });
    } else if (/^\s*>\s?/.test(line)) {
      if (paragraph.length) flush();
      list.push(line.replace(/^\s*>\s?/, '').trim());
    } else {
      paragraph.push(trimmed);
    }
  }

  flush();
  // Un bloque de código sin cierre se muestra igualmente.
  if (code?.length) blocks.push({ type: 'code', value: code.join('\n') });
  return blocks;
}

function renderList(tag, className, items, key) {
  return h(
    tag,
    { key, className },
    items.map((item, index) => h('li', { key: index }, renderInlineMarkdown(item)))
  );
}

function renderCells(tag, cells) {
  return cells.map((cell, index) => h(tag, { key: index }, renderInlineMarkdown(cell)));
}

function renderBlock(block, key) {
  switch (block.type) {
    case 'paragraph':
      return h('p', { key, className: 'md-paragraph' }, renderInlineMarkdown(block.value));
    case 'heading':
      return h('h3', { key, className: 'md-heading' }, renderInlineMarkdown(block.value));
    case 'list':
      return renderList('ul', 'md-list', block.items, key);
    case 'ordered-list':
      return renderList('ol', 'md-ordered-list', block.items, key);
    case 'table':
      return h(
        'div',
        { key, className: 'md-table-wrap' },
        h(
          'table',
          { className: 'md-table' },
          h('thead', null, h('tr', null, renderCells('th', block.header))),
          h(
            'tbody',
            null,
            block.rows.map((row, index) => h('tr', { key: index }, renderCells('td', row)))
          )
        )
      );
    default:
      return h('pre', { key, className: 'md-code-block' }, h('code', null, block.value));
  }
}

export function renderMarkdown(content = '') {
  return h(
    'div',
    { className: 'markdown-content' },
    parseBlocks(content).map((block, index) => renderBlock(block, `${block.type}-${index}`))
  );
}
