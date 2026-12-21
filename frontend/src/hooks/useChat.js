import { useCallback, useEffect, useRef, useState } from 'react';

import { askAssistant } from '../api/chatClient';

export const STORAGE_KEY = 'academic-chat-assistant-history-v1';

const GREETING =
  'Hola. Soy tu asistente académico para programación en C. ¿En qué te gustaría trabajar hoy?';
const FAILURE_REPLY =
  'No pude responder tu pregunta en este momento. Revisa que el backend esté levantado y que la API esté disponible.';
const NOTICE_MS = 1800;

function createMessage(role, content, sources = [], citations = []) {
  return {
    id: `${role}-${Date.now()}-${Math.random().toString(16).slice(2)}`,
    role,
    content,
    sources,
    citations,
  };
}

const initialMessages = () => [createMessage('assistant', GREETING)];

function isValidMessage(message) {
  return (
    Boolean(message) &&
    (message.role === 'user' || message.role === 'assistant') &&
    typeof message.content === 'string'
  );
}

function loadMessages() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY));
    if (Array.isArray(parsed)) {
      const valid = parsed.filter(isValidMessage);
      if (valid.length) return valid;
    }
  } catch {
    // Almacenamiento bloqueado o datos inválidos: se usa el chat inicial.
  }
  return initialMessages();
}

function saveMessages(messages) {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(messages.slice(-100)));
  } catch {
    // El chat sigue funcionando aunque el navegador impida guardar.
  }
}

export function useChat() {
  // Inicialización perezosa: el historial se lee antes del primer guardado.
  const [messages, setMessages] = useState(loadMessages);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const requestRef = useRef(null);
  const noticeTimerRef = useRef(null);
  const messagesRef = useRef([]);
  useEffect(() => {
    messagesRef.current = messages;
  }, [messages]);

  useEffect(() => saveMessages(messages), [messages]);

  useEffect(
    () => () => {
      requestRef.current?.abort();
      clearTimeout(noticeTimerRef.current);
    },
    []
  );

  const showNotice = useCallback((text) => {
    clearTimeout(noticeTimerRef.current);
    setNotice(text);
    noticeTimerRef.current = setTimeout(() => setNotice(''), NOTICE_MS);
  }, []);

  const send = useCallback(async (text) => {
    const trimmed = text.trim();
    // La referencia bloquea un segundo envío antes de que React vuelva a renderizar.
    if (!trimmed || requestRef.current) return;

    const controller = new AbortController();
    requestRef.current = controller;
    setLoading(true);
    setError('');
    setNotice('');
    setMessages((previous) => [...previous, createMessage('user', trimmed)]);

    try {
      const history = messagesRef.current
        .filter((m) => m.content !== GREETING && m.content !== FAILURE_REPLY)
        .map((m) => ({ role: m.role, content: m.content }));
      const { answer, sources, citations } = await askAssistant(trimmed, {
        signal: controller.signal,
        history,
      });
      if (controller.signal.aborted) return;
      setMessages((previous) => [
        ...previous,
        createMessage('assistant', answer, sources, citations),
      ]);
    } catch (err) {
      if (controller.signal.aborted) return;
      setError(err.message || 'Ocurrió un error inesperado.');
      setMessages((previous) => [...previous, createMessage('assistant', FAILURE_REPLY)]);
    } finally {
      if (requestRef.current === controller) {
        requestRef.current = null;
        setLoading(false);
      }
    }
  }, []);

  const reset = useCallback(() => {
    // Cancela la petición en curso para que no escriba en el chat nuevo.
    requestRef.current?.abort();
    requestRef.current = null;
    setLoading(false);
    setError('');
    setMessages(initialMessages());
    showNotice('El chat se reinició correctamente.');
  }, [showNotice]);

  const copy = useCallback(
    async (content) => {
      try {
        await navigator.clipboard.writeText(content);
        showNotice('Respuesta copiada al portapapeles.');
      } catch {
        setError('No fue posible copiar la respuesta.');
      }
    },
    [showNotice]
  );

  return { messages, loading, error, notice, send, reset, copy };
}
