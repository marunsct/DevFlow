"""What every JavaScript pack shares: node:test units and Playwright acceptance runs."""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from pathlib import Path

#: The Playwright release whose browser build the image installs. A different
#: version looks for a browser build that is not there.
PLAYWRIGHT = "1.64.0"

#: The accessibility engine the page probe runs (`page_check`). A dev
#: dependency only: it is test setup, never shipped, and a brief's "no external
#: dependencies" constrains what ships (`app.agents.brief_constraints`).
AXE_CORE = "4.14.0"

#: The unit test files: Node's own test-file names, anywhere under `tests/`, as
#: a pattern Node expands itself - quoted, so no shell expands it first. Node 22
#: and later load a directory given to `--test` as a module and fail before a
#: test runs, so `tests/` itself cannot be named the way Node 20 allowed.
UNIT_FILES = "'tests/**/{test,test-*,*[._-]test}.{js,mjs,cjs}'"

#: Every test of Node's own runner fails at 5 seconds, the limit Jest and Vitest give a unit test: measured on one run,
#: a unit test whose promise never settled held `node --test` until the sandbox's five-minute limit, on every unit run
#: the harness made. It was 20 seconds until a service run's test helper declared a request body and never sent it
#: (LF.1640): twenty-five tests that posted each waited out the 20 seconds, one after another, and every unit run
#: was ended at the five-minute limit with no report written.
TEST_TIMEOUT = "--test-timeout=5000"
#: The run ends once its tests have, whatever they left open (LF.1640): without it, a server a test started and never
#: closed kept `node --test` running after its last test until the sandbox's limit, and its report was never written.
#: Node 22 and later; the report is written whole first.
UNTIL_ITS_TESTS_END = "--test-force-exit"
#: Both, as each pack's `node --test` unit script names them.
TEST_LIMITS = f"{TEST_TIMEOUT} {UNTIL_ITS_TESTS_END}"
#: The test files run in the runner's own process, not one child process each (LF.2186). With `--test-force-exit`,
#: each child exits as soon as its last test ends, before all of its results have reached the runner: measured on Node
#: 24, a command-line program's acceptance file of 33 tests was reported as 20 to 33 of them, run to run, the report
#: whole and its own totals agreeing - so the 13 it lost read "never ran" and the suite went back to its writers for
#: five rounds over tests that were right. In one process nothing is lost (15 of 15 runs whole) and an open server
#: still ends the run.
IN_THE_RUNNER_S_PROCESS = "--test-isolation=none"
#: An acceptance test meets the product as its user does - a program started as its own process - and keeps the
#: 20 seconds; it ends with its tests too, every result reported.
ACCEPTANCE_TEST_LIMITS = f"--test-timeout=20000 {UNTIL_ITS_TESTS_END} {IN_THE_RUNNER_S_PROCESS}"

UNIT_SCRIPT = (
    f"mkdir -p test-results && node --test {TEST_LIMITS} --test-reporter=spec --test-reporter-destination=stdout "
    f"--test-reporter=junit --test-reporter-destination=test-results/unit.xml {UNIT_FILES}"
)

GITIGNORE = """node_modules/
test-results/
playwright-report/
data/
"""

INSTALL = (("npm", "install", "--no-audit", "--no-fund"),)
UNIT_TEST = ("npm", "test")
ACCEPTANCE_TEST = ("npm", "run", "test:acceptance")


def playwright_selection(argv: Sequence[str], due: Sequence[str], files: Sequence[str]) -> tuple[str, ...] | None:
    """The suite's command asking Playwright for the tests whose titles carry `due`, or None.

    Playwright runs its files in its own order, so `files` is not used; a command other than the pack's own, or no id
    to ask for, is left to run whole.
    """
    from app.acceptance.junit import pattern_for  # noqa: PLC0415 - the id grammar is the suite's

    pattern = pattern_for(due, "js")
    if not pattern or tuple(argv[:3]) != ACCEPTANCE_TEST:
        return None
    # `/.../i`: Playwright reads a slashed pattern with its own flags, ignoring case as the harness reads ids.
    return (*argv, *(() if "--" in argv else ("--",)), "--grep", f"/{pattern}/i")


def playwright_exclusion(argv: Sequence[str], names: Sequence[str]) -> tuple[str, ...] | None:
    """The suite's command asking Playwright for every test but those titled `names`, or None."""
    titles = [name for name in dict.fromkeys(names) if name.strip()]
    if not titles or tuple(argv[:3]) != ACCEPTANCE_TEST or "--grep-invert" in argv:
        return None
    pattern = "|".join(re.sub(r"[\\^$.*+?()[\]{}|/]", lambda m: "\\" + m.group(0), title) for title in titles)
    return (*argv, *(() if "--" in argv else ("--",)), "--grep-invert", f"/{pattern}/")

#: The Node.js major version the harness's own image runs, so CI tests the
#: product on the runtime it was built and tested on.
NODE_MAJOR = "24"

CI_SETUP = (
    "      - uses: actions/setup-node@v4\n"
    "        with:\n"
    f"          node-version: {NODE_MAJOR}",
)

#: Playwright's browser build, which the harness's image already has and a CI
#: runner does not. Only for packs whose acceptance tests drive a page.
CI_BROWSERS = ("npx playwright install --with-deps chromium",)


def service_dockerfile(start: str, port: int = 3000) -> str:
    """A container for a Node.js service, started the way its `start` script starts it.

    Dependencies are installed before the source is copied, so a change to the
    code does not reinstall them; it runs as the image's unprivileged `node`
    user; and it listens on every interface (`HOST`), which inside a container
    is the only way anything reaches it. Configuration comes from the
    environment the service already reads - `PORT`, `DATA_DIR` - never a
    credential written into the file.
    """
    argv = ", ".join(f'"{part}"' for part in start.split())
    return (
        "# {{title}}: build with `docker build -t {{project}} .`, run with\n"
        f"# `docker run -p {port}:{port} -v {{{{project}}}}-data:/app/data {{{{project}}}}`.\n"
        f"FROM node:{NODE_MAJOR}-slim\n"
        f"ENV NODE_ENV=production HOST=0.0.0.0 PORT={port} DATA_DIR=/app/data\n"
        "WORKDIR /app\n"
        "COPY package.json package-lock.json* ./\n"
        "RUN npm install --omit=dev --no-audit --no-fund\n"
        "COPY . .\n"
        "RUN mkdir -p /app/data && chown -R node:node /app/data\n"
        "USER node\n"
        f"EXPOSE {port}\n"
        f"CMD [{argv}]\n"
    )


DOCKERIGNORE = """node_modules/
test-results/
playwright-report/
data/
tests/
acceptance/
.git/
*.log
"""


#: Where the page check writes what the page reported, relative to the project.
PAGE_LOAD_REPORT = "test-results/page-load.json"

#: What the page check measures of the rendered page at the width it is at, for a reviewer that cannot see it (plan
#: SP.4, `app.agents.page_facts`): the text colours on their backgrounds with their contrast ratios, what sticks out
#: past the viewport, the stylesheet rules that match no element, the rules that take the focus outline away and the
#: form fields with no label. A browser function, run by `page.evaluate`; it names no product and no framework.
PAGE_FACTS = r"""() => {
  const width = window.innerWidth;
  const clip = (value, most) => String(value || '').replace(/\s+/g, ' ').trim().slice(0, most);
  const named = (el) => {
    let what = el.tagName.toLowerCase();
    if (el.id) what += '#' + el.id;
    else if (typeof el.className === 'string' && el.className.trim()) {
      what += '.' + el.className.trim().split(/\s+/).slice(0, 2).join('.');
    }
    const text = clip(el.getAttribute('aria-label') || el.textContent, 30);
    return text ? `${what} "${text}"` : what;
  };
  const shown = (el) => {
    const box = el.getBoundingClientRect();
    const style = getComputedStyle(el);
    return box.width > 1 && box.height > 1 && style.visibility !== 'hidden' && style.display !== 'none';
  };
  // Any colour the browser computes - rgb, oklch, color() - read back as sRGB through a one-pixel canvas.
  const canvas = document.createElement('canvas');
  canvas.width = 1;
  canvas.height = 1;
  const pen = canvas.getContext('2d', { willReadFrequently: true });
  const rgba = (colour) => {
    pen.clearRect(0, 0, 1, 1);
    pen.fillStyle = 'rgba(0, 0, 0, 0)';
    pen.fillStyle = colour;
    pen.fillRect(0, 0, 1, 1);
    const [r, g, b, a] = pen.getImageData(0, 0, 1, 1).data;
    return [r, g, b, a / 255];
  };
  const over = (top, bottom) => [0, 1, 2].map((i) => top[i] * top[3] + bottom[i] * (1 - top[3]));
  const backdrop = (el) => {
    const layers = [];
    for (let node = el; node && node.nodeType === 1; node = node.parentElement) {
      const style = getComputedStyle(node);
      if (style.backgroundImage && style.backgroundImage !== 'none') return null;
      const colour = rgba(style.backgroundColor);
      if (colour[3] > 0) layers.push(colour);
      if (colour[3] >= 1) break;
    }
    let base = [255, 255, 255];
    for (const layer of layers.reverse()) base = over(layer, base);
    return base;
  };
  const luminance = (rgb) => {
    const [r, g, b] = rgb.map((c) => {
      const s = c / 255;
      return s <= 0.03928 ? s / 12.92 : ((s + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const hex = (rgb) => '#' + rgb.map((c) => Math.round(c).toString(16).padStart(2, '0')).join('');
  const everything = [...document.body.querySelectorAll('*')];
  const pairs = new Map();
  const withText = everything.filter((el) => [...el.childNodes].some((n) => n.nodeType === 3 && n.textContent.trim()));
  for (const el of withText.slice(0, 600)) {
    if (!shown(el)) continue;
    const style = getComputedStyle(el);
    const back = backdrop(el);
    if (!back) continue;
    const fore = over(rgba(style.color), back);
    const one = luminance(fore);
    const two = luminance(back);
    const ratio = (Math.max(one, two) + 0.05) / (Math.min(one, two) + 0.05);
    const size = parseFloat(style.fontSize) || 16;
    const large = size >= 24 || (Number(style.fontWeight) >= 700 && size >= 18.66);
    const needed = large ? 3 : 4.5;
    const key = `${hex(fore)} on ${hex(back)}`;
    const pair = pairs.get(key) || {
      text: hex(fore), background: hex(back), ratio: Math.round(ratio * 100) / 100, count: 0, below: 0, example: named(el),
    };
    pair.count += 1;
    if (ratio < needed && needed > pair.below) {
      pair.below = needed;
      pair.example = named(el);
    }
    pairs.set(key, pair);
  }
  const colours = [...pairs.values()]
    .sort((a, b) => (b.below > 0) - (a.below > 0) || b.count - a.count)
    .slice(0, 8);
  // What sticks out past the viewport: the outermost element that does, not everything inside it.
  const fits = (el) => {
    const box = el.getBoundingClientRect();
    return box.right <= width + 1 && box.left >= -1;
  };
  const scrolledInside = (el) => {
    for (let node = el.parentElement; node && node !== document.body; node = node.parentElement) {
      if (getComputedStyle(node).overflowX !== 'visible') return true;
    }
    return false;
  };
  const overflowing = [document.body, ...everything]
    .filter((el) => shown(el) && !fits(el) && el.getBoundingClientRect().right > 0
      && (!el.parentElement || fits(el.parentElement)) && !scrolledInside(el))
    .slice(0, 5)
    .map((el) => `${named(el)} reaches ${Math.round(el.getBoundingClientRect().right)}px`);
  // Stylesheet rules that match no element as the page first loads, and those that take the focus outline away.
  const rules = [];
  const walk = (list) => {
    for (const rule of list) {
      if (rule.selectorText !== undefined && rule.style) rules.push(rule);
      else if (rule.cssRules) walk(rule.cssRules);
    }
  };
  for (const sheet of document.styleSheets) {
    try {
      walk(sheet.cssRules);
    } catch (error) {
      // Another origin's stylesheet cannot be read.
    }
  }
  const parts = (selector) => {
    const out = [];
    let depth = 0;
    let start = 0;
    for (let i = 0; i < selector.length; i += 1) {
      const c = selector[i];
      if (c === '(') depth += 1;
      else if (c === ')') depth -= 1;
      else if (c === ',' && depth === 0) {
        out.push(selector.slice(start, i));
        start = i + 1;
      }
    }
    out.push(selector.slice(start));
    return out;
  };
  const bare = (selector) => selector.replace(/::?[a-zA-Z-]+(\((?:[^()]|\([^()]*\))*\))?/g, '').trim();
  const matches = (selector) => {
    const plain = bare(selector);
    if (!plain || /^[>+~]|[>+~]$/.test(plain)) return true;
    try {
      return Boolean(document.querySelector(plain));
    } catch (error) {
      return true;
    }
  };
  const unmatched = rules.filter((rule) => !parts(rule.selectorText).some(matches));
  const outlineRemoved = rules
    .filter((rule) => rule.style.outlineStyle === 'none' || /^(none|0(px)?)$/.test(String(rule.style.outline || '').trim())
      || /^0(px)?$/.test(String(rule.style.outlineWidth || '').trim()))
    .map((rule) => clip(rule.selectorText, 80))
    .slice(0, 5);
  // Form fields a screen reader cannot name: no label, no aria-label or aria-labelledby, no title.
  const field = (el) => {
    const type = el.getAttribute('type');
    const name = el.getAttribute('name') || el.id;
    return `${el.tagName.toLowerCase()}${type ? `[type=${type}]` : ''}${name ? ` "${clip(name, 30)}"` : ''}`;
  };
  const unlabelled = [...document.querySelectorAll('input, select, textarea')]
    .filter((el) => shown(el) && !['hidden', 'submit', 'reset', 'image'].includes(
      String(el.getAttribute('type') || '').toLowerCase()))
    .filter((el) => !(el.labels && [...el.labels].some((label) => label.textContent.trim()))
      && !clip(el.getAttribute('aria-label'), 80) && !clip(el.getAttribute('title'), 80)
      && !String(el.getAttribute('aria-labelledby') || '').split(/\s+/)
        .some((id) => id && document.getElementById(id) && document.getElementById(id).textContent.trim()))
    .slice(0, 6)
    .map((el) => {
      const placeholder = clip(el.getAttribute('placeholder'), 40);
      return placeholder ? `${field(el)} has only its placeholder "${placeholder}"` : `${field(el)} has no label`;
    });
  // The custom properties the loaded stylesheets declare: whether the pack's tokens reached the page (plan PQ.5).
  const declared = [...new Set(rules.flatMap((rule) => [...rule.style].filter((name) => name.startsWith('--'))))]
    .slice(0, 80);
  return {
    width,
    pageWider: Math.max(0, document.documentElement.scrollWidth - width),
    colours,
    overflowing,
    rules: rules.length,
    unmatched: unmatched.length,
    unmatchedExamples: unmatched.slice(0, 8).map((rule) => clip(rule.selectorText, 80)),
    outlineRemoved,
    unlabelled,
    declared,
  };
}"""

#: The control the Tab key has just reached, and whether it shows an outline or a ring; null when focus left the
#: page's controls. Run after each press of Tab by the page check (plan SP.4).
FOCUSED = r"""() => {
  const el = document.activeElement;
  if (!el || el === document.body || el === document.documentElement) return null;
  const style = getComputedStyle(el);
  const outline = style.outlineStyle !== 'none' && parseFloat(style.outlineWidth) > 0;
  const ring = Boolean(style.boxShadow) && style.boxShadow !== 'none';
  const text = String(el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder')
    || el.getAttribute('name') || el.id || '').replace(/\s+/g, ' ').trim().slice(0, 40);
  return { control: `${el.tagName.toLowerCase()} "${text}"`, seen: outline || ring };
}"""

#: The controls on the page whose inner parts do nothing when pressed, though the control itself acts: at most 3
#: findings like `"All": a press on its "(0)" does nothing, while a press on the control itself changes the page`.
#: Run by the page check on a page of its own with `(browser, address)`; see `page_check`.
#:
#: Measured on one run: a page's filter controls each showed a count in an element of its own (`All <span>(2)</span>`)
#: and one listener on their container acted only when the element pressed was the control itself. Where a press lands
#: depends on the fonts: in the run's browser it met the label, so every test passed; in the scorer's it met the count
#: and the filter never changed, so a hidden test failed. A person pressing the count gets nothing either way. Each
#: candidate part is pressed with the pointer at its centre, and only when that changes nothing is the control itself
#: activated (the event a listener on the control expects) to see whether it would have.
#: The probe is a script of its own, as `base_elements.css` is: it is read here and put into the page check.
INERT_PARTS = Path(__file__).with_name("inert_parts.js").read_text(encoding="utf-8").rstrip("\n")

#: The kept global setup of a pack whose product is a page. `%(page)s` is the
#: page's path. See `page_check`.
_PAGE_CHECK = """// Kept by the harness. Before any test runs, the page is loaded once with
// nothing driving it, and what it reports going wrong and what it shows are
// written down and printed: an error thrown while its scripts load stops all
// the code after it, and a control nothing renders is never there - either way
// every test fails with "element not found", which says nothing about why.
import { chromium } from '@playwright/test';
import { mkdirSync, writeFileSync } from 'node:fs';
import { createRequire } from 'node:module';
import { dirname, join } from 'node:path';

const NOT_THE_PRODUCT = /favicon\\.ico/;

// The page as it is while the requests its scripts make are held back, and as it is when they fail: each on a page
// of its own, so nothing here is reported as the page's own problem. `requests` counts what was held back; with
// none, the page asks for nothing as it loads and neither state can be shown this way.
async function statesOf(browser, address) {
  const states = { requests: 0 };
  const scripted = (request) => ['fetch', 'xhr'].includes(request.resourceType());
  const held = await browser.newPage();
  try {
    await held.route('**/*', async (route) => {
      if (!scripted(route.request())) return route.continue();
      states.requests += 1;
      await new Promise((resolve) => setTimeout(resolve, 2_500));
      return route.continue().catch(() => {});
    });
    await held.goto(address, { waitUntil: 'domcontentloaded', timeout: 10_000 });
    await held.waitForTimeout(600);
    states.busy = (await held.locator('body').ariaSnapshot({ timeout: 2_000 })).slice(0, 1_000);
  } finally {
    await held.close().catch(() => {});
  }
  if (!states.requests) return states;
  const failing = await browser.newPage();
  try {
    await failing.route('**/*', (route) => (scripted(route.request()) ? route.abort('failed') : route.continue()));
    await failing.goto(address, { waitUntil: 'load', timeout: 10_000 });
    await failing.waitForTimeout(600);
    states.failed = (await failing.locator('body').ariaSnapshot({ timeout: 2_000 })).slice(0, 1_000);
  } finally {
    await failing.close().catch(() => {});
  }
  return states;
}

export default async function pageCheck(config) {
  const baseURL = config.projects?.[0]?.use?.baseURL;
  if (!baseURL) return;
  const problems = [];
  let shows = '';
  // How the page sits on a phone, and how it looks: measured once here, so
  // every run of the suite records it. See `app.analysis.interface_checks`.
  const layout = {};
  // The page as text facts at each width, for a reviewer that cannot see it (`app.agents.page_facts`).
  const facts = {};
  const root = config.configFile ? dirname(config.configFile) : process.cwd();
  mkdirSync(join(root, 'test-results'), { recursive: true });
  const note = (text) => {
    if (problems.length < 20 && !problems.includes(text)) problems.push(text);
  };
  let browser;
  try {
    browser = await chromium.launch();
  } catch (error) {
    // Not the product's problem, and the tests will say so themselves.
    console.log(`The page check could not start a browser: ${String(error.message).split('\\n')[0]}`);
    return;
  }
  try {
    const page = await browser.newPage();
    page.on('pageerror', (error) => note(`uncaught error: ${error.message}`));
    page.on('console', (message) => {
      if (message.type() === 'error' && !message.text().startsWith('Failed to load resource')) {
        note(`console error: ${message.text()}`);
      }
    });
    page.on('requestfailed', (request) => {
      if (!NOT_THE_PRODUCT.test(request.url())) {
        note(`request failed: ${request.url()} (${request.failure()?.errorText})`);
      }
    });
    page.on('response', (response) => {
      if (response.status() >= 400 && !NOT_THE_PRODUCT.test(response.url())) {
        note(`HTTP ${response.status()} for ${response.url()}`);
      }
    });
    await page.goto(new URL('%(page)s', baseURL).href, { waitUntil: 'load', timeout: 10_000 });
    await page.waitForTimeout(500);
    // What a person opening the page sees, as the accessibility tree the
    // tests' locators search: a control a test cannot find is either absent
    // here or named differently here.
    shows = (await page.locator('body').ariaSnapshot({ timeout: 3_000 })).slice(0, 1_500);
    try {
      // What an accessibility engine finds on the page as it loads: only what
      // it calls serious or critical. axe-core is a dev dependency of the
      // project; without it this measures nothing and says nothing.
      const axe = createRequire(import.meta.url).resolve('axe-core/axe.min.js');
      await page.addScriptTag({ path: axe });
      layout.accessibility = await page.evaluate(async () => {
        const found = await window.axe.run(document, { resultTypes: ['violations'] });
        return found.violations
          .filter((rule) => rule.impact === 'serious' || rule.impact === 'critical')
          .slice(0, 10)
          .map((rule) => ({
            id: rule.id,
            impact: rule.impact,
            help: rule.help,
            count: rule.nodes.length,
            where: rule.nodes.slice(0, 3).map((node) => node.target.join(' ')),
            // What axe measured, element by element: for contrast, the two
            // colours, the ratio and the ratio needed. Without it one run's
            // fixers changed colours blind for three rounds.
            why: rule.nodes.slice(0, 3).map((node) => String(
              (node.any && node.any[0] && node.any[0].message) || node.failureSummary || '',
            ).replace(/\\s+/g, ' ').slice(0, 240)),
          }));
      });
    } catch (error) {
      // Not installed, or the page would not run it: nothing is said.
    }
    try {
      await page.setViewportSize({ width: 1280, height: 800 });
      await page.screenshot({ path: join(root, 'test-results/page-desktop.png'), fullPage: true });
      try {
        facts.desktop = await page.evaluate(%(facts)s);
      } catch (error) {
        // A fact that cannot be measured says nothing.
      }
      try {
        // The same facts in the dark colour scheme, which the pack's tokens declare (plan PQ.5).
        await page.emulateMedia({ colorScheme: 'dark' });
        await page.waitForTimeout(100);
        facts.dark = await page.evaluate(%(facts)s);
      } catch (error) {
        // A fact that cannot be measured says nothing.
      } finally {
        await page.emulateMedia({ colorScheme: 'light' }).catch(() => {});
      }
      await page.setViewportSize({ width: 375, height: 740 });
      await page.waitForTimeout(200);
      layout.phoneOverflow = await page.evaluate(
        () => Math.max(0, document.documentElement.scrollWidth - window.innerWidth),
      );
      // At a phone's width too: controls drawn over each other, and controls
      // too small to tap (WCAG 2.5.8: 24 by 24 CSS pixels). A model sees the
      // markup, never the rendered boxes; these are the boxes, measured.
      Object.assign(layout, await page.evaluate(() => {
        const name = (el) => (el.getAttribute('aria-label') || el.textContent || el.getAttribute('placeholder')
          || el.getAttribute('name') || el.id || '').trim().replace(/\\s+/g, ' ').slice(0, 40);
        const label = (el) => `${el.tagName.toLowerCase()} "${name(el)}"`;
        const controls = [...document.querySelectorAll('a[href], button, input:not([type=hidden]), select, textarea, [role=button]')]
          .filter((el) => { const r = el.getBoundingClientRect(); const s = getComputedStyle(el);
            return r.width > 0 && r.height > 0 && s.visibility !== 'hidden' && s.display !== 'none'; });
        const smallTargets = controls
          .filter((el) => !(el.tagName === 'A' && el.closest('p, li')))  // a link in running text is exempt
          .filter((el) => { const r = el.getBoundingClientRect(); return r.width < 24 || r.height < 24; })
          .slice(0, 5).map((el) => { const r = el.getBoundingClientRect();
            return `${label(el)} is ${Math.round(r.width)}x${Math.round(r.height)}px`; });
        const overlaps = [];
        for (let i = 0; i < controls.length && overlaps.length < 5; i += 1) {
          for (let j = i + 1; j < controls.length && overlaps.length < 5; j += 1) {
            const a = controls[i]; const b = controls[j];
            if (a.contains(b) || b.contains(a)) continue;
            const r = a.getBoundingClientRect(); const q = b.getBoundingClientRect();
            const w = Math.min(r.right, q.right) - Math.max(r.left, q.left);
            const h = Math.min(r.bottom, q.bottom) - Math.max(r.top, q.top);
            const smaller = Math.min(r.width * r.height, q.width * q.height);
            if (w > 0 && h > 0 && w * h >= 0.25 * smaller) overlaps.push(`${label(a)} and ${label(b)}`);
          }
        }
        return { smallTargets, overlaps };
      }));
      await page.screenshot({ path: join(root, 'test-results/page-phone.png'), fullPage: true });
      try {
        facts.phone = await page.evaluate(%(facts)s);
        facts.phone.shows = (await page.locator('body').ariaSnapshot({ timeout: 3_000 })).slice(0, 1_000);
      } catch (error) {
        // A fact that cannot be measured says nothing.
      }
      try {
        // Keyboard focus as a person moving through the page with Tab meets it.
        await page.setViewportSize({ width: 1280, height: 800 });
        facts.focus = [];
        for (let press = 0; press < 8; press += 1) {
          await page.keyboard.press('Tab');
          const reached = await page.evaluate(%(focused)s);
          if (!reached) break;
          if (!facts.focus.some((seen) => seen.control === reached.control)) facts.focus.push(reached);
        }
      } catch (error) {
        // A fact that cannot be measured says nothing.
      }
    } catch (error) {
      // A measurement that cannot be taken says nothing; the tests still run.
    }
    try {
      // What the page shows while its requests are on their way and when they fail (plan PQ.8).
      facts.states = await statesOf(browser, new URL('%(page)s', baseURL).href);
    } catch (error) {
      // A state that cannot be shown says nothing.
    }
    try {
      // The parts of a control that do nothing when pressed, though the control itself acts (LF.1690).
      layout.inertParts = await (%(inert)s)(browser, new URL('%(page)s', baseURL).href);
    } catch (error) {
      // A press that cannot be made says nothing.
    }
  } catch (error) {
    note(`the page did not load: ${String(error.message).split('\\n')[0]}`);
  } finally {
    await browser.close();
  }
  writeFileSync(join(root, '%(report)s'), JSON.stringify({ problems, shows, layout, facts }, null, 2));
  if (problems.length) {
    console.log(
      '\\nThe page reported these problems when it loaded, before any test touched it:\\n'
      + problems.map((problem) => `  - ${problem}`).join('\\n')
      + '\\nCode that throws while the page loads stops everything after it, so the tests '
      + 'then fail with "element not found". Fix these first.\\n',
    );
  }
  if (shows) {
    console.log(`\\nThe page, loaded with nothing driving it, shows:\\n${shows}\\n`);
  }
  if (layout.overlaps?.length || layout.smallTargets?.length) {
    console.log(
      '\\nAt a phone\\'s width (375px), measured in the browser:\\n'
      + (layout.overlaps || []).map((pair) => `  - drawn over each other: ${pair}`).join('\\n')
      + ((layout.overlaps || []).length && (layout.smallTargets || []).length ? '\\n' : '')
      + (layout.smallTargets || []).map((small) => `  - too small to tap (under 24x24px): ${small}`).join('\\n')
      + '\\n',
    );
  }
  if (layout.inertParts?.length) {
    console.log(
      '\\nPressed where a person may press them, these controls do nothing, though each acts when it is itself '
      + 'activated:\\n' + layout.inertParts.map((part) => `  - ${part}`).join('\\n') + '\\n',
    );
  }
  if (layout.accessibility?.length) {
    console.log(
      '\\nAn accessibility check of the page as it loads finds these serious or critical problems:\\n'
      + layout.accessibility
        .map((rule) => `  - ${rule.id} (${rule.impact}): ${rule.help} - ${rule.count} element(s), e.g. ${rule.where.join(', ')}`
          + (rule.why || []).filter(Boolean).map((why, i) => `\\n      ${rule.where[i] || ''}: ${why}`).join(''))
        .join('\\n')
      + '\\n',
    );
  }
}
"""


