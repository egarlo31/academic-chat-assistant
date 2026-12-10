import { useState } from 'react';

import Composer from './components/Composer';
import MessageList from './components/MessageList';
import PromptSuggestions from './components/PromptSuggestions';
import { useChat } from './hooks/useChat';

export default function App() {
  const { messages, loading, error, notice, send, reset, copy } = useChat();
  const [input, setInput] = useState('');

  const handleSubmit = (text) => {
    setInput('');
    send(text);
  };

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand-block">
          <p className="eyebrow">Academic Chat Assistant</p>
          <h1>Asistente académico en C</h1>
        </div>

        <button type="button" className="ghost-button" onClick={reset}>
          Reiniciar chat
        </button>
      </header>

      <main className="chat-panel">
        <section className="chat-column">
          <MessageList messages={messages} loading={loading} onCopy={copy} />

          {error && <div className="error-banner" role="alert">{error}</div>}
          {notice && <div className="notice-banner" role="status">{notice}</div>}

          <PromptSuggestions onSelect={setInput} disabled={loading} />

          <Composer value={input} onChange={setInput} onSubmit={handleSubmit} loading={loading} />
        </section>
      </main>
    </div>
  );
}
