import { createHash } from 'node:crypto';
import { mkdir, readFile, readdir, realpath, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { createRequire } from 'node:module';
import { basename, dirname, extname, join, relative, resolve, sep } from 'node:path';
import { pathToFileURL } from 'node:url';
import { densitySelectionCases } from './density-selection.mjs';

const controls = 'reference-controls--sheet';
const workflow = 'reference-workflow--sheet';
const viewport = { width: 1440, height: 900 };
const digest = bytes => createHash('sha256').update(bytes).digest('hex');
const button = (scope, name) => scope.getByRole('button', { name, exact: true });
const region = (page, name) => page.getByRole('region', { name, exact: true });
const visible = locator => locator.waitFor({ state: 'visible' });
const runButton = page => page.getByRole('button', { name: /^Run saved(?: r\d+)?$/i });
const onlineField = page => region(page, 'Task inspector').getByRole('combobox', {
  name: /^(?:Online input field|Sample sales.*sales.*required\))$/i,
});

async function loadBuild(artifact, revision, stories) {
  const [recorded] = (await readFile(join(artifact, 'revision.txt'), 'utf8')).trim().split(/\s+/);
  if (!/^[a-f0-9]{40}$/.test(revision) || recorded !== revision) {
    throw new Error(`Build revision mismatch: expected ${revision}, handoff records ${recorded}`);
  }
  const root = await realpath(join(artifact, 'storybook-static'));
  const manifest = await readFile(join(artifact, 'static-sha256.txt'));
  const files = new Map();
  for (const line of manifest.toString('utf8').trimEnd().split(/\r?\n/)) {
    const match = /^([a-f0-9]{64}) [ *](?:\.\/)?(.+)$/.exec(line);
    if (!match) throw new Error(`Malformed checksum entry: ${line}`);
    const [, checksum, file] = match;
    if (files.has(file) || file.split('/').some(part => !part || part === '.' || part === '..')) {
      throw new Error(`Invalid or duplicate build path: ${file}`);
    }
    const path = join(root, file);
    if (await realpath(path) !== path) throw new Error(`Symlink in build: ${file}`);
    const bytes = await readFile(path);
    if (digest(bytes) !== checksum) throw new Error(`SHA-256 mismatch: ${file}`);
    files.set(file, bytes);
  }
  const inventory = await readdir(root, { withFileTypes: true, recursive: true });
  const names = inventory.filter(entry => !entry.isDirectory());
  if (names.length !== files.size || names.some(entry =>
    !entry.isFile() || !files.has(relative(root, join(entry.parentPath, entry.name)).split(sep).join('/')))) {
    throw new Error('Static directory inventory does not match the manifest');
  }
  const { entries } = JSON.parse(files.get('index.json'));
  if (!files.has('iframe.html') || stories.some(id => entries[id]?.type !== 'story')) {
    throw new Error(`Pinned build is missing an iframe or required reference story: ${stories.join(', ')}`);
  }
  return { files, manifestSha256: digest(manifest) };
}

async function serve(files) {
  const types = { '.html': 'text/html', '.js': 'text/javascript', '.mjs': 'text/javascript',
    '.css': 'text/css', '.json': 'application/json', '.svg': 'image/svg+xml', '.woff2': 'font/woff2' };
  const server = createServer((request, response) => {
    let file;
    try {
      file = decodeURIComponent(new URL(request.url, 'http://127.0.0.1').pathname).slice(1);
    } catch {
      return response.writeHead(400).end();
    }
    if (!files.has(file)) return response.writeHead(404).end();
    response.writeHead(200, {
      'Content-Type': types[extname(file)] ?? 'application/octet-stream',
      'Cache-Control': 'no-store',
    }).end(files.get(file));
  });
  return new Promise((ready, fail) => {
    server.once('error', fail);
    server.listen(0, '127.0.0.1', () => ready(server));
  });
}

async function tabTo(page, target, key = 'Tab') {
  await visible(target);
  for (let step = 0; step < 60; step++) {
    if (await target.evaluate(node => node === document.activeElement)) return;
    await page.keyboard.press(key);
  }
  throw new Error(`Could not reach expected control by ${key}: ${target}`);
}

async function keyboardActivate(page, target) {
  await tabTo(page, target);
  await page.keyboard.press('Enter');
}

