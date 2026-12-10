import { StrictMode } from 'react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { act, renderHook } from '@testing-library/react';

import { STORAGE_KEY, useChat } from './useChat';

const ok = (answer) => ({ ok: true, status: 200, json: async () => ({ answer, sources: [] }) });

beforeEach(() => localStorage.clear());
afterEach(() => vi.unstubAllGlobals());

describe('useChat', () => {
  // CP-HOOK-001
  it('send añade el mensaje del usuario y la respuesta', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ok('Un puntero guarda una dirección.')));
    const { result } = renderHook(() => useChat());

    await act(() => result.current.send('¿Qué es un puntero?'));

    expect(result.current.messages.map((m) => m.role)).toEqual(['assistant', 'user', 'assistant']);
    expect(result.current.messages[2].content).toBe('Un puntero guarda una dirección.');
  });

  // CP-HOOK-002
  it('loading es true durante la petición', async () => {
    let release;
    vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => { release = resolve; })));
    const { result } = renderHook(() => useChat());

    let pending;
    act(() => { pending = result.current.send('hola'); });
    expect(result.current.loading).toBe(true);

    await act(async () => {
      release(ok('listo'));
      await pending;
    });
    expect(result.current.loading).toBe(false);
  });

  // CP-HOOK-003
  it('guarda el error cuando askAssistant lanza', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ({
      ok: false,
      status: 503,
      json: async () => ({ detail: 'Servicio no disponible' }),
    })));
    const { result } = renderHook(() => useChat());

    await act(() => result.current.send('hola'));

    expect(result.current.error).toBe('Servicio no disponible');
    expect(result.current.loading).toBe(false);
  });

  // CP-HOOK-004
  it('reset vuelve al mensaje inicial', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => ok('respuesta')));
    const { result } = renderHook(() => useChat());
    await act(() => result.current.send('hola'));

    act(() => result.current.reset());

    expect(result.current.messages).toHaveLength(1);
    expect(result.current.messages[0].content).toMatch(/asistente académico/i);
  });

  // CP-HOOK-005
  it('conserva el historial guardado al recargar en StrictMode', () => {
    const history = [{ id: '1', role: 'user', content: 'pregunta guardada' }];
    localStorage.setItem(STORAGE_KEY, JSON.stringify(history));

    const { result } = renderHook(() => useChat(), { wrapper: StrictMode });

    expect(result.current.messages[0].content).toBe('pregunta guardada');
    expect(localStorage.getItem(STORAGE_KEY)).toContain('pregunta guardada');
  });

  // CP-HOOK-006
  it('ignora datos corruptos en localStorage', () => {
    localStorage.setItem(STORAGE_KEY, '{no es json');
    const { result } = renderHook(() => useChat());
    expect(result.current.messages).toHaveLength(1);
  });

  // CP-HOOK-007
  it('reset descarta la respuesta de una petición en curso', async () => {
    let release;
    vi.stubGlobal('fetch', vi.fn(() => new Promise((resolve) => { release = resolve; })));
    const { result } = renderHook(() => useChat());
    let pending;
    act(() => { pending = result.current.send('hola'); });

    await act(async () => {
      result.current.reset();
      release(ok('respuesta tardía'));
      await pending;
    });

    expect(result.current.messages).toHaveLength(1);
    expect(result.current.loading).toBe(false);
  });
});
