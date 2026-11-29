async (browser, address) => {
  const CONTROLS = 'button, [role=button], [role=tab], [role=menuitem], [role=switch]';
  const FIELDS = 'input:not([type]), input[type=text], input[type=search], textarea';
  const MOST_PRESSED = 8;
  const MOST_FOUND = 3;
  const found = [];
  const seen = { events: 0 };
  // A control is pressed once, by what it is called: a control each record repeats is the same control.
  const pressed = new Set();
  let page = null;
  let filled = false;
  // Every change the page makes or asks for: its document, a request, a dialog, a new window, an address.
  const state = async () => ({
    url: page.url(),
    events: seen.events,
    changes: await page.evaluate(() => (typeof window.__changes === 'number' ? window.__changes : -1)).catch(() => -1),
  });
  const changedSince = async (before) => {
    await page.waitForTimeout(350);
    const now = await state();
    return now.url !== before.url || now.events !== before.events || now.changes !== before.changes || now.changes < 0;
  };
  // The page as it settles after it loads: controls a page draws once its data has come are read too. A page that is
  // still changing after a few looks changes by itself and cannot be read this way.
  const settled = async () => {
    for (let look = 0; look < 5; look += 1) {
      if (!(await changedSince(await state()))) return true;
    }
    return false;
  };
  const open = async () => {
    if (page) await page.close().catch(() => {});
    page = await browser.newPage();
    filled = false;
    // What the probe does never changes what the product stores: only reads reach its server.
    await page.route('**/*', (route) => (['GET', 'HEAD'].includes(route.request().method())
      ? route.continue() : route.abort()).catch(() => {}));
    page.on('dialog', (dialog) => { seen.events += 1; dialog.dismiss().catch(() => {}); });
    page.on('popup', (popup) => { seen.events += 1; popup.close().catch(() => {}); });
    page.on('request', () => { seen.events += 1; });
    await page.goto(address, { waitUntil: 'load', timeout: 10_000 });
    await page.waitForTimeout(300);
    await page.evaluate(() => {
      window.__changes = 0;
      new MutationObserver((list) => { window.__changes += list.length; })
        .observe(document, { subtree: true, childList: true, attributes: true, characterData: true });
    });
    return settled();
  };
  // The next control with parts of its own not pressed yet, on the page as it is now: its index, its name, and where
  // its first part a press lands on is; null when there is none.
  const next = () => page.evaluate(([selector, done]) => {
    const shown = (el) => {
      const box = el.getBoundingClientRect();
      const style = getComputedStyle(el);
      return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
    };
    const name = (el) => String(el.getAttribute('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' ')
      .slice(0, 40);
    const controls = [...document.querySelectorAll(selector)];
    for (const [index, control] of controls.entries()) {
      // A count in its name is not the control's: `All (2)` after a record is added is the `All (0)` pressed before.
      const called = `${control.tagName.toLowerCase()}|${name(control).replace(/\d+/g, '#')}`;
      if (done.includes(called) || !control.children.length) continue;
      if (control.disabled || control.getAttribute('aria-disabled') === 'true' || !shown(control)) continue;
      control.scrollIntoView({ block: 'center', inline: 'center' });
      for (const part of control.querySelectorAll('*')) {
        // A control inside a control is pressed for itself, not as a part of the one around it.
        if (!shown(part) || part.matches(`a, input, select, textarea, label, ${selector}`)) continue;
        const box = part.getBoundingClientRect();
        const x = box.left + box.width / 2;
        const y = box.top + box.height / 2;
        const hit = document.elementFromPoint(x, y);
        if (hit && part.contains(hit)) {
          return { index, called, x, y, control: name(control) || control.tagName.toLowerCase(),
            part: name(part) || part.tagName.toLowerCase() };
        }
      }
    }
    return null;
  }, [CONTROLS, [...pressed]]).catch(() => null);
  // A record added the way a person adds one, so the controls each record shows are there to press: each empty text
  // field filled with a word, then Enter in the last, or its form sent. Only once a page; nothing reaches the server.
  const addARecord = async () => {
    filled = true;
    const fields = [];
    for (const field of await page.$$(FIELDS)) {
      if (await field.isVisible().catch(() => false) && await field.isEditable().catch(() => false)
          && !(await field.inputValue().catch(() => 'x'))) fields.push(field);
    }
    if (!fields.length) return false;
    for (const field of fields.slice(0, 3)) await field.fill('Probe entry').catch(() => {});
    const last = fields[Math.min(fields.length, 3) - 1];
    const before = await state();
    await last.press('Enter').catch(() => {});
    if (!(await changedSince(before))) {
      await last.evaluate((el) => el.form?.requestSubmit?.()).catch(() => {});
      await page.waitForTimeout(350);
    }
    // A form sent to an address of its own leaves the page: it is opened again, as it was, with no record added.
    if (page.url() !== before.url) {
      const read = await open();
      filled = true;
      return read;
    }
    return settled();
  };
  if (!(await open())) return found;  // a page that changes by itself cannot be read this way
  for (let step = 0; step < MOST_PRESSED * 2 && pressed.size < MOST_PRESSED && found.length < MOST_FOUND; step += 1) {
    const point = await next();
    if (!point) {
      // The controls a page shows once it holds a record: added once, and the page read again.
      if (filled || !(await addARecord())) break;
      continue;
    }
    pressed.add(point.called);
    const before = await state();
    await page.mouse.click(point.x, point.y);
    // A part that acts leaves the page changed; the next control is read on the page as it now is.
    if (await changedSince(before)) {
      if (page.url() !== before.url && !(await open())) break;
      continue;
    }
    const still = await state();
    await page.evaluate(([selector, index]) => document.querySelectorAll(selector)[index]?.click(), [CONTROLS, point.index])
      .catch(() => {});
    if (await changedSince(still)) {
      found.push(`"${point.control}": a press on its "${point.part}" does nothing, while a press on the control `
        + 'itself changes the page');
      if (page.url() !== still.url && !(await open())) break;
    }
  }
  await page.close().catch(() => {});
  return found;
}
