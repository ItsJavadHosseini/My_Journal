import { expect, test } from '@playwright/test';

/**
 * Smoke flow against a real backend and a throwaway database:
 * create an account, add a trade, find it in the trades list.
 */
test('create an account, add a trade and see it in the trades list', async ({ page }) => {
  const suffix = Date.now().toString(36);
  const accountName = `E2E Account ${suffix}`;
  const symbol = `E2E${suffix.slice(-4).toUpperCase()}`;

  await page.goto('/');
  await expect(page.getByRole('heading', { name: 'Dashboard' })).toBeVisible();

  // Create an account; it becomes the active account automatically.
  await page.getByRole('link', { name: 'Accounts', exact: true }).first().click();
  await expect(page.getByRole('heading', { name: 'Accounts', exact: true })).toBeVisible();

  const newAccountButton = page
    .getByRole('button', { name: /New account|Create your first account/ })
    .first();
  await newAccountButton.click();
  await page.getByLabel('Name', { exact: false }).first().fill(accountName);
  await page.getByRole('button', { name: 'Create account' }).click();

  await expect(page.getByRole('heading', { name: accountName })).toBeVisible();

  // Create a planned trade in the new account.
  await page.getByRole('link', { name: 'Trades', exact: true }).first().click();
  await expect(page.getByRole('heading', { name: 'Trades', exact: true })).toBeVisible();

  await page.getByRole('link', { name: 'New trade' }).first().click();
  await expect(page.getByRole('heading', { name: 'New trade' })).toBeVisible();

  await page.getByLabel('Symbol', { exact: false }).fill(symbol);
  await page.getByLabel('Position size', { exact: false }).fill('1');
  await page.getByLabel('Entry price', { exact: false }).fill('1.08500');
  await page.getByRole('button', { name: 'Create trade' }).click();

  // Detail page opens after creation.
  await expect(page.getByRole('heading', { name: symbol })).toBeVisible();
  await expect(page.getByText('Planned', { exact: true }).first()).toBeVisible();

  // The trade shows up in the server-paginated list.
  await page.getByRole('link', { name: 'Back to trades' }).click();
  await expect(page.getByRole('link', { name: symbol })).toBeVisible();
});
