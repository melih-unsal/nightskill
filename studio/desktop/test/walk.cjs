// What a person does in the first five minutes, on a page of the app: the first start, taking a flow, running it, a table of it.
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const LINK = fs.readFileSync(path.join(__dirname, 'practice-link.txt'), 'utf8').trim();

/** The flow as it was learned when the button had another name: for the flow the site has changed. */
function rename(data, from, to) {
  const called = new RegExp(`name: (''|"|')${from}\\1`), read = f => fs.readFileSync(f, 'utf8');
  const all = fs.readdirSync(data, { recursive: true }).map(f => path.join(data, String(f))).filter(f => /\.yaml$/.test(f) && called.test(read(f)));
  assert.equal(all.length, 1, `one flow with ${from}`);
  fs.writeFileSync(all[0], read(all[0]).replace(called, (_, mark) => `name: ${mark}${to}${mark}`));
}

async function walk(page, { shots = '', table = '', data = '' } = {}) {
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
  if (data) {
    // The button is not there any more: the app sees it, asks, and goes on after a yes.
    const run = async () => {
      await page.getByRole('tab', { name: 'Once' }).click();
      await page.getByLabel('Name', { exact: true }).fill('Gus Fry');
      await page.getByLabel('Email', { exact: true }).fill('gus@example.com');
      await page.getByRole('button', { name: 'Run', exact: true }).click();
    };
    rename(data, 'Save', 'Save it');
    await run();
    const ask = page.getByRole('dialog', { name: 'Shall I repair this step?' });
    await ask.getByText('It looks like it is called "Save" now').waitFor({ timeout: 60_000 });
    await ask.getByRole('img').waitFor();
    await ask.getByRole('switch', { name: /Repair by itself/ }).check();
    await shot('5-repair');
    await ask.getByRole('button', { name: 'Yes, repair it and go on' }).click();
    await page.locator('.ended.done').waitFor({ timeout: 60_000 });
    assert.equal(await ask.count(), 0);
    // From now on it does not ask.
    rename(data, 'Save', 'Save it');
    await run();
    await page.getByText('Repaired by itself: "Save it" is "Save" now.').waitFor({ timeout: 60_000 });
    await shot('6-by-itself');
    await page.getByRole('button', { name: 'Settings' }).click();
    assert.equal(await page.getByRole('switch', { name: /Repair by itself/ }).isChecked(), true);
  }
  await page.getByRole('button', { name: 'Assistants' }).click();
  await page.getByText('Claude Code', { exact: true }).waitFor();
  await page.getByRole('button', { name: 'History' }).click();
  await page.locator('.runs .dot.done').first().waitFor();
  }
}
module.exports = { walk };
