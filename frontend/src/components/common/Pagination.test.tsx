import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { Pagination } from '@/components/common/Pagination';

describe('Pagination', () => {
  it('shows the range and disables buttons at the edges', async () => {
    const user = userEvent.setup();
    const onPageChange = vi.fn();

    const { rerender } = render(
      <Pagination
        page={1}
        pages={3}
        pageSize={20}
        total={45}
        onPageChange={onPageChange}
        itemLabel="trades"
      />,
    );

    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 1–20 of 45 trades');
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Next page' })).toBeEnabled();

    await user.click(screen.getByRole('button', { name: 'Next page' }));
    expect(onPageChange).toHaveBeenCalledWith(2);

    rerender(
      <Pagination
        page={3}
        pages={3}
        pageSize={20}
        total={45}
        onPageChange={onPageChange}
        itemLabel="trades"
      />,
    );
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 41–45 of 45 trades');
    expect(screen.getByRole('button', { name: 'Next page' })).toBeDisabled();
    expect(screen.getByRole('button', { name: 'Previous page' })).toBeEnabled();
  });

  it('renders nothing when there are no items', () => {
    const { container } = render(
      <Pagination page={1} pages={0} pageSize={20} total={0} onPageChange={vi.fn()} />,
    );
    expect(container).toBeEmptyDOMElement();
  });
});
