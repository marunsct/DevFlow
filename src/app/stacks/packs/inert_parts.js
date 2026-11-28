async (browser, address) => {
  const CONTROLS = 'button, [role=button], [role=tab], [role=menuitem], [role=switch]';
  const found = [];
  const seen = { events: 0 };
  let page = null;
  const open = async () => {
    if (page) await page.close().catch(() => {});
    page = await browser.newPage();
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
  };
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
  await open();
  const quiet = await state();
  if (await changedSince(quiet)) return found;  // a page that changes by itself cannot be read this way
  const indices = await page.evaluate((selector) => [...document.querySelectorAll(selector)]
    .map((control, index) => (control.children.length ? index : -1)).filter((index) => index >= 0), CONTROLS);
  for (const index of indices.slice(0, 8)) {
    if (found.length >= 3) break;
    const point = await page.evaluate(([selector, index]) => {
      const control = document.querySelectorAll(selector)[index];
      if (!control || control.disabled || control.getAttribute('aria-disabled') === 'true') return null;
      const shown = (el) => {
        const box = el.getBoundingClientRect();
        const style = getComputedStyle(el);
        return box.width > 0 && box.height > 0 && style.visibility !== 'hidden' && style.display !== 'none';
      };
      if (!shown(control)) return null;
      control.scrollIntoView({ block: 'center', inline: 'center' });
      const name = (el) => String(el.getAttribute('aria-label') || el.textContent || '').trim().replace(/\s+/g, ' ')
        .slice(0, 40);
      for (const part of control.querySelectorAll('*')) {
        // A control inside a control is pressed for itself, not as a part of the one around it.
        if (!shown(part) || part.matches(`a, input, select, textarea, label, ${selector}`)) continue;
        const box = part.getBoundingClientRect();
        const x = box.left + box.width / 2;
        const y = box.top + box.height / 2;
        const hit = document.elementFromPoint(x, y);
        if (hit && part.contains(hit)) {
          return { x, y, control: name(control) || control.tagName.toLowerCase(),
            part: name(part) || part.tagName.toLowerCase() };
        }
      }
      return null;
    }, [CONTROLS, index]).catch(() => null);
    if (!point) continue;
    const before = await state();
    await page.mouse.click(point.x, point.y);
    // A part that acts leaves the page changed; the next control is read on the page as it now is.
    if (await changedSince(before)) {
      if (page.url() !== before.url) await open();
      continue;
    }
    const pressed = await state();
    await page.evaluate(([selector, index]) => document.querySelectorAll(selector)[index].click(), [CONTROLS, index])
      .catch(() => {});
    if (await changedSince(pressed)) {
      found.push(`"${point.control}": a press on its "${point.part}" does nothing, while a press on the control `
        + 'itself changes the page');
      if (page.url() !== pressed.url) await open();
    }
  }
  await page.close().catch(() => {});
  return found;
}
