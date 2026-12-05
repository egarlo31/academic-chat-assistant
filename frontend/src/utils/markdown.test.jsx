import { describe, expect, it } from 'vitest';
import { render } from '@testing-library/react';

import MarkdownRenderer from '../components/MarkdownRenderer';
import { sanitizeUrl } from './markdown';

const draw = (content) => render(<MarkdownRenderer content={content} />).container;

describe('Markdown', () => {
  // CP-MD-001
  it('convierte un bloque de código C en pre > code', () => {
    const container = draw('```c\nint main(void) { return 0; }\n```');
    expect(container.querySelector('pre code').textContent).toBe('int main(void) { return 0; }');
  });

  // CP-MD-002
  it('convierte código en línea en code', () => {
    const container = draw('El tipo `int` es entero.');
    expect(container.querySelector('code').textContent).toBe('int');
    expect(container.querySelector('pre')).toBeNull();
  });

  // CP-MD-003
  it('convierte una tabla con separador en table', () => {
    const container = draw('| Tipo | Bytes |\n| --- | --- |\n| char | 1 |\n| int | 4 |');
    expect(container.querySelector('table')).not.toBeNull();
    expect(container.querySelectorAll('th')).toHaveLength(2);
    expect(container.querySelectorAll('tbody tr')).toHaveLength(2);
  });

  // CP-MD-004
  it('convierte un enlace https en a', () => {
    const link = draw('[x](https://a.com)').querySelector('a');
    expect(link.getAttribute('href')).toBe('https://a.com');
    expect(link.getAttribute('rel')).toBe('noopener noreferrer');
  });

  // CP-MD-005
  it('no crea enlace para javascript:', () => {
    const container = draw('[x](javascript:alert(1))');
    expect(container.querySelector('a')).toBeNull();
    expect(container.textContent).toBe('x');
  });

  // CP-MD-006
  it('bloquea enlaces data:', () => {
    const container = draw('[x](data:text/html,<script>alert(1)</script>)');
    expect(container.querySelector('a')).toBeNull();
    expect(container.querySelector('script')).toBeNull();
  });

  // CP-MD-007
  it('convierte negritas y cursivas', () => {
    const container = draw('**bold** y *em*');
    expect(container.querySelector('strong').textContent).toBe('bold');
    expect(container.querySelector('em').textContent).toBe('em');
  });

  // CP-MD-008
  it('no trata los guiones bajos de identificadores C como cursiva', () => {
    const text = 'Usa size_t, uint8_t y my_var_name.';
    const container = draw(text);
    expect(container.querySelector('em')).toBeNull();
    expect(container.textContent).toBe(text);
  });

  // CP-MD-009
  it('no trata los asteriscos de punteros como cursiva', () => {
    const text = 'Declara int *p, *q; y calcula a * b * c.';
    const container = draw(text);
    expect(container.querySelector('em')).toBeNull();
    expect(container.textContent).toBe(text);
  });
});

describe('Seguridad de enlaces', () => {
  // CP-SEC-001
  it.each([
    'javascript:alert(1)',
    'JavaScript:alert(1)',
    '  javascript:alert(1)',
    'java\tscript:alert(1)',
    'data:text/html,hola',
    'vbscript:msgbox(1)',
    'file:///etc/passwd',
    '//sitio-externo.com',
    '/\\sitio-externo.com',
  ])('bloquea %j', (url) => {
    expect(sanitizeUrl(url)).toBeNull();
  });

  // CP-SEC-002
  it.each([
    'http://a.com',
    'https://a.com',
    'mailto:a@b.com',
    '#seccion',
    '/docs/c',
    './guia.md',
    'guia.md',
  ])('permite %j', (url) => {
    expect(sanitizeUrl(url)).toBe(url);
  });

  // CP-SEC-003
  it('muestra el HTML recibido como texto, sin ejecutarlo', () => {
    const container = draw('<img src=x onerror=alert(1)>');
    expect(container.querySelector('img')).toBeNull();
    expect(container.textContent).toContain('<img');
  });
});
