export const MAX_LENGTH = 4000;
export const COUNTER_THRESHOLD = 3200;

export default function Composer({ value, onChange, onSubmit, loading }) {
  const canSend = value.trim().length > 0 && !loading;

  const handleSubmit = (event) => {
    event.preventDefault();
    if (canSend) onSubmit(value);
  };

  const handleKeyDown = (event) => {
    if ((event.ctrlKey || event.metaKey) && event.key === 'Enter') {
      event.preventDefault();
      event.currentTarget.form?.requestSubmit();
    }
  };

  return (
    <form onSubmit={handleSubmit} className="composer">
      <textarea
        aria-label="Pregunta sobre programación en C"
        value={value}
        onChange={(event) => onChange(event.target.value)}
        onKeyDown={handleKeyDown}
        placeholder="Escribe tu duda sobre C..."
        rows={4}
        maxLength={MAX_LENGTH}
        disabled={loading}
      />

      <div className="composer-actions">
        <span className="helper-text">Enfoque actual: lenguaje C · Ctrl/Cmd + Enter para enviar</span>
        {value.length > COUNTER_THRESHOLD && (
          <span className="char-counter">
            {value.length}/{MAX_LENGTH}
          </span>
        )}
        <button type="submit" disabled={!canSend}>
          {loading ? 'Enviando...' : 'Enviar'}
        </button>
      </div>
    </form>
  );
}