def page_check(page_path: str = "/") -> str:
    """The kept global setup that loads the page once and records what it reports.

    Measured on one run: the page threw `loadTasks(...).then is not a function`
    while its scripts loaded, so nothing rendered, and every test failed with
    "element not found". The stages after it edited labels and markup,
    because nothing they could run showed the error - an engineer would have
    seen it in the browser console at once. Playwright starts the
    server before its global setup, so this sees the product the tests see,
    and its output is in every run of the suite, the agents' and the
    harness's alike.

    It also records what the page shows - its accessibility tree, which is
    what the tests' locators search. On another run the page loaded cleanly
    and every test still waited for a field labelled "Title": the form was
    built by an `init()` nothing called. Six fix stages worked on unit-test
    setup instead, because "element not found" cannot tell an absent control
    from a misnamed one, and the page's own tree tells both at a glance.
    """
    return _PAGE_CHECK % {"page": page_path, "report": PAGE_LOAD_REPORT, "facts": PAGE_FACTS, "focused": FOCUSED,
                          "inert": INERT_PARTS}



def the_brief_s_start_or(command: str) -> str:
    """A service's server command for its suite: the project's `start.sh` when it has one, else `command`.

    The brief names the service by its `start.sh`; the suite started it by the
    pack's own command, so nothing ever ran the script the customer runs. One
    run's drafting rewrote it to a Python with none of the product's
    dependencies: the suite passed every test and the product would not start
    at all for anyone else.
    """
    return f"if [ -f start.sh ]; then exec sh start.sh; else {command}; fi"

#: Where the suite's server lives in a pack that gives each suite file a store of its own (`playwright_config`).
SUITE_SERVER_PATH = "scripts/suite-server.mjs"
#: The request header that names the suite file a request comes from.
SUITE_FILE_HEADER = "x-suite-file"

#: The kept suite server (review 2026-12-09 item 8). Measured on one medium run: every acceptance file ran against one
#: server and one store, so what one file left - its records, its sign-ins counted against a limit - changed what the
#: next file saw; the files that sorted later failed whole while the product was unchanged. Playwright has no start per
#: file, so each file is a project of its own that names its file on every request (`PER_FILE_PROJECTS`), and this
#: server, which Playwright starts in the product's place, passes each connection's bytes to the copy of the product
#: for that file. A copy for the next file is started while the current one serves, so no file waits for a start; a
#: product whose second copy cannot start (or stops by itself) shares one copy for the rest of the run, and says so.
SUITE_SERVER = r"""// Kept by the harness: the acceptance suite's server. Playwright starts it for every run of the suite; never start
// it yourself. It starts the product with the suite's own command and gives each suite file a copy of the product of
// its own, on an empty data folder: the configuration names the file on every request its tests make (the
// `x-suite-file` header), and the first request naming a new file goes to a fresh copy, started beforehand. A request
// naming no file goes to the copy in use. The bytes of every request and answer pass through untouched.
import { spawn } from 'node:child_process';
import fs from 'node:fs';
import net from 'node:net';

const COMMAND = process.env.SUITE_SERVER_COMMAND;
const readyPath = process.env.SUITE_SERVER_READY || '/';
const PORT = Number(process.env.PORT);
const dataRoot = process.env.DATA_DIR || 'data';
const WAIT_MS = Number(process.env.SUITE_SERVER_WAIT_MS || 60000);
const NAMED = /^x-suite-file:[ \t]*(.*?)[ \t]*$/im;

if (!COMMAND || !PORT) {
  console.error('suite-server: SUITE_SERVER_COMMAND and PORT are both needed');
  process.exit(2);
}

let made = 0;
let current = null;
let standby = Promise.resolve(null);
let perFile = true;
let claimed = null;
const seen = new Set();
const copies = new Set();

function freePort() {
  return new Promise((resolve, reject) => {
    const probe = net.createServer();
    probe.once('error', reject);
    probe.listen(0, '127.0.0.1', () => {
      const { port } = probe.address();
      probe.close(() => resolve(port));
    });
  });
}

async function answers(port) {
  try {
    const answer = await fetch(`http://127.0.0.1:${port}${readyPath}`, { signal: AbortSignal.timeout(2000) });
    await answer.arrayBuffer().catch(() => {});
    return answer.status >= 200 && answer.status < 404;
  } catch {
    return false;
  }
}

// Every process under `pid`, by each process's parent in /proc (Linux); elsewhere none, and only the copy itself is
// stopped.
function descendants(pid) {
  const children = new Map();
  let entries = [];
  try {
    entries = fs.readdirSync('/proc');
  } catch {
    return [];
  }
  for (const entry of entries) {
    if (!/^\d+$/.test(entry)) continue;
    try {
      const stat = fs.readFileSync(`/proc/${entry}/stat`, 'utf8');
      const parent = Number(stat.slice(stat.lastIndexOf(')') + 2).split(' ')[1]);
      children.set(parent, [...(children.get(parent) || []), Number(entry)]);
    } catch {
      // gone already
    }
  }
  const found = [];
  const walk = (parent) => {
    for (const child of children.get(parent) || []) {
      found.push(child);
      walk(child);
    }
  };
  walk(pid);
  return found;
}

function stop(copy) {
  if (!copy || copy.exited) return;
  copy.stopping = true;
  const pids = [...descendants(copy.child.pid), copy.child.pid];
  for (const pid of pids) {
    try { process.kill(pid, 'SIGTERM'); } catch { /* already gone */ }
  }
  setTimeout(() => {
    for (const pid of pids) {
      try { process.kill(pid, 'SIGKILL'); } catch { /* already gone */ }
    }
  }, 5000).unref();
}

function oneCopyFromHere(why) {
  if (!perFile) return;
  perFile = false;
  console.error(`suite-server: every suite file shares one copy of the product from here: ${why}`);
  standby.then(stop);
}

async function start() {
  const number = made++;
  const port = await freePort();
  const dataDir = number === 0 ? dataRoot : `${dataRoot}-file-${number}`;
  const child = spawn('sh', ['-c', COMMAND], {
    env: { ...process.env, PORT: String(port), DATA_DIR: dataDir, ...(number ? { SUITE_PAGE_BUILT: '1' } : {}) },
    stdio: ['ignore', 'inherit', 'inherit'],
  });
  const copy = { number, port, child, dataDir, exited: false, stopping: false };
  copies.add(copy);
  child.once('exit', (code, signal) => {
    copy.exited = true;
    copies.delete(copy);
    if (copy.stopping) return;
    if (copy === current) {
      // The copy in use stopped by itself: the suite's server ends with it, as the product alone did.
      for (const other of copies) stop(other);
      process.exit(code ?? 1);
    }
    oneCopyFromHere(`a fresh copy stopped by itself (code ${code}, signal ${signal})`);
  });
  const limit = number === 0 ? Infinity : WAIT_MS;
  copy.ready = (async () => {
    const deadline = Date.now() + limit;
    while (!copy.exited && Date.now() < deadline) {
      if (await answers(port)) return true;
      await new Promise((resolve) => setTimeout(resolve, 200));
    }
    return false;
  })();
  return copy;
}

async function choose(file) {
  await current.ready;
  if (!file || !perFile || file === claimed || seen.has(file)) return current;
  seen.add(file);
  if (claimed === null) {
    // The first file takes the copy the suite started with.
    claimed = file;
    return current;
  }
  const next = await standby;
  if (!next || !(await next.ready)) {
    stop(next);
    oneCopyFromHere('a fresh copy of the product did not answer');
    return current;
  }
  const done = current;
  current = next;
  claimed = file;
  stop(done);
  standby = start();
  return current;
}

let queue = Promise.resolve();
function route(file) {
  const chosen = queue.then(() => choose(file));
  queue = chosen.catch(() => {});
  return chosen;
}

const server = net.createServer((client) => {
  let buffered = Buffer.alloc(0);
  client.on('error', () => {});
  const onData = (chunk) => {
    buffered = Buffer.concat([buffered, chunk]);
    const end = buffered.indexOf('\r\n\r\n');
    if (end < 0 && buffered.length < 65536) return;
    client.pause();
    client.off('data', onData);
    const named = NAMED.exec(buffered.subarray(0, end < 0 ? buffered.length : end).toString('latin1'));
    route(named ? named[1] : '').then((copy) => {
      const upstream = net.connect(copy.port, '127.0.0.1');
      upstream.on('error', () => client.destroy());
      upstream.on('close', () => client.destroy());
      client.on('close', () => upstream.destroy());
      upstream.on('connect', () => {
        upstream.write(buffered);
        client.pipe(upstream);
        upstream.pipe(client);
        client.resume();
      });
    }, () => client.destroy());
  };
  client.on('data', onData);
});

function stopEverything() {
  for (const copy of copies) stop(copy);
}
process.once('exit', () => {
  for (const copy of copies) {
    try { process.kill(copy.child.pid, 'SIGKILL'); } catch { /* already gone */ }
  }
});
for (const signalName of ['SIGINT', 'SIGTERM']) {
  process.once(signalName, () => { stopEverything(); process.exit(0); });
}

current = await start();
standby = current.ready.then((ok) => (ok ? start() : null));
server.listen(PORT, '127.0.0.1');
"""

#: The configuration's part that makes each suite file a project of its own, naming its file on every request (with
#: `SUITE_SERVER`). A project's name is left empty, so no report or listing changes: Playwright gives each its own id.
PER_FILE_PROJECTS = r"""
// Each suite file is a project of its own that names its file on every request its tests make, so the suite's server
// (scripts/suite-server.mjs) gives each file a copy of the product with an empty data folder of its own.
function suiteFiles(folder, prefix = '') {
  let found = [];
  let entries = [];
  try {
    entries = fs.readdirSync(folder, { withFileTypes: true });
  } catch {
    return found;
  }
  for (const entry of entries) {
    if (entry.name === 'node_modules' || entry.name.startsWith('.')) continue;
    if (entry.isDirectory()) found = found.concat(suiteFiles(path.join(folder, entry.name), `${prefix}${entry.name}/`));
    else if (entry.name.endsWith('.spec.js')) found.push(`${prefix}${entry.name}`);
  }
  return found.sort();
}
const literally = (part) => part.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
const exactly = (file) => new RegExp('(^|[\\\\/])acceptance[\\\\/]' + file.split('/').map(literally).join('[\\\\/]') + '$');
const perFile = suiteFiles('acceptance').map((file) => ({
  testMatch: exactly(file),
  use: { extraHTTPHeaders: { 'x-suite-file': file } },
}));
"""

#: What the suite's writer is told where each suite file gets a copy of the product of its own.
FRESH_STORE_PER_FILE_GUIDE = (
    "Each suite file meets a copy of the product of its own, started with an empty `DATA_DIR`: what one file creates, "
    "counts or uses up never reaches another file. The tests of one file share that copy and run one after another, "
    "so a test still creates what it reads and looks for its own records. A request reaches the file's own copy "
    "through the `request` and `page` fixtures, or a context made with `playwright.request.newContext()` or "
    "`browser.newContext()`; a plain `fetch` does not. Add a header to one request (`headers: { ... }`), never with "
    "`test.use({ extraHTTPHeaders })`, which replaces the one that names the file."
)


def playwright_config(
    server_command: str,
    ready_path: str = "/",
    screenshot: str = "only-on-failure",
    *,
    checks_the_page: bool = False,
    server_timeout_ms: int = 30_000,
    fresh_store_per_file: bool = False,
) -> str:
    """A Playwright configuration that starts the product with `server_command`.

    The port is chosen once per run of the suite and published in
    `ACCEPTANCE_PORT`, because Playwright evaluates this file in its main
    process and again in each worker: a random pick per evaluation started the
    server on one port and pointed every test at another, so every run an agent
    started failed with ERR_CONNECTION_REFUSED (only the harness's own runs,
    which pass the port, worked) - and the agents, reasonably, went after the
    server and this file, dozens of refused calls a run.

    The server is told its port in `PORT`, and gets a fresh `DATA_DIR` under
    `test-results/` for every run of the suite - named fresh, not emptied by a
    shell chain: one run's stages copied `rm -rf ... && node ...` out of this
    file and tried to run it themselves, fourteen times. A product with a page keeps a
    screenshot of every test (`screenshot="on"`) as evidence for its reviews.

    `fresh_store_per_file` (a pack whose product starts quickly and can run twice at once): the kept suite server
    (`SUITE_SERVER`) starts in the product's place, and each suite file meets a copy of the product of its own on an
    empty data folder. Off, the configuration is as it was.
    """
    # A shell's own `${HOST:-127.0.0.1}` is literal text in this template string; `${port}` stays JavaScript's.
    command = re.sub(r"\$\{(?=[A-Z_][A-Z0-9_]*[:}-])", r"\\${", server_command)
    config = """import { defineConfig } from '@playwright/test';

// The harness runs this suite; keep it as it is. Acceptance tests reach the
// product through the server below - never from disk, and never on another port.
// The harness passes a free port; a run started by hand picks one at random, so
// two runs on one machine never fight over it. Picked once and put in the
// environment: Playwright loads this file again in every worker process, and
// workers inherit the environment, so they all reach the one server started.
process.env.ACCEPTANCE_PORT ||= String(20000 + Math.floor(Math.random() * 20000));
process.env.ACCEPTANCE_RUN ||= String(Date.now());
const port = Number(process.env.ACCEPTANCE_PORT);

export default defineConfig({
  testDir: './acceptance',
  testMatch: '**/*.spec.js',
  // Short on purpose: the suite is written before the product, and runs red
  // many times a sprint. A control that does not exist yet must fail in
  // seconds, not wait out a 30-second default per action.
  timeout: 15_000,
  expect: { timeout: 3_000 },
  fullyParallel: false,
  workers: 1,
  retries: 0,
  reporter: [['list'], ['junit', { outputFile: 'test-results/acceptance.xml' }]],
  outputDir: 'test-results/evidence',%(global_setup)s
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    actionTimeout: 3_000,
    navigationTimeout: 10_000,
    screenshot: '%(screenshot)s',
    trace: 'off',
  },
  webServer: {
    command: `%(command)s`,
    url: `http://127.0.0.1:${port}%(ready)s`,
    // A fresh, empty data directory for every run of the suite.
    env: { PORT: String(port), DATA_DIR: `test-results/acceptance-data-${port}-${process.env.ACCEPTANCE_RUN}` },
    reuseExistingServer: false,
    // Playwright prints a server's stderr and ignores its stdout unless told otherwise; Spring and .NET write their
    // startup errors to stdout, so a product that did not start said nothing (measured on a Java run: three attempts).
    stdout: 'pipe',
    stderr: 'pipe',
    timeout: %(server_timeout)s,
  },
});
""" % {
        "command": command,
        "ready": ready_path, "screenshot": screenshot,
        "server_timeout": f"{server_timeout_ms:_}",
        "global_setup": "\n  globalSetup: './playwright.setup.mjs'," if checks_the_page else "",
    }
    if not fresh_store_per_file:
        return config
    for old, new in (
        ("\n  use: {", "\n  ...(perFile.length ? { projects: perFile } : {}),\n  use: {"),
        ("from '@playwright/test';\n", "from '@playwright/test';\nimport fs from 'node:fs';\nimport path from 'node:path';\n"),
        ("\nexport default defineConfig({", PER_FILE_PROJECTS + "\nexport default defineConfig({"),
        (f"command: `{command}`,", f"command: 'node {SUITE_SERVER_PATH}',"),
        ("    // A fresh, empty data directory for every run of the suite.\n    env: { PORT: String(port), ",
         "    // A fresh, empty data directory for every run of the suite; each suite file gets one of its own beside it.\n"
         f"    env: {{ SUITE_SERVER_COMMAND: `{command}`, SUITE_SERVER_READY: '{ready_path}', PORT: String(port), "),
    ):
        assert config.count(old) == 1, old
        config = config.replace(old, new)
    return config


UNIT_GUIDE = """Unit tests go in `tests/`, one file per module, named `<module>.test.js`, using
`node:test` and `node:assert/strict`, and import the product's modules directly.
Run them with `npm test`. Install a dependency with `npm install <name>` (add
`--save-dev` for one only tests use). Never start a server yourself."""

#: Playwright's per-failure context: the test's name, then the page's
#: accessibility tree at the moment it failed, in a fenced yaml block.
_CONTEXT_NAME = re.compile(r"^- Name: .*? >> (.+)$", re.M)
_CONTEXT_PAGE = re.compile(r"```yaml\n(.*?)\n```", re.S)


def failure_pages(project_root: Path, evidence_dir: str) -> dict[str, str]:
    """Test title -> the page's accessibility tree when that test failed.

    Playwright writes `error-context.md` beside each failure's screenshot. Its
    page snapshot says what was there when the assertion gave up - on one run
    a list item whose Edit button changed nothing when clicked and whose
    checkbox had no label - where the failure message says only "element not
    found". Never raises.
    """
    found: dict[str, str] = {}
    try:
        for path in sorted((project_root / evidence_dir).glob("*/error-context.md")):
            text = path.read_text(encoding="utf-8", errors="replace")
            name, page = _CONTEXT_NAME.search(text), _CONTEXT_PAGE.search(text)
            if name and page:
                title = name.group(1).strip()
                # Nested in `describe` blocks the name is "outer >> title"
                # here and "outer › title" in the JUnit report: keep both
                # the whole name and the title alone.
                for key in (title, title.split(" >> ")[-1].strip()):
                    found.setdefault(key, page.group(1).strip())
    except OSError:
        pass
    return found


#: The locator a Playwright action was waiting for, from its call log: the
#: last `getByRole`, `getByLabel` or `getByText` with a string argument.
_WAITED_FOR = re.compile(r"waiting for (.*)")
_BY_ROLE = re.compile(r"""getByRole\((['"])(\w+)\1\s*(?:,\s*\{([^}]*)\})?\)""")
_BY_NAME = re.compile(r"""getBy(Label|Text)\((['"])((?:(?!\2).)*)\2\s*(?:,\s*\{([^}]*)\})?\)""")
_NAME_OPTION = re.compile(r"""name:\s*(['"])((?:(?!\1).)*)\1""")
_EXACT_OPTION = re.compile(r"exact:\s*true")

#: A node in Playwright's page snapshot: `- textbox "Title:" [ref=e5]`, and
#: text on its own: `- text: "Title:"`.
_SNAPSHOT_NODE = re.compile(r'^[ \t]*-[ \t]*([a-z]+)[ \t]+"((?:[^"\\]|\\.)*)"', re.M)
_SNAPSHOT_TEXT = re.compile(r'^[ \t]*-[ \t]*text:[ \t]*"?(.*?)"?[ \t]*$', re.M)
#: An element's own text after its role: `- paragraph: Buy milk`,
#: `- listitem [ref=e9]: Read`. An input's value is shown the same way
#: (`- textbox "Title": milk`) and is not text a locator finds, so not those.
_SNAPSHOT_CONTENT = re.compile(
    r'^[ \t]*-[ \t]*(?!text:)([a-z]+)(?:[ \t]+"(?:[^"\\]|\\.)*")?(?:[ \t]+\[[^\]]*\])*:[ \t]+"?(.+?)"?[ \t]*$', re.M
)
_HOLDS_A_VALUE = frozenset({"textbox", "searchbox", "combobox", "spinbutton", "slider"})


def _loose(name: str) -> str:
    return re.sub(r"[\W_]+", "", name).lower()


def _same_as(wanted: str, name: str, exact: bool) -> bool:
    """Whether Playwright would take `name` for `wanted`: exact is the whole
    string, case and all; otherwise a case-insensitive substring. Both with
    whitespace normalised, as Playwright does."""
    wanted, name = " ".join(wanted.split()), " ".join(name.split())
    return name == wanted if exact else wanted.lower() in name.lower()


def _what_it_waited_for(message: str) -> tuple[str, str, str, bool, str] | None:
    """(kind, role, name, exact, locator text) of the last named locator a
    failed action waited for, or None."""
    waits = _WAITED_FOR.findall(message or "")
    if not waits:
        return None
    by_role = list(_BY_ROLE.finditer(waits[-1]))
    by_name = list(_BY_NAME.finditer(waits[-1]))
    last_role = by_role[-1] if by_role else None
    last_name = by_name[-1] if by_name else None
    if last_role and (not last_name or last_role.start() > last_name.start()):
        options = last_role.group(3) or ""
        named = _NAME_OPTION.search(options)
        if not named:
            return None
        return ("role", last_role.group(2), named.group(2),
                bool(_EXACT_OPTION.search(options)), last_role.group(0))
    if last_name:
        return (last_name.group(1).lower(), "", last_name.group(3),
                bool(_EXACT_OPTION.search(last_name.group(4) or "")), last_name.group(0))
    return None


def _nodes_and_texts(page: str) -> tuple[list[tuple[str, str]], list[tuple[str, str]]]:
    nodes = [(role, name) for role, name in _SNAPSHOT_NODE.findall(page) if role != "text"]
    texts = [("text", text) for text in _SNAPSHOT_TEXT.findall(page) if text] + [
        ("text", text) for role, text in _SNAPSHOT_CONTENT.findall(page)
        if role not in _HOLDS_A_VALUE
    ]
    return nodes, texts


def _found(sought: tuple[str, str, str, bool, str], page: str) -> bool:
    """Whether anything on `page` is what `sought` looks for, by Playwright's rules."""
    kind, role, wanted, exact, _ = sought
    nodes, texts = _nodes_and_texts(page)
    if kind == "role":
        candidates = [(r, n) for r, n in nodes if r == role]
    elif kind == "label":
        candidates = nodes
    else:
        candidates = nodes + texts
    return any(_same_as(wanted, name, exact) for _, name in candidates)


#: What a page snapshot marks that is not the page: element refs, focus, cursor.
_SNAPSHOT_MARKS = re.compile(r"\s*\[(?:ref=\w+|active|cursor=\w+)\]")


def _as_shown(page: str) -> str:
    return "\n".join(_SNAPSHOT_MARKS.sub("", line).rstrip() for line in (page or "").strip().splitlines())


def needs_what_it_never_made(failures: Sequence[tuple[str, str, str]], fresh: str) -> dict[str, str]:
    """Locked tests that wait for something only data brings, having made none.

    `failures` is (test name, failure message, page it failed on); `fresh` is
    the page as it first loads. One run locked three tests that opened the
    page and at once waited for an item's own controls - `checkbox "Done"`,
    `button "Edit"`, `button "Delete"` - while every test starts from an empty
    product. Each failed on the page exactly as it first loads, so it had
    created nothing; and the product showed `checkbox "Done"` on the page
    another test failed on, after that test had added something. Only both
    together say so: a control missing from a fresh page that no other page
    shows either is the product's to build. Test name -> why. Never raises.
    """
    found: dict[str, str] = {}
    fresh_page = _as_shown(fresh)
    if not fresh_page:
        return found
    for name, message, page in failures:
        if _as_shown(page) != fresh_page:
            continue
        sought = _what_it_waited_for(message)
        if sought is None or _found(sought, fresh_page):
            continue
        for other, _, elsewhere in failures:
            if other == name or _as_shown(elsewhere) == fresh_page or not _found(sought, elsewhere):
                continue
            found[name] = (
                f"it waits for {sought[4]} on the page exactly as it first loads - it has "
                f"created nothing yet - and the product shows that only once something "
                f"exists: it is on the page `{other}` failed on, after that test made "
                "something"
            )
            break
    return found


def near_misses(message: str, page: str) -> str:
    """What on the page a failed locator nearly matched, or "".

    One run spent six fix stages on a locked test waiting for
    `getByLabel('Title', { exact: true })` while the page it failed on showed
    `textbox "Title:"`. Both were in front of every stage - the call log and
    the page - and none connected them. Said only when nothing on the page
    matches the locator under Playwright's own rules and something differs
    from it only in case, punctuation or role; otherwise the miss is about
    something else (timing, visibility, the action before it) and this is
    silent. Never raises.
    """
    try:
        sought = _what_it_waited_for(message)
        if sought is None or not page:
            return ""
        kind, wanted_role, wanted, exact, locator = sought
        nodes, texts = _nodes_and_texts(page)
        if _found(sought, page):
            return ""
        near = []
        for role, name in nodes + (texts if kind == "text" else []):
            close = _loose(name) == _loose(wanted) or (
                kind == "role" and role != wanted_role and _same_as(wanted, name, exact)
            )
            shown = f'{role} "{name}"' if role != "text" else f'text "{name}"'
            if close and shown not in near:
                near.append(shown)
        if not near:
            return ""
        return (
            f"\nNearly there: the test waits for {locator}, and nothing on the page "
            f"matches it; the page has {', '.join(near[:3])}. A locked test is the "
            "requirement, so the page is what changes to match it."
        )
    except Exception:  # noqa: BLE001 - a hint is never worth a failure
        return ""


#: A matcher's declaration in the runner's own type definitions.
_DECLARED_MATCHER = re.compile(r"^\s+(to[A-Z][A-Za-z]*)\s*[(<]", re.M)


def playwright_assertions(project_root: Path) -> frozenset[str]:
    """Every `expect(...).toX` matcher the installed Playwright declares, or empty when unreadable.

    Read from the project's own `node_modules`, so it is the version the suite
    will run on. Measured on one run: a locked suite called
    `expect(...).toBeUnchecked()`, which does not exist, in two tests that
    failed before reaching it until the product was built - and then could
    never pass.
    """
    names: set[str] = set()
    for relative in ("node_modules/playwright/types/test.d.ts", "node_modules/@playwright/test/types/test.d.ts"):
        try:
            names.update(_DECLARED_MATCHER.findall((project_root / relative).read_text(encoding="utf-8", errors="replace")))
        except OSError:
            continue
    return frozenset(names)


#: How a browser test finds a control, shared by every pack with a page. The
#: matcher sentence because two runs' QA wrote `toBeUnchecked()`, which
#: Playwright does not define; the check caught it each time
#: (`assertions_that_do_not_exist`), and each time cost the suite a send-back.
#:
#: The last because `check()` confirms the new state on the control after
#: clicking it. One run's locked suite checked the last record shown in a
#: view of unfinished records; the product rightly took it out of that view at
#: once, `check()` timed out on a control that was gone, and two criteria were
#: deferred as undeliverable on a product the benchmark's hidden tests passed
#: 10 of 10.
PLAYWRIGHT_LOCATORS_RULE = (
    "Use Playwright's locator methods: getByLabel, getByRole, getByText, getByAltText. "
    "Methods from other libraries like getByLabelText, getByPlaceholderText, findBy* or queryBy* "
    "do not exist in Playwright. For form fields, find them by their label: getByLabel('...', { exact: true }). "
    "In getByRole, the role must be an ARIA role (e.g. textbox, combobox) - never an HTML tag like textarea or select. "
    "locator() accepts only hasText, hasNotText, has and hasNot options - never a name option; "
    "to find by an accessible name, use getByRole. "
    "Every test starts on a blank page; navigate with await page.goto('/') before any storage access - "
    "never access localStorage or sessionStorage before goto, which causes a browser SecurityError."
)

#: Measured over three runs: suites compared a promise where its value was meant - `expect(page.getByText(..))
#: .toBeVisible()` unawaited (dozens in one suite), `String(res.headerValue('content-type'))` read as `"[object
#: Promise]"` - and each one went to a fixer as a product fault no product change could close.
AWAIT_EVERY_VALUE = (
    "Await every Playwright call that gives back a value or waits for the page: `await expect(locator)...`, "
    "`await response.json()`, `await response.text()`, `await response.headerValue('content-type')`, "
    "`await locator.textContent()`, `await locator.inputValue()`, `await locator.count()`. Unawaited, the test "
    "holds a promise in place of the value - `String()` of it is \"[object Promise]\" - and fails, or passes, "
    "whatever the product does. `response.status()`, `response.ok()` and `response.headers()` give their value at "
    "once and take no await."
)

#: LF.1590. Measured on one run: the brief labelled a control of each list item, the product gave that label to the
#: control (through the label element around it) and again to the label element itself (`aria-label`), and the locked
#: suite, which found the control by its role, passed; three hidden tests finding it by its label failed on two matches.
LABELLED_IS_FOUND_BY_ITS_LABEL = (
    "A control the brief says is labelled is found by that label - `getByLabel('...', { exact: true })`, inside its "
    "item where each item of a list shows one - even when its role is known too. A role locator sees only elements of "
    "that role, so a page that also gives the label to a second element where the control sits (the label element "
    "itself, or something around the control) passes it, while a screen reader, and every test finding the control "
    "by its label, meets two. Found by its label, the locator refuses the second, as it should."
)

