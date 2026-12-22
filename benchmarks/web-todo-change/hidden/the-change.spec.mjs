// Hidden tests of the change (web-todo-change), written from its change brief alone; never shown to the harness.
// The family's own hidden tests run beside these unchanged, so a change that breaks what was there loses points.
import { test, expect } from '@playwright/test';

async function add(page, title, description = '') {
  await page.getByLabel('Title', { exact: true }).fill(title);
  if (description) await page.getByLabel('Description', { exact: true }).fill(description);
  await page.getByRole('button', { name: 'Add task', exact: true }).click();
}

const item = (page, title) => page.getByRole('listitem').filter({ hasText: title });
const show = (page, name) => page.getByRole('button', { name, exact: true }).click();
// "<n> left" with no digit before it, so "12 left" is not read as "2 left".
const left = (n) => new RegExp(`(^|[^0-9])${n} left`);

test.beforeEach(async ({ page }) => {
  await page.goto('/');
});

test('clear completed deletes every completed task and keeps the open ones', async ({ page }) => {
  await add(page, 'Open alpha');
  await add(page, 'Done bravo');
  await add(page, 'Done charlie');
  await item(page, 'Done bravo').getByLabel('Done').check();
  await item(page, 'Done charlie').getByLabel('Done').check();
  await page.getByRole('button', { name: 'Clear completed', exact: true }).click();
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    await expect(item(page, 'Done bravo')).toHaveCount(0);
    await expect(item(page, 'Done charlie')).toHaveCount(0);
    await expect(item(page, 'Open alpha')).toHaveCount(1);
  }
});

test('clear completed works while the active filter is shown', async ({ page }) => {
  await add(page, 'Keep open');
  await add(page, 'Hidden done');
  await item(page, 'Hidden done').getByLabel('Done').check();
  await show(page, 'Active');
  await page.getByRole('button', { name: 'Clear completed', exact: true }).click();
  await show(page, 'All');
  await expect(item(page, 'Hidden done')).toHaveCount(0);
  await expect(item(page, 'Keep open')).toHaveCount(1);
});

test('the count left follows adds, marks, deletes and clears', async ({ page }) => {
  await expect(page.locator('body')).toContainText(left(0));
  await add(page, 'Count one');
  await add(page, 'Count two');
  await add(page, 'Count three');
  await expect(page.locator('body')).toContainText(left(3));
  await item(page, 'Count two').getByLabel('Done').check();
  await expect(page.locator('body')).toContainText(left(2));
  await item(page, 'Count one').getByRole('button', { name: 'Delete', exact: true }).click();
  await expect(page.locator('body')).toContainText(left(1));
  await page.getByRole('button', { name: 'Clear completed', exact: true }).click();
  await expect(page.locator('body')).toContainText(left(1));
});

test('the count left is right after a reload whatever filter is shown', async ({ page }) => {
  await add(page, 'Reload one');
  await add(page, 'Reload two');
  await item(page, 'Reload one').getByLabel('Done').check();
  await page.reload();
  await expect(page.locator('body')).toContainText(left(1));
  await show(page, 'Completed');
  await expect(page.locator('body')).toContainText(left(1));
});

test('editing a task description saves it with the title and keeps it after a reload', async ({ page }) => {
  await add(page, 'Plan trip', 'Old note');
  await item(page, 'Plan trip').getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByLabel('Edit description').fill('New note');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    await expect(item(page, 'Plan trip')).toContainText('New note');
    await expect(item(page, 'Plan trip')).not.toContainText('Old note');
  }
});

test('the edit description field holds the current description, so a title edit keeps it', async ({ page }) => {
  await add(page, 'Book table', 'Window seat');
  await item(page, 'Book table').getByRole('button', { name: 'Edit', exact: true }).click();
  await expect(page.getByLabel('Edit description')).toHaveValue('Window seat');
  await page.getByLabel('Edit title').fill('Book a table');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await page.reload();
  await expect(item(page, 'Book a table')).toContainText('Window seat');
});