async function focusEvidence(page, meaningful) {
  const state = await page.evaluate(() => {
    const node = document.activeElement;
    const style = getComputedStyle(node);
    const rect = node.getBoundingClientRect();
    const left = Math.max(0, rect.left);
    const right = Math.min(innerWidth, rect.right);
    const top = Math.max(0, rect.top);
    const bottom = Math.min(innerHeight, rect.bottom);
    const hit = document.elementFromPoint((left + right) / 2, (top + bottom) / 2);
    const outlined = !['none', 'hidden'].includes(style.outlineStyle) &&
      parseFloat(style.outlineWidth) > 0 && !['transparent', 'rgba(0, 0, 0, 0)'].includes(style.outlineColor);
    return {
      tag: node.tagName,
      label: node === document.body ? '' : (node.getAttribute('aria-label') || node.textContent.trim()).slice(0, 100),
      focusVisible: node.matches(':focus-visible'),
      indicator: outlined || style.boxShadow !== 'none',
      visible: style.visibility === 'visible' && Number(style.opacity) > 0 &&
        right > left && bottom > top && node.contains(hit),
      enabled: !node.matches(':disabled,[aria-disabled="true"]'),
    };
  });
  return { ...state, meaningful: await meaningful() };
}

function expectFocus(check, phase, state) {
  check(`Meaningful visible focus ${phase}`,
    state.meaningful && state.visible && state.focusVisible && state.indicator && state.enabled, state);
}

async function beginRun(page) {
  await keyboardActivate(page, runButton(page));
  const dialog = page.getByRole('dialog');
  await visible(dialog);
  await keyboardActivate(page, button(dialog, 'Run simulation'));
  await dialog.waitFor({ state: 'hidden' });
}

async function saveDraft(page) {
  await button(page, 'Save draft').click();
  const dialog = page.getByRole('dialog', { name: 'Save changes to a shared source?' });
  if (await dialog.isVisible()) await button(dialog, 'Save revision').click();
}

async function savedSnapshot(page) {
  const panel = region(page, 'Draft and saved state');
  const label = panel.locator('dt').filter({
    hasText: /^(?:Saved inputs\b|Online field\s*·\s*saved r\d+$)/i,
  });
  const value = label.locator('xpath=following-sibling::dd[1]');
  return (await label.innerText()) + ' | ' + (await value.innerText());
}

const cases = [
  {
    id: 'removal-focus', story: controls,
    async test(page, check, capture) {
      const confirmation = region(page, 'Confirmation');
      const opener = button(confirmation, 'Remove wire');
      const restore = button(confirmation, 'Restore example');
      await keyboardActivate(page, opener);
      const dialog = page.getByRole('dialog');
      await visible(dialog);
      await keyboardActivate(page, button(dialog, 'Remove wire'));
      await dialog.waitFor({ state: 'hidden' });
      await visible(restore);
      if (await opener.count()) throw new Error('Expected removal fixture to replace its original trigger');
      const focus = await focusEvidence(page, () => restore.evaluate(node => node === document.activeElement));
      expectFocus(check, 'after confirming removal', focus);
      await capture('confirmed');
    },
  },
  {
    id: 'run-focus', story: workflow,
    async test(page, check, capture) {
      const online = onlineField(page);
      if (await online.inputValue() === 'previous_online') {
        await online.selectOption('online');
        await saveDraft(page);
      }
      const run = runButton(page);
      const details = region(page, 'Run details');
      const progress = details.getByRole('progressbar');
      const meaningful = async () => await details.evaluate(node => node.contains(document.activeElement)) ||
        await run.evaluate(node => node === document.activeElement && !node.disabled);
      await beginRun(page);
      await visible(progress);
      await page.evaluate(() => new Promise(ready => requestAnimationFrame(() => requestAnimationFrame(ready))));
      expectFocus(check, 'during progress', await focusEvidence(page, meaningful));
      await capture('progress');
      await visible(details.getByText('23', { exact: true }).first());
      await progress.waitFor({ state: 'hidden' });
      expectFocus(check, 'after completion', await focusEvidence(page, meaningful));
      await capture('complete');
    },
  },
  {
    id: 'incomplete-save', story: workflow,
    async test(page, check, capture) {
      const run = runButton(page);
      const save = button(page, 'Save draft');
      const online = onlineField(page);
      const remove = page.getByRole('button', { name: /^(?:Remove online wire|Remove wire to Forecast online · sales)$/i });
      const before = await savedSnapshot(page);
      if (!await run.isEnabled() || !await online.inputValue()) throw new Error('Expected a runnable fixture with an online mapping');
      await remove.click();
      const draftValue = await online.inputValue();
      if (draftValue !== '') throw new Error(`Expected removal to clear the online mapping, got ${draftValue}`);
      const saveEnabled = await save.isEnabled();
      if (saveEnabled) await saveDraft(page);
      const after = await savedSnapshot(page);
      const runnable = await run.isEnabled();
      check('Incomplete save preserves the runnable saved snapshot', before === after && runnable,
        { before, after, runEnabled: runnable, saveEnabled });
      const retained = await online.inputValue();
      check('Incomplete draft stays editable', retained === '' && await online.isEnabled(), { value: retained });
      const hints = await page.getByRole('alert')
        .or(region(page, 'Task inspector').getByText(/\b(?:connect|choose|select|wire|map)\b/i))
        .or(region(page, 'Draft and saved state').getByText(/\b(?:connect|choose|select|wire|map)\b/i))
        .filter({ visible: true }).allTextContents();
      const actionable = hints.filter(hint =>
        /\b(?:online|sales|inputs?|fields?)\b/i.test(hint) && /\b(?:connect|choose|select|wire|map)\b/i.test(hint));
      check('Validation explains the draft mapping to repair before Save', actionable.length > 0, { hints });
      await capture('incomplete');
      await online.selectOption('online');
      if (await save.isEnabled()) await saveDraft(page);
      const recovered = await run.isEnabled();
      check('Corrected draft can be saved and run', recovered, { snapshot: await savedSnapshot(page) });
      if (!recovered) return capture('recovery-blocked');
      await beginRun(page);
      await visible(region(page, 'Run details').getByText('23', { exact: true }).first());
      await capture('recovered');
    },
  },
];

