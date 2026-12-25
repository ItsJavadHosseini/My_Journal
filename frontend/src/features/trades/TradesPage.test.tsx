import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { http, HttpResponse } from 'msw';
import { describe, expect, it } from 'vitest';
import { AppProviders } from '@/app/AppProviders';
import { TradesPage } from '@/features/trades/TradesPage';
import { mockAccount, mockTrade, server } from '@/test/server';

describe('TradesPage', () => {
  it('sends filters to the server and keeps pagination in server params', async () => {
    const user = userEvent.setup();
    const requests: string[] = [];

    server.use(
      http.get('*/api/v1/trades', ({ request }) => {
        requests.push(request.url);
        return HttpResponse.json({ items: [mockTrade], total: 1, page: 1, page_size: 20, pages: 1 });
      }),
    );

    render(
      <MemoryRouter initialEntries={['/trades']}>
        <AppProviders>
          <TradesPage />
        </AppProviders>
      </MemoryRouter>,
    );

    expect(await screen.findByText('EURUSD')).toBeInTheDocument();
    await waitFor(() => expect(requests.length).toBeGreaterThan(0));

    const first = new URL(requests[0]);
    expect(first.searchParams.get('account_id')).toBe(mockAccount.account_id);
    expect(first.searchParams.get('page')).toBe('1');
    expect(first.searchParams.get('page_size')).toBe('20');
    expect(screen.getByText(/Showing/)).toHaveTextContent('Showing 1–1 of 1 trades');

    await user.type(screen.getByLabelText(/Symbol/), 'EURUSD');
    await user.click(screen.getByRole('button', { name: 'Apply filters' }));

    await waitFor(() => {
      const last = new URL(requests[requests.length - 1]);
      expect(last.searchParams.get('symbol')).toBe('EURUSD');
      expect(last.searchParams.get('page')).toBe('1');
    });
  });
});
