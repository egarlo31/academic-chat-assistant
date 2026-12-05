import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { fireEvent, render, screen } from '@testing-library/react';

import App from './App';

const textbox = () => screen.getByRole('textbox', { name: /Pregunta sobre programación en C/i });
const sendButton = () => screen.getByRole('button', { name: 'Enviar' });
const type = (value) => fireEvent.change(textbox(), { target: { value } });

const stubAnswer = (answer, sources = []) =>
  vi.stubGlobal('fetch', vi.fn(async () => ({
    ok: true,
    status: 200,
    json: async () => ({ answer, sources }),
  })));

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe('App smoke', () => {
  // CP-APP-001
  it('renderiza la estructura principal del chat', () => {
    render(<App />);

    expect(
      screen.getByRole('heading', { name: /Asistente académico en C/i })
    ).toBeInTheDocument();
    expect(textbox()).toBeInTheDocument();
    expect(screen.getByText(/Soy tu asistente académico/i)).toBeInTheDocument();
  });
});

describe('App', () => {
  // CP-APP-002
  it('al enviar añade la burbuja del usuario', async () => {
    stubAnswer('Es una variable que guarda direcciones.');
    const { container } = render(<App />);

    type('Pregunta de prueba');
    fireEvent.click(sendButton());

    expect(container.querySelector('.message-row.user')).toHaveTextContent('Pregunta de prueba');
    expect(await screen.findByText(/guarda direcciones/)).toBeInTheDocument();
    expect(textbox()).toHaveValue('');
  });

  // CP-APP-003
  it('las preguntas sugeridas rellenan el textarea', () => {
    render(<App />);
    const prompt = 'Explica qué es un puntero en C y cómo se usa.';

    fireEvent.click(screen.getByRole('button', { name: prompt }));

    expect(textbox()).toHaveValue(prompt);
  });

  // CP-APP-004
  it('muestra las fuentes y solo enlaza las URL seguras', async () => {
    stubAnswer('Respuesta', [
      { title: 'Manual de C', url: 'https://a.com', score: 0.9 },
      { title: 'Fuente insegura', url: 'javascript:alert(1)', score: 0.1 },
    ]);
    render(<App />);

    type('hola');
    fireEvent.click(sendButton());

    expect(await screen.findByRole('link', { name: 'Manual de C' })).toHaveAttribute(
      'href',
      'https://a.com'
    );
    expect(screen.getByText('Fuente insegura')).toBeInTheDocument();
    expect(screen.queryByRole('link', { name: 'Fuente insegura' })).toBeNull();
  });

  // CP-LIM-001
  it('limita el textarea a 4000 caracteres', () => {
    render(<App />);
    expect(textbox()).toHaveAttribute('maxlength', '4000');
  });

  // CP-LIM-002
  it('muestra el contador solo por encima de 3200 caracteres', () => {
    render(<App />);

    type('a'.repeat(3200));
    expect(screen.queryByText('3200/4000')).toBeNull();
    type('a'.repeat(3201));
    expect(screen.getByText('3201/4000')).toBeInTheDocument();
  });

  // CP-LIM-003
  it('deshabilita el envío si el texto está vacío o hay una petición en curso', () => {
    vi.stubGlobal('fetch', vi.fn(() => new Promise(() => {})));
    render(<App />);

    expect(sendButton()).toBeDisabled();
    type('   ');
    expect(sendButton()).toBeDisabled();
    type('hola');
    expect(sendButton()).toBeEnabled();
    fireEvent.click(sendButton());
    expect(screen.getByRole('button', { name: 'Enviando...' })).toBeDisabled();
  });
});
