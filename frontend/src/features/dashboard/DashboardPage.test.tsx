import { fireEvent, render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter } from 'react-router-dom';
import { describe, expect, it } from 'vitest';
import { AppProviders } from '@/app/AppProviders';
import { DashboardPage } from '@/features/dashboard/DashboardPage';

function renderDashboard() {
  return render(
    <MemoryRouter initialEntries={['/']}>
      <AppProviders>
        <DashboardPage />
      </AppProviders>
    </MemoryRouter>,
  );
}

describe('DashboardPage', () => {
  it('shows KPIs, breakdown and recent trades from the API', async () => {
    renderDashboard();

    expect(await screen.findByRole('heading', { name: 'Dashboard' })).toBeInTheDocument();
    expect(await screen.findByText('Account: Test Account.', { exact: false })).toBeInTheDocument();
    expect((await screen.findAllByText('+$1,250.00')).length).toBeGreaterThan(0);
    expect((await screen.findAllByText('$11,250.00')).length).toBeGreaterThan(0);
    expect(screen.getByText('66.67%')).toBeInTheDocument();
    expect((await screen.findAllByText('EURUSD')).length).toBeGreaterThan(0);
    expect(screen.getByText('Breakout')).toBeInTheDocument();
  });

  it('compares against the previous window when a custom range is chosen', async () => {
    const user = userEvent.setup();
    renderDashboard();

    await screen.findAllByText('$11,250.00');

    await user.selectOptions(screen.getByLabelText('Date range'), 'custom');
    fireEvent.change(screen.getByLabelText('From'), { target: { value: '2026-03-01' } });
    fireEvent.change(screen.getByLabelText('To'), { target: { value: '2026-03-10' } });

    // Current window net P&L 1250.00 minus previous window 500.00 = +750.00.
    expect((await screen.findAllByText('+$750.00 vs prev. period')).length).toBeGreaterThan(0);
  });
});