FIND_CONTROLS ="""Find each control by the name a person sees, exactly as the brief gives
it: a field the brief says is labelled "Email" is
`page.getByLabel('Email', { exact: true })`, a button named "Send" is
`page.getByRole('button', { name: 'Send', exact: true })`, an entry of a list is
`page.getByRole('listitem')`. A placeholder is not a label, and a test id or a CSS
class is not something a person sees: never find a control by them - a product
could pass such a test and still lack what the brief asked for. Nor by a CSS
selector on its role: `locator('[role="listitem"]')` matches only an element
carrying that attribute, never an `<li>` whose role is its own. Assert only with
matchers Playwright defines: a checked box is `toBeChecked()`, an unchecked one
`not.toBeChecked()` - there is no `toBeUnchecked`. An action that takes its own
control off the page - a record that no longer belongs in the view shown once it
changes - is a `click()`, not `check()` or `uncheck()`: those confirm the new
state on the control afterwards, a control that has gone cannot be confirmed,
and the test times out on a product that did the right thing. Assert the change
on what the page shows after it. Act on a locator - `page.getByLabel(...).fill(...)`,
never `page.fill(selector, ...)` or `page.click(selector)` - and never take
`.first()` of a control found by its name: both act on whichever match comes
first, so a page that shows the same control twice still passes, where a
locator refuses more than one. """ + LABELLED_IS_FOUND_BY_ITS_LABEL + " " + PLAYWRIGHT_LOCATORS_RULE + " " + AWAIT_EVERY_VALUE + """ A locator found by its text keeps that filter:
once the test changes the text, find the item again by its new text. A list
item takes no name from its text: find one by
`page.getByRole('listitem').filter({ hasText: '...' })`, never by
`getByRole('listitem', { name: '...' })`, which matches none. What an edit
shows - its field, the control that confirms it - is found on the page by its
label or name, not inside the item: while it is edited the item's text is in a
field, and a field's value is not text a filter can match."""

#: Locators that find a control by something no person sees. A suite that
#: uses one is sent back by the acceptance review (`suite.locators_nobody_sees`).
#: Measured on one run: QA found a field the brief called "labelled" by its
#: placeholder, the product gave it a placeholder and no label, the locked
#: suite passed, and three of the benchmark's hidden tests - which find it by
#: its label - failed.
#:
#: A CSS selector on `role` too: `[role="listitem"]` matches only an element
#: that carries the attribute, never one whose role is its own - an `<li>` in a
#: list, a `<button>`. One run's locked suite found every task that way, so a
#: product rendering a plain list would have failed it while doing exactly what
#: the brief asked.
#:
#: And any other CSS selector on an attribute, a class or an id. One run's
#: locked suite found every completion control as
#: `input[type="checkbox"].task-complete`: the brief labelled it "Done", the
#: product gave it no label, the suite passed - and the two hidden tests that
#: find it by its label failed. A selector on the document's head (a
#: `meta[name="viewport"]`) is not a control, and an engine prefix
#: (`text=`, `role=`) is not CSS.
LOCATORS_NOBODY_SEES = (
    r"\bgetByPlaceholder\s*\(",
    r"\bgetByTestId\s*\(",
    r"""\blocator\s*\(\s*(['"`])(?![a-z_-]+=)(?!\s*(?:meta|link|script|style|head|html|title)\b)"""
    r"""(?:(?!\1).)*?(?:\[\s*[\w-]+\s*[~|^$*]?=|[.#][A-Za-z_-])""",
    # A control found by its tag alone - any link, any field - is found without the name a person reads. Measured on
    # one run: `listItem.locator('a')` passed a page that linked the URL where the brief linked the title.
    r"""\blocator\s*\(\s*(['"`])\s*(?:a|button|input|select|textarea)(?:\[[\w-]+\])?\s*\1\s*\)""",
)

#: Locator methods from other libraries (such as Testing Library) that do not
#: exist on Playwright page or locator objects. A suite using one fails at runtime
#: with "is not a function" once the page opens.
LOCATORS_THAT_DO_NOT_EXIST = (
    r"\b(?:get|query|find|getAll|queryAll|findAll)ByLabelText\s*\(",
    r"\b(?:get|query|find|getAll|queryAll|findAll)ByPlaceholderText\s*\(",
    r"\b(?:get|query|find|getAll|queryAll|findAll)ByDisplayValue\s*\(",
    r"\b(?:query|find|getAll|queryAll|findAll)By(?:Role|Text|Label|Placeholder|AltText|Title|TestId)\s*\(",
    r"""\b(?:get|query|find|getAll|queryAll|findAll)ByRole\s*\(\s*['"`](?:textarea|input|select|dropdown|field)['"`]""",
    # A locator used as a list: `const items = page.locator('li'); items.map(...)`. A locator is not an array, so the
    # call throws "is not a function" on every product; `await items.all()` gives one. Measured on one run: a locked
    # test did this and the builder ran the suite ten times against it. The use is reported, never a later
    # declaration of the same name that holds a real list.
    r"""(?s)\b(?:const|let|var)\s+(?P<v>\w+)\s*=\s*\w+\s*\.\s*(?:locator|getBy\w+)\s*\("""
    r"""(?:(?!\.all\s*\(|\.count\s*\(|\.evaluate\w*\s*\(|\.all[A-Z]\w*\s*\()[^;\n])*;"""
    r"""(?:(?!\b(?:const|let|var)\s+(?P=v)\b).)*?(?P<call>\b(?P=v)\s*\.\s*(?:map|forEach|reduce|some|every))\s*\(""",
)

#: Roles that take no name from what they show, found by a `name` anyway: the
#: locator matches nothing on a page that shows exactly what the brief asks.
#: Measured on one run, in a browser: `getByRole('listitem', { name: 'Original' })`
#: found 0 items on a page listing "Original"; `filter({ hasText })` found 1.
#: The locked edit tests that used it could never pass.
LOCATORS_BY_A_NAME_THE_ROLE_NEVER_HAS = (
    r"""\bgetByRole\s*\(\s*['"`](?:listitem|list|paragraph|generic)['"`]\s*,\s*\{[^}]*\bname\s*:""",
)


#: Ways a test acts on whichever of several matches comes first. Playwright's
#: locators are strict - one that matches two controls refuses to act - and
#: these are the ways round it. One run's locked suite pressed its filters
#: with `page.click('text=Active')`; the product drew every filter twice, the
#: suite passed, and the hidden test that finds the filter by its name failed
#: on "resolved to 2 elements".
LOCATORS_THAT_PICK_ONE = (
    r"""\bpage\s*\.\s*(?:click|dblclick|fill|check|uncheck|hover|press|type|tap|focus|"""
    r"""selectOption|setChecked|setInputFiles|dispatchEvent)\s*\(\s*['"`]""",
    r"""\b(?:getByLabel|getByText|getByTitle|getByAltText)\s*\([^()]*\)\s*\.\s*(?:first|last|nth)\s*\(""",
    r"""\bgetByRole\s*\([^()]*\bname\s*:[^()]*\)\s*\.\s*(?:first|last|nth)\s*\(""",
    r"""\b(?:locator|filter)\s*\([^()]*\bhasText\s*:[^()]*\)\s*\.\s*(?:first|last|nth)\s*\(""",
)

#: A locator found by the text it shows: `const row = page.getByRole(...).filter({ hasText: 'x' })`.
_FOUND_BY_TEXT = re.compile(
    r"""\b(?:const|let|var)\s+(\w+)\s*=\s*[^;\n]*?\.filter\(\s*\{\s*hasText\s*:\s*(?:(['"`])(.+?)\2|/(.+?)/\w*)"""
)
_A_TEST = re.compile(r"\btest\s*\(")


def asserted_without_the_text_it_is_found_by(text: str) -> list[tuple[int, str, str]]:
    """(line, locator, text) where a test finds something by a text and asserts it does not show it.

    A locator filtered by a text matches only what shows that text, so asserting
    that what it finds - or anything inside it - does not contain the text can
    pass only on a page that hides the text somewhere in it. Measured on one
    run: the locked test found an item by its title, edited the title, and
    asserted the item no longer showed the old one; a fix stage kept the old
    title in an invisible element "for locator matching", and the customer's
    check that the old title is gone failed.
    """
    found = []
    starts = [match.start() for match in _A_TEST.finditer(text)] + [len(text)]
    for begin, end in zip(starts, starts[1:]):
        body = text[begin:end]
        for match in _FOUND_BY_TEXT.finditer(body):
            name, said = match.group(1), match.group(3) or match.group(4) or ""
            if not said:
                continue
            negated = re.compile(
                r"expect\(\s*" + re.escape(name) + r"\b[^;]*?\)\s*\.\s*not\s*\.\s*(?:toContainText|toHaveText)\(\s*"
                r"(?:(['\"`])" + re.escape(said) + r"\1|/" + re.escape(said) + r"/)"
            )
            for hit in negated.finditer(body, match.end()):
                found.append((text.count("\n", 0, begin + hit.start()) + 1, name, said))
    return found


#: A quoted string with nothing interpolated: `'x'`, `"x"`, `` `x` ``.
_A_PLAIN_STRING = r"""(?:'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`(?:\\.|[^`\\$])*`)"""
#: Where a locator is given a text: `hasText:`, `getByText(`, a `getByRole(...)` option `name:`; then a string, a
#: regular expression literal or a name bound to a string.
_A_TEXT_GIVEN = re.compile(
    r"""(?:\bhasText\s*:\s*|\bgetByText\s*\(\s*|\bgetByRole\s*\(\s*""" + _A_PLAIN_STRING + r"""\s*,\s*\{[^{}()]*?\bname\s*:\s*)"""
    r"""(?P<text>""" + _A_PLAIN_STRING + r"""|/(?:\\.|[^/\\\n])+/[a-z]*|[A-Za-z_$][\w$]*)"""
)
_EXACT = re.compile(r"""\bexact\s*:\s*true\b""")
_A_BOUND_STRING = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(""" + _A_PLAIN_STRING + r""")\s*[;\n]""")
_A_BOUND_EXPRESSION = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*""")
_AN_EXPECT = re.compile(r"""\bexpect(?:\s*\.\s*soft)?\s*\(""")
_ITS_MATCHER = re.compile(
    r"""\s*\.\s*(?P<not>not\s*\.\s*)?(?P<matcher>toBeAttached|toBeVisible|toBeHidden|toHaveCount)\s*\((?P<args>[^()]*)\)"""
)
#: How long an assertion waits, which changes nothing it asserts: `{ timeout: 5000 }`.
_WAITING_ONLY = re.compile(r"""(?:,\s*)?\{\s*timeout\s*:\s*[\w.]+\s*,?\s*\}""")
#: An awaited step that is not an assertion: what the page shows may change across it.
_A_STEP = re.compile(r"""\bawait\s+(?!expect\b)""")


def _the_closing_paren(text: str, opened: int) -> int:
    """Where the `(` just before `opened` closes, past quoted text; -1 if it never does."""
    depth, at, quote = 1, opened, ""
    while at < len(text):
        char = text[at]
        if quote:
            if char == "\\":
                at += 1
            elif char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if not depth:
                return at
        at += 1
    return -1


def _the_string(literal: str) -> str:
    return re.sub(r"\\(.)", r"\1", literal[1:-1])


def _the_locator_named(body: str, name: str, before: int, depth: int = 0) -> str:
    """The expression `name` was last bound to before `before`, with a bound locator it starts from written out."""
    bound = [m for m in _A_BOUND_EXPRESSION.finditer(body, 0, before) if m.group(1) == name]
    if not bound or depth > 3:
        return ""
    start = bound[-1].end()
    end = start
    parens = 0
    while end < len(body):
        if parens <= 0 and (body[end] == ";" or (body[end] == "\n" and not body[end:].lstrip().startswith("."))):
            break
        parens += {"(": 1, ")": -1}.get(body[end], 0)
        end += 1
    expression = body[start:end].strip()
    head = re.match(r"([A-Za-z_$][\w$]*)\s*\.", expression)
    if head and head.group(1) not in ("page", "request"):
        written = _the_locator_named(body, head.group(1), bound[-1].start(), depth + 1)
        if written:
            expression = written + expression[len(head.group(1)):]
    return expression


def _texts_and_frame(expression: str, strings: dict[str, str]) -> tuple[list[tuple[str, bool]], str]:
    """Each text a locator is given, with whether it is matched loosely, and the locator with its texts blanked out.

    Loosely: a string Playwright matches ignoring case and as part of the text. Exactly: with `exact: true` anywhere
    in the locator, or a regular expression (its text kept only when it has nothing but anchors around it).
    """
    exact = bool(_EXACT.search(expression))
    texts: list[tuple[str, bool]] = []
    for match in _A_TEXT_GIVEN.finditer(expression):
        given = match.group("text")
        if given[0] in "'\"`":
            texts.append((_the_string(given), not exact))
        elif given[0] == "/":
            whole = re.fullmatch(r"/\^?((?:[^\\.*+?()\[\]{}|^$/]|\\[-.()\[\]{}*+?|/\\])+)\$?/[a-hj-z]*", given)
            if whole:
                texts.append((re.sub(r"\\(.)", r"\1", whole.group(1)), False))
        elif given in strings:
            texts.append((strings[given], not exact))
    frame = _A_TEXT_GIVEN.sub(lambda m: m.group(0)[: m.start("text") - m.start()] + "#", expression)
    frame = re.sub(r",?\s*\bexact\s*:\s*true\s*", "", frame)
    frame = re.sub(r",\s*\{\s*\}", "", frame)
    return texts, " ".join(frame.split()).replace(" ", "")


def absences_a_longer_text_also_meets(text: str) -> list[tuple[int, str, str]]:
    """(line, text, longer) where a test expects a locator found by `text` absent and, with no step between, one found by
    `longer` present, and `longer` holds `text` in any case.

    Playwright matches a string given as `hasText`, to `getByText` or as a role's `name` without `exact: true` ignoring
    case and as part of the text, so the first locator also matches what shows `longer`: the absence cannot hold on any
    page the test's other assertion accepts. Measured on one run: a locked test made records titled 'case-work' and
    'case-Work', filtered, then expected the item with 'case-work' gone and the one with 'case-Work' shown; three
    attempts over two hours went to a product that already filtered right, and a dispute called the test sound.
    Only the same locator in both assertions, its texts aside, is read: a different one may look in another place.
    """
    code = code_only(text)
    in_the_file = {m.group(1): _the_string(m.group(2)) for m in _A_BOUND_STRING.finditer(code)}
    found: list[tuple[int, str, str]] = []
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    for begin, end in zip(starts, starts[1:]):
        body = code[begin:end]
        strings = {**in_the_file, **{m.group(1): _the_string(m.group(2)) for m in _A_BOUND_STRING.finditer(body)}}
        absent: list[tuple[int, int, list[tuple[str, bool]], str]] = []
        present: list[tuple[int, int, list[tuple[str, bool]], str]] = []
        for opened in _AN_EXPECT.finditer(body):
            closes = _the_closing_paren(body, opened.end())
            matcher = _ITS_MATCHER.match(body, closes + 1) if closes > 0 else None
            if matcher is None:
                continue
            what = body[opened.end():closes].strip()
            if re.fullmatch(r"[A-Za-z_$][\w$]*", what):
                what = _the_locator_named(body, what, opened.start())
            texts, frame = _texts_and_frame(what, strings)
            if not texts:
                continue
            negated, name = bool(matcher.group("not")), matcher.group("matcher")
            args = _WAITING_ONLY.sub("", matcher.group("args")).strip()
            if name == "toHaveCount":
                if negated or not re.fullmatch(r"\d+", args):
                    continue
                is_absent = int(args) == 0
            elif args:
                continue
            else:
                is_absent = negated != (name == "toBeHidden")
            (absent if is_absent else present).append((opened.start(), matcher.end(), texts, frame))
        for at, finished, texts, frame in absent:
            for said, loose in texts:
                if not loose or not said.strip():
                    continue
                folded = " ".join(said.split()).casefold()
                for other_at, other_finished, others, other_frame in present:
                    if other_frame != frame:
                        continue
                    # Up to and with the later assertion's own `expect`, so its `await` reads as an assertion's.
                    between = body[min(finished, other_finished):max(at, other_at) + len("expect")]
                    if _A_STEP.search(between):
                        continue
                    longer = next((t for t, _ in others if t != said and folded in " ".join(t.split()).casefold()), "")
                    if longer:
                        found.append((code.count("\n", 0, begin + at) + 1, said, longer))
                        break
    return list(dict.fromkeys(found))


#: A text matcher right after an `expect(...)`, and where its argument starts.
_A_TEXT_MATCHER = re.compile(r"""\s*\.\s*(?:toContainText|toHaveText)\s*\(\s*""")
#: The end of a locator that picks one of what it matches.
_PICKS_ONE = re.compile(r"""\.\s*(?:first|last)\s*\(\s*\)$|\.\s*nth\s*\(\s*-?\d+\s*\)$""")
#: A call of a plain function: `item(page, 'x')`.
_A_PLAIN_CALL = re.compile(r"""^(?:await\s+)?[A-Za-z_$][\w$]*\s*\(""")
_AN_ARRAY_ENTRY = re.compile(r"""\s*(""" + _A_PLAIN_STRING + r""")\s*(,)?""")


def _strings_in_an_array(code: str, opened: int) -> int:
    """How many plain strings the array literal whose `[` is at `opened` holds; -1 when it holds anything else."""
    count, at = 0, opened + 1
    while True:
        closing = re.compile(r"\s*\]").match(code, at)
        if closing:
            return count
        entry = _AN_ARRAY_ENTRY.match(code, at)
        if entry is None:
            return -1
        count, at = count + 1, entry.end()
        if entry.group(2) is None and not re.compile(r"\s*\]").match(code, at):
            return -1


def _a_locator_of_one(expression: str) -> bool:
    """Whether `expression` ends by picking one match, or is one call of a plain function (a suite's own helper)."""
    if _PICKS_ONE.search(expression):
        return True
    call = _A_PLAIN_CALL.match(expression)
    return bool(call) and _the_closing_paren(expression, call.end()) == len(expression) - 1


def lists_of_texts_on_one_element(text: str) -> list[tuple[int, str]]:
    """(line, locator) where a test asserts a list of texts, in array form, on a locator that finds one element.

    The array form of `toContainText`/`toHaveText` compares one entry with each element the locator matches, in
    order, so on one element it never passes, however right the page is. Read only where it is certain: two or more
    plain strings, on a locator that ends in `.first()`, `.last()` or `.nth(n)` or is one call of a helper, and the
    same file asserting a single text on that same locator - which the runner refuses on a locator matching several.
    Measured on one run: three locked tests asserted two texts in array form on the one item found by its title; the
    item showed both, and fixers worked a right product for over three hours.
    """
    code = code_only(text)
    lists: list[tuple[int, str]] = []
    singles: set[str] = set()
    for found in _AN_EXPECT.finditer(code):
        closed = _the_closing_paren(code, found.end())
        if closed < 0:
            continue
        matcher = _A_TEXT_MATCHER.match(code, closed + 1)
        if matcher is None:
            continue
        expression = " ".join(code[found.end():closed].split())
        if not code.startswith("[", matcher.end()):
            singles.add(expression)
        elif _a_locator_of_one(expression) and _strings_in_an_array(code, matcher.end()) >= 2:
            lists.append((code.count("\n", 0, found.start()) + 1, expression))
    return [(line, expression) for line, expression in lists if expression in singles]


