export const EXAMPLE_PROMPTS = [
  'Explica qué es un puntero en C y cómo se usa.',
  '¿Cómo se usa malloc para reservar memoria dinámica en C?',
  'Explica la diferencia entre printf y scanf en C.',
  '¿Qué significa un segmentation fault en C?',
];

export default function PromptSuggestions({ prompts = EXAMPLE_PROMPTS, onSelect, disabled }) {
  return (
    <div className="prompt-suggestions" role="group" aria-label="Preguntas sugeridas">
      {prompts.map((prompt) => (
        <button
          key={prompt}
          type="button"
          className="prompt-chip"
          disabled={disabled}
          onClick={() => onSelect(prompt)}
        >
          {prompt}
        </button>
      ))}
    </div>
  );
}
