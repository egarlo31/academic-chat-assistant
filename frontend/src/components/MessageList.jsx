import { useEffect, useRef } from 'react';

import MessageBubble from './MessageBubble';

export default function MessageList({ messages, loading, onCopy }) {
  const endRef = useRef(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  return (
    <div className="messages" aria-live="polite">
      {messages.map((message) => (
        <MessageBubble key={message.id} message={message} onCopy={onCopy} />
      ))}

      {loading && (
        <div className="message-row assistant">
          <div className="avatar">AI</div>
          <div className="bubble typing" aria-label="El asistente está respondiendo">
            <span />
            <span />
            <span />
          </div>
        </div>
      )}

      <div ref={endRef} />
    </div>
  );
}
