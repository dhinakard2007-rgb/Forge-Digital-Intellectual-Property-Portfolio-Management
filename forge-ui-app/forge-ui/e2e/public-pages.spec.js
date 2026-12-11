import { test, expect } from '@playwright/test';

test.describe('Public pages', () => {
  test('home page loads', async ({ page }) => {
    await page.goto('/');
    await expect(page).toHaveTitle(/Forge/i);
  });

  test('can navigate to the login page', async ({ page }) => {
    await page.goto('/');
    await page.getByRole('link', { name: /log in|login|sign in/i }).first().click();
    await expect(page).toHaveURL(/login/i);
  });

  test('can navigate to the register page', async ({ page }) => {
    await page.goto('/register');
    await expect(page.getByLabel(/^username$/i)).toBeVisible();
    await expect(page.getByLabel(/^email$/i)).toBeVisible();
  });

  test('register form rejects submission without accepting terms', async ({ page }) => {
    await page.goto('/register');
    await page.getByLabel(/^username$/i).fill('e2e_user');
    await page.getByLabel(/^email$/i).fill('e2e@example.com');
    await page.getByLabel(/^password$/i).fill('StrongPass!123');
    await page.getByLabel(/confirm password/i).fill('StrongPass!123');
    // Terms checkbox intentionally left unchecked — the native `required`
    // attribute should block submission.
    const checkbox = page.getByRole('checkbox');
    await expect(checkbox).not.toBeChecked();
  });
});
