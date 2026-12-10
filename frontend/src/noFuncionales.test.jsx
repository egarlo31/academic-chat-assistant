import { beforeEach, afterEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';

import App from './App';
import MarkdownRenderer from './components/MarkdownRenderer';

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

const section = '## Punteros\nUsa `int *p` con **cuidado**.\n\n```c\nint x = 0;\n```\n\n';

describe('No funcionales del frontend', () => {
  // Rend01-FE
  it('renderiza una respuesta típica en menos de 3 s', () => {
    const start = performance.now();
    render(<MarkdownRenderer content={section.repeat(10)} />);
    const elapsed = performance.now() - start;

    console.log(`Rend01-FE: ${elapsed.toFixed(1)} ms`);
    expect(elapsed).toBeLessThan(3000);
  });

  // Estres01-FE
  it('renderiza 500 secciones sin fallar', () => {
    const start = performance.now();
    const { container } = render(<MarkdownRenderer content={section.repeat(500)} />);
    const elapsed = performance.now() - start;

    console.log(`Estres01-FE: ${elapsed.toFixed(1)} ms`);
    expect(container.querySelectorAll('pre')).toHaveLength(500);
    expect(elapsed).toBeLessThan(10000);
  });

  // Auto01-FE
  it('completa el flujo sugerencia, envío, respuesta y reinicio', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: true,
      status: 200,
      json: async () => ({ answer: 'Usa `malloc` y luego `free`.', sources: [] }),
    })));
    render(<App />);

    fireEvent.click(screen.getByRole('button', { name: /Cómo se usa malloc/ }));
    fireEvent.click(screen.getByRole('button', { name: 'Enviar' }));
    expect(await screen.findByText('free')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Reiniciar chat' }));
    expect(screen.queryByText('free')).toBeNull();
  });
});
