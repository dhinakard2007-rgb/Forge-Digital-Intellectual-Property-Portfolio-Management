import { test, expect } from '@playwright/test';

// These tests need a real seeded account against a running backend
// (see e2e/README.md). They're skipped by default via test.skip so the
// rest of the E2E suite still runs green out of the box; flip
// RUN_AUTH_E2E=1 once you've seeded an account to include them.
const runAuthTests = process.env.RUN_AUTH_E2E === '1';
const ADMIN_USERNAME = process.env.E2E_ADMIN_USERNAME || 'e2e_admin';
const ADMIN_PASSWORD = process.env.E2E_ADMIN_PASSWORD || 'ChangeMe!12345';

test.describe('Authenticated admin workflow', () => {
  test.skip(!runAuthTests, 'Set RUN_AUTH_E2E=1 and seed an admin account first — see e2e/README.md');

  test('admin can log in and reach the dashboard', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel(/username/i).fill(ADMIN_USERNAME);
    await page.getByLabel(/password/i).fill(ADMIN_PASSWORD);
    await page.getByRole('button', { name: /log in/i }).click();
    await expect(page).toHaveURL(/dashboard/i);
  });

  test('admin can open the new-asset form from the dashboard', async ({ page }) => {
    await page.goto('/login');
    await page.getByLabel(/username/i).fill(ADMIN_USERNAME);
    await page.getByLabel(/password/i).fill(ADMIN_PASSWORD);
    await page.getByRole('button', { name: /log in/i }).click();
    await expect(page).toHaveURL(/dashboard/i);

    await page.getByRole('button', { name: /add asset|new asset|upload/i }).first().click();
    await expect(page.getByLabel(/title/i)).toBeVisible();
  });
});
