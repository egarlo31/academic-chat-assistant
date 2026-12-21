import { sanitizeUrl } from '../utils/markdown';
import MarkdownRenderer from './MarkdownRenderer';

function isExternalUrl(url) {
  return typeof url === 'string' && /^https?:\/\//i.test(url.trim());
}

function SourceList({ sources, citations = [] }) {
  const byNumber = new Map(citations.map((c) => [c.n, c]));
  return (
    <div className="message-sources">
      <p>Fuentes consultadas</p>
      <ul aria-label="Fuentes consultadas">
        {sources.map((source, index) => {
          const href = sanitizeUrl(source.url);
          const title = source.title || source.url;
          const citation = byNumber.get(index + 1);
          const label = citation ? `[${citation.n}] ${title}` : title;
          // Las rutas locales del corpus no son enlaces navegables.
          return (
            <li key={`${source.url}-${index}`}>
              {href && isExternalUrl(href) ? (
                <a href={href} target="_blank" rel="noopener noreferrer">
                  {label}
                </a>
              ) : (
                label
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}

export default function MessageBubble({ message, onCopy }) {
  const isUser = message.role === 'user';

  return (
    <div className={`message-row ${message.role}`}>
      <div className="avatar">{isUser ? 'Tú' : 'AI'}</div>

      <div className="bubble-wrap">
        <div className="bubble">
          <div className="message-role">{isUser ? 'Usuario' : 'Asistente'}</div>
          {isUser ? (
            <div className="message-content plain-user-message">{message.content}</div>
          ) : (
            <MarkdownRenderer content={message.content} />
          )}
          {!isUser && message.sources?.length > 0 && (
            <SourceList sources={message.sources} citations={message.citations || []} />
          )}
        </div>

        {!isUser && (
          <div className="message-actions">
            <button
              type="button"
              aria-label="Copiar respuesta al portapapeles"
              onClick={() => onCopy(message.content)}
            >
              Copiar
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
