import { writeFile } from 'node:fs/promises';
import { arch, platform, release } from 'node:os';
import { join } from 'node:path';
import { createRequire } from 'node:module';

const require = createRequire(import.meta.url);
const timeout = 15_000;
const rootSelector = '#storybook-root [data-weavem-sheet], #storybook-root[data-weavem-sheet]';
const contextSettings = {
  deviceScaleFactor: 1,
  colorScheme: 'dark',
  reducedMotion: 'reduce',
  locale: 'en-US',
  timezoneId: 'UTC',
  isMobile: false,
  hasTouch: false,
  serviceWorkers: 'block',
};
const screenshotSettings = { type: 'png', fullPage: true, animations: 'disabled', caret: 'hide', scale: 'css' };

export const captureSettings = {
  viewportHeight: 900,
  context: contextSettings,
  screenshot: screenshotSettings,
  storyRoot: rootSelector,
};

export async function browserMetadata(browser) {
  const cdp = await browser.newBrowserCDPSession();
  try {
    return {
      browser: 'Chromium headless shell',
      version: browser.version(),
      cdp: await cdp.send('Browser.getVersion'),
      playwright: require('playwright/package.json').version,
      node: process.version,
      platform: platform(),
      arch: arch(),
      kernel: release(),
    };
  } finally {
    await cdp.detach();
  }
}