#: An action on the page through a locator, after which what an item shows may change (`clic[k]`: the method's name
#: kept out of the source's product words).
_AN_ACTION = re.compile(
    r"""\.\s*(?:(?:dbl)?clic[k]|tap|press|pressSequentially|type|fill|clear|check|uncheck|setChecked|selectOption)\s*\("""
)
#: A string given as the text a locator filters by: `hasText: 'x'`, `hasText: name`.
_FILTERED_BY = re.compile(r"""\bhasText\s*:\s*(?P<text>""" + _A_PLAIN_STRING + r"""|[A-Za-z_$][\w$]*)""")
#: What may follow the call that filters, the result still the item found: `.first()`, `.nth(0)`.
_STILL_THE_ITEM = re.compile(r"""(?:\s*\.\s*(?:first|last)\s*\(\s*\)|\s*\.\s*nth\s*\(\s*-?\d+\s*\))*\s*""")
#: A look inside what was found: `.getByLabel(`, `.locator(`.
_A_LOOK_INSIDE = re.compile(r"""\s*\.\s*(?:getBy\w+|locator)\s*\(""")
_A_FUNCTION = re.compile(r"""\bfunction\s+([A-Za-z_$][\w$]*)\s*\(([^()]*)\)\s*\{""")
_AN_ARROW = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?\(([^()]*)\)\s*=>\s*""")
_A_STATEMENT_BINDING = re.compile(r"""\s*(?:(?:const|let|var)\s+)?([A-Za-z_$][\w$]*)\s*=(?![=>])\s*""")
_A_HEAD = re.compile(r"""\s*(?:await\s+)?([A-Za-z_$][\w$]*)\s*(?=[.(])""")


def _statements(code: str) -> list[tuple[int, str]]:
    """(offset, text) of each statement of `code`: ended by `;`, a brace, or a line end not continued by `.`, outside
    brackets and quotes."""
    found: list[tuple[int, str]] = []
    start, depth, quote, at = 0, 0, "", 0
    while at < len(code):
        char = code[at]
        if quote:
            if char == "\\":
                at += 2
                continue
            if char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "([":
            depth += 1
        elif char in ")]":
            depth -= 1
        elif depth <= 0 and (char in ";{}" or (char == "\n" and not code[at + 1:].lstrip().startswith("."))):
            if code[start:at].strip():
                found.append((start, code[start:at]))
            start = at + 1
        at += 1
    if code[start:].strip():
        found.append((start, code[start:]))
    return found


def _the_arguments(text: str) -> list[str]:
    """`text`, the inside of a call's parentheses, split into its arguments."""
    parts, start, depth, quote = [], 0, 0, ""
    for at, char in enumerate(text):
        if quote:
            if char == quote and text[at - 1] != "\\":
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
        elif char == "," and not depth:
            parts.append(text[start:at].strip())
            start = at + 1
    if text[start:].strip():
        parts.append(text[start:].strip())
    return parts


def _a_string_of(given: str, strings: dict[str, str]) -> str:
    """The string `given` - a plain string literal, or a name bound to one - stands for; "" for anything else."""
    given = given.strip()
    if given[:1] in ("'", '"', "`") and re.fullmatch(_A_PLAIN_STRING, given):
        return _the_string(given)
    return strings.get(given, "")


def _the_filter_ending(expression: str) -> re.Match[str] | None:
    """The `hasText` the whole of `expression` is filtered by last - nothing but `.first()` or `.nth(n)` after its call."""
    for match in _FILTERED_BY.finditer(expression):
        depth, at = 0, match.start()
        while at > 0:
            at -= 1
            depth += {")": 1, "(": -1}.get(expression[at], 0)
            if depth < 0:
                break
        closes = _the_closing_paren(expression, at + 1) if depth < 0 else -1
        if closes > 0 and _STILL_THE_ITEM.fullmatch(expression, closes + 1):
            return match
    return None


def _the_block(text: str) -> str:
    """`text`, which starts just inside a `{`, up to the `}` that closes it, past quoted text."""
    depth, quote = 1, ""
    for at, char in enumerate(text):
        if quote:
            if char == quote and text[at - 1] != "\\":
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if not depth:
                return text[:at]
    return text


def _helpers_that_find_by_text(code: str) -> dict[str, tuple[list[str], str]]:
    """Each function of the file that returns a locator filtered by a text: name -> (its parameters, what it filters by)."""
    found: dict[str, tuple[list[str], str]] = {}
    for pattern in (_A_FUNCTION, _AN_ARROW):
        for match in pattern.finditer(code):
            params = [re.split(r"\s*=", p, maxsplit=1)[0].strip() for p in _the_arguments(match.group(2))]
            rest = code[match.end():]
            if pattern is _A_FUNCTION or rest.startswith("{"):
                rest = _the_block(rest[1:] if rest.startswith("{") else rest)
                returned = re.search(r"\breturn\s+", rest)
                if not returned:
                    continue
                rest = rest[returned.end():]
            statement = _statements(rest[:1500])
            if not statement:
                continue
            ending = _the_filter_ending(statement[0][1].strip())
            if ending:
                found[match.group(1)] = (params, ending.group("text"))
    return found


def _the_item_at(expression: str, strings: dict[str, str], helpers: dict[str, tuple[list[str], str]]) -> tuple[str, int]:
    """(the text, where its expression ends) when `expression` starts with an item found by a string text: a locator
    filtered by it, or a call of a helper of the file that returns one; ("", 0) otherwise."""
    head = _A_HEAD.match(expression)
    if head and head.group(1) in helpers and expression[head.end():head.end() + 1] == "(":
        closes = _the_closing_paren(expression, head.end() + 1)
        if closes < 0:
            return "", 0
        params, given = helpers[head.group(1)]
        arguments = _the_arguments(expression[head.end() + 1:closes])
        text = _a_string_of(given, {})
        if not text and given in params and params.index(given) < len(arguments):
            text = _a_string_of(arguments[params.index(given)], strings)
        return text, closes + 1
    # A locator written out: the text it is filtered by last, before any look inside it.
    looks = [m.start() for m in _A_LOOK_INSIDE.finditer(expression)]
    for end in [*looks, len(expression)]:
        ending = _the_filter_ending(expression[:end])
        if ending and (text := _a_string_of(ending.group("text"), strings)):
            return text, end
    return "", 0


def items_found_again_by_a_text_after_an_action(text: str) -> list[tuple[int, str]]:
    """(line, text) where a test acts inside an item it found by `text` (a string `hasText`, written out or through a
    helper of the file), then looks inside that item again by the same text.

    The action may change what the item shows: a field holding `text` as its value is not its text. Measured on one
    run: a locked test pressed "Edit" inside the item filtered by its title, then looked inside it for the "Edit title"
    field; the product, as specified, swapped the title for that field, the locator matched nothing, and fixers spent
    about forty minutes on the product. Advice, not proof: a product that keeps the text shown passes.
    A look inside for that same text (the test expects it kept) is not one.
    """
    code = code_only(text)
    in_the_file = {m.group(1): _the_string(m.group(2)) for m in _A_BOUND_STRING.finditer(code)}
    helpers = _helpers_that_find_by_text(code)
    # Where an item written out in place may start: the page, or a call of one of those helpers.
    heads = r"(?<![\w$.])(?:" + "|".join(re.escape(name) for name in ["page", *helpers]) + r")\b"
    found: list[tuple[int, str]] = []
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    for begin, end in zip(starts, starts[1:]):
        body = code[begin:end]
        opened = re.search(r"=>\s*\{|\)\s*\{", body)
        if not opened:
            continue
        strings = {**in_the_file, **{m.group(1): _the_string(m.group(2)) for m in _A_BOUND_STRING.finditer(body)}}
        items: dict[str, str] = {}
        inside: dict[str, str] = {}
        acted: set[str] = set()
        hit: tuple[int, str] | None = None
        for offset, statement in _statements(body[opened.end():]):
            at = begin + opened.end() + offset
            # A look inside an item already acted in, by the text it was found by.
            for name, said in items.items():
                if said not in acted:
                    continue
                for look in re.finditer(rf"(?<![\w$.]){re.escape(name)}(?={_A_LOOK_INSIDE.pattern})", statement):
                    call = statement[look.end():]
                    opens = call.index("(") + 1
                    if said not in call[:max(_the_closing_paren(call, opens), opens)]:
                        hit = hit or (code.count("\n", 0, at + look.start()) + 1, said)
            for place in (re.finditer(heads, statement) if acted else ()):
                said, ends = _the_item_at(statement[place.start():], strings, helpers)
                if said and said in acted and _A_LOOK_INSIDE.match(statement, place.start() + ends):
                    call = statement[place.start() + ends:]
                    opens = call.index("(") + 1
                    if said not in call[:max(_the_closing_paren(call, opens), opens)]:
                        hit = hit or (code.count("\n", 0, at + place.start()) + 1, said)
                        break
            if hit:
                break
            # An action through the item, or through a locator bound inside it.
            if _AN_ACTION.search(statement) and (head := _A_HEAD.match(statement)):
                owner = inside.get(head.group(1), head.group(1))
                said = items.get(owner) or _the_item_at(statement[len(re.match(r"\s*(?:await\s+)?", statement).group(0)):],
                                                        strings, helpers)[0]
                if said:
                    acted.add(said)
            bound = _A_STATEMENT_BINDING.match(statement)
            if bound:
                name, expression = bound.group(1), statement[bound.end():]
                items.pop(name, None)
                inside.pop(name, None)
                said, ends = _the_item_at(expression, strings, helpers)
                if said and _STILL_THE_ITEM.fullmatch(expression, ends):
                    items[name] = said
                elif (owner := _A_HEAD.match(expression)) and owner.group(1) in items:
                    inside[name] = owner.group(1)
        if hit:
            found.append(hit)
    return found


_FAILED_LOCATOR_TEXT =re.compile(r"""Locator:[^\n]*\.filter\(\{\s*hasText:\s*(?:'([^'\n]+)'|"([^"\n]+)"|/([^/\n]+)/\w*)""")
_EXPECTED_TEXT = re.compile(r'Expected (?:substring|string): "([^"\n]+)"')


def a_locator_left_behind(message: str) -> tuple[str, str] | None:
    """(old text, new text) when a test failed on a locator found by a text the page no longer shows.

    The test changed the text, then looked for the new one through the
    locator it had found by the old: "element(s) not found", while the page it
    failed on shows the new text and not the old. The product did the change;
    the test cannot see it. Measured on one run: two locked tests of editing
    failed this way on every round of two attempts at a sprint, handed each
    time to product fixers who may not change the suite.
    """
    found = _FAILED_LOCATOR_TEXT.search(message or "")
    expected = _EXPECTED_TEXT.search(message or "")
    if not found or not expected or "element(s) not found" not in message:
        return None
    old = next(group for group in found.groups() if group)
    new = expected.group(1)
    if old in new:
        return None
    page = message.split("What the page showed when this failed:", 1)
    if len(page) < 2 or new not in page[1] or old in page[1]:
        return None
    return old, new


_A_HELPER = re.compile(r"(?:async\s+)?function\s+(\w+)\s*\(|(?:const|let|var)\s+(\w+)\s*=\s*(?:async\s*)?\(")


#: A test callback that destructures the `page` fixture: `async ({ page }) =>`,
#: `async ({ page, request }) =>`.
_TAKES_THE_PAGE = re.compile(r"\(\s*\{[^}]*\bpage\b[^}]*\}")


def tests_that_never_open_the_page(text: str) -> list[tuple[int, str]]:
    """(line, title) of each test that acts on `page` with nothing that opens it.

    Every test starts in a blank browser tab, so one that never calls `goto` -
    itself, in a `beforeEach`, or through a helper of the file that does - acts
    on a page with nothing on it and can never pass. Measured on one run: two
    locked tests filled the title field with no `page.goto('/')`, timed out
    on every round, and the QA lead asked whether any right product could pass
    them said none could not.
    """
    if re.search(r"\bbeforeEach\s*\([^)]*\)?[\s\S]{0,600}?\bgoto\s*\(", text):
        return []
    opening = set()
    starts = [match.start() for match in _A_TEST.finditer(text)]
    for match in _A_HELPER.finditer(text):
        name = match.group(1) or match.group(2)
        following = text[match.end():next((at for at in starts if at > match.start()), len(text))]
        if name and re.search(r"\bgoto\s*\(", following[:2000]):
            opening.add(name)
    found = []
    for begin, end in zip(starts, starts[1:] + [len(text)]):
        body = text[begin:end]
        # The `page` fixture, taken by the test: the only way a test acts on
        # the page. The word alone was read as one - measured on one run, an
        # API test of pagination, taking only `request`, was flagged for the
        # comment "Get next page with offset=2", reopened the locked suite
        # twice, and its criterion's tests were set aside as unpassable.
        if not _TAKES_THE_PAGE.search(code_only(body)[:400]) or re.search(r"\bgoto\s*\(", body):
            continue
        if any(re.search(rf"\b{re.escape(name)}\s*\(", body) for name in opening):
            continue
        title = re.match(r"""test\s*\(\s*(['"`])(.*?)\1""", body)
        found.append((text.count("\n", 0, begin) + 1, title.group(2) if title else "a test"))
    return found


def code_only(text: str) -> str:
    """`text` with its comments blanked out, every position and line kept.

    A check that reads a test file reads its code, not what a comment says
    about it: one measured check refused a correct suite whose comment said
    "the product keeps nothing in localStorage at first". Strings are kept -
    a test's title is one - and a `//` inside one is not a comment.
    """
    out = list(text)
    i, n = 0, len(text)
    quote = ""
    while i < n:
        char = text[i]
        if quote:
            if char == "\\":
                i += 2
                continue
            if char == quote:
                quote = ""
            i += 1
            continue
        if char in "'\"`":
            quote = char
            i += 1
            continue
        if text.startswith("//", i):
            end = text.find("\n", i)
            end = n if end < 0 else end
            for k in range(i, end):
                out[k] = " "
            i = end
            continue
        if text.startswith("/*", i):
            end = text.find("*/", i + 2)
            end = n if end < 0 else end + 2
            for k in range(i, end):
                if out[k] != "\n":
                    out[k] = " "
            i = end
            continue
        i += 1
    return "".join(out)


def _without_the_arguments_of(text: str, callee: str) -> str:
    """`text` with the arguments of every call to `callee` blanked, positions kept."""
    out = list(text)

    def blank(k: int) -> None:
        if text[k] != "\n":
            out[k] = " "

    for match in re.finditer(rf"\b{callee}\s*\(", text):
        depth, quote, k = 1, "", match.end()
        while k < len(text):
            char = text[k]
            if quote:
                if char == "\\" and k + 1 < len(text):
                    blank(k)
                    blank(k + 1)
                    k += 2
                    continue
                if char == quote:
                    quote = ""
            elif char in "'\"`":
                quote = char
            elif char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
                if not depth:
                    break
            blank(k)
            k += 1
    return "".join(out)


#: What a blank page cannot do before `goto`: touch storage, or fetch a relative address (there is no origin to resolve
#: it against). Measured on one run: four tests made their records with `page.evaluate(() => fetch('/api/...'))` before
#: opening the page; a fixer spent fifteen minutes on a right product and changed nothing.
_STORAGE_USAGE = re.compile(r"""\b(localStorage|sessionStorage)\b|\b(fetch)\s*\(\s*['"`]/(?!/)""")
_GOTO = re.compile(r"\bgoto\s*\(")


def storage_before_page_open(text: str) -> list[tuple[int, str, str]]:
    """(line, storage_name, context) of storage accessed before page.goto.

    Playwright starts every test with a blank page (`about:blank`). Accessing
    `localStorage` or `sessionStorage` in `evaluate` on `about:blank` throws a
    browser `SecurityError: Access is denied for this document.` in Chromium.
    Storage operations require navigating to the application origin with
    `await page.goto('/')` first.

    What `addInitScript` is given runs in each page as it opens, on the
    product's own origin - the documented way to give a test stored data
    before the page loads - so storage named there is not read early. Nor is
    storage a comment names.
    """
    text = _without_the_arguments_of(code_only(text), "addInitScript")
    before_each_has_goto = bool(re.search(r"\bbeforeEach\s*\([^)]*\)?[\s\S]{0,600}?\bgoto\s*\(", text))
    starts = [m.start() for m in _A_TEST.finditer(text)]
    first_test = starts[0] if starts else len(text)
    preamble = text[:first_test]

    helpers_touching_storage: dict[str, tuple[int, str, str, bool]] = {}
    for match in _A_HELPER.finditer(preamble):
        name = match.group(1) or match.group(2)
        if not name:
            continue
        next_helper = _A_HELPER.search(preamble, match.end())
        end_pos = next_helper.start() if next_helper else first_test
        body = preamble[match.start():end_pos]
        s_match = _STORAGE_USAGE.search(body)
        if s_match:
            g_match = _GOTO.search(body)
            line = text.count("\n", 0, match.start() + s_match.start()) + 1
            if g_match and g_match.start() > s_match.start():
                helpers_touching_storage[name] = (line, (s_match.group(1) or "fetch('/...')"), name, True)
            elif not g_match:
                helpers_touching_storage[name] = (line, (s_match.group(1) or "fetch('/...')"), name, False)

    # A helper of the file that opens the page opens it for the test that calls it: measured on one run, a test's
    # `await goToApp(page)` was not counted, and a right test was sent back for an hour of repair.
    openers = []
    for match in _A_HELPER.finditer(preamble):
        name = match.group(1) or match.group(2)
        following = _A_HELPER.search(preamble, match.end())
        body = preamble[match.start():following.start() if following else first_test]
        if name and _GOTO.search(body) and name not in helpers_touching_storage:
            openers.append(re.escape(name))
    opens_the_page = re.compile(rf"\b(?:goto|{'|'.join(openers)})\s*\(") if openers else _GOTO

    problems: list[tuple[int, str, str]] = []
    for name, (line, storage_name, ctx, has_late_goto) in helpers_touching_storage.items():
        if has_late_goto:
            problems.append((line, storage_name, f"helper `{name}`"))

    for be_match in re.finditer(r"\bbeforeEach\s*\(", preamble):
        body = preamble[be_match.start():first_test]
        s_match = _STORAGE_USAGE.search(body)
        if s_match:
            g_match = _GOTO.search(body[:s_match.start()])
            if not g_match:
                line = text.count("\n", 0, be_match.start() + s_match.start()) + 1
                problems.append((line, (s_match.group(1) or "fetch('/...')"), "`beforeEach`"))

    for begin, end in zip(starts, starts[1:] + [len(text)]):
        body = text[begin:end]
        title_match = re.match(r"""test\s*\(\s*(['"`])(.*?)\1""", body)
        title = title_match.group(2) if title_match else "a test"

        if not before_each_has_goto:
            # From after the title: a title that names the storage it checks is not a use of it. Measured on one
            # run: "[AC-9] ... updates localStorage completed flag" was called a test that can never pass, the
            # suite's repair made it worse, the criterion was deferred, and its hidden test failed.
            s_match = _STORAGE_USAGE.search(body, title_match.end() if title_match else 0)
            if s_match:
                g_match = opens_the_page.search(body[:s_match.start()])
                if not g_match:
                    line = text.count("\n", 0, begin + s_match.start()) + 1
                    problems.append((line, (s_match.group(1) or "fetch('/...')"), f"test `{title}`"))
            for h_name, (h_line, s_name, _, has_late_goto) in helpers_touching_storage.items():
                if not has_late_goto:
                    h_call = re.search(rf"\b{re.escape(h_name)}\s*\(", body)
                    if h_call:
                        g_match = opens_the_page.search(body[:h_call.start()])
                        if not g_match:
                            line = text.count("\n", 0, begin + h_call.start()) + 1
                            problems.append((line, s_name, f"test `{title}` calling `{h_name}`"))

    return problems


_A_LOCAL_REQUIRE = re.compile(r"\b(?:const|let|var)\s+require\s*=|\bcreateRequire\b")
_A_REQUIRE_CALL = re.compile(r"(?<![\w$.])require\s*\(")


def module_system_mismatch(project_root: Path, path: Path, text: str) -> list[tuple[int, str]]:
    """(line, why) where a test calls CommonJS `require` in a file Node loads as an ES module.

    In a package whose manifest says `"type": "module"` - or in an `.mjs` file -
    `require` is not defined, and the file throws before any of its tests run.
    A file that makes its own `require` with `createRequire` (Node's documented
    way to load CommonJS from an ES module) is fine, as is a comment.
    """
    if path.suffix not in {".js", ".mjs", ".ts"}:
        return []
    is_module = path.suffix == ".mjs"
    if not is_module:
        try:
            import json

            manifest = json.loads((project_root / "package.json").read_text(encoding="utf-8"))
            is_module = isinstance(manifest, dict) and manifest.get("type") == "module"
        except (OSError, ValueError):
            return []
    code = code_only(text)
    if not is_module or _A_LOCAL_REQUIRE.search(code):
        return []
    match = _A_REQUIRE_CALL.search(code)
    if not match:
        return []
    line = code.count("\n", 0, match.start()) + 1
    statement = code.splitlines()[line - 1] if line <= len(code.splitlines()) else ""
    # Inside a function the call throws only when that code runs; at the top it throws as the file loads.
    when = ("the test around it fails with `require is not defined`" if statement[:1].isspace()
            else "it throws before its tests run")
    return [(
        line,
        "uses CommonJS `require(...)` in a file Node loads as an ES module (`package.json` "
        f"says `\"type\": \"module\"`), so {when}. {_the_import_instead(code, statement)}",
    )]


_A_REQUIRE_STATEMENT = re.compile(
    r"""^\s*(?:const|let|var)\s+(\{[^}]*\}|[A-Za-z_$][\w$]*)\s*=\s*require\(\s*(['"])([^'"]+)\2\s*\)"""
)
_AN_IMPORT = re.compile(r"""^\s*import\s+([^'";]+?)\s+from\s+(['"])([^'"]+)\2""", re.M)


def _the_import_instead(code: str, statement: str) -> str:
    """The exact correction for one `require` statement: the line to delete, or the `import` to write at the top.

    Measured on one run: told to "use `import` (`import { test, expect } from '@playwright/test';`)" about a
    `require` inside one test of a module whose name the file already imported at its top, QA kept the line through
    three review rounds and the suite was locked with it.
    """
    found = _A_REQUIRE_STATEMENT.match(statement)
    if not found:
        return "Load it with an `import` at the top of the file instead."
    target, module = found.group(1), found.group(3)
    names = ({part.split(":")[-1].strip() for part in target.strip("{} ").split(",") if part.strip()}
             if target.startswith("{") else {target})
    for imported in _AN_IMPORT.finditer(code):
        if imported.group(3) != module:
            continue
        have = {part.split(" as ")[-1].strip() for part in imported.group(1).replace("{", ",").replace("}", ",").split(",")}
        if names <= have:
            where = code.count("\n", 0, imported.start()) + 1
            return (f"Delete the line `{statement.strip()[:160]}`: line {where} already imports "
                    f"{', '.join(f'`{name}`' for name in sorted(names))} from '{module}'.")
    written = f"import {target.strip()} from '{module}';" if target.startswith("{") else (
        f"import {target} from '{module}';")
    return f"Delete it and write `{written}` at the top of the file, with the other imports."


_AN_ASYNC_HELPER = re.compile(
    r"""(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*async\b|async\s+function\s+([A-Za-z_$][\w$]*)\b"""
)
#: What may follow a promise: a method every promise has.
_PROMISE_METHOD = re.compile(r"\)\s*\.\s*(?:then|catch|finally)\b")


def _the_call_s_end(code: str, start: int) -> int:
    """The index just past the `)` closing the call whose `(` is at or after `start`."""
    depth, quote, k = 0, "", code.find("(", start)
    if k < 0:
        return len(code)
    while k < len(code):
        char = code[k]
        if quote:
            if char == "\\":
                k += 2
                continue
            if char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if not depth:
                return k + 1
        k += 1
    return len(code)


def unawaited_helpers(text: str) -> list[tuple[int, str]]:
    """(line, helper) where an async helper of the file is used without being awaited.

    An async function returns a Promise; a locator method called on it, or a
    variable that holds it and is used as the value, throws "is not a
    function". A call inside an expression that is awaited (`await
    Promise.all([helper(a), helper(b)])`), one that is returned, and one whose
    promise is handled with `then`, `catch` or `finally` are all fine.
    """
    code = code_only(text)
    helpers = {m.group(1) or m.group(2) for m in _AN_ASYNC_HELPER.finditer(code) if m.group(1) or m.group(2)}
    found: list[tuple[int, str]] = []
    for name in sorted(helpers):
        for match in re.finditer(rf"(?<![\w$.]){re.escape(name)}\s*\(", code):
            line_start = code.rfind("\n", 0, match.start()) + 1
            statement_start = max(code.rfind(";", 0, match.start()), code.rfind("{", 0, match.start()),
                                  code.rfind("}", 0, match.start()), line_start - 1) + 1
            before = code[statement_start:match.start()]
            if re.search(r"\b(?:await|return)\b", before) or re.search(r"\bfunction\s*$", before):
                continue
            end = _the_call_s_end(code, match.start())
            after = code[end - 1:end + 40]
            if _PROMISE_METHOD.match(after):
                continue
            assigned = re.search(r"\b(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*=\s*$", before)
            chained = re.match(r"\)\s*\.", after)
            if assigned or chained:
                found.append((code.count("\n", 0, match.start()) + 1, name))
    return sorted(set(found))


_A_LOCATOR_WITH_A_NAME = re.compile(r"""\blocator\s*\(\s*(['"`])[^'"`]+\1\s*,\s*\{[^}]*\bname\s*:""")


def locators_with_a_name_option(text: str) -> list[int]:
    """Lines where `locator(selector, { name })` is called: Playwright ignores `name` there.

    `locator()` takes only `hasText`, `hasNotText`, `has` and `hasNot`, so the
    locator matches every element the selector does. Measured on one run: two
    locked tests counted `locator('button', { name: 'Edit' })` and found both
    of a page's controls, and specialists spent 102 minutes on a product that
    was right.
    """
    code = code_only(text)
    return sorted({code.count("\n", 0, m.start()) + 1 for m in _A_LOCATOR_WITH_A_NAME.finditer(code)})


#: Text a page locator matches, given as a string that starts with `^` or ends with `$`: a pattern written as text.
_A_PATTERN_AS_TEXT = re.compile(
    r"""(?:\bhas(?:Not)?Text\s*:\s*|\bgetByText\s*\(\s*)(['"`])(\^[^'"`\n]*|[^'"`\n]*\$|"""
    # Backslashes meant for a regular expression, in a string: `'Lifecycle task \\(edited\\)'`. Measured on one
    # run: Playwright looked for the backslashes, and the test failed every round until a dispute named it.
    r"""[^'"`\n]*\\\\[()\[\]{}.*+?|dDsSwW][^'"`\n]*)\1"""
)


def whole_page_lookups(text: str, per_record: list[str]) -> list[int]:
    """Lines that ask the whole page (`page.getBy...`) for a control named in `per_record`, which every record has.

    The page has one per record, so the lookup matches several and the runner refuses it - but only once the product
    draws more than one record (measured: a whole fix round went by first). Find the record, then the control in it.
    """
    if not per_record:
        return []
    names = "|".join(re.escape(name) for name in per_record)
    lookup = re.compile(rf"""(?<![\w.])page\s*\.\s*getBy(?:Role|Text|Label)\s*\([^)]*?['"`](?:{names})['"`]""")
    code = code_only(text)
    return sorted({code.count("\n", 0, m.start()) + 1 for m in lookup.finditer(code)})


def locators_matching_a_pattern_as_text(text: str) -> list[int]:
    """Lines where a locator is given `'^B$'` as text: Playwright matches a string as text, so it looks for `^B$`.

    Only a regular expression literal (`/^B$/`) is a pattern. Measured on one run: a filtering test waited for a
    control inside an item no page shows, fixers spent an hour on a product that filtered, and the same locator's
    `not.toBeVisible()` passed whatever the page drew.
    """
    code = code_only(text)
    return sorted({code.count("\n", 0, m.start()) + 1 for m in _A_PATTERN_AS_TEXT.finditer(code)})


#: Something only the test can know: the clock, a random number, a fresh id.
_MADE_AT_RUN_TIME = re.compile(
    r"\bDate\s*\.\s*now\s*\(|\bMath\s*\.\s*random\s*\(|\brandomUUID\s*\(|\bperformance\s*\.\s*now\s*\(|"
    r"\bnew\s+Date\s*\(\s*\)\s*\.\s*(?:getTime|valueOf|toISOString)\s*\("
)
_A_BINDING = re.compile(r"\b(?:const|let|var)\s+(\w+)\s*=\s*([^;\n]+)")
#: A binding whose own making sends what it makes to the product - a request, a field filled - and so gives it.
#: Measured on one run: `const bm = await (await request.post('/api/x', { data: { title: `x-${Date.now()}` } })).json()`
#: read back as `bm.title` sent a locked suite to its writers four times.
_GIVEN_IN_ITS_MAKING = re.compile(r"\brequest\s*\.\s*(?:post|put|patch|fetch)\s*\(|\bfetch\s*\(|\.\s*(?:fill|type|pressSequentially)\s*\(")
#: What stands just before a value a test looks for, not one it gives:
#: `hasText: v`, `getByRole('row', { name: v`, `getByText(v`, `toHaveText(v`,
#: `text=${v`. A `name:` anywhere else may be a request body's - given.
_LOOKED_FOR = re.compile(
    r"""(?:\bhasText\s*:|\bgetByRole\s*\([^()]*\{[^{}()]*\bname\s*:|\bgetBy\w+\s*\(|\.\s*to[A-Z]\w*\s*\(|"""
    r"""text=\$\{|has-text\(\s*['"`]?\$\{)\s*$"""
)


def expects_what_it_never_gave(text: str) -> list[tuple[int, str, str]]:
    """(line, title, value) of each test that looks for a value it made and never gave the product.

    A value made by the test at run time - from the clock, a random number, a
    fresh id, or a helper of the file that uses one - exists only in the test.
    A test that looks for it on the page without first entering it, sending
    it, or passing it to anything that might, can never pass. Measured on one
    run: the locked test of adding, editing and deleting in turn made a new
    title, pressed Save without typing it, and looked for an item showing it;
    every round of three sprints failed it, and the criterion was deferred.
    """
    starts = [match.start() for match in _A_TEST.finditer(text)]
    makers, givers = set(), set()
    helpers = list(_A_HELPER.finditer(text))
    bounds = sorted({*starts, *(match.start() for match in helpers), len(text)})
    for match in helpers:
        name = match.group(1) or match.group(2)
        body = text[match.end():next(at for at in bounds if at > match.start())]
        # A helper that sends what it is given or makes (a request, a field filled) gives it, and what it hands back
        # is the product's. Measured on one run: `createTask` titled a record from the clock, posted it and returned
        # the answer, and fourteen reads of `made.body.id` were findings that kept a locked suite open.
        if name and _GIVEN_IN_ITS_MAKING.search(body):
            givers.add(name)
        elif name and _MADE_AT_RUN_TIME.search(body[:400]):
            makers.add(name)
    made_by = re.compile(
        _MADE_AT_RUN_TIME.pattern
        + "".join(rf"|\b{re.escape(name)}\s*\(" for name in sorted(makers))
    )
    given_by = re.compile("|".join(
        [_GIVEN_IN_ITS_MAKING.pattern, *(rf"\b{re.escape(name)}\s*\(" for name in sorted(givers))]))
    found = []
    for begin, end in zip(starts, starts[1:] + [len(text)]):
        body = text[begin:end]
        title = re.match(r"""test\s*\(\s*(['"`])(.*?)\1""", body)
        for binding in _A_BINDING.finditer(body):
            value, made = binding.group(1), binding.group(2)
            if not made_by.search(made) or given_by.search(made):
                continue
            uses = [use for use in re.finditer(rf"\b{re.escape(value)}\b", body) if use.start() >= binding.end()]
            looked = [use for use in uses if _LOOKED_FOR.search(body[max(0, use.start() - 120):use.start()])]
            if looked and len(looked) == len(uses):
                line = text.count("\n", 0, begin + looked[0].start()) + 1
                found.append((line, title.group(2) if title else "a test", value))
    return found


#: A position in a list a test reads: `.nth(1)`, `.first()`, `.last()`.
_A_POSITION = re.compile(r"\.\s*(?:nth\s*\(\s*(\d+)\s*\)|(first)\s*\(\s*\)|(last)\s*\(\s*\))")
#: What a test asserts a thing shows.
_ITS_TEXT = re.compile(r"\b(?:toContainText|toHaveText)\s*\(|\bgetByText\s*\(")


def positions_it_asserts(text: str) -> list[tuple[int, str, list[str]]]:
    """(line, title, positions) of each test that asserts what is shown at two or more places in a list.

    Reading a position to act on it - the first item's checkbox - says nothing
    about order; asserting what two positions show does. Measured on one run:
    the locked list test added two items and expected the second at
    position 0 and the first at position 1 - newest first - while the locked
    removal test removed the first item and expected the second to remain -
    oldest first. Each fix that made one pass broke the other, twice, and
    neither criterion said anything about order.
    """
    found = []
    starts = [match.start() for match in _A_TEST.finditer(text)]
    for begin, end in zip(starts, starts[1:] + [len(text)]):
        body = text[begin:end]
        title = re.match(r"""test\s*\(\s*(['"`])(.*?)\1""", body)
        held: dict[str, str] = {}
        positions: list[str] = []
        first_line = 0
        offset = 0
        for statement in body.split(";"):
            where = [
                match.group(1) or ("0" if match.group(2) else "last")
                for match in _A_POSITION.finditer(statement)
            ]
            bound = re.match(r"\s*(?:const|let|var)\s+(\w+)\s*=", statement)
            if bound and where:
                held[bound.group(1)] = where[-1]
            if _ITS_TEXT.search(statement):
                asserted = where[-1:] or [
                    held[name] for name in held if re.search(rf"\b{re.escape(name)}\b", statement)
                ][-1:]
                for position in asserted:
                    if position not in positions:
                        positions.append(position)
                        first_line = first_line or text.count("\n", 0, begin + offset) + 1
            offset += len(statement) + 1
        if len(positions) >= 2:
            found.append((first_line, title.group(2) if title else "a test", positions))
    return found


_FILTERED_BY_TEXT = re.compile(r"""\.filter\(\{\s*hasText:\s*(?:'([^'\n]+)'|"([^"\n]+)"|/([^/\n]+)/\w*)""")
#: What a test looked for inside the filtered item: `.getByLabel('Edit title')`
#: or `.getByRole('button', { name: 'Save' })`.
_WITHIN_THE_FILTER = re.compile(
    r"""^\s*\}?\s*\)?\s*\.(?:getByLabel\(\s*'([^']+)'|getByRole\(\s*'\w+'\s*,\s*\{\s*name:\s*'([^']+)')"""
)
#: A line of the page tree for a field, its value after the colon.
_A_FIELD_LINE = re.compile(r"^\s*-\s*(?:textbox|searchbox|combobox|spinbutton)\b.*:\s*(.+)$")


def a_locator_filtered_by_a_field_value(message: str) -> str | None:
    """The text, when a test failed on a locator filtered by it and the page shows it only in a field.

    A field's value is not the text of what holds it, so `filter({ hasText })`
    stops matching an item the moment its text moves into a field to be
    edited. Measured on one run: three locked edit tests found the "Edit
    title" field and the "Save" control inside the item filtered by its title;
    the page they failed on showed the item holding a field "Edit title" whose
    value was that title - and nothing else with it - on every round of three
    attempts at a sprint.
    """
    message = message or ""
    found = _FILTERED_BY_TEXT.search(message)
    if not found or not ("Timeout" in message or "element(s) not found" in message):
        return None
    said = next(group for group in found.groups() if group)
    page = message.split("What the page showed when this failed:", 1)
    if len(page) < 2:
        return None
    lines = [line for line in page[1].splitlines() if said in line]
    if lines:
        return said if all(_A_FIELD_LINE.match(line) for line in lines) else None
    # Shown nowhere at all: the field's value was changed too. The test's own
    # target - the field or control it looked for inside the item - being on
    # the page is the evidence the item is there, being edited.
    target = _WITHIN_THE_FILTER.search(message[found.end():found.end() + 200])
    wanted = target and (target.group(1) or target.group(2))
    if wanted and f'"{wanted}"' in page[1]:
        return said
    return None


#: How a test finds a control by a name, with `{name}` for the name escaped.
#: A suite that never finds a control the brief names this way cannot tell a
#: product that gave it that name from one that did not.
FINDS_BY_NAME = (
    r"""\bgetByLabel\s*\(\s*(?:(['"`]){name}\1|/\^?{name}\$?/)""",
    r"""\bgetByRole\s*\([^()]*\bname\s*:\s*(?:(['"`]){name}\1|/\^?{name}\$?/)""",
)

#: The whole shape of a test, callback included. The example once ended in
#: `...`; one run's QA wrote `async (page) => ...`, Playwright refused every
#: test before running any ("First argument must use the object destructuring
#: pattern"), and QA spent ten minutes reading Playwright's own source to learn
#: that a test receives its fixtures as one object.
NAMING = """Each test's title starts with the id of the criterion it proves, in square
brackets, and its callback takes the fixtures it uses as one destructured object:
`test('[AC-3] a completed item stays completed after a reload', async ({ page }) => { ... })`
(`async ({ request }) => ...` for a service; never `async (page) => ...`, which
Playwright refuses before running any test). A test that proves two:
`[AC-3][AC-4] ...`. A test with no criterion id in its title proves nothing the
harness can count."""


#: A Playwright failure raised by the spec's own code. Product code runs in the
#: page, where its errors surface through `page.evaluate` or as failed
#: expectations, so a bare TypeError or ReferenceError is the test's. One run's
#: locked suite called `addTask(page, ...)` on a helper declared
#: `addTask({ page }, ...)`: nine of eleven tests threw before touching the page.
#:
#: And Playwright's own refusals of the spec's shape, which no product can get
#: past: one run's locked suite left a test unclosed, so the next two were
#: written inside its body and the runner failed it with "did not expect
#: test() to be called here" - read as the product failing, round after round.
#: A test's own code that no product can pass, read from the test's source -
#: its failure is an ordinary assertion and says nothing. Measured on one gate
#: run: `const id = (await request.get(...)).json().then((r) => r.id)` stores a
#: Promise, the request was sent with `assignee_id: {}`, the service rightly
#: answered 422, and fixers bent the product to coerce it for an hour.
#: Playwright's page assertions: they wait for the page and return a promise, so each needs `await`.
_PAGE_MATCHERS = (
    "toBeVisible|toBeHidden|toHaveText|toContainText|toHaveCount|toBeChecked|toHaveValue|toHaveValues|"
    "toHaveAttribute|toBeEnabled|toBeDisabled|toBeEditable|toHaveURL|toHaveTitle|toBeAttached|toBeEmpty|"
    "toBeFocused|toHaveClass|toHaveId|toHaveCSS|toHaveJSProperty|toHaveScreenshot|toBeInViewport|toHaveAccessibleName"
)
_AN_UNAWAITED_PAGE_ASSERTION = re.compile(
    r"^[ \t]*expect\s*\((?:(?!\n[ \t]*(?:await|const|let|var|expect)\b)[\s\S]){0,400}?\)\s*\.\s*(?:not\s*\.\s*)?(?:"
    + _PAGE_MATCHERS + r")\s*\(",
    re.M,
)


def unawaited_page_assertions(text: str) -> list[int]:
    """The lines where a Playwright page assertion is a statement of its own without `await`.

    Unawaited, the test does not wait for it: it passes a product that fails it, or fails detached at a line it
    never reached. Measured on one run: dozens in one suite, and two fixers chased the detached failure.
    """
    if "@playwright/test" not in text:
        return []
    code = code_only(text)
    return [code.count("\n", 0, m.start()) + 1 for m in _AN_UNAWAITED_PAGE_ASSERTION.finditer(code)]


#: How a test file of this language defines a helper of its own, with a group `name`
#: (`app.acceptance.suite.helpers_whose_result_differs_each_call`): `function unique(prefix) {`,
#: `const unique = (prefix) => ...`, `const unique = async function (prefix) {`.
HELPER_DEFINITIONS = (
    r"\b(?:async\s+)?function\s*\*?\s*(?P<name>[A-Za-z_$][\w$]*)\s*\([^)]*\)\s*(?::[^{=]*)?\{",
    r"\b(?:const|let|var)\s+(?P<name>[A-Za-z_$][\w$]*)\s*(?::[^=]*)?=\s*(?:async\s*)?"
    r"(?:function\s*\*?\s*[\w$]*\s*\([^)]*\)\s*(?::[^{=]*)?\{|(?:\([^()]*\)|[A-Za-z_$][\w$]*)\s*(?::[^=]*)?=>)",
)
#: Where such a helper's code ends: "braces" - at the brace that closes its body, or its arrow's one expression.
HELPER_BODY = "braces"
#: What gives a different value on every call: a random id, a random draw, a clock in milliseconds or finer, a counter
#: stepped on. Not a date (`toDateString`, a day): two calls a test makes close together give the same one.
VALUES_MADE_EACH_CALL = (
    r"\brandomUUID\s*\(",
    r"\brandomBytes\s*\(",
    r"\bgetRandomValues\s*\(",
    r"\bMath\.random\s*\(",
    r"\bDate\.now\s*\(",
    r"\bnew\s+Date\s*\(\s*\)\s*\.(?:getTime|valueOf|toISOString)\s*\(",
    r"\bperformance\.now\s*\(",
    r"\bprocess\.hrtime\b",
    r"\b(?:nanoid|uuidv4|v4|uuid)\s*\(",
    r"\+\+\s*[A-Za-z_$][\w$.]*|[A-Za-z_$][\w$.]*\s*\+\+",
)

#: Fields taken straight off a response, not its body: `const { id } = await request.post(...)`, `= await fetch(...)`.
#: A response object has no such field, so `id` is undefined on every product. Measured on one run: four locked tests
#: posted a note, read `id` off the response, asked for `/notes/undefined` and got 404; three fixes of a right product
#: were reverted before anyone read the test.
FIELDS_OFF_A_RESPONSE = (
    r"""\b(?:const|let|var)\s*\{[^}=]*\}\s*=\s*await\s+(?:(?:[\w$]+\.)?request\.(?:get|post|put|patch|delete|head|fetch)"""
    r"""|fetch)\s*\(""")

TEST_SOURCE_BUGS = (
    FIELDS_OFF_A_RESPONSE,
    r"\b(?:const|let|var)\s+\w+\s*=\s*\(\s*await\b[^;]*?\)\s*\.json\(\)\s*\.then\(",
    # A field read off `json()` itself: `res.json().id`, `res.json()['id']`. It returns a promise - in Playwright and in
    # fetch alike - so the field is undefined on every product. Measured on one run: `createResp.json().id` sent
    # `DELETE /api/bookmarks/undefined`, the service rightly answered 422, and five locked tests went past the cap.
    r"\.json\(\)\s*(?:\.\s*(?!then\b|catch\b|finally\b)[A-Za-z_$][\w$]*|\[)",
    # A lookup by empty text: `getByText('')`, `filter({ hasText: '' })`. It matches nearly every element, so "it is
    # not visible" never holds and "it is visible" holds on any page. Measured on one run: a dispute's rewrite asserted
    # `expect(page.getByText('')).not.toBeVisible()`, and a right product failed it through every round after.
    # Text of only spaces is the same: the runner collapses white space, so `getByText('   ')` looks up empty text too
    # (measured on one run: a refusal test asserted `getByText('   ')` was not visible, and every fix was reverted).
    r"""\b(?:getByText|getByLabel|getByPlaceholder)\(\s*(['"`])[ \t]*\1\s*[,)]|\bhasText\s*:\s*(['"`])[ \t]*\2""",
)

#: What each of `TEST_SOURCE_BUGS` does wrong, by its pattern, for the finding that names it; a pattern not here keeps
#: a promise as a value. Measured on one run: an empty-text lookup was reported as an unawaited promise, so the
#: writers were told to await something that needed no await.
TEST_SOURCE_BUG_WHY = {
    FIELDS_OFF_A_RESPONSE: ("takes fields straight off the response, which has none of the body's fields - read the "
                            "body first (`await response.json()`) and take them from that"),
    TEST_SOURCE_BUGS[-1]: ("looks an element up by empty text, which matches nearly every element on the page - "
                           "name the text, label or placeholder it means to find"),
}

TEST_BUGS = (
    r"Playwright Test did not expect \S+ to be called here",
    r"First argument must use the object destructuring pattern",
    # Not a body that is not JSON: `response.json()` on a product's `404 Not Found` throws a SyntaxError
    # naming JSON. Measured on one run: fourteen right tests were sent back to QA as broken for it.
    # Nor a request nothing answered: Node's `fetch` says `TypeError: fetch failed` when no server is listening -
    # measured on one run, a start-script test's request reopened the suite while the service had not come up.
    r"^(?!.*\bevaluate\b)(?!.*\bSyntaxError\b.*\bJSON\b)(?!.*\bTypeError: fetch failed\b).*\b(?:TypeError|ReferenceError|SyntaxError)\b",
    r"^(?!.*\bevaluate\b).*Cannot read propert(?:y|ies) of (?:undefined|null)",
    r"^(?!.*\bevaluate\b).*\bis not a function\b",
    r"^(?!.*\bevaluate\b).*\bis not defined\b",
    # A request to an address the suite never serves: it starts the product on
    # a port of its own and gives tests that address as `baseURL`. Measured on
    # one gate run: a helper built `new URL('/api/tasks', 'http://localhost')`
    # and every test using it failed on `connect ECONNREFUSED ::1:80`.
    r"\bconnect ECONNREFUSED (?:\[?::1\]?|127\.0\.0\.1|localhost):(?:80|443)\b",
)


#: A field read off nothing, in the runner's words, and the field: `Cannot read properties of null (reading 'token')`.
_READ_OFF_NOTHING = re.compile(r"Cannot read propert(?:y|ies) of (?:null|undefined) \(reading '([^'\n]*)'\)")
#: The line the runner points at in its code frame: `> 43 |     expect(typeof body.refresh_token).toBe('string');`.
_THE_FAILING_LINE = re.compile(r"^\s*>\s*\d+\s*\|(.*)$", re.M)
#: Where a test begins in a spec file, and its title.
_A_SPEC_TEST = re.compile(r"""^[ \t]*(?:test|it)(?:\.\w+)?\(\s*(['"`])(.+?)\1""", re.M)
#: The product's answer read as JSON.
_AN_ANSWER = re.compile(r"""\.json\s*\(\s*\)""")
#: The product's answer, or nothing when it is not OK: `res.ok() ? await res.json() : null`,
#: `!res.ok() ? null : await res.json()`, `res.status() === 200 ? ... : undefined`, `res.json().catch(() => null)`.
_AN_ANSWER_OR_NOTHING = re.compile(
    r"""\b(?:ok|status)\b(?:\s*\(\s*\))?[^?;\n]{0,40}\?[^:;\n]{0,200}\.json\s*\(\s*\)[^:;\n]{0,40}:\s*(?:null|undefined)\b"""
    r"""|\b(?:ok|status)\b(?:\s*\(\s*\))?[^?;\n]{0,40}\?\s*(?:null|undefined)\s*:[^;\n]{0,200}\.json\s*\(\s*\)"""
    r"""|\.json\s*\(\s*\)\s*\.catch\s*\(\s*\(?\s*[\w$]*\s*\)?\s*=>\s*(?:null|undefined)\s*\)""")
#: A helper that gives nothing when the product's answer is not OK: `if (!res.ok()) return null;`.
_NOTHING_WHEN_NOT_OK = re.compile(
    r"""\bif\s*\(\s*!\s*[\w$.]+\.ok\b(?:\s*\(\s*\))?\s*\)\s*\{?\s*return\b(?:\s*(?:null|undefined))?\s*[;}\n]"""
    r"""|\bif\s*\(\s*[\w$.]+\.status\b(?:\s*\(\s*\))?\s*(?:!==?|<|>=?)\s*\d+\s*\)\s*\{?\s*return\b"""
    r"""(?:\s*(?:null|undefined))?\s*[;}\n]""")
#: An expression up to its statement's end; a ternary carried on to lines that begin with `?` or `:` stays whole.
_AN_EXPRESSION = r"""([^;\n]{1,400}(?:\n[ \t]*[?:][^;\n]{0,400})*)"""
_A_DESTRUCTURING = re.compile(r"""\b(?:const|let|var)\s*\{([^{}]*)\}\s*=\s*""" + _AN_EXPRESSION)
_A_CALL_OF = re.compile(r"""^\s*(?:await\s+)?([A-Za-z_$][\w$]*)\s*\(""")
_A_DECLARED_NAME = re.compile(r"""\b(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=|\b(?:const|let|var)\s*\{([^{}]*)\}\s*=""")
#: An assertion on a response's status: `expect(res.status()).toBe(200)`, `expect(res.ok()).toBeTruthy()`,
#: `await expect(res).toBeOK()`.
_A_STATUS_ASSERTED = re.compile(
    r"""\bexpect\s*\(\s*([A-Za-z_$][\w$]*)\s*\.\s*(?:status|ok|statusCode)\b|\bexpect\s*\([^;\n]*\)\s*\.\s*toBeOK\s*\(""")
_NOT_A_VALUE = frozenset({"await", "typeof", "return", "new", "this", "expect", "JSON", "Object", "Array", "String"})


def _the_function(text: str, name: str) -> str:
    """The text of the function `name` the file defines, from its name to its closing brace; "" when none."""
    start = re.search(
        rf"""\bfunction\s+{re.escape(name)}\s*\(|\b(?:const|let|var)\s+{re.escape(name)}\s*=\s*(?:async\s*)?"""
        r"""(?:function\b|\([^()]*\)\s*=>|[A-Za-z_$][\w$]*\s*=>)""", text)
    if start is None:
        return ""
    opened = text.find("{", start.end())
    if opened < 0:
        return ""
    depth = 0
    for at in range(opened, min(len(text), opened + 6000)):
        depth += {"{": 1, "}": -1}.get(text[at], 0)
        if depth == 0:
            return text[start.start():at + 1]
    return ""


def _the_key_for(name: str, pattern: str) -> str | None:
    """The key a destructuring pattern's `{...}` takes `name` from (`body`, `body: name`); None when it binds none."""
    for part in pattern.split(","):
        key, _, alias = part.split("=", 1)[0].partition(":")
        if (alias or key).strip() == name:
            return key.strip()
    return None


def _an_answer_in(expression: str, text: str, key: str | None, depth: int) -> bool:
    """Whether `expression` (or its field `key`) is the product's answer, or nothing when that answer is not OK."""
    if _AN_ANSWER_OR_NOTHING.search(expression) or (key is None and _AN_ANSWER.search(expression)):
        return True
    called = _A_CALL_OF.match(expression)
    helper = _the_function(text, called.group(1)) if called and depth < 2 else ""
    if not helper or not _AN_ANSWER.search(helper):
        return key is not None and _AN_ANSWER.search(expression) is not None
    if key is not None:
        given = re.search(rf"""(?<![\w$.]){re.escape(key)}\s*:\s*([^,{{}}\n]{{1,300}})""", helper)
        if given is not None and _an_answer_in(given.group(1), text, None, depth + 1):
            return True
        return _given_by_the_product(key, helper, text, depth + 1)
    if _NOTHING_WHEN_NOT_OK.search(helper):
        return True
    returned = [m.group(1) for m in re.finditer(r"""\breturn\s+""" + _AN_EXPRESSION, helper)]
    return bool(returned) and all(
        _an_answer_in(value, text, None, depth + 1) or (
            re.fullmatch(r"\s*([A-Za-z_$][\w$]*)\s*", value) is not None
            and _given_by_the_product(value.strip(), helper, text, depth + 1))
        for value in returned)


def _given_by_the_product(name: str, scope: str, text: str, depth: int = 0) -> bool:
    """Whether `scope` gives `name` a value, and every value it gives it is the product's answer or nothing when that
    answer is not OK - read off `.json()`, or from a function of the file (`text`) that gives that."""
    given = False
    for found in re.finditer(rf"""(?<![\w$.]){re.escape(name)}\s*=(?![=>])\s*""" + _AN_EXPRESSION, scope):
        given = True
        if not _an_answer_in(found.group(1), text, None, depth):
            return False
    for found in _A_DESTRUCTURING.finditer(scope):
        key = _the_key_for(name, found.group(1))
        if key is None:
            continue
        given = True
        if not _an_answer_in(found.group(2), text, key, depth):
            return False
    return given


def _the_spec_tests(text: str) -> list[tuple[int, str, str]]:
    """(line, title, body) of each test of a spec file's code."""
    starts = list(_A_SPEC_TEST.finditer(text))
    return [(text.count("\n", 0, match.start()) + 1, match.group(2).strip(),
             text[match.start():starts[index + 1].start() if index + 1 < len(starts) else len(text)])
            for index, match in enumerate(starts)]


#: A control pressed or ticked: `.click(`, `.dblclick(`, `.tap(`, `.check(`, `.uncheck(`, `.setChecked(`.
_A_PRESS = re.compile(r"""\.\s*(?:(?:dbl)?clic[k]|tap|check|uncheck|setChecked)\s*\(""")
#: A step that changes or leaves the page some other way: typing, a key, a choice, a visit, a reload, going back.
_ANOTHER_STEP = re.compile(
    r"""\.\s*(?:fill|type|press|pressSequentially|clear|selectOption|setInputFiles|goto|reload|goBack|goForward|"""
    r"""evaluate|dispatchEvent|dragTo|hover|focus)\s*\(""")
#: A field emptied or given only blanks: `.fill('')`, `.fill('   ')`, `.clear()`.
_AN_EMPTYING = re.compile(r"""\.\s*(?:fill|type|pressSequentially)\s*\(\s*(['"`])[ \t]*\1\s*[,)]|\.\s*clear\s*\(""")
#: A call of anything awaited: a helper of the suite's own does what this reader cannot see.
_AN_AWAITED_CALL = re.compile(r"""\bawait\s+(?!expect\b)[A-Za-z_$][\w$]*\s*\(""")
#: A lookup that finds a control by a name: by role with a name, by label, by text, by title.
_A_NAMED_LOOKUP = re.compile(
    r"""\bgetByRole\s*\(\s*(['"])\w+\1\s*(?:,\s*\{(?P<options>[^{}]*)\})?\s*\)"""
    r"""|\bgetBy(?:Label|Text|Title)\s*\(\s*(?P<quote>['"])(?P<name>(?:(?!(?P=quote)).)*)(?P=quote)""")
_A_LOCATOR_BOUND = re.compile(r"""^\s*(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=(?![=>])\s*(?:await\s+)?(.*)$""", re.S)
_AN_EXPECT_OF = re.compile(r"""\bexpect(?:\s*\.\s*soft)?\s*\(""")


def _the_control_named(expression: str, held: dict[str, str]) -> str:
    """The name of the control `expression` finds: its last lookup's name, or the name of the locator it starts from
    when it looks nothing up itself; "" when it finds one by no name."""
    lookups = list(_A_NAMED_LOOKUP.finditer(expression))
    if lookups:
        last = lookups[-1]
        if last.group("name") is not None:
            return last.group("name")
        named = _NAME_OPTION.search(last.group("options") or "")
        return named.group(2) if named else ""
    head = re.match(r"\s*(?:await\s+)?([A-Za-z_$][\w$]*)", expression)
    return held.get(head.group(1), "") if head else ""


#: A quoted text or a pattern literal in a matcher's arguments: `.toContainText('reading')`, `.toHaveText(/done/i)`.
_A_MATCHER_TEXT = re.compile(r"""(['"`])((?:\\.|(?!\1)[^\\\n])*)\1|(?<=[(,\s])/((?:\\.|[^/\\\n])+)/[a-z]*""")


def _what_a_matcher_says(matcher: str) -> str:
    """The texts an assertion's matcher holds the page to, joined by " | "; "" when it names none."""
    found = []
    for literal in _A_MATCHER_TEXT.finditer(matcher):
        text = literal.group(2) if literal.group(2) is not None else re.sub(r"\\(.)", r"\1", literal.group(3) or "")
        if text.strip():
            found.append(text.strip())
    return " | ".join(found)


def page_steps(text: str) -> list[tuple[int, str, list[tuple[int, str, str, str]]]]:
    """(line, title, steps) of each test of a Playwright spec file; each step (line, kind, name, said) in the test's
    order.

    `kind` is "press" for a control pressed or ticked, "expect" for an assertion, "empty" for a field emptied or given
    only blanks, "other" for typing, a key, a choice, a visit or a reload, or a call of the suite's own helper; a
    locator only bound to a name is no step. `name` is the name the
    control was found by (`getByRole('button', { name: 'Save' })`, `getByLabel('Done')`, or a name bound to one), ""
    when it was found by none - a list item narrowed by its text, a class. `said` is, for an assertion, the texts its
    matcher holds the page to (`toContainText('reading')` says "reading"; the subject's own lookup is not said), and
    "" for every other step."""
    found = []
    for line, title, whole in _the_spec_tests(code_only(text)):
        arrow = whole.find("=>")
        opens = whole.find("{", arrow) if arrow >= 0 else -1
        if opens < 0:
            continue
        body = _the_block(whole[opens + 1:])
        held: dict[str, str] = {}
        steps: list[tuple[int, str, str, str]] = []
        for offset, statement in _statements(body):
            at = line + whole.count("\n", 0, opens + 1 + offset + len(statement) - len(statement.lstrip()))
            bound = _A_LOCATOR_BOUND.match(statement)
            pressed = _A_PRESS.search(statement)
            expects = _AN_EXPECT_OF.search(statement)
            if expects:
                closes = _the_closing_paren(statement, expects.end())
                subject = statement[expects.end():closes if closes > 0 else len(statement)]
                said = _what_a_matcher_says(statement[closes + 1:]) if closes > 0 else ""
                steps.append((at, "expect", _the_control_named(subject, held), said))
            elif pressed:
                expression = re.sub(r"^\s*(?:(?:const|let|var)\s+[A-Za-z_$][\w$]*\s*=\s*)?(?:await\s+)?", "",
                                    statement[:pressed.start()])
                steps.append((at, "press", _the_control_named(expression, held), ""))
            elif _AN_EMPTYING.search(statement):
                steps.append((at, "empty", "", ""))
            elif _ANOTHER_STEP.search(statement) or _AN_AWAITED_CALL.search(statement):
                steps.append((at, "other", "", ""))
            elif bound:
                held[bound.group(1)] = _the_control_named(bound.group(2), held)
        found.append((line, title, steps))
    return found


def null_from_the_product(text: str, test_name: str, message: str) -> bool:
    """Whether a test's "Cannot read properties of null (reading 'x')" read a field off the product's own answer.

    `text` is the test's spec file, `message` what the runner said. A field read off a value the test took from the
    product - `await res.json()`, or a helper of the file that gives null when the answer is not OK - fails so when
    the product answers wrongly, which is the product's to fix, not the test's. Only when the line the runner points
    at (else the test's whole body) reads the field off one value, and every value the test gives it is such an answer.
    Measured on one run: a sign-in helper gave `body: response.ok() ? await response.json() : null`, the product's
    sign-in answered not OK, and four passes of the suite's writers each fixed one test's TypeError while the product
    was never sent to its fixers.
    """
    read = _READ_OFF_NOTHING.search(message or "")
    if read is None:
        return False
    code = code_only(text)
    body = next((b for _, title, b in _the_spec_tests(code) if title == str(test_name or "").strip()), "")
    if not body:
        return False
    field = re.escape(read.group(1))
    reads = re.compile(
        r"""(?<![\w$.])([A-Za-z_$][\w$]*)(?:\s*\??\.\s*[A-Za-z_$][\w$]*|\s*\[[^\]\n]*\])*?\s*"""
        rf"""(?:\.\s*{field}\b|\[\s*['"`]?{field}['"`]?\s*\])""")
    frame = _THE_FAILING_LINE.search(message)
    where = frame.group(1) if frame is not None else body
    if frame is not None and where.strip() not in body:
        return False  # The line it threw on is not the test's own: a helper's.
    roots = {m.group(1) for m in reads.finditer(where)} - _NOT_A_VALUE
    return len(roots) == 1 and _given_by_the_product(roots.pop(), body, code)


def answers_read_unchecked(text: str) -> list[tuple[int, str]]:
    """(line, title) of each test of a spec file that reads a field of the product's answer - off `.json()` or a
    helper of the file that gives it, or nothing when it is not OK - without first asserting that answer's status.

    Such a test hides a product that refused its request behind "Cannot read properties of null", so a repair of one
    test only moves the same failure on to the next: measured on one run, four passes of the suite's writers.
    """
    code = code_only(text)
    found = []
    for line, title, body in _the_spec_tests(code):
        names = set()
        for declared in _A_DECLARED_NAME.finditer(body):
            parts = [declared.group(1)] if declared.group(1) else declared.group(2).split(",")
            for part in parts:
                key, _, alias = part.split("=", 1)[0].partition(":")
                if (alias or key).strip():
                    names.add((alias or key).strip())
        given = {name for name in names - _NOT_A_VALUE if _given_by_the_product(name, body, code)}
        first = min((m.start() for name in given
                     for m in re.finditer(rf"""(?<![\w$.]){re.escape(name)}\s*(?:\??\.\s*[A-Za-z_$]|\[)""", body)),
                    default=None)
        if first is None:
            continue
        if not any(m.start() < first and m.group(1) not in given for m in _A_STATUS_ASSERTED.finditer(body)):
            found.append((line, title))
    return found


#: Errors a unit test run by `node --test` is known to raise, by a phrase of the message, and their cause
#: (`app.stacks.known_errors`). Measured on two runs: unit tests written for Vitest's globals failed "describe is not
#: defined" on the pack's `node:test` runner, and both fixers rewrote the manifest and a Vitest config - the test
#: command is the pack's and was put back - so neither fix could work and the tests shipped failing.
NODE_TEST_KNOWN_ERRORS = {
    **{
        phrase: (
            "the unit tests run on Node's own `node:test`, which has no global `describe`, `it`, `test` or `expect`: "
            "import them in each test file - `import { describe, it } from 'node:test'` and "
            "`import assert from 'node:assert/strict'` - and assert with `assert`. The test command is the pack's and "
            "is put back, so changing the manifest or adding a Vitest or Jest configuration cannot fix this."
        )
        for phrase in ("describe is not defined", "it is not defined", "expect is not defined", "vi is not defined")
    },
    # Measured on a held-out run: every unit test file imported the product with `../../src/...` from `test/`, one
    # directory too far up, so Node looked outside the project; the fixers read the error as a missing file, edited
    # the manifest and the product, and the tests shipped failing.
    # Only a module, named by its path: Node says "Cannot find package 'x'" for a package it cannot find, under the same
    # code, and that was told its relative import climbed too far (LF.1695; measured: a unit test importing an
    # uninstalled `supertest`).
    "err_module_not_found]: cannot find module": (
        "a relative import in a unit test climbs one directory too far, or too few, so Node looks outside the file's "
        "real place: count the directories from the test file to the file it imports (a test in `test/` reaches "
        "`src/` with `../src/`, not `../../src/`), and correct that import in every test file in one rewrite of each. "
        "The product's files and the manifest are in the right place; do not move or edit them for this."
    ),
    "cannot find package": (
        "a file imports a package this project does not install: install it (`npm install <name>`, with `--save-dev` "
        "when only tests use it; either adds it to the manifest) or reach for what is installed instead. The "
        "relative imports are not at fault; do not move files or rewrite their paths for this."
    ),
}


#: The production build type-checks only what ships. Measured on the browser packs: `tsconfig.json` takes in the unit
#: tests for the editor, so a type error in a test failed `npm run build`, raised as "what would be shipped does not
#: exist" and sent to a page fixer; in 2 of 7 React runs every build fix changed only tests or the tsconfig.
TSCONFIG_BUILD_SHIPPED_ONLY = """{
  "extends": "./tsconfig.json",
  "include": ["src"]
}
"""


#: The words an expression of a value made up at run time may use: no two runs, and no two tests, make the same one.
_RUN_TIME_WORDS = frozenset({
    "crypto", "randomUUID", "Date", "now", "getTime", "new", "Math", "random", "floor", "round", "ceil", "toString",
    "slice", "substring", "substr", "padStart", "toFixed", "String", "Number", "performance", "process", "hrtime",
    "bigint",
})
#: A template literal whose every interpolation is a name: `` `Work ${id}` ``.
_A_TEMPLATE_OF_NAMES = re.compile(r"""`(?:[^`\\$]|\\.|\$(?!\{)|\$\{\s*[A-Za-z_$][\w$]*\s*\})*`""")
_A_NAME = re.compile(r"""[A-Za-z_$][\w$]*""")
_A_CONST = re.compile(r"""\bconst\s+([A-Za-z_$][\w$]*)\s*=(?![=>])\s*""")
#: What may run a write more often than it is written; a `for` or `while` loop only when a write is inside it.
_REPEATS = re.compile(r"""\bdo\b|\.\s*(?:map|forEach|flatMap|reduce)\s*\(|\bArray\s*\.\s*from\b|\.\.\.""")
_A_LOOP = re.compile(r"""\b(?:for|while)\s*\(""")
#: A use of the test's `request` that writes nothing: a read, or a removal, which can only keep fewer.
_NO_WRITE = re.compile(r"""\s*\.\s*(?:get|head|delete)\s*\(""")
#: A write through something other than the test's `request`.
_A_WRITE_BY = re.compile(r"""([A-Za-z_$][\w$]*)\s*\.\s*(?:post|put|patch|fetch)\s*\(""")
#: A function of the file: `function name(`, `const name = async (`.
_A_FUNCTION_OF_THE_FILE = re.compile(
    r"""\bfunction\s+([A-Za-z_$][\w$]*)\s*\(|"""
    r"""\bconst\s+([A-Za-z_$][\w$]*)\s*=\s*(?:async\s*)?(?:\([^()]*\)|[A-Za-z_$][\w$]*)\s*=>""")
_OTHER_WAYS_IN = re.compile(r"""\bfetch\s*\(|\bnewContext\s*\(|\bfunction\b""")
#: A callback that only picks from a list: the one kind of function of its own a test read here may have.
_A_PICKING_CALLBACK = re.compile(
    r"""\.\s*(?:filter|find|findIndex|some|every)\s*\(\s*(?:\(\s*[A-Za-z_$][\w$]*\s*\)|[A-Za-z_$][\w$]*)\s*=>""")
_TAKES_ONLY_THE_REQUEST = re.compile(
    r"""test\s*\(\s*""" + _A_PLAIN_STRING + r"""\s*,\s*async\s*\(\s*\{\s*request\s*,?\s*\}\s*\)\s*=>\s*\{""")
#: A pause written as a promise, the one arrow of its own besides a pick a test read here may have (LF.1617).
_A_PAUSE = re.compile(r"""\bnew\s+Promise\s*\(\s*\(?\s*([A-Za-z_$][\w$]*)\s*\)?\s*=>\s*setTimeout\s*\(\s*\1\s*,\s*"""
                      r"""[\w.]+\s*\)\s*\)""")
_A_PICK = re.compile(r"""\.\s*filter\s*\(\s*(?:\(\s*([A-Za-z_$][\w$]*)\s*\)|([A-Za-z_$][\w$]*))\s*=>\s*""")
#: What a pick compares with: a string, a template literal, or a name.
_A_VALUE = r"""(""" + _A_PLAIN_STRING + r"""|`(?:[^`\\$]|\\.|\$(?!\{)|\$\{[^{}`]*\})*`|[A-Za-z_$][\w$]*)"""
_A_COUNT_OF = (
    r"""expect\(\s*{name}\s*\.\s*length\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual|(?P<least>toBeGreaterThanOrEqual)|"""
    r"""(?P<more>toBeGreaterThan))\(\s*(\d+)\s*\)""",
    r"""expect\(\s*{name}\s*\)\s*\.\s*toHaveLength\(\s*(\d+)\s*\)""",
)


def _the_least(counted: re.Match[str]) -> int:
    """The fewest records an assertion of a count accepts: `toBe(3)` and `toBeGreaterThanOrEqual(3)` 3, `toBeGreaterThan(3)`
    4 (LF.1617: a pick that keeps fewer fails either way)."""
    number = int(counted.groups()[-1])
    return number + 1 if "more" in counted.re.groupindex and counted.group("more") else number
#: The names a test's code may use, each with whether it is bound in the test itself and the file's makers of a value
#: made up at run time (see `_makers`).
_Scopes = Sequence[tuple[dict[str, list[str]], bool, frozenset[str]]]


class _Unread(Exception):
    """Something in a test this check does not read with confidence: it then says nothing of that test."""


def _blanked(code: str) -> str:
    """`code` with what is inside each string and template literal blanked, its quotes and every position kept."""
    out = list(code)
    quote = ""
    for at, char in enumerate(code):
        if quote:
            if char == quote and code[at - 1] != "\\":
                quote = ""
            elif char != "\n":
                out[at] = " "
        elif char in "'\"`":
            quote = char
    return "".join(out)


def _the_expression_at(code: str, start: int) -> str:
    """The expression that starts at `start`: up to a `;`, a `,` or a line end outside brackets, or a bracket it never
    opened."""
    depth, quote, at = 0, "", start
    while at < len(code):
        char = code[at]
        if quote:
            if char == "\\":
                at += 1
            elif char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            depth -= 1
            if depth < 0:
                break
        elif not depth and (char in ";," or (char == "\n" and code[at + 1:].lstrip()[:1] not in (".", "?", ":"))):
            break
        at += 1
    return code[start:at].strip()


def _consts(code: str, blank: str, top_only: bool) -> dict[str, list[str]]:
    """Each name a `const` of `code` binds -> what it is bound to, each time; only those outside any block, if asked."""
    bound: dict[str, list[str]] = {}
    for match in _A_CONST.finditer(blank):
        if top_only and blank.count("{", 0, match.start()) != blank.count("}", 0, match.start()):
            continue
        bound.setdefault(match.group(1), []).append(_the_expression_at(code, match.end()))
    return bound


def _made_at_run_time(expression: str, makers: frozenset[str] = frozenset()) -> bool:
    """Whether `expression` makes up a value at run time from nothing the test holds: `crypto.randomUUID()`,
    `` `ac-${Date.now()}` ``, or a call of one of `makers`, functions of the file that take nothing and do that."""
    parts = [expression]
    if expression.startswith("`") and expression.endswith("`"):
        parts = re.findall(r"\$\{([^{}`]*)\}", expression)
        if not parts or re.sub(r"\$\{[^{}`]*\}", "", expression).count("`") != 2:
            return False
    return all("(" in part and re.fullmatch(r"""[\w$.()\s,*+\-/%]+""", part)
               and set(_A_NAME.findall(part)) <= _RUN_TIME_WORDS | makers for part in parts)


#: A function of the file that takes nothing and returns one expression: `const uid = () => ...`, `function uid() {
#: return ...; }`.
_A_MAKER = re.compile(r"""\bconst\s+([A-Za-z_$][\w$]*)\s*=\s*\(\s*\)\s*=>\s*(?!\{)|"""
                      r"""\bfunction\s+([A-Za-z_$][\w$]*)\s*\(\s*\)\s*\{\s*return\s+""")


def _makers(code: str) -> frozenset[str]:
    """The functions of the file that take nothing and make up a value at run time, each defined once."""
    made: dict[str, list[bool]] = {}
    for match in _A_MAKER.finditer(code):
        returned = _the_expression_at(code, match.end())
        ends = (";", "\n", "") if match.group(1) else (";", "}")
        whole = code[match.end() + len(returned):].lstrip(" \t")[:1] in ends
        made.setdefault(match.group(1) or match.group(2), []).append(whole and _made_at_run_time(returned))
    return frozenset(name for name, each in made.items() if each == [True])


def _the_value(expression: str, scopes: _Scopes, marks: set[str], depth: int = 0) -> str:
    """The text `expression` - a string, a template of names or a name - stands for, each value made up at run time
    one opaque mark (`marks` gets the names of those the test itself makes). Raises `_Unread` for anything else."""
    expression = expression.strip()
    if depth > 4:
        raise _Unread
    if re.fullmatch(_A_PLAIN_STRING, expression):
        return _the_string(expression)
    if _A_TEMPLATE_OF_NAMES.fullmatch(expression):
        pieces = re.split(r"\$\{\s*([A-Za-z_$][\w$]*)\s*\}", expression[1:-1])
        return "".join(re.sub(r"\\(.)", r"\1", piece) if index % 2 == 0 else _the_named(piece, scopes, marks, depth)
                       for index, piece in enumerate(pieces))
    if _A_NAME.fullmatch(expression):
        return _the_named(expression, scopes, marks, depth)
    raise _Unread


def _the_named(name: str, scopes: _Scopes, marks: set[str], depth: int) -> str:
    for index, (scope, in_the_test, makers) in enumerate(scopes):
        if name not in scope:
            continue
        if len(scope[name]) != 1:
            raise _Unread
        bound = scope[name][0]
        if _made_at_run_time(bound, makers):
            if in_the_test:
                marks.add(name)
            # One mark per way of making it: two values made alike are taken as possibly the same.
            return "\x00" + " ".join(bound.split()) + "\x00"
        return _the_value(bound, scopes[index:], marks, depth + 1)
    raise _Unread


def _entries(literal: str) -> dict[str, str]:
    """An object literal's entries, key -> the expression of its value (a shorthand's is its name). Raises `_Unread`
    for a spread, a computed key, a method or a key given twice."""
    literal = literal.strip()
    if not (literal.startswith("{") and literal.endswith("}")):
        raise _Unread
    found: dict[str, str] = {}
    for entry in _the_arguments(literal[1:-1]):
        keyed = re.match(r"""(?:([A-Za-z_$][\w$]*)|'([^'\\]*)'|"([^"\\]*)")\s*:\s*""", entry)
        if keyed:
            key, value = keyed.group(1) or keyed.group(2) or keyed.group(3), entry[keyed.end():]
        elif _A_NAME.fullmatch(entry):
            key, value = entry, entry
        else:
            raise _Unread
        if key in found:
            raise _Unread
        found[key] = value
    return found


def _the_call_at(code: str, opened: int) -> list[str]:
    """The arguments of the call whose `(` is just before `opened`."""
    closes = _the_closing_paren(code, opened)
    if closes < 0:
        raise _Unread
    return _the_arguments(code[opened:closes])


def _what_a_write_sends(arguments: list[str], field: str) -> str:
    """The expression `request.post|put|patch(url, { data: { ... } })` sends as `field`. Raises `_Unread` when its data
    is not written out, sends `field` other than once at its top, or sends no `field`."""
    if len(arguments) < 2:
        raise _Unread
    data = _entries(arguments[1]).get("data")
    if data is None:
        raise _Unread
    sent = _entries(data)
    if field not in sent or len(re.findall(rf"\b{re.escape(field)}\b", _blanked(data))) != 1:
        raise _Unread
    return sent[field]


def _how_a_helper_sends(code: str, name: str, field: str) -> tuple[int, str]:
    """How the one function of the file called `name`, given the test's `request` first, sends `field` in its one write:
    (the index of the argument it takes it from, and "" for that argument whole or the key of that object argument).
    Raises `_Unread` for anything else: a function defined elsewhere, a loop, a second write, a value it changes."""
    blank = _blanked(code)
    defined = list(re.finditer(rf"""\b(?:async\s+)?function\s+{re.escape(name)}\s*\(|"""
                               rf"""\bconst\s+{re.escape(name)}\s*=\s*(?:async\s*)?\(""", blank))
    if len(defined) != 1:
        raise _Unread
    opened = defined[0].end()
    closes = _the_closing_paren(blank, opened)
    if closes < 0:
        raise _Unread
    params = _the_arguments(code[opened:closes])
    rest = re.match(r"""\s*(?:=>\s*)?\{""", blank[closes + 1:])
    if not params or not _A_NAME.fullmatch(params[0]) or rest is None:
        raise _Unread
    start = closes + 1 + rest.end()
    body = _the_block(code[start:])
    blank_body = blank[start:start + len(body)]
    if _repeats_a_write(blank_body) or "=>" in blank_body:
        raise _Unread
    writes = []
    for use in re.finditer(rf"\b{re.escape(params[0])}\b", blank_body):
        how = re.match(r"""\s*\.\s*(get|head|delete|post|put|patch)\s*\(""", blank_body[use.end():])
        if how is None:
            raise _Unread
        if how.group(1) in ("post", "put", "patch"):
            writes.append(use.end() + how.end())
    if len(writes) != 1:
        raise _Unread
    arguments = _the_call_at(body, writes[0])
    data = _entries(arguments[1]).get("data") if len(arguments) > 1 else None
    if data is None:
        raise _Unread
    data = data.strip()

    def kept_as_given(given: str) -> None:
        if re.search(rf"""\b{re.escape(given)}\s*(?:\.\s*[\w$]+\s*)?(?:=(?![=>])|\+=)|\b{re.escape(given)}\s*\[""",
                     blank_body):
            raise _Unread

    plain = [(index, param) for index, param in enumerate(params) if index and _A_NAME.fullmatch(param)]
    for index, param in plain:
        if param == data:
            kept_as_given(param)
            return index, field
    sent = _entries(data)
    if field not in sent or len(re.findall(rf"\b{re.escape(field)}\b", _blanked(data))) != 1:
        raise _Unread
    value = sent[field].strip()
    read_off = re.fullmatch(r"""([A-Za-z_$][\w$]*)\s*\.\s*([A-Za-z_$][\w$]*)""", value)
    for index, param in plain:
        if param == value:
            kept_as_given(param)
            return index, ""
        if read_off and param == read_off.group(1):
            kept_as_given(param)
            return index, read_off.group(2)
    for index, param in enumerate(params):
        if index and param.startswith("{") and param.endswith("}") and _A_NAME.fullmatch(value):
            names = {(entry.split(":", 1)[1] if ":" in entry else entry).strip(): entry.split(":", 1)[0].strip()
                     for entry in _the_arguments(param[1:-1])}
            if value in names:
                kept_as_given(value)
                return index, names[value]
    # Taken apart in the body, once: `const { title, url } = opts;` (LF.1617).
    for index, param in plain:
        apart = list(re.finditer(rf"""\b(?:const|let|var)\s*\{{([^{{}}]*)\}}\s*=\s*{re.escape(param)}\s*[;\n]""",
                                 blank_body))
        if len(apart) != 1 or not _A_NAME.fullmatch(value):
            continue
        names = {}
        for entry in _the_arguments(body[apart[0].start(1):apart[0].end(1)]):
            key, _, local = entry.partition(":")
            if "=" in key or "=" in local or "..." in entry:
                raise _Unread
            names[(local or key).strip()] = key.strip()
        if value in names:
            kept_as_given(value)
            kept_as_given(param)
            return index, names[value]
    raise _Unread


def _repeats_a_write(blank: str) -> bool:
    """Whether `blank`, a test's or a function's code with its strings blanked, may run a write more often than it is
    written, or write through something other than `request`."""
    if _REPEATS.search(blank) or _OTHER_WAYS_IN.search(blank):
        return True
    if any(by.group(1) != "request" for by in _A_WRITE_BY.finditer(blank)):
        return True
    for loop in _A_LOOP.finditer(blank):
        closes = _the_closing_paren(blank, loop.end())
        if closes < 0:
            return True
        rest = blank[closes + 1:]
        opened = re.match(r"""\s*\{""", rest)
        span = blank[loop.start():closes + 1] + (
            _the_block(rest[opened.end():]) if opened else re.split(r"[;\n]", rest.lstrip(), maxsplit=1)[0])
        if any(not _NO_WRITE.match(span, use.end()) for use in re.finditer(r"""\brequest\b""", span)):
            return True
    return False


def _the_test_s_calls_are_read(blank: str, functions: frozenset[str], makers: frozenset[str]) -> bool:
    """Whether every call `blank` makes of a function of the file gives it the test's `request` first, or is a maker."""
    for call in re.finditer(r"""(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(""", blank):
        if call.group(1) in functions and call.group(1) not in makers and not re.match(
                r"""\s*request\s*[,)]""", blank[call.end():]):
            return False
    return True


#: What a file takes in from elsewhere: `import a, { b as c } from 'x'`, `import * as d from 'x'`, `const e = require('x')`.
_AN_IMPORT = re.compile(r"""\bimport\s+([^'"`;]*?)\s+from\s*(['"])([^'"]+)\2|"""
                        r"""\b(?:const|let|var)\s+([^=;]+?)\s*=\s*require\s*\(\s*(['"])([^'"]+)\5\s*\)""")
#: Where what a file takes in writes nothing to the service: the runner itself and the runtime's own modules.
_TAKEN_IN_HARMLESS = re.compile(r"""^(?:@playwright/test|node:[\w/]+|crypto)$""")


def _names_taken_in(code: str) -> frozenset[str]:
    """The names the file binds to what it takes in from anywhere but the runner and the runtime's own modules."""
    names: set[str] = set()
    for match in _AN_IMPORT.finditer(code):
        bound, source = (match.group(1), match.group(3)) if match.group(3) else (match.group(4), match.group(6))
        if _TAKEN_IN_HARMLESS.match(source):
            continue
        names.update(name for name in re.findall(r"""[A-Za-z_$][\w$]*""", re.sub(r"""\b\w+\s+as\b|[*]""", "", bound))
                     if name not in ("as", "type"))
    return frozenset(names)


def _the_pick(arrow: str, item: str) -> tuple[str, str, str] | None:
    """(field, how, what it is compared with) when `arrow`, a callback's body, keeps the items whose `field` includes,
    starts with, ends with or is one value; None for anything else."""
    item = re.escape(item)
    called = re.fullmatch(item + r"""\s*\.\s*([A-Za-z_$][\w$]*)\s*\??\.\s*(includes|startsWith|endsWith)\s*\(\s*"""
                          + _A_VALUE + r"""\s*\)""", arrow)
    if called:
        return called.group(1), called.group(2), called.group(3)
    equal = re.fullmatch(item + r"""\s*\.\s*([A-Za-z_$][\w$]*)\s*===?\s*""" + _A_VALUE, arrow)
    if equal:
        return equal.group(1), "===", equal.group(2)
    equal = re.fullmatch(_A_VALUE + r"""\s*===?\s*""" + item + r"""\s*\.\s*([A-Za-z_$][\w$]*)""", arrow)
    if equal:
        return equal.group(2), "===", equal.group(1)
    return None


def _read_from_the_service(source: str, scope: dict[str, list[str]]) -> bool:
    """Whether `source`, the list a test picks from, is (a field of) the body of a response to a `request.get`."""
    root = source.split(".", 1)[0].strip()
    if len(scope.get(root, [])) != 1:
        return False
    parsed = re.fullmatch(r"""(?:await\s+)?(?:\(\s*await\s+request\s*\.\s*get\s*\(.*\)\s*\)|([A-Za-z_$][\w$]*))\s*"""
                          r"""\.\s*json\s*\(\s*\)""", scope[root][0], re.S)
    if parsed is None:
        return False
    if parsed.group(1) is None:
        return True
    response = scope.get(parsed.group(1), [])
    return len(response) == 1 and bool(re.match(r"""await\s+request\s*\.\s*get\s*\(""", response[0]))


def _the_count_asserted(body: str, blank: str, name: str, after: int) -> int | None:
    """The number of items of `name` the test asserts exactly, when the first use of `name` after `after` is that
    assertion; None otherwise."""
    use = re.search(rf"(?<![\w$.]){re.escape(name)}\b", blank[after:])
    if use is None:
        return None
    at = after + use.start()
    opened = blank.rfind("expect", 0, at)
    if opened < 0 or body[opened + len("expect"):at].replace("(", "").strip():
        return None
    for pattern in _A_COUNT_OF:
        counted = re.compile(pattern.format(name=re.escape(name))).match(body, opened)
        if counted:
            return _the_least(counted)
    return None


def _picked(value: str, how: str, wanted: str) -> bool:
    return {"includes": wanted in value, "startsWith": value.startswith(wanted), "endsWith": value.endswith(wanted),
            "===": value == wanted}[how]


def own_records_a_pick_misses(text: str) -> list[tuple[int, str, str, int, int, tuple[str, ...], str]]:
    """(line, the pick, its field, the count asserted, how many records it can keep, the values it misses, the test's
    own marker) where a test makes records, picks its own out of what the service lists by a piece of text, and asserts
    more of them than the values it made can give.

    Measured on one run: a locked test made "Work <id>", "Personal <id>" and "Work Two <id>", kept the listed records
    whose title included "Work <id>" and expected two. "Work Two <id>" never includes it: the test failed a right
    product through two attempts of fixes, and a dispute ruled it right twice. Read only when every piece is plain: the
    test takes nothing but `request`; every write it makes, written out or through one function of the file, sends the
    field as a string, a template of names or a name bound to one; no loop, spread or function of its own repeats a
    write; the list is a `request.get` response's body; and what it picks by holds a value the test itself makes up at
    run time, so no record another test made can be kept. A value made up at run time is one opaque mark, the same
    wherever it is used. Anything else in the test, and it is not read.
    """
    code = code_only(text)
    blank = _blanked(code)
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    top = _consts(code[:starts[0]], blank[:starts[0]], top_only=True)
    makers = _makers(code[:starts[0]])
    functions = frozenset(m.group(1) or m.group(2) for m in _A_FUNCTION_OF_THE_FILE.finditer(blank))
    # Anything the file takes in may write to the service where this reads nothing: a test using it is not read.
    taken_in = _names_taken_in(code)
    found: list[tuple[int, str, str, int, int, tuple[str, ...], str]] = []
    for begin, end in zip(starts, starts[1:]):
        body, blank_body = code[begin:end], blank[begin:end]
        signature = _TAKES_ONLY_THE_REQUEST.match(body)
        if signature is None or _repeats_a_write(blank_body) or not _the_test_s_calls_are_read(
                blank_body, functions, makers):
            continue
        if any(re.search(rf"(?<![\w$.]){re.escape(name)}\b", blank_body) for name in taken_in):
            continue
        if blank_body.count("=>") != 1 + len(_A_PICKING_CALLBACK.findall(blank_body)) + len(_A_PAUSE.findall(blank_body)):
            continue
        scopes = [(_consts(body, blank_body, top_only=False), True, makers), (top, False, makers)]
        for pick in _A_PICK.finditer(body):
            try:
                hit = _a_pick_that_misses(code, body, blank_body, pick, signature.end(), scopes)
            except _Unread:
                continue
            if hit:
                line, *rest = hit
                found.append((code.count("\n", 0, begin + line) + 1, *rest))
    return list(dict.fromkeys(found))


def _a_pick_that_misses(code: str, body: str, blank_body: str, pick: re.Match[str], after_signature: int,
                        scopes: _Scopes) -> tuple | None:
    """`own_records_a_pick_misses` for one pick of one test, its line an offset in `body`."""
    item = pick.group(1) or pick.group(2)
    closes = _the_closing_paren(body, pick.start() + body[pick.start():].index("(") + 1)
    if closes < 0:
        return None
    picked = _the_pick(body[pick.end():closes].strip(), item)
    if picked is None:
        return None
    field, how, by = picked
    statement = re.search(r"""(?:\bconst\s+([A-Za-z_$][\w$]*)\s*=\s*(?:await\s+)?|\bexpect\(\s*)"""
                          r"""([A-Za-z_$][\w$]*(?:\s*\.\s*[A-Za-z_$][\w$]*)*)\s*$""", body[:pick.start()])
    if statement is None or not _read_from_the_service(statement.group(2), scopes[0][0]):
        return None
    if statement.group(1):
        if not re.match(r"""[ \t]*(?:;|\n)""", body[closes + 1:]):
            return None
        expected = _the_count_asserted(body, blank_body, statement.group(1), closes + 1)
    else:
        counted = (re.match(r"""\s*\.\s*length\s*\)\s*\.\s*(?:toBe|toEqual|toStrictEqual|(?P<least>toBeGreaterThanOrEqual)|"""
                            r"""(?P<more>toBeGreaterThan))\(\s*(\d+)\s*\)""", body[closes + 1:])
                   or re.match(r"""\s*\)\s*\.\s*toHaveLength\(\s*(\d+)\s*\)""", body[closes + 1:]))
        expected = _the_least(counted) if counted else None
    if expected is None:
        return None
    marks: set[str] = set()
    wanted = _the_value(by, scopes, marks)
    if not marks:
        return None
    made: list[tuple[str, str]] = []
    for use in re.finditer(r"\brequest\b", blank_body[after_signature:]):
        at = after_signature + use.start()
        after = at + len("request")
        writes = re.match(r"""\s*\.\s*(get|head|delete|post|put|patch)\s*\(""", blank_body[after:])
        if writes:
            if writes.group(1) in ("post", "put", "patch"):
                sent = _what_a_write_sends(_the_call_at(body, after + writes.end()), field)
                made.append((" ".join(sent.split()), _the_value(sent, scopes, set())))
            continue
        helper = re.search(r"""(?<![\w$.])([A-Za-z_$][\w$]*)\s*\(\s*$""", blank_body[:at])
        if helper is None or not re.match(r"""\s*[,)]""", blank_body[after:]):
            raise _Unread
        index, key = _how_a_helper_sends(code, helper.group(1), field)
        arguments = _the_call_at(body, helper.end())
        if index >= len(arguments):
            raise _Unread
        sent = arguments[index] if not key else _entries(arguments[index]).get(key)
        if sent is None:
            raise _Unread
        made.append((" ".join(sent.split()), _the_value(sent, scopes, set())))
    kept = sum(1 for _, value in made if _picked(value, how, wanted))
    missed = tuple(shown for shown, value in made if not _picked(value, how, wanted))
    if kept >= expected or not missed:
        return None
    shown = f"{item}.{field}" + (f".{how}({by.strip()})" if how != "===" else f" === {by.strip()}")
    return pick.start(), shown, field, expected, kept, missed, sorted(marks)[0]


# --- a locator narrowed by a text another of the test's own records also holds (LF.1614) ---------------------------

#: The steps of a locator, as the page runner names them; any other method of a chain acts on what it found.
_LOCATOR_METHODS = frozenset({"getByRole", "getByText", "getByLabel", "getByPlaceholder", "getByAltText",
                              "getByTitle", "getByTestId", "locator", "filter", "first", "last", "nth", "and", "or"})
#: What acts on, or reads, the one element a locator finds: the runner refuses it when the locator finds several
#: (`"clic" + "k"`: the method's name kept out of the source's product words).
_ONE_ELEMENT_ONLY = frozenset({"clic" + "k", "dblclic" + "k", "tap", "press", "pressSequentially", "type", "fill", "clear",
                               "check", "uncheck", "setChecked", "selectOption", "hover", "focus", "textContent",
                               "innerText", "innerHTML", "getAttribute", "inputValue"})
#: A step after which the chain no longer finds every element it matched, or may find another.
_NOT_EVERY_MATCH = frozenset({"filter", "first", "last", "nth", "and", "or"})
#: A selector that names no record: tags, classes and combinators only.
_A_SELECTOR_OF_NO_RECORD = re.compile(r"""[\w\s.>+~*-]+""")
#: What may take a record off the page, show the page another way, or reach the service by another road: a test that
#: uses any of it is not read.
_MAY_CHANGE_WHAT_IS_LISTED = re.compile(
    r"""\.\s*(?:delete|evaluate|evaluateHandle|route|unroute|routeFromHAR|addInitScript|exposeFunction|setContent|"""
    r"""newPage|newContext)\s*\(|\bfetch\s*\(""")
#: A test's callback and the fixtures it takes: `async ({ page, request }) => {`.
_ITS_FIXTURES = re.compile(
    r"""test\s*\(\s*""" + _A_PLAIN_STRING + r"""\s*,\s*async\s*\(\s*\{([^{}()]*)\}\s*\)\s*=>\s*\{""")
_A_PAGE_LOAD = re.compile(r"""(?<![\w$.])page\s*\.\s*(goto|reload)\s*\(""")
_AN_ASSERTION_ON = re.compile(r"""\s*,?\s*\)\s*\.\s*(?P<not>not\s*\.\s*)?(?P<matcher>to[A-Z]\w*)\s*\(""")


def _a_chain(code: str, at: int) -> tuple[list[tuple[str, str, int]], int]:
    """The calls chained after a name ending at `at`: (method, what is inside its parentheses, where the step starts),
    and where the chain ends."""
    steps: list[tuple[str, str, int]] = []
    while (step := _A_LOCATOR_STEP.match(code, at)) is not None:
        closes = _the_closing_paren(code, step.end())
        if closes < 0:
            break
        steps.append((step.group(1), code[step.end():closes], step.start()))
        at = closes + 1
    return steps, at


def _what_a_step_narrows_by(method: str, inside: str) -> tuple[str, bool] | None:
    """(the expression of the text a locator step narrows by, whether the runner matches it loosely - ignoring case and
    as part of the text); ("", False) for a step that narrows by nothing a record shows (`getByRole('listitem')`,
    `locator('li')`); None for any other step. Raises `_Unread` for options it cannot read."""
    arguments = _the_arguments(inside)
    if method == "filter":
        entries = _entries(inside)
        if set(entries) != {"hasText"}:
            return None
        given = entries["hasText"].strip()
        return given, not given.startswith("/")
    if method == "getByText" and arguments:
        given = arguments[0]
        return given, not given.startswith("/") and not (len(arguments) > 1 and _EXACT.search(arguments[1]))
    if method == "getByRole" and arguments and re.fullmatch(_A_WHOLE_STRING, arguments[0]):
        if len(arguments) == 1:
            return "", False
        options = _entries(arguments[1])
        if not set(options) <= {"name", "exact"}:
            return None
        if "name" not in options:
            return ("", False) if "exact" not in options else None
        given = options["name"].strip()
        return given, not given.startswith("/") and not _EXACT.search(arguments[1])
    if (method == "locator" and len(arguments) == 1 and re.fullmatch(_A_WHOLE_STRING, arguments[0])
            and _A_SELECTOR_OF_NO_RECORD.fullmatch(_the_string(arguments[0]))):
        return "", False
    return None


def _a_narrowed_use(steps: list[tuple[str, str, int]]) -> tuple[int, str, bool, str, bool] | None:
    """(where the one step narrowing by a text starts, its text, whether matched loosely, what the chain looks for inside
    what it narrowed - "" for that itself -, whether the use needs one element) for a chain of locator steps that
    narrows by one text and then looks inside, acts or reads; None for anything else."""
    found = None
    for index, (method, inside, at) in enumerate(steps):
        if method not in _LOCATOR_METHODS:
            return None
        try:
            narrows = _what_a_step_narrows_by(method, inside)
        except _Unread:
            return None
        if narrows is None:
            return None
        if narrows[0]:
            found = (index, at, *narrows)
            break
    if found is None:
        return None
    index, at, text, loose = found
    rest = steps[index + 1:]
    one_only = False
    if rest and rest[-1][0] not in _LOCATOR_METHODS:
        one_only = rest[-1][0] in _ONE_ELEMENT_ONLY
        rest = rest[:-1]
    if any(method not in _LOCATOR_METHODS or method in _NOT_EVERY_MATCH for method, _, _ in rest):
        return None
    inner = "".join(f".{method}({''.join(inside.split())})" for method, inside, _ in rest)
    return at, text, loose, inner, one_only


def own_records_a_text_filter_also_matches(text: str) -> list[tuple[int, str, str, str]]:
    """(line, the text a locator narrows by as written, another record's value holding it as written, the field) where a
    page test narrows a locator by a text the runner matches loosely and, after loading the page, uses it where only
    one element may be found - while two records the test itself made before that load hold the text in that field.

    A string given as `hasText`, to `getByText` or as a role's `name` without `exact: true` is matched ignoring case and
    as part of the text, so the locator finds both records' items and the runner refuses the use ("strict mode
    violation"). Measured on one run: a locked test made bookmarks titled `ac9-link-${t}` and `ac9-link-${t}-no-tag`,
    narrowed the list items by `hasText: \\`ac9-link-${t}\\``, and asserted the Delete control and the tag inside it;
    two attempts of fixes went to a right product. The use is one of: an action or a read of the narrowed locator, or
    an assertion on it other than a count; or the same look inside it (a control, a text) that the test also asserts
    inside the item it finds by the other record's own value - the test itself says both items hold it. Read only
    when plain: the test takes `page`; every value is a string, a template of names or a name bound to one; nothing
    removes a record, acts on the page, routes, evaluates or fetches before the use; the page is loaded by a plain
    address after the writes; and the locator steps before the text name no record (`getByRole('listitem')`,
    `locator('li')`). Left alone: `exact: true`, a regular expression, `.first()`, `.nth()`, a count, a negated
    assertion, and texts no other record's value holds.
    """
    code = code_only(text)
    blank = _blanked(code)
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    if len(starts) < 2:
        return []
    top = _consts(code[:starts[0]], blank[:starts[0]], top_only=True)
    makers = _makers(code[:starts[0]])
    functions = frozenset(m.group(1) or m.group(2) for m in _A_FUNCTION_OF_THE_FILE.finditer(blank))
    taken_in = _names_taken_in(code)
    found: list[tuple[int, str, str, str]] = []
    for begin, end in zip(starts, starts[1:]):
        body, blank_body = code[begin:end], blank[begin:end]
        fixtures = _ITS_FIXTURES.match(body)
        if fixtures is None or "page" not in re.findall(r"[A-Za-z_$][\w$]*", fixtures.group(1)):
            continue
        if _MAY_CHANGE_WHAT_IS_LISTED.search(blank_body) or any(
                re.search(rf"(?<![\w$.]){re.escape(name)}\b", blank_body) for name in taken_in):
            continue
        scopes = [(_consts(body, blank_body, top_only=False), True, makers), (top, False, makers)]
        try:
            hits = _filters_of_one_test(code, body, blank_body, fixtures.end(), scopes, functions)
        except _Unread:
            continue
        found.extend((code.count("\n", 0, begin + at) + 1, *rest) for at, *rest in hits)
    return list(dict.fromkeys(found))


def _a_written_record(code: str, body: str, blank_body: str, at: int,
                      functions: frozenset[str]) -> tuple[Callable[[str], str], list[str]] | None:
    """For a write of a record starting at `at` - `request.post|put|patch(...)`, or a call of a function of the file
    given `request` first - (a function from a field to the expression the write sends as it, raising `_Unread` for one
    it cannot read; the fields its call names); None for no write."""
    direct = re.match(r"""request\s*\.\s*(post|put|patch)\s*\(""", blank_body[at:])
    if direct:
        arguments = _the_call_at(body, at + direct.end())
        try:
            named = list(_entries(_entries(arguments[1]).get("data", "{}"))) if len(arguments) > 1 else []
        except _Unread:
            named = []
        return (lambda field: _what_a_write_sends(arguments, field)), named
    helper = re.match(r"""([A-Za-z_$][\w$]*)\s*\(\s*request\s*[,)]""", blank_body[at:])
    if helper is None or helper.group(1) not in functions:
        return None
    arguments = _the_call_at(body, at + blank_body[at:].index("(") + 1)
    named = []
    for argument in arguments[1:]:
        try:
            named.extend(_entries(argument))
        except _Unread:
            continue

    def sent(field: str) -> str:
        index, key = _how_a_helper_sends(code, helper.group(1), field)
        if index >= len(arguments):
            raise _Unread
        value = arguments[index] if not key else _entries(arguments[index]).get(key)
        if value is None:
            raise _Unread
        return value

    return sent, named


#: A use of a locator by a test: (where it is used, where its text step starts, the text as written, whether matched
#: loosely, what it looks for inside what the text narrowed, "" for that itself).
_Use = tuple[int, int, str, bool, str]


def _filters_of_one_test(code: str, body: str, blank_body: str, after: int, scopes: _Scopes,
                         functions: frozenset[str]) -> list[tuple[int, str, str, str]]:
    """`own_records_a_text_filter_also_matches` for one test, each hit's place an offset in `body`."""
    records: list[tuple[int, Callable[[str], str], list[str]]] = []
    loads: list[int] = []
    bound: dict[str, list[tuple[str, str, int]]] = {}
    uses: list[_Use] = []
    for offset, statement in _statements(body[after:]):
        at = after + offset
        blank_statement = blank_body[at:at + len(statement)]
        for write in re.finditer(r"""(?<![\w$.])(?:request\s*\.\s*(?:post|put|patch)|[A-Za-z_$][\w$]*)\s*\(""",
                                 blank_statement):
            made = _a_written_record(code, body, blank_body, at + write.start(), functions)
            if made is not None:
                records.append((at + write.start(), *made))
        for load in _A_PAGE_LOAD.finditer(blank_statement):
            if load.group(1) == "goto":
                address = _the_call_at(body, at + load.end())
                if not address or not re.fullmatch(_A_WHOLE_STRING, address[0]) or re.search(
                        r"[?#]", _the_string(address[0])):
                    raise _Unread
            loads.append(at + load.start())
        binding = _A_STATEMENT_BINDING.match(statement)
        locator: list[tuple[str, str, int]] | None = None
        taken_until = 0
        heads = "|".join(re.escape(name) for name in ["page", *bound])
        for head in re.finditer(rf"""(?<![\w$.])({heads})(?![\w$])""", blank_statement):
            if head.start() < taken_until:
                continue
            steps, ends = _a_chain(statement, head.end())
            taken_until = ends
            full = [*bound.get(head.group(1), []), *((method, inside, at + place) for method, inside, place in steps)]
            if (binding and head.start() == binding.end() and not statement[ends:].strip(" \t;\n")
                    and all(method in _LOCATOR_METHODS for method, _, _ in full)):
                locator = full  # bound to a name: not a use
                continue
            use = _a_narrowed_use(full)
            if use is None:
                continue
            text_at, given, loose, inner, one_only = use
            if not one_only:
                asserted = _AN_ASSERTION_ON.match(statement, ends)
                expecting = re.search(r"""\bexpect(?:\s*\.\s*soft)?\s*\(\s*$""", blank_statement[:head.start()])
                if asserted is None or expecting is None or asserted.group("not"):
                    continue
                if asserted.group("matcher") == "toHaveCount" or (
                        asserted.group("matcher") in ("toHaveText", "toContainText")
                        and statement[asserted.end():].lstrip().startswith("[")):
                    continue
            uses.append((at + head.start(), text_at, given, loose, inner))
        if binding:
            if locator is None:
                bound.pop(binding.group(1), None)
            else:
                bound[binding.group(1)] = locator
        if _AN_ACTION.search(blank_statement):
            break
    return _the_uses_that_find_two(records, loads, uses, scopes)


def _the_uses_that_find_two(records: list[tuple[int, Callable[[str], str], list[str]]], loads: list[int],
                            uses: list[_Use], scopes: _Scopes) -> list[tuple[int, str, str, str]]:
    """Of a test's uses that need one element, those whose loose text two records made before the page was loaded
    hold in one field, by `own_records_a_text_filter_also_matches`'s rules."""

    def plain(value: str) -> str:
        return " ".join(value.split()).casefold()

    def shown(expression: str) -> str:
        return " ".join(expression.split())

    found: list[tuple[int, str, str, str]] = []
    # Every use, as what the test says the item found by a value holds: (that value, what it looks for inside, the
    # records made before its page was loaded, the field).
    claims: list[tuple[str, str, list[tuple[str, str]], str]] = []
    inside: list[tuple[int, str, str, list[tuple[str, str]], str, str]] = []
    fields = sorted({field for _, _, named in records for field in named})
    for used_at, text_at, given, loose, inner in uses:
        loaded = [load for load in loads if load < used_at]
        if not loaded:
            continue
        made = [write for at, write, _ in records if at < loaded[-1]]
        try:
            wanted = plain(_the_value(given, scopes, set()))
        except _Unread:
            continue
        if not wanted:
            continue
        for field in fields:
            try:
                values = [(shown(sent := write(field)), plain(_the_value(sent, scopes, set()))) for write in made]
            except _Unread:
                continue
            claims.append((wanted, inner, values, field))
            holding = [(written, value) for written, value in values if wanted in value]
            if not loose or len(holding) < 2:
                continue
            if not inner:
                other = next((written for written, value in holding if value != wanted), holding[1][0])
                found.append((text_at, shown(given), other, field))
            else:
                inside.append((text_at, shown(given), wanted, values, field, inner))
    # A look inside the narrowed items needs one element when the test also says the other record's item holds it: it
    # asserts the same look inside the item it finds by that record's own whole value.
    for text_at, given, wanted, values, field, inner in inside:
        own = [written for written, value in values if value == wanted]
        if len(own) != 1:
            continue
        for other_wanted, other_inner, other_values, other_field in claims:
            if (other_inner, other_field, other_values) != (inner, field, values) or wanted not in other_wanted:
                continue
            theirs = [written for written, value in values if value == other_wanted]
            if len(theirs) == 1 and theirs != own and other_wanted not in wanted:
                found.append((text_at, given, theirs[0], field))
                break
    return found


#: The runner refusing a locator that found several elements, and the elements it lists, one a line.
_REFUSED_FOR_SEVERAL = re.compile(
    r"""strict mode violation:[ \t]*(?P<locator>[^\n]+?)[ \t]+resolved to \d+ elements:(?P<listed>(?:\n[ \t]*\d+\)[^\n]*)+)""")
#: A quoted text as the runner prints it in a locator.
_PRINTED_TEXT = r"""'((?:\\.|[^'\\\n])*)'"""
#: The steps of a printed locator that narrow by a text: `filter({ hasText: 'x' })`, `getByText('x')`,
#: `getByRole('link', { name: 'x' })`; a step with `exact: true` or a regular expression is not loose.
_A_PRINTED_NARROWING = re.compile(
    r"""\.?filter\(\{\s*hasText:\s*'(?P<filtered>(?:\\.|[^'\\\n])*)'\s*\}\)|"""
    r"""getByText\(\s*'(?P<text>(?:\\.|[^'\\\n])*)'\s*(?P<text_options>,\s*\{[^{}]*\})?\s*\)|"""
    r"""getByRole\(\s*'[\w-]+'\s*,\s*\{(?P<role_options>[^{}]*?\bname:\s*'(?P<named>(?:\\.|[^'\\\n])*)'[^{}]*)\}\s*\)""")
#: One element the runner lists: its markup, then what the runner would find it by.
_A_LISTED_ELEMENT = re.compile(r"""^[ \t]*\d+\)[ \t]*(?P<markup><.*?>)(?:[ \t]+aka[ \t]+(?P<aka>.*))?$""", re.M)
#: The text of an element the runner shows whole: `<a ...>text</a>`.
_ITS_OWN_TEXT = re.compile(r"""^<([\w-]+)\b[^>]*>([^<…]+)</\1>$""")
#: The fewest characters of a text the test writes, outside what it fills in at run time, that tell it as its own.
LEAST_WRITTEN = 4


def _texts_the_test_writes(code: str) -> list[re.Pattern[str]]:
    """Each template literal of `code` that fills something in at run time, as a pattern of the texts it gives, what
    it fills in read as any text; those with fewer than `LEAST_WRITTEN` characters of their own left out. A plain
    string is not one: a constant such as a control's name is no record's."""
    patterns = []
    for literal in re.finditer(r"""`(?:\\.|[^`\\])*\$\{(?:\\.|[^`\\])*`""", code_only(code)):
        pieces = re.split(r"""\$\{[^{}`]*\}""", literal.group(0)[1:-1])
        own = [re.sub(r"\\(.)", r"\1", piece) for piece in pieces]
        if sum(len(piece.strip()) for piece in own) >= LEAST_WRITTEN:
            patterns.append(re.compile(".+?".join(re.escape(piece) for piece in own), re.I))
    return patterns


def several_of_its_own_records_matched(message: str, test_code: str) -> tuple[str, list[str]] | None:
    """(the text, the texts of the listed elements holding it) when the runner refused a use of a locator narrowed by a
    loosely matched text because it found several elements, and two of those it lists show different texts, each
    holding the narrowing text and one the test's own code writes; None otherwise (LF.1615).

    The page lists two of the records the test writes, and the text finds both: no product that lists every record
    can let the use pass. Measured on one run: `getByRole('listitem').filter({ hasText: 'ac9-link-<id>' })` found the
    items of `ac9-link-<id>` and `ac9-link-<id>-no-tag`, and fixers went at a right page for two attempts. Two listed
    elements with the same text are left alone: a product that shows one record twice is the product's to fix.
    """
    refused = _REFUSED_FOR_SEVERAL.search(message or "")
    if refused is None:
        return None
    # Only a test that takes nothing off the page and shows it no other way: else a product that failed to remove or
    # hide a record would be refused the same way, and that is the product's to fix.
    blank = _blanked(code_only(test_code))
    if _AN_ACTION.search(blank) or _MAY_CHANGE_WHAT_IS_LISTED.search(blank) or re.search(
            r"""\bgoto\s*\(\s*[`'"][^`'"]*[?#]""", code_only(test_code)):
        return None
    narrowing = _A_PRINTED_NARROWING.search(refused.group("locator"))
    if narrowing is None:
        return None
    if re.search(r"\bexact:\s*true", narrowing.group("text_options") or narrowing.group("role_options") or ""):
        return None
    text = next(group for group in (narrowing.group("filtered"), narrowing.group("text"), narrowing.group("named"))
                if group is not None)
    wanted = " ".join(re.sub(r"\\(.)", r"\1", text).split()).casefold()
    if not wanted:
        return None
    written = _texts_the_test_writes(test_code)
    holding: dict[str, None] = {}
    for listed in _A_LISTED_ELEMENT.finditer(refused.group("listed")):
        own = _ITS_OWN_TEXT.match(listed.group("markup").strip())
        shown = [own.group(2)] if own else []
        shown += [re.sub(r"\\(.)", r"\1", quoted) for quoted in re.findall(_PRINTED_TEXT, listed.group("aka") or "")]
        for said in shown:
            plain = " ".join(said.split())
            if wanted in plain.casefold() and any(pattern.search(plain) for pattern in written):
                holding.setdefault(plain, None)
                break
    if len(holding) < 2:
        return None
    return " ".join(re.sub(r"\\(.)", r"\1", text).split()), list(holding)


#: A string written out whole: no `${...}` in it.
_A_WHOLE_STRING = r"""(?:'(?:\\.|[^'\\\n])*'|"(?:\\.|[^"\\\n])*"|`[^`$\\]*`)"""
#: One step of a locator: `.getByRole(...)`, `.locator(...)`.
_A_LOCATOR_STEP = re.compile(r"""\s*\.\s*([A-Za-z_$][\w$]*)\s*\(""")
#: A CSS selector with no text, position or state in it: tags, ids, classes, combinators and a few attributes.
_A_PLAIN_SELECTOR = re.compile(
    r"""(?:[\w#.\-\s>+~*]|\[(?:data-testid|data-test|id|class|role|aria-label)"""
    r"""(?:[~|^$*]?=\s*(?:"[^"\]]*"|'[^'\]]*'|[\w-]+))?\])+""")
#: The last part of a selector for every item of a list: `li`, with classes at most.
_EVERY_ITEM = re.compile(r"""(?:^|[\s>+~])li(?:\.[\w-]+)*\s*$""")
#: The role a list's items are found by.
_AN_ITEM_ROLE = re.compile(r"""\s*(['"`])listitem\1\s*""")
#: Options of a `getByRole` that find the one element they name, not narrow what it holds.
_NAME_OPTIONS_ONLY = re.compile(r"""\s*\{\s*(?:(?:name|exact)\s*:\s*(?:""" + _A_WHOLE_STRING
                                + r"""|true|false|/(?:\\.|[^/\\\n])+/[a-z]*)\s*,?\s*)+\}\s*""")
#: An exact number of items asserted: `toHaveCount(2)`; of a number read with `.count()`, `toBe(0)` and its kin.
_AN_EXACT_COUNT_OF_A_LOCATOR = re.compile(r"""\s*\.\s*toHaveCount\s*\(\s*(\d+)\s*(?:,\s*\{[^{}()]*\}\s*)?\)""")
_AN_EXACT_NUMBER = re.compile(r"""\s*\.\s*(?:toBe|toEqual|toStrictEqual)\s*\(\s*(\d+)\s*\)""")
#: What may empty the list, or repeat what changes it, before a count; in a hook, what may empty the store.
_MAY_EMPTY_THE_LIST = re.compile(
    r"""\b\w*(?:clear|clean|reset|wipe|empty|purge|truncate|removeall|deleteall)\w*\s*\(|"""
    r"""\b(?:for|while|do)\b|\.\s*(?:forEach|map)\s*\(|\.\s*selectOption\s*\(|\brequest\s*\.\s*delete\s*\(""", re.I)
#: A filter or a search on the page.
_A_FILTER = re.compile(r"""filter|search|query|find""", re.I)
#: Where the list is a file's alone: a signed-in user's, a context of its own, a service it starts or answers for.
_A_LIST_OF_ITS_OWN = re.compile(
    r"""\bauthorization\b|\bbearer\b|\bcookie|\btoken\b|storageState|extraHTTPHeaders|\bnewContext\b|\broute\s*\(|"""
    r"""\bstartService\s*\(|sign_?-?in|log_?-?in|sign_?-?up|\bregister""", re.I)
#: A list shown in parts of a set size, whatever the service holds.
_A_PART_OF_A_LIST = re.compile(r"""paginat|per[_\s-]?page|page[_\s-]?size|\blimit\b|load more|show more|next page""",
                               re.I)
#: A test that makes a record: sent to the service, or typed into the page and sent.
_SENDS_A_RECORD = re.compile(r"""\brequest\s*\.\s*(?:post|put|patch)\s*\(|\bfetch\s*\(""")
#: Typing into a field of the page.
_TYPING = frozenset({"fill", "type", "pressSequentially"})
#: What reads, waits on or points at what a locator finds, changing nothing the page holds.
_READS = frozenset({"count", "all", "isVisible", "isHidden", "isChecked", "isEnabled", "isDisabled", "isEditable",
                    "textContent", "innerText", "innerHTML", "getAttribute", "inputValue", "waitFor", "boundingBox",
                    "screenshot", "evaluate", "allTextContents", "allInnerTexts", "hover", "focus", "blur",
                    "scrollIntoViewIfNeeded", "highlight"})
#: An awaited step's last call: `<what it acts on>.<method>(<arguments>)`.
_ITS_LAST_CALL = re.compile(r"""(?P<target>.+)\.\s*(?P<method>[A-Za-z_$][\w$]*)\s*\((?P<args>[^()]*)\)\s*;?\s*""")
#: What an awaited step acts on that is not a locator: an assertion, the service, the page or the browser itself.
_NOT_A_LOCATOR = re.compile(r"""(?:page|context|browser)\s*$|(?:expect|request|test|Promise)\b""")
_A_SETUP_HOOK = re.compile(r"""\btest\s*\.\s*(?:beforeEach|beforeAll)\s*\(""")
#: The last locator step of a statement: what an action acts on.
_ITS_LAST_STEP = re.compile(
    r"""\.\s*(?:getBy\w+|locator)\s*\(([^;\n()]*)\)(?:\s*\.\s*(?:first|last|nth)\s*\([^()]*\))*\s*$""")
#: Words of a locator's options, not values.
_OPTION_WORDS = frozenset({"name", "exact", "true", "false", "level", "checked", "pressed", "selected", "expanded",
                           "disabled", "includeHidden"})


def _named_by_the_test(given: str, typed: set[str]) -> bool:
    """Whether a locator's arguments `given` name something by a value of the test's own: a name, a template filled
    at run time, or a string the test typed into the page."""
    literal = re.sub(r"""/(?:\\.|[^/\\\n])+/[a-z]*""", "''", re.sub(_A_WHOLE_STRING, "''", given))
    words = set(re.findall(r"""[A-Za-z_$][\w$]*""", literal)) - _OPTION_WORDS
    return bool("${" in given or words
                or any(_the_string(m.group(0)) in typed for m in re.finditer(_A_WHOLE_STRING, given)))


def _a_whole_list(expression: str) -> bool:
    """Whether `expression` finds every item of a list on the page: from `page`, through parts found with no text of a
    record, to `getByRole('listitem')` or a selector ending in `li`, with nothing that narrows or picks after it."""
    head = re.match(r"""\s*(?:await\s+)?page\b""", expression)
    if head is None:
        return False
    at, last = head.end(), ""
    while expression[at:].strip():
        step = _A_LOCATOR_STEP.match(expression, at)
        if step is None:
            return False
        closes = _the_closing_paren(expression, step.end())
        if closes < 0:
            return False
        method, given = step.group(1), _the_arguments(expression[step.end():closes])
        if not given or not re.fullmatch(_A_WHOLE_STRING, given[0]):
            return False
        if method == "getByRole" and _AN_ITEM_ROLE.fullmatch(given[0]):
            if len(given) > 1:
                return False
            last = "item"
        elif method == "getByRole" and (len(given) == 1 or (len(given) == 2 and _NAME_OPTIONS_ONLY.fullmatch(given[1]))):
            last = "part"
        elif method == "locator" and len(given) == 1:
            selector = _the_string(given[0])
            if "," in selector or not _A_PLAIN_SELECTOR.fullmatch(selector):
                return False
            last = "item" if _EVERY_ITEM.search(selector) else "part"
        elif method == "getByTestId" and len(given) == 1:
            last = "part"
        else:
            return False
        at = closes + 1
    return last == "item"


def _what_the_test_typed(body: str) -> set[str]:
    return {_the_string(m.group(1)) for m in re.finditer(
        r"""\.\s*(?:fill|type|pressSequentially)\s*\(\s*(""" + _A_WHOLE_STRING + r""")""", body)}


def _actions(code: str) -> list[tuple[str, str, str]]:
    """(what it acts on, the method, its arguments) of each awaited step of `code` whose last call acts on what a
    locator finds; a name bound to a locator is written out where it can be."""
    found = []
    for step in re.finditer(r"""\bawait\s+""", code):
        end = code.find("\n", step.end())
        last = _ITS_LAST_CALL.fullmatch(code[step.end():len(code) if end < 0 else end])
        if last is None or last.group("method") in _READS:
            continue
        target = last.group("target").strip()
        if _NOT_A_LOCATOR.match(target):
            continue
        if re.fullmatch(r"""[A-Za-z_$][\w$]*""", target):
            target = _the_locator_named(code, target, step.start()) or target
        found.append((target, last.group("method"), last.group("args").strip()))
    return found


def _narrowed_before(body: str, blank: str, at: int, empties: re.Pattern[str] = _MAY_EMPTY_THE_LIST) -> bool:
    """Whether what a test does before `at` may leave the list showing less than every record, or empty it: a filter
    or a search typed into or acted on and last left with a value, a page address with a query, a link followed, a
    control named by a value of the test's own acted on, or anything `empties` finds (by default, anything that empties
    the list or repeats an action)."""
    before, blank_before = body[:at], blank[:at]
    if empties.search(blank_before):
        return True
    for goto in re.finditer(r"""\bgoto\s*\(""", before):
        closes = _the_closing_paren(before, goto.end())
        if closes < 0 or re.search(r"""[?#]""", before[goto.end():closes]):
            return True
    typed = _what_the_test_typed(body)
    left_with_a_value = False
    for target, method, given in _actions(before):
        if method not in _TYPING and method != "clear":
            if re.search(r"""getByRole\(\s*(['"`])link\1""", target):
                return True
            # Acting on what a value of the test's own names - a tag it gave, shown as a control - may narrow the
            # list to its records; a control named by a word of the page does not.
            last = _ITS_LAST_STEP.search(target)
            if last and _named_by_the_test(last.group(1), typed):
                return True
        if not _A_FILTER.search(" ".join(m.group(0) for m in re.finditer(_A_PLAIN_STRING, target))):
            continue
        if method == "clear" or re.fullmatch(r"""(['"`])\1""", given):
            left_with_a_value = False
        elif method in _TYPING:
            left_with_a_value = True
        else:
            left_with_a_value = not re.search(r"""clear|reset|\ball\b""", target, re.I)
    return left_with_a_value


def _makes_a_record(body: str) -> bool:
    """Whether a test sends a record to the service, or types into the page and then acts on it."""
    if _SENDS_A_RECORD.search(body):
        return True
    methods = [method for _, method, _ in _actions(body)]
    return any(method in _TYPING for method in methods) and any(
        method not in _TYPING and method != "clear" for method in methods)


def _the_counted_locator(body: str, read: str, before: int) -> str | None:
    """The locator whose `.count()` `read` is - `await items.count()`, or a name bound once to one - or None."""
    direct = re.fullmatch(r"""\(?\s*await\s+([\s\S]+?)\s*\.\s*count\s*\(\s*\)\s*\)?""", read)
    if direct:
        return direct.group(1)
    if not re.fullmatch(r"""[A-Za-z_$][\w$]*""", read):
        return None
    bound = [m for m in _A_BOUND_EXPRESSION.finditer(body, 0, before) if m.group(1) == read]
    if len(bound) != 1 or re.search(rf"""(?<![\w$.]){re.escape(read)}\s*(?:[-+*/]?=(?![=>])|\+\+|--)""",
                                    body[bound[0].end():before]):
        return None
    counted = re.match(r"""await\s+([^;\n]+?)\s*\.\s*count\s*\(\s*\)\s*;?[ \t]*(?:\n|$)""", body[bound[0].end():])
    return counted.group(1) if counted else None


#: What may empty the store before a number the page shows for every record: `_MAY_EMPTY_THE_LIST` without a choice
#: made in a list (`selectOption`), which on such a page is most often a record's own state being changed.
_MAY_EMPTY_THE_STORE = re.compile(
    r"""\b\w*(?:clear|clean|reset|wipe|empty|purge|truncate|removeall|deleteall)\w*\s*\(|"""
    r"""\b(?:for|while|do)\b|\.\s*(?:forEach|map)\s*\(|\brequest\s*\.\s*delete\s*\(""", re.I)
#: A text that is a number of records: one whole number of at most two digits, alone or with a few words ("2",
#: "Finished: 2", "2 books"); a digit inside a word ("AC3", "e2e") is no number of anything.
_A_NUMBER_OF_RECORDS = re.compile(r"""(?P<words>[^\d\n]{0,24}?)(?<![\w.,])(?P<number>\d{1,2})(?![\w.,])[^\d\n]{0,24}""")
#: Words that make a number something other than how many records there are: a length, a time, a rating, a limit.
_NOT_A_NUMBER_OF_RECORDS = re.compile(
    r"""char|letter|word|line|byte|second|minute|hour|\bdays?\b|week|month|year|star|point|percent|%|px|step|"""
    r"""\bpage|version|\bof\b|error|attempt|\btr(?:y|ies)\b|\bmax|\bmin\b|least|most|limit|rating|score|\$|€|£""", re.I)
#: The parts of a locator that find something on the whole page, given whole: no filter, no record's item, row or cell.
_PAGE_WIDE_STEPS = frozenset({"getByText", "getByTestId", "getByLabel", "getByRole", "locator", "first", "last", "nth"})
_A_RECORD_S_ROLE = re.compile(r"""\s*(['"`])(?:listitem|row|cell|gridcell|article)\1\s*""")
_EXACT_ONLY = re.compile(r"""\s*\{\s*exact\s*:\s*(?:true|false)\s*,?\s*\}\s*""")


def _a_page_wide_locator(expression: str) -> bool:
    """Whether `expression` finds one thing on the whole page, not inside a record: from `page`, by texts, labels,
    roles, test ids and plain selectors given whole, with no filter and no list's item, row or cell on the way."""
    head = re.match(r"""\s*(?:await\s+)?page\b""", expression)
    if head is None:
        return False
    at = head.end()
    while expression[at:].strip():
        step = _A_LOCATOR_STEP.match(expression, at)
        if step is None or step.group(1) not in _PAGE_WIDE_STEPS:
            return False
        closes = _the_closing_paren(expression, step.end())
        if closes < 0:
            return False
        method, given = step.group(1), _the_arguments(expression[step.end():closes])
        if method not in ("first", "last", "nth"):
            if not given or not re.fullmatch(_A_WHOLE_STRING, given[0]) or len(given) > 2:
                return False
            options = given[1] if len(given) == 2 else ""
            if method == "getByRole":
                if _A_RECORD_S_ROLE.fullmatch(given[0]) or (options and not _NAME_OPTIONS_ONLY.fullmatch(options)):
                    return False
            elif method == "locator":
                selector = _the_string(given[0])
                if options or not _A_PLAIN_SELECTOR.fullmatch(selector) or re.search(r"""(?:^|[\s>+~])(?:li|tr|td)\b""",
                                                                                      selector):
                    return False
            elif options and not _EXACT_ONLY.fullmatch(options):
                return False
        at = closes + 1
    return True


def _a_number_of_records(text: str) -> int | None:
    """The number `text` shows when it reads as how many records there are; None otherwise."""
    found = _A_NUMBER_OF_RECORDS.fullmatch(text.strip())
    if found is None or len(re.findall(r"""[^\W\d_]+""", text)) > 3 or _NOT_A_NUMBER_OF_RECORDS.search(text):
        return None
    return int(found.group("number"))


def _numbers_the_test_gives(body: str) -> set[str]:
    """Each number written in what a test types or chooses on the page, or sends to the service: a value of its own."""
    strings = {m.group(1): _the_string(m.group(2)) for m in _A_BOUND_STRING.finditer(body)}
    given: set[str] = set()
    for call in re.finditer(r"""\.\s*(?:fill|type|pressSequentially|selectOption)\s*\(|"""
                            r"""\b(?:request|api|client)\s*\.\s*(?:post|put|patch)\s*\(""", body):
        closes = _the_closing_paren(body, call.end())
        arguments = _the_arguments(body[call.end():closes if closes >= 0 else len(body)])
        if "selectOption" not in call.group(0) and not re.search(r"""fill|type|pressSequentially""", call.group(0)):
            arguments = arguments[1:]  # A request's first argument is where it goes, not what it sends.
        for argument in arguments:
            given.update(re.findall(r"""(?<![\w$.])\d+(?![\w$.])""", strings.get(argument.strip(), argument)))
    return given


def _records_it_may_make(code: str) -> int:
    """At most how many records `code` makes: each field it types into, and each record it sends."""
    return len(re.findall(r"""\.\s*(?:fill|type|pressSequentially)\s*\(|"""
                          r"""\b(?:request|api|client)\s*\.\s*(?:post|put)\s*\(|\bfetch\s*\(""", code))


def _a_number_shown_for_every_record(body: str, blank: str, read: str, closes: int, at: int) -> int | None:
    """The number an assertion expects the whole page to show - the text a page-wide locator is found by, or the text
    it holds - when it reads as how many records there are and the test made no fewer records itself; None else."""
    shown = _SHOWN.match(body, closes + 1)
    if shown is None:
        return None
    locator = _the_locator_named(body, read, at) if re.fullmatch(r"""[A-Za-z_$][\w$]*""", read) else read
    if not locator or not _a_page_wide_locator(locator):
        return None
    if shown.group("matcher") in ("toHaveText", "toContainText"):
        given = re.fullmatch(r"""\s*(""" + _A_WHOLE_STRING + r""")\s*(?:,\s*\{[^{}()]*\}\s*)?""", shown.group("args"))
        texts = [_the_string(given.group(1))] if given else []
    else:
        texts = [_the_string(m.group(1)) for m in re.finditer(
            r"""\bgetByText\s*\(\s*(""" + _A_WHOLE_STRING + r""")""", locator)]
    number = _a_number_of_records(texts[-1]) if texts else None
    if number is None or str(number) in _numbers_the_test_gives(body):
        return None
    made = _records_it_may_make(body[:at])
    # Its own records or fewer: a number the test could only mean as a count of what it made. A bare "0" before the
    # test made anything may be any page's starting display, and is left to the empty-state check.
    if number > made or (not made and re.fullmatch(r"""\s*\d+\s*""", texts[-1])):
        return None
    if _narrowed_before(body, blank, at, _MAY_EMPTY_THE_STORE) or re.search(r"""\bgoto\s*\(\s*(?!['"]/?['"])""",
                                                                             body[:at]):
        return None
    return number


#: An exact value the runner expected and the one it received: `Expected: 0` then `Received: 3`, or as strings.
_EXPECTED_AND_RECEIVED = re.compile(
    r"""Expected(?: string| substring| length)?:\s*"?(?P<expected>[^"\n]*)"?[ \t]*\n\s*"""
    r"""Received(?: string| length)?:\s*"?(?P<received>[^"\n]*)"?""")
#: A line of what the page showed, as an accessibility snapshot gives it: `- strong [ref=e11]: Title 12`.
_A_SNAPSHOT_TEXT = re.compile(r"""^[ \t]*- (?!waiting\b|Expect\b)[\w-]+(?: "[^"\n]*")?(?: \[[^\]\n]*\])*:[ \t]*(?P<text>[^\n]+)$""",
                              re.M)
_AN_ANSI_COLOUR = re.compile(r"""\x1b\[[0-9;]*m""")


def _records_written(code: str) -> list[re.Pattern[str]]:
    """The texts of records `code` writes: a text with a run-time part (`_texts_the_test_writes`), a text typed into a
    field, and a text sent as a value to the service - each of at least `LEAST_WRITTEN` characters."""
    patterns = _texts_the_test_writes(code)
    strings = {m.group(1): _the_string(m.group(2)) for m in _A_BOUND_STRING.finditer(code)}
    texts: list[str] = []
    for typed in re.finditer(r"""\.\s*(?:fill|type|pressSequentially)\s*\(\s*(""" + _A_WHOLE_STRING
                             + r"""|[A-Za-z_$][\w$]*)\s*[,)]""", code):
        given = typed.group(1)
        texts.append(_the_string(given) if given[0] in "'\"`" else strings.get(given, ""))
    for sent in re.finditer(r"""\b(?:request|api|client)\s*\.\s*(?:post|put|patch)\s*\(""", code):
        closes = _the_closing_paren(code, sent.end())
        inside = code[sent.end():closes if closes >= 0 else len(code)]
        texts += [_the_string(value) for value in re.findall(r""":\s*(""" + _A_WHOLE_STRING + r""")""", inside)]
    patterns += [re.compile(re.escape(text.strip()), re.I) for text in texts if len(text.strip()) >= LEAST_WRITTEN]
    return patterns


def other_tests_records_in_a_failure(message: str, own: str, others: str) -> bool:
    """Whether a failed count of every record shows other tests' records were counted: more received than expected
    (`Expected: 0`, `Received: 3`), or the page - the elements a locator was refused for matching, or what the page
    showed - holding a record another test writes (`others`) and this one (`own`) does not."""
    text = _AN_ANSI_COLOUR.sub("", str(message or ""))
    for compared in _EXPECTED_AND_RECEIVED.finditer(text):
        expected, received = re.findall(r"""\d+""", compared.group("expected")), re.findall(r"""\d+""", compared.group("received"))
        if len(expected) == 1 and len(received) == 1 and int(received[0]) > int(expected[0]):
            return True
    theirs = _records_written(others)
    if not theirs:
        return False
    shown = [found.group("text") for found in _A_SNAPSHOT_TEXT.finditer(text)]
    refused = _REFUSED_FOR_SEVERAL.search(text)
    for listed in _A_LISTED_ELEMENT.finditer(refused.group("listed") if refused else ""):
        whole = _ITS_OWN_TEXT.match(listed.group("markup").strip())
        shown += [whole.group(2)] if whole else []
    mine = _records_written(own)
    return any(any(p.search(said) for p in theirs) and not any(p.search(said) for p in mine) for said in shown)


def counts_of_every_listed_record(text: str, others: str = "",
                                  failures: dict[str, str] | None = None) -> list[tuple[int, str, str, int]]:
    """(line, the test's title, the assertion, the number) where a page test asserts an exact number of every item of
    a list on the page - `expect(page.getByRole('listitem')).toHaveCount(0)`, or a `.count()` of one compared with
    `toBe(0)` - or a number of records the whole page shows (`expect(page.getByText('1')).toBeVisible()`,
    `expect(page.getByTestId('done-count')).toHaveText('2')`), while another test of the suite, in `text` or in
    `others` (the suite's other files), makes records.

    Given `failures` ({test name: its failure} once the suite is locked and measured), only a test whose failure shows
    other tests' records were counted (`other_tests_records_in_a_failure`) is named.

    For a suite that runs against one service started once and never emptied between tests: the list then shows the
    other tests' records as well, and no product can make the number come out. Measured on four full-stack runs:
    tests that counted the whole list as 0 after saving one record and deleting it, or after a refused save, were
    locked, and their criteria shipped deferred. Left alone: a list narrowed by a text, a test id of a record, or a
    position; a number worked out at run time (`before + 1`); a count after anything that empties the list, repeats an
    action, filters or searches it, follows a link, acts on a control named by the test's own value, or opens an
    address with a query; a file whose hooks may empty the store, or that answers for the service (`route`), signs
    in, makes a context of its own or starts a service of its own; and a list shown in parts of a set size, counted at
    anything but 0.

    A number of records the page shows (LF.2018): measured on one full-stack run, five page tests each made a record
    or two, set their state, and expected the page-wide "finished" count to show exactly their own number; the page
    counted every test's records, the locked tests failed, and the sprint was planned again three times over them.
    Read only from a locator of the whole page (no filter, item, row or cell), at no more than the records the test
    made itself, and never a number the test typed, chose or sent, a length, time, rating or limit, a bare number
    before the test made anything, or one read after the test opened any address but the start page.
    """
    code = code_only(text)
    blank = _blanked(code)
    hooks = "\n".join(blank[m.start():_the_closing_paren(blank, m.end()) + 1] for m in _A_SETUP_HOOK.finditer(blank))
    if _A_LIST_OF_ITS_OWN.search(blank) or _MAY_EMPTY_THE_LIST.search(hooks):
        return []
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    bodies = [(begin, code[begin:end], blank[begin:end]) for begin, end in zip(starts, starts[1:])]
    made_in_others = _makes_a_record(code_only(others))
    found: list[tuple[int, str, str, int]] = []
    for index, (begin, body, blank_body) in enumerate(bodies):
        if not made_in_others and not any(_makes_a_record(other) for n, (_, other, _) in enumerate(bodies) if n != index):
            continue
        titled = re.match(r"""test\s*\(\s*(""" + _A_PLAIN_STRING + r""")""", body)
        title = _the_string(titled.group(1)) if titled else ""
        if failures is not None:
            fixed = title.split("${", 1)[0].strip()
            messages = [message for name, message in failures.items() if fixed and fixed in name]
            if not messages:
                continue
            theirs = code_only(others) + "\n" + "\n".join(other for n, (_, other, _) in enumerate(bodies) if n != index)
            if not any(other_tests_records_in_a_failure(message, body, theirs) for message in messages):
                continue
        for expect in _AN_EXPECT.finditer(blank_body):
            closes = _the_closing_paren(body, expect.end())
            if closes < 0:
                continue
            read = body[expect.end():closes].strip()
            line = code.count("\n", 0, begin + expect.start()) + 1
            counted = _AN_EXACT_COUNT_OF_A_LOCATOR.match(body, closes + 1)
            locator: str | None = read
            if counted is None:
                counted = _AN_EXACT_NUMBER.match(body, closes + 1)
                locator = _the_counted_locator(body, read, expect.start()) if counted else None
            if counted is None or locator is None:
                shown = _a_number_shown_for_every_record(body, blank_body, read, closes, expect.start())
                if shown is not None:
                    assertion = body[expect.start():_SHOWN.match(body, closes + 1).end()]
                    found.append((line, title, " ".join(assertion.split()), shown))
                continue
            if re.fullmatch(r"""[A-Za-z_$][\w$]*""", locator):
                locator = _the_locator_named(body, locator, expect.start())
            number = int(counted.group(1))
            if not _a_whole_list(locator) or _narrowed_before(body, blank_body, expect.start()):
                continue
            if number and _A_PART_OF_A_LIST.search(body):
                continue
            found.append((line, title, " ".join(body[expect.start():counted.end()].split()), number))
    return found


#: The words a page shows when there is nothing yet to list: "No entries yet", "Nothing to show", "The list is empty".
#: Not "cannot be empty": a refusal's words, and a test reaches those only by acting on the page first.
_THE_EMPTY_STATE = re.compile(
    r"""\bno\s+\w+(?:\s+\w+)?\s+yet\b|\bnothing\s+(?:yet|here|to\s+show)\b|\b(?:is|are)\s+(?:still\s+)?empty\b""",
    re.I)
#: An assertion that a text is shown: on a locator found by it, or as the text a locator holds.
_SHOWN = re.compile(r"""\s*\.\s*(?P<matcher>toBeVisible|toBeAttached|toHaveText|toContainText)\s*\((?P<args>[^()]*)\)""")


def _the_empty_state_asserted(body: str, read: str, matcher: str, args: str, before: int) -> str:
    """The empty state's words an assertion expects shown - the text its locator is found by, or the text it expects
    the locator to hold - or ""."""
    if matcher in ("toHaveText", "toContainText"):
        given = re.match(r"""\s*(""" + _A_WHOLE_STRING + r""")""", args)
        texts = [_the_string(given.group(1))] if given else []
    else:
        if re.fullmatch(r"""[A-Za-z_$][\w$]*""", read):
            read = _the_locator_named(body, read, before) or read
        texts = [_the_string(m.group("text")) for m in _A_TEXT_GIVEN.finditer(read)
                 if re.fullmatch(_A_WHOLE_STRING, m.group("text"))]
    return next((text for text in texts if _THE_EMPTY_STATE.search(text)), "")


def waits_for_an_empty_store(text: str, others: str = "") -> list[tuple[int, str, str]]:
    """(line, the test's title, the words) where a page test opens the page and expects it to show what it shows with no
    records at all ("No entries yet") while another test of the suite, in `text` or in `others` (the suite's other files),
    makes records.

    For a suite that runs against one service started once and never emptied between tests: the page then lists the
    other tests' records and never shows its empty state, whatever the product does. Measured on one full-stack run: a
    locked test commented that it removed earlier records, removed none, and expected the empty state's words; the
    page it failed on listed seven records other tests made, and the failure went to two fixers as a page defect.
    Left alone: a test that does anything on the page or sends anything before the assertion (a refusal's words, a
    search with no match, its own record removed), a test that may empty the list first, a negated assertion, and a
    file whose hooks may empty the store, or that answers for the service, signs in, or has a service of its own.
    """
    code = code_only(text)
    blank = _blanked(code)
    hooks = "\n".join(blank[m.start():_the_closing_paren(blank, m.end()) + 1] for m in _A_SETUP_HOOK.finditer(blank))
    if _A_LIST_OF_ITS_OWN.search(blank) or _MAY_EMPTY_THE_LIST.search(hooks):
        return []
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    bodies = [(begin, code[begin:end], blank[begin:end]) for begin, end in zip(starts, starts[1:])]
    made_in_others = _makes_a_record(code_only(others))
    found: list[tuple[int, str, str]] = []
    for index, (begin, body, blank_body) in enumerate(bodies):
        if not made_in_others and not any(_makes_a_record(other) for n, (_, other, _) in enumerate(bodies) if n != index):
            continue
        titled = re.match(r"""test\s*\(\s*(""" + _A_PLAIN_STRING + r""")""", body)
        title = _the_string(titled.group(1)) if titled else ""
        for expect in _AN_EXPECT.finditer(blank_body):
            closes = _the_closing_paren(body, expect.end())
            shown = _SHOWN.match(body, closes + 1) if closes >= 0 else None
            if shown is None:
                continue
            words = _the_empty_state_asserted(body, body[expect.end():closes].strip(), shown.group("matcher"),
                                              shown.group("args"), expect.start())
            before = body[:expect.start()]
            # Anything the test did first may be what the words answer: a refusal, a search, its own record removed.
            if (not words or _makes_a_record(before) or _actions(before)
                    or _narrowed_before(body, blank_body, expect.start())):
                continue
            found.append((code.count("\n", 0, begin + expect.start()) + 1, title, words))
            break
    return found


#: A request a suite makes: a call on the runner's request fixture (or a client named like one), `fetch`, or a page
#: opened by its address.
_A_REQUEST_CALL = re.compile(
    r"(?<![\w$])(?:(?:request|api|client|ctx|context|apiContext|http|agent|axios|page\s*\.\s*request)\s*\.\s*"
    r"(?:get|post|put|patch|delete|head|fetch)|fetch|page\s*\.\s*goto)\s*\(")
_A_LITERAL = re.compile(r"'(?:\\.|[^'\\\n])*'|\"(?:\\.|[^\"\\\n])*\"|`(?:\\.|[^`\\])*`")
_A_NAMED_FUNCTION = re.compile(r"(?<![\w$.])(?:async\s+)?function\s*\*?\s*([A-Za-z_$][\w$]*)\s*\(")
_AN_ASSIGNMENT = re.compile(r"(?<![\w$.])(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=;\n]+)?=(?![=>])\s*(?:async\s+)?")
_A_CONSTANT_STRING = re.compile(r"(?<![\w$.])(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*=\s*(" + _A_LITERAL.pattern + ")")
#: A fixture of `test.extend({...})`: `name: async ({ request }, use) => {`.
_A_FIXTURE = re.compile(
    r"(?<![\w$.])([A-Za-z_$][\w$]*)\s*:\s*(?:async\s+)?\(\s*\{[^{}]*\}\s*,\s*[A-Za-z_$][\w$]*\s*\)\s*=>\s*\{")
#: A test declared with its title; `skip` and `fixme` declare one that does not run.
_A_DECLARED_TEST = re.compile(r"(?<![\w$.])(?:test|it)(?:\s*\.\s*(only|fail|slow|skip|fixme))?\s*\(\s*(['\"`])")
_A_HOOK = re.compile(r"(?<![\w$.])(?:test\s*\.\s*)?(beforeEach|afterEach|beforeAll|afterAll)\s*\(")
_A_CALLBACK = re.compile(r"(?:async\s+)?(?:function\s*[\w$]*\s*)?\(([^()]*)\)\s*(?::[^={]+)?(?:=>\s*)?\{")
#: A loop with literal bounds: `for (let i = 0; i < 12; i++) {`.
_A_COUNTED_LOOP = re.compile(
    r"(?<![\w$.])for\s*\(\s*(?:let|var|const)?\s*([A-Za-z_$][\w$]*)\s*=\s*(\d+)\s*;\s*\1\s*(<=?)\s*(\d+)\s*;[^)]*\)\s*\{")
#: The most a loop is taken to repeat: a bound past it is a stress test, not a count to multiply.
_MOST_LOOP_REPEATS = 1_000


def _the_body_after(code: str, at: int) -> str:
    """The function body that starts at `at` (just past its arrow): a block, or one expression."""
    while at < len(code) and code[at] in " \t\r\n":
        at += 1
    if code[at:at + 1] == "{":
        return _the_block(code[at + 1:])
    depth, end, quote = 0, at, ""
    while end < len(code):
        char = code[end]
        if quote:
            if char == "\\":
                end += 1
            elif char == quote:
                quote = ""
        elif char in "'\"`":
            quote = char
        elif char in "([{":
            depth += 1
        elif char in ")]}":
            if not depth:
                break
            depth -= 1
        elif char in ";\n" and not depth:
            break
        end += 1
    return code[at:end]


def _functions_of(code: str) -> dict[str, str]:
    """Each function a suite file declares by name - `function f(`, `const f = async (...) => ...`, a fixture - with
    its body."""
    found: dict[str, str] = {}
    for match in _A_NAMED_FUNCTION.finditer(code):
        close = _the_closing_paren(code, match.end())
        brace = code.find("{", close) if close >= 0 else -1
        if brace >= 0:
            found.setdefault(match.group(1), _the_block(code[brace + 1:]))
    for match in _AN_ASSIGNMENT.finditer(code):
        at = match.end()
        if code.startswith("function", at):
            opened = code.find("(", at)
            close = _the_closing_paren(code, opened + 1) if opened >= 0 else -1
            brace = code.find("{", close) if close >= 0 else -1
            if brace >= 0:
                found.setdefault(match.group(1), _the_block(code[brace + 1:]))
        elif code[at:at + 1] == "(":
            close = _the_closing_paren(code, at + 1)
            arrow = re.match(r"\s*(?::[^=;{]+?)?=>", code[close + 1:]) if close >= 0 else None
            if arrow:
                found.setdefault(match.group(1), _the_body_after(code, close + 1 + arrow.end()))
        elif arrow := re.match(r"[A-Za-z_$][\w$]*\s*=>", code[at:]):
            found.setdefault(match.group(1), _the_body_after(code, at + arrow.end()))
    for match in _A_FIXTURE.finditer(code):
        found.setdefault(match.group(1), _the_block(code[match.end():]))
    return found


def _the_callback(code: str, start: int) -> tuple[str, str] | None:
    """(its parameters, its body) of the callback the call whose arguments start at `start` is given; None if none."""
    callback = _A_CALLBACK.search(code, start)
    if callback is None:
        return None
    return callback.group(1), _the_block(code[callback.end():])


def _past_the_title(code: str, at: int, quote: str) -> int:
    """Where a title opened by `quote` just before `at` ends."""
    while at < len(code):
        if code[at] == "\\":
            at += 2
            continue
        if code[at] == quote:
            return at + 1
        at += 1
    return len(code)


def client_calls(texts: Sequence[str], names_the_route: Callable[[str], bool] | None) -> tuple[list[int], int]:
    """(how many requests to one route each test that runs makes, how many the files' once-a-file hooks make).

    `names_the_route` says whether a string's text is an address of that route; None counts every request the suite
    makes. A request is counted where the code names the route - a string, or a constant holding one - in the test,
    in a hook of its file (`beforeEach` once a test, `beforeAll` once a file), in a helper or fixture it calls at any
    depth, and inside a loop with literal bounds as often as the loop runs. A helper several files declare counts as
    the costliest of them. Read from the code, not run: what one run of the suite asks of the product, as the code
    says it. Never raises; ([], 0) on any doubt.
    """
    try:
        codes = [code_only(text) for text in texts]
        functions: dict[str, list[str]] = {}
        constants: set[str] = set()
        for code in codes:
            for name, body in _functions_of(code).items():
                functions.setdefault(name, []).append(body)
            if names_the_route is not None:
                constants.update(match.group(1) for match in _A_CONSTANT_STRING.finditer(code)
                                 if names_the_route(match.group(2)[1:-1]))
        cost: dict[str, int] = {}

        def direct(body: str) -> int:
            if names_the_route is None:
                return len(_A_REQUEST_CALL.findall(body))
            said = sum(1 for literal in _A_LITERAL.findall(body) if names_the_route(literal[1:-1]))
            return said + sum(len(re.findall(rf"(?<![\w$.]){re.escape(name)}(?![\w$])(?!\s*=(?!=))", body))
                              for name in constants)

        def calls(body: str, open_: frozenset[str]) -> int:
            total = direct(body)
            for name in functions:
                if name in open_:
                    continue
                sites = sum(1 for site in re.finditer(rf"(?<![\w$.]){re.escape(name)}\s*\(", body)
                            if not re.search(r"function\s*\*?\s*$", body[:site.start()]))
                if sites:
                    total += sites * of(name, open_)
            passed = 0
            for loop in _A_COUNTED_LOOP.finditer(body):
                if loop.start() < passed:
                    continue
                block = _the_block(body[loop.end():])
                passed = loop.end() + len(block)
                repeats = int(loop.group(4)) - int(loop.group(2)) + (1 if loop.group(3) == "<=" else 0)
                if 1 < repeats <= _MOST_LOOP_REPEATS:
                    total += (repeats - 1) * calls(block, open_)
            return total

        def of(name: str, open_: frozenset[str]) -> int:
            if name not in cost:
                cost[name] = max(calls(body, open_ | {name}) for body in functions[name])
            return cost[name]

        def fixtures(parameters: str) -> int:
            # A fixture runs for a test that names it among its parameters: `async ({ request, account }) => {`.
            named = re.findall(r"[A-Za-z_$][\w$]*", parameters.split("}")[0]) if "{" in parameters else []
            return sum(of(name, frozenset()) for name in dict.fromkeys(named) if name in functions)

        per_test: list[int] = []
        once = 0
        for code in codes:
            each_test = 0
            for hook in _A_HOOK.finditer(code):
                found = _the_callback(code, hook.end())
                if found is None:
                    continue
                spent = calls(found[1], frozenset()) + fixtures(found[0])
                if hook.group(1) in ("beforeEach", "afterEach"):
                    each_test += spent
                else:
                    once += spent
            for declared in _A_DECLARED_TEST.finditer(code):
                if declared.group(1) in ("skip", "fixme"):
                    continue
                found = _the_callback(code, _past_the_title(code, declared.end(), declared.group(2)))
                if found is not None:
                    per_test.append(calls(found[1], frozenset()) + fixtures(found[0]) + each_test)
        return per_test, once
    except Exception:  # noqa: BLE001 - nothing counted is nothing found
        return [], 0


#: An assertion that a bound locator is not on the page: `expect(row).not.toBeVisible()`, `.toBeHidden()`,
#: `.toHaveCount(0)`, `.not.toBeAttached()` (LF.2429).
_SHOWN_ABSENT = re.compile(
    r"""\bexpect\s*\(\s*(?P<name>[A-Za-z_$][\w$]*)\s*\)\s*\.\s*(?:not\s*\.\s*(?:toBeVisible|toBeAttached)\s*\(\s*(?:\{[^{}]*\})?\s*\)"""
    r"""|toBeHidden\s*\(\s*(?:\{[^{}]*\})?\s*\)|toHaveCount\s*\(\s*0\s*(?:,\s*\{[^{}]*\})?\s*\))""")
#: A step that acts on what a locator finds, through any chain of locators from it: `row.getByRole('combobox')
#: .selectOption('read')`. `[c]lick` is the browser's own method, written so the product-word guard does not count it.
_ACTS_ON = (r"""\.(?:[c]lick|dbl[c]lick|tap|fill|type|press|pressSequentially|check|uncheck|setChecked|selectOption|"""
            r"""setInputFiles|dragTo|hover|focus|clear)\s*\(""")
#: Any awaited step that is not an assertion: what the page shows may change across it.
_AN_AWAITED_STEP = re.compile(r"""\bawait\s+(?!expect\b)""")


def uses_of_what_was_shown_absent(text: str) -> list[tuple[int, str, str]]:
    """(line, the test's title, the locator's name) where a test asserts a bound locator is not on the page and its next
    step acts on what that locator finds: no step between could have brought it back, so the step waits for something
    the test has just shown is not there, on every product. Measured on one run: a test hid a book, asserted its row
    hidden, then chose an option in that row's own control; it timed out, and a fixer made the hidden row usable."""
    code = code_only(text)
    found: list[tuple[int, str, str]] = []
    starts = [m.start() for m in _A_TEST.finditer(code)] + [len(code)]
    for begin, end in zip(starts, starts[1:]):
        body = code[begin:end]
        title = re.match(r"""test\s*\(\s*(['"`])(.*?)\1""", body)
        for absent in _SHOWN_ABSENT.finditer(body):
            name = absent.group("name")
            after = body[absent.end():]
            step = _AN_AWAITED_STEP.search(after)
            if step is None:
                continue
            statement = after[step.end():].split(";", 1)[0].split("\n\n", 1)[0]
            if re.match(rf"""{re.escape(name)}\b(?:\s*\.\s*[A-Za-z_$][\w$]*\s*\((?:[^()]|\([^()]*\))*\))*\s*{_ACTS_ON}""",
                        statement.strip()):
                found.append((code.count("\n", 0, begin + absent.start()) + 1,
                              title.group(2) if title else "a test", name))
    return list(dict.fromkeys(found))
