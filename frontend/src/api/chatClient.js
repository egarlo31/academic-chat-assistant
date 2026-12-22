export const DEFAULT_TIMEOUT_MS = 30000;
export const TIMEOUT_MESSAGE = 'El asistente tardó demasiado en responder';

const FORMAT_MESSAGE = 'La respuesta recibida no tiene el formato esperado.';
const NETWORK_MESSAGE = 'No fue posible conectar con el asistente.';
export const UNAVAILABLE_MESSAGE =
  'El asistente no está disponible en este momento (servicio en degradado o en arranque). Inténtalo de nuevo en unos minutos.';

function buildChatUrl() {
  // Se lee en cada llamada. Vacío = ruta relativa (proxy de Vite).
  const base = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '');
  return `${base}/api/v1/chat`;
}

function toCitations(value) {
  if (!Array.isArray(value)) return [];
  return value.filter(
    (citation) =>
      citation &&
      Number.isInteger(citation.n) &&
      typeof citation.title === 'string' &&
      typeof citation.url === 'string',
  );
}

function toSources(value) {
  if (!Array.isArray(value)) return [];
  return value.filter(
    (source) => source && typeof source.title === 'string' && typeof source.url === 'string'
  );
}

/**
 * Envía la pregunta al backend.
 * @returns {Promise<{answer: string, sources: Array<{title: string, url: string, score: number}>}>}
 */
export async function askAssistant(
  message,
  { signal, timeoutMs = DEFAULT_TIMEOUT_MS, history = [] } = {},
) {
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, timeoutMs);

  const abortFromCaller = () => controller.abort();
  if (signal?.aborted) controller.abort();
  signal?.addEventListener('abort', abortFromCaller);

  try {
    const cleanHistory = (Array.isArray(history) ? history : [])
      .filter(
        (turn) =>
          (turn.role === 'user' || turn.role === 'assistant') &&
          typeof turn.content === 'string' &&
          turn.content.trim(),
      )
      .slice(-20)
      .map((turn) => ({ role: turn.role, content: turn.content }));
    const requestBody = cleanHistory.length ? { message, history: cleanHistory } : { message };
    const response = await fetch(buildChatUrl(), {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(requestBody),
      signal: controller.signal,
    });

    const payload = await response.json().catch((error) => {
      if (controller.signal.aborted) throw error;
      return {};
    });

    if (!response.ok) {
      if (response.status === 503) {
        throw new Error(UNAVAILABLE_MESSAGE);
      }
      const detail = payload?.detail || 'No se pudo completar la solicitud.';
      throw new Error(typeof detail === 'string' ? detail : 'Error del asistente.');
    }

    if (typeof payload?.answer !== 'string' || !payload.answer.trim()) {
      throw new Error(FORMAT_MESSAGE);
    }

    return {
      answer: payload.answer.trim(),
      sources: toSources(payload.sources),
      citations: toCitations(payload.citations),
    };
  } catch (error) {
    if (timedOut) throw new Error(TIMEOUT_MESSAGE);
    if (error?.name === 'TypeError') throw new Error(NETWORK_MESSAGE);
    throw error;
  } finally {
    clearTimeout(timer);
    signal?.removeEventListener('abort', abortFromCaller);
  }
}