function inspectLayout(selector) {
  const root = document.querySelector(selector);
  const page = document.documentElement;
  const viewport = { width: innerWidth, height: innerHeight, deviceScaleFactor: devicePixelRatio };
  const pageWidth = Math.max(page.scrollWidth, document.body.scrollWidth);
  const pageHeight = Math.max(page.scrollHeight, document.body.scrollHeight);
  const issues = [];
  const epsilon = 1;
  const pageRect = root.getBoundingClientRect();
  const story = { x: pageRect.x, y: pageRect.y, width: pageRect.width, height: pageRect.height };

  if (pageWidth > page.clientWidth + epsilon) {
    issues.push(`Page horizontal overflow: ${pageWidth}px of content in ${page.clientWidth}px`);
  }
  if (story.x < -epsilon || pageRect.right > page.clientWidth + epsilon || story.y < -epsilon ||
      pageRect.bottom > pageHeight + epsilon) {
    issues.push('The story root extends beyond the capturable page');
  }
  if (pageHeight > viewport.height + epsilon && [page, document.body].some((el) => {
    return ['hidden', 'clip'].includes(getComputedStyle(el).overflowY);
  })) issues.push('Page vertical overflow is hidden');

  const cssLabel = (el) => `${el.localName}${el.id ? `#${el.id}` : ''}${
    el.classList.length ? `.${[...el.classList].slice(0, 3).join('.')}` : ''}`;
  const ancestors = [];
  for (let el = root.parentElement; el && el !== document.body; el = el.parentElement) ancestors.push(el);
  for (const el of [...ancestors, root, ...root.querySelectorAll('*')]) {
    if (!(el instanceof HTMLElement) || !el.clientWidth || !el.clientHeight) continue;
    const allowed = el.closest('[data-sheet-allow-overflow]');
    if (el !== root && (el.matches('input, textarea, select') ||
        (allowed && allowed !== root && root.contains(allowed)))) continue;
    const style = getComputedStyle(el);
    if (style.visibility !== 'visible' || style.clip !== 'auto' || style.clipPath !== 'none') continue;
    if (el.scrollWidth > el.clientWidth + epsilon && (el === root || style.overflowX !== 'visible')) {
      issues.push(`Content horizontal overflow in ${cssLabel(el)}: ${el.scrollWidth}px / ${el.clientWidth}px`);
    }
    if (el.scrollHeight > el.clientHeight + epsilon && (el === root || style.overflowY !== 'visible')) {
      issues.push(`Content vertical overflow in ${cssLabel(el)}: ${el.scrollHeight}px / ${el.clientHeight}px`);
    }
  }

  for (const font of document.fonts) {
    if (font.status === 'error') issues.push(`Font failed to load: ${font.family} ${font.weight} ${font.style}`);
  }
  for (const img of root.querySelectorAll('img[src], img[srcset]')) {
    if (img.currentSrc && !img.naturalWidth) issues.push(`Image failed to decode: ${img.currentSrc}`);
  }
  if (document.querySelector('#storybook-preview-iframe, .sb-show-errordisplay')) {
    issues.push('Storybook manager or story error UI is visible');
  }
  return { viewport, page: { width: pageWidth, height: pageHeight }, story, issues };
}

export async function captureSheet(browser, url, sheet, width, output) {
  const viewport = { width, height: captureSettings.viewportHeight };
  const context = await browser.newContext({ ...contextSettings, viewport, screen: viewport });
  const capture = { ...sheet, width, route: `${url.pathname}${url.search}`, issues: [] };
  const issues = new Set();
  const location = (value) => value.replaceAll(url.origin, '');
  try {
    await context.route('**/*', async (route) => {
      const requestURL = new URL(route.request().url());
      if (requestURL.origin === url.origin || ['data:', 'blob:'].includes(requestURL.protocol)) {
        await route.continue();
      } else {
        issues.add(`Blocked off-origin request: ${requestURL.href}`);
        await route.abort();
      }
    });
    await context.routeWebSocket(/.*/, async (ws) => {
      issues.add(`Unexpected WebSocket: ${ws.url()}`);
      await ws.close();
    });
    const page = await context.newPage();
    page.setDefaultTimeout(timeout);
    page.on('pageerror', (error) => issues.add(`Page error: ${location(error.message)}`));
    page.on('console', (message) => {
      if (message.type() === 'error') issues.add(`Console error: ${location(message.text())}`);
    });
    page.on('requestfailed', (request) => {
      issues.add(`Request failed: ${location(request.url())} (${request.failure()?.errorText})`);
    });
    page.on('response', (response) => {
      if (response.status() >= 400) issues.add(`HTTP ${response.status()}: ${location(response.url())}`);
    });

    await page.goto(url.href, { waitUntil: 'load' });
    const root = page.locator(rootSelector);
    await root.waitFor({ state: 'visible' });
    await root.evaluate((el) => {
      for (const img of el.querySelectorAll('img[loading="lazy"]')) img.loading = 'eager';
    });
    const assetsReady = await page.waitForFunction((selector) => {
      const root = document.querySelector(selector);
      return root && document.fonts.status === 'loaded' &&
        [...root.querySelectorAll('img[src], img[srcset]')].every((img) => img.complete);
    }, rootSelector);
    await assetsReady.dispose();
    await root.evaluate(async (el) => {
      await Promise.allSettled([...el.querySelectorAll('img[src], img[srcset]')].map((img) => img.decode()));
    });
    await page.waitForLoadState('networkidle');
    const stable = await page.waitForFunction(async (selector) => {
      const bounds = () => document.querySelector(selector)?.getBoundingClientRect().toJSON();
      const before = JSON.stringify(bounds());
      await new Promise((ready) => requestAnimationFrame(() => requestAnimationFrame(ready)));
      return before === JSON.stringify(bounds()) && document.fonts.status === 'loaded';
    }, rootSelector);
    await stable.dispose();

    const { issues: layoutIssues, ...layout } = await page.evaluate(inspectLayout, rootSelector);
    for (const issue of layoutIssues) issues.add(location(issue));
    capture.layout = layout;
    const image = `${sheet.slug}-${width}.png`;
    const png = await page.screenshot(screenshotSettings);
    capture.image = image;
    capture.pixels = { width: png.readUInt32BE(16), height: png.readUInt32BE(20) };
    if (capture.pixels.width !== width || capture.pixels.height < layout.page.height ||
        layout.viewport.width !== width || layout.viewport.height !== viewport.height ||
        layout.viewport.deviceScaleFactor !== contextSettings.deviceScaleFactor) {
      issues.add('Browser or PNG dimensions differ from the requested full-page capture');
    }
    await writeFile(join(output, image), png);
  } catch (error) {
    issues.add(location(error.message));
  } finally {
    await context.close();
  }
  capture.issues = [...issues];
  return capture;
}