const [handoff, revision, output, suite = 'focused'] = process.argv.slice(2);
const report = { revision, viewport, suite, cases: [], setupErrors: [] };
let directory;
let server;
let browser;
try {
  if (!handoff || !revision || !output || !process.env.WEAVEM_REVIEW_PLAYWRIGHT) {
    throw new Error('Usage: WEAVEM_REVIEW_PLAYWRIGHT=/absolute/path/to/playwright/index.mjs node phase1-regressions.mjs <artifact-root> <revision> <new-evidence-directory> [density-selection]');
  }
  const artifact = await realpath(handoff);
  const out = resolve(output);
  const destination = join(await realpath(dirname(out)), basename(out));
  if (destination === artifact || destination.startsWith(artifact + sep)) {
    throw new Error('Evidence directory must be outside the supplied artifact');
  }
  await mkdir(destination, { mode: 0o700 });
  directory = destination;
  const playwright = pathToFileURL(resolve(process.env.WEAVEM_REVIEW_PLAYWRIGHT));
  let checks = cases;
  if (suite === 'density-selection') {
    const { PNG } = createRequire(playwright)('pngjs');
    checks = densitySelectionCases(bytes => PNG.sync.read(bytes), tabTo);
  } else if (suite !== 'focused') {
    throw new Error(`Unknown regression suite: ${suite}`);
  }
  const build = await loadBuild(artifact, revision, [...new Set(checks.map(check => check.story))]);
  Object.assign(report, { artifact, staticFiles: build.files.size, manifestSha256: build.manifestSha256 });
  process.env.TMPDIR = directory;
  const { chromium } = await import(playwright.href);
  server = await serve(build.files);
  const origin = `http://127.0.0.1:${server.address().port}`;
  report.origin = origin;
  browser = await chromium.launch({ executablePath: process.env.WEAVEM_REVIEW_BROWSER });
  report.browser = browser.version();
  for (const { id, story, test, context: options } of checks) {
    const settings = { viewport, colorScheme: 'dark', reducedMotion: 'reduce', ...options };
    const result = { id, story, settings, checks: [], errors: [], captures: [] };
    report.cases.push(result);
    const context = await browser.newContext(settings);
    const page = await context.newPage();
    try {
      await context.route('**/*', route => {
        const url = new URL(route.request().url());
        if (url.origin === origin && ['GET', 'HEAD'].includes(route.request().method())) return route.continue();
        result.errors.push(`Unexpected browser request: ${url}`);
        return route.abort();
      });
      page.setDefaultTimeout(4500);
      page.on('pageerror', error => result.errors.push(error.message));
      page.on('response', response => {
        if (response.status() >= 400) result.errors.push(`HTTP ${response.status()} ${response.url()}`);
      });
      await page.goto(`${origin}/iframe.html?id=${story}&viewMode=story`);
      await visible(page.getByRole('heading', { level: 1 }));
      await test(page, (expectation, passed, actual) => result.checks.push({ expectation, passed, actual }),
        async state => {
          const file = `${id}-${state}.png`;
          const bytes = await page.screenshot({ path: join(directory, file) });
          result.captures.push(file);
          return bytes;
        });
    } catch (error) {
      result.errors.push(error.message);
    } finally {
      await context.close();
    }
    result.status = result.errors.length ? 'error' : result.checks.every(check => check.passed) ? 'pass' : 'fail';
    console.log(`${result.status.toUpperCase()} ${id}`);
  }
} catch (error) {
  report.setupErrors.push(error.message);
} finally {
  await browser?.close();
  if (server) {
    await new Promise(ready => server.close(ready));
    report.serverClosed = !server.listening;
  }
}
const error = report.setupErrors.length || report.cases.some(result => result.status === 'error');
process.exitCode = error ? 2 : report.cases.some(result => result.status === 'fail') ? 1 : 0;
const json = JSON.stringify(report, null, 2) + '\n';
if (directory) await writeFile(join(directory, 'results.json'), json, { flag: 'wx', mode: 0o600 });
if (report.setupErrors.length) console.error(report.setupErrors.join('\n'));
