import { afterEach, describe, expect, it, vi } from 'vitest';

import { DEFAULT_TIMEOUT_MS, askAssistant } from './chatClient';

const reply = (status, body) => ({
  ok: status >= 200 && status < 300,
  status,
  json: async () => body,
});

// fetch que nunca responde y solo termina cuando se aborta.
const hangingFetch = () =>
  vi.fn(
    (_url, { signal }) =>
      new Promise((_resolve, reject) => {
        signal.addEventListener('abort', () =>
          reject(new DOMException('Aborted', 'AbortError'))
        );
      })
  );

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe('chatClient', () => {
  // CP-CLI-001
  it('con 200 devuelve la respuesta como texto y sus fuentes', async () => {
    const sources = [{ title: 'Manual de C', url: 'https://a.com', score: 0.9 }];
    vi.stubGlobal('fetch', vi.fn(async () => reply(200, { answer: ' Hola ', sources })));

    await expect(askAssistant('¿Qué es un puntero?')).resolves.toEqual({
      answer: 'Hola',
      sources,
      citations: [],
    });
  });

  // CP-CLI-002
  it('con 500 lanza un Error con el mensaje del backend', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(500, { detail: 'Fallo interno' })));
    await expect(askAssistant('hola')).rejects.toThrow('Fallo interno');
  });

  // CP-CLI-003
  it('al superar el tiempo límite lanza "tardó demasiado"', async () => {
    vi.stubGlobal('fetch', hangingFetch());
    await expect(askAssistant('hola', { timeoutMs: 20 })).rejects.toThrow('tardó demasiado');
  });

  // CP-CLI-003 (valor por defecto)
  it('usa 30 s como tiempo límite por defecto', async () => {
    vi.useFakeTimers();
    vi.stubGlobal('fetch', hangingFetch());
    const settled = vi.fn();
    const pending = askAssistant('hola').catch(settled);

    await vi.advanceTimersByTimeAsync(DEFAULT_TIMEOUT_MS - 1);
    expect(settled).not.toHaveBeenCalled();
    await vi.advanceTimersByTimeAsync(1);
    await pending;

    expect(DEFAULT_TIMEOUT_MS).toBe(30000);
    expect(settled).toHaveBeenCalledOnce();
  });

  // CP-CLI-004
  it('con URL base vacía usa la ruta relativa', async () => {
    vi.stubEnv('VITE_API_BASE_URL', '');
    const fetchMock = vi.fn(async () => reply(200, { answer: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    await askAssistant('hola');

    expect(fetchMock.mock.calls[0][0]).toBe('/api/v1/chat');
  });

  // CP-CLI-005
  it('con URL base configurada la antepone', async () => {
    vi.stubEnv('VITE_API_BASE_URL', 'http://localhost:8000/');
    const fetchMock = vi.fn(async () => reply(200, { answer: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    await askAssistant('hola');

    expect(fetchMock.mock.calls[0][0]).toBe('http://localhost:8000/api/v1/chat');
  });

  // CP-CLI-006
  it('rechaza una respuesta 200 sin texto', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => reply(200, { answer: '   ' })));
    await expect(askAssistant('hola')).rejects.toThrow('formato esperado');
  });

  // CP-CLI-007
  it('envía el mensaje sin añadirle instrucciones', async () => {
    const fetchMock = vi.fn(async () => reply(200, { answer: 'ok' }));
    vi.stubGlobal('fetch', fetchMock);

    await askAssistant('¿Qué es malloc?');

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({ message: '¿Qué es malloc?' });
  });

  // CP-CLI-008: historial multi-turno y citas validadas
  it('envía el historial reciente y devuelve las citas', async () => {
    const citations = [{ n: 1, chunk_id: 'c1', title: 'Manual', url: 'https://a.com', score: 0.9 }];
    const fetchMock = vi.fn(async () =>
      reply(200, { answer: 'ok [1]', sources: [], citations: [...citations, { n: 'x' }] }),
    );
    vi.stubGlobal('fetch', fetchMock);

    const result = await askAssistant('¿y cómo lo libero?', {
      history: [
        { role: 'user', content: '¿Qué es malloc?' },
        { role: 'assistant', content: 'Reserva memoria.' },
      ],
    });

    expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
      message: '¿y cómo lo libero?',
      history: [
        { role: 'user', content: '¿Qué es malloc?' },
        { role: 'assistant', content: 'Reserva memoria.' },
      ],
    });
    expect(result.citations).toEqual(citations);
  });
});

describe('chatClient unavailable', () => {
  it('con 503 muestra mensaje comprensible sin detalle interno', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async () => reply(503, { detail: 'El servicio de chat no está disponible.' }))
    );
    await expect(askAssistant('¿Qué es malloc?')).rejects.toThrow(/no está disponible/);
  });
});
