// Capability tests for the web-todo benchmark (combined plan 2026-12-22, item 6), written from brief.md alone.
// Each test holds one rule the brief states in one sentence that the hidden and quality sets do not check, and
// quotes that sentence. Proven both ways by `scripts/bench/check_added_tests.py web-todo` (capability-breaks.json).
// Scored apart from the hidden tests; never shown to the harness.
import { test, expect } from '@playwright/test';

async function add(page, title, description = '') {
  await page.getByLabel('Title', { exact: true }).fill(title);
  if (description) await page.getByLabel('Description', { exact: true }).fill(description);
  await page.getByRole('button', { name: 'Add task', exact: true }).click();
}

const item = (page, title) => page.getByRole('listitem').filter({ hasText: title });
const show = (page, name) => page.getByRole('button', { name, exact: true }).click();

test.beforeEach(async ({ page }) => {
  await page.goto('/');
});

// The hidden tests mark one task alone; a mark that lands on the wrong task, or on every task, passes them.
// Brief: "Each task has a checkbox labelled "Done" that marks it complete or incomplete."
test('marking one task done leaves the other tasks as they were', async ({ page }) => {
  await add(page, 'Alpha job');
  await add(page, 'Bravo job');
  await add(page, 'Charlie job');
  await item(page, 'Bravo job').getByLabel('Done').check();
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    await expect(item(page, 'Alpha job').getByLabel('Done')).not.toBeChecked();
    await expect(item(page, 'Bravo job').getByLabel('Done')).toBeChecked();
    await expect(item(page, 'Charlie job').getByLabel('Done')).not.toBeChecked();
  }
});

// Under a filter a task's place in the shown list differs from its place among all tasks; the mark must still reach
// the task it belongs to. The hidden set checks only the Active side, with one task.
// Brief: "Each task has a checkbox labelled "Done" that marks it complete or incomplete."
test('a task marked incomplete while filtered to completed leaves the completed list', async ({ page }) => {
  await add(page, 'Still open');
  await add(page, 'Reopen me');
  await item(page, 'Reopen me').getByLabel('Done').check();
  await show(page, 'Completed');
  await expect(item(page, 'Still open')).toHaveCount(0);
  // A click, not uncheck(): the item may leave the list the moment it is open again.
  await item(page, 'Reopen me').getByLabel('Done').click();
  await expect(item(page, 'Reopen me')).toHaveCount(0);
  await show(page, 'Active');
  await expect(item(page, 'Reopen me')).toHaveCount(1);
  await expect(item(page, 'Still open')).toHaveCount(1);
});

// Brief: "Each task has a button named "Delete" that removes it."
test('deleting a task under a filter removes that task and no other', async ({ page }) => {
  await add(page, 'Stays open');
  await add(page, 'Goes away');
  await item(page, 'Goes away').getByLabel('Done').check();
  await show(page, 'Completed');
  await item(page, 'Goes away').getByRole('button', { name: 'Delete', exact: true }).click();
  await show(page, 'All');
  await expect(item(page, 'Goes away')).toHaveCount(0);
  await expect(item(page, 'Stays open')).toHaveCount(1);
  await page.reload();
  await expect(item(page, 'Goes away')).toHaveCount(0);
  await expect(item(page, 'Stays open')).toHaveCount(1);
});

// Brief: "It shows a text field labelled "Edit title" and a button named "Save" that saves the new title."
test('editing a task under a filter renames that task and no other', async ({ page }) => {
  await add(page, 'Untouched');
  await add(page, 'Rename me');
  await item(page, 'Rename me').getByLabel('Done').check();
  await show(page, 'Completed');
  await item(page, 'Rename me').getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByLabel('Edit title').fill('Fresh name');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await show(page, 'All');
  await expect(item(page, 'Fresh name')).toHaveCount(1);
  await expect(item(page, 'Rename me')).toHaveCount(0);
  await expect(item(page, 'Untouched')).toHaveCount(1);
  await page.reload();
  await expect(item(page, 'Fresh name')).toHaveCount(1);
  await expect(item(page, 'Untouched')).toHaveCount(1);
});

// An edit saves a new title; the task is still the same task, so it still shows the description it was added with.
// Brief: "Each task is an item of a list and shows its title and description."
test('an edited task still shows its description', async ({ page }) => {
  await add(page, 'Draft heading', 'Keep this note');
  await item(page, 'Draft heading').getByRole('button', { name: 'Edit', exact: true }).click();
  await page.getByLabel('Edit title').fill('Final heading');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  await expect(item(page, 'Final heading')).toContainText('Keep this note');
  await page.reload();
  await expect(item(page, 'Final heading')).toContainText('Keep this note');
});

// Deleting one task removes it alone: the tasks after it keep their own Done marks, before and after a reload.
// Brief: "Each task has a button named "Delete" that removes it."
test('deleting a task leaves the other tasks with their own done marks', async ({ page }) => {
  await add(page, 'Delete first');
  await add(page, 'Open second');
  await add(page, 'Done third');
  await item(page, 'Done third').getByLabel('Done').check();
  await item(page, 'Delete first').getByRole('button', { name: 'Delete', exact: true }).click();
  for (const reload of [false, true]) {
    if (reload) await page.reload();
    await expect(item(page, 'Delete first')).toHaveCount(0);
    await expect(item(page, 'Open second').getByLabel('Done')).not.toBeChecked();
    await expect(item(page, 'Done third').getByLabel('Done')).toBeChecked();
  }
});
