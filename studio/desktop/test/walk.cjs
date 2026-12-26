// What a person does in the first five minutes, on a page of the app: the first start, taking a flow, running it, a table of it.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const LINK = fs.readFileSync(path.join(__dirname, 'practice-link.txt'), 'utf8').trim();

async function walk(page, { shots = '', table = '' } = {}) {
  const shot = async name => { if (shots) await page.screenshot({ path: path.join(shots, `${name}.png`) }); };
  page.setDefaultTimeout(20_000);
  try { await steps(); } catch (e) { await shot('failed'); throw new Error(`${e.message}\nThe page says: ${(await page.locator('body').innerText().catch(() => '')).slice(0, 1500)}`); }

  async function steps() {
  await page.waitForSelector('.welcome');
  await page.getByRole('tab', { name: 'English' }).click();
  await shot('1-welcome');
  await page.getByRole('button', { name: 'Start', exact: true }).click();
  await page.getByRole('heading', { name: 'Which boring job should I take over?' }).waitFor();
  await shot('2-home');
  await page.evaluate(() => { location.hash = '/open'; });
  await page.getByLabel('Have a link? Paste it here').fill(LINK);
  await page.getByRole('button', { name: 'Look at it' }).click();
  await page.getByRole('button', { name: 'Keep this flow' }).click();
  await page.getByRole('heading', { name: 'Add a customer' }).waitFor();
  await page.getByLabel('Name', { exact: true }).fill('Bo Lee');
  await page.getByLabel('Email', { exact: true }).fill('bo@example.com');
  await page.getByRole('button', { name: 'Run', exact: true }).click();
  await page.locator('.ended').waitFor({ timeout: 60_000 });
  await shot('3-ran');
  assert.match(await page.locator('.ended').innerText(), /^Done/, await page.locator('.ended').innerText());
  // Who left the counting off is asked once more now. The answer is no: nothing of this walk is ever sent.
  const ask = page.getByRole('region', { name: 'It worked. May nightskill count how it goes?' });
  await ask.waitFor();
  await shot('3-asked');
  await ask.getByRole('button', { name: 'No', exact: true }).click();
  await ask.waitFor({ state: 'detached' });
  if (table) {
    await page.getByRole('tab', { name: 'Table' }).click();
    await page.evaluate(file => { window.pickedForTest = file; }, table);
    await page.getByText('Choose a CSV or Excel file').click();
    await page.getByRole('button', { name: 'Run all 3 rows' }).click();
    await page.getByText('3 of 3 rows done').waitFor({ timeout: 60_000 });
    await shot('4-table');
  }
  assert.equal(await page.locator('.survey').count(), 0, 'nothing else is asked after a no');
  await page.getByRole('button', { name: 'Assistants' }).click();
  await page.getByText('Claude Code', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'History' }).click();
  await page.locator('.runs .dot.done').first().waitFor();
  }
}
module.exports = { walk };
