import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';

import App from './App';

describe('App smoke', () => {
  it('renderiza la estructura principal del chat', () => {
    render(<App />);

    expect(
      screen.getByRole('heading', { name: /Asistente académico en C/i })
    ).toBeInTheDocument();
    expect(
      screen.getByRole('textbox', { name: /Pregunta sobre programación en C/i })
    ).toBeInTheDocument();
  });
});
