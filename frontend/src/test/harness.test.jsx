import { describe, expect, it } from 'vitest';
import { render, screen } from '@testing-library/react';

function HarnessProbe() {
  return <div role="status">harness ok</div>;
}

describe('frontend test harness', () => {
  it('renderiza un componente y aplica matchers de jest-dom', () => {
    render(<HarnessProbe />);

    expect(screen.getByRole('status')).toHaveTextContent('harness ok');
  });
});
