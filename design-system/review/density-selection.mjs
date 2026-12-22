const button = (scope, name) => scope.getByRole('button', { name, exact: true });

async function keyboardFocus(target) {
  return target.evaluate(node => {
    const style = getComputedStyle(node);
    const focused = document.activeElement === node && node.matches(':focus-visible');
    const outlined = !['none', 'hidden'].includes(style.outlineStyle) && parseFloat(style.outlineWidth) > 0;
    const rect = node.getBoundingClientRect();
    const hit = document.elementFromPoint(rect.x + rect.width / 2, rect.y + rect.height / 2);
    return { focused, outlined, visible: node.contains(hit), width: style.outlineWidth,
      offset: style.outlineOffset, color: style.outlineColor };
  });
}

async function documentBoxes(targets) {
  return Object.fromEntries(await Promise.all(Object.entries(targets).map(async ([name, target]) =>
    [name, await target.evaluate(node => {
      const { x, y, width, height } = node.getBoundingClientRect();
      return { x: x + scrollX, y: y + scrollY, width, height };
    })])));
}

async function screenshotState(page, capture, decode, name, targets) {
  await page.evaluate(() => window.scrollTo(0, 0));
  const boxes = Object.fromEntries(await Promise.all(Object.entries(targets).map(async ([name, target]) =>
    [name, await target.boundingBox()])));
  const image = decode(await capture(name));
  for (const [name, box] of Object.entries(boxes)) {
    if (!box || box.x < 0 || box.y < 0 || box.x + box.width > image.width || box.y + box.height > image.height) {
      throw new Error(`Evidence target outside screenshot: ${name} ${JSON.stringify(box)}`);
    }
  }
  return { image, boxes };
}

function paintDifference(before, after, name, exclude) {
  const a = before.boxes[name];
  const b = after.boxes[name];
  const left = Math.ceil(Math.max(a.x, b.x));
  const top = Math.ceil(Math.max(a.y, b.y));
  const right = Math.floor(Math.min(a.x + a.width, b.x + b.width));
  const bottom = Math.floor(Math.min(a.y + a.height, b.y + b.height));
  const omitted = exclude ? [before.boxes[exclude], after.boxes[exclude]] : [];
  let compared = 0;
  let changed = 0;
  for (let y = top; y < bottom; y++) {
    for (let x = left; x < right; x++) {
      if (omitted.some(box => x >= box.x && x < box.x + box.width && y >= box.y && y < box.y + box.height)) continue;
      const i = (y * before.image.width + x) * 4;
      const j = (y * after.image.width + x) * 4;
      const delta = Math.abs(before.image.data[i] - after.image.data[j]) +
        Math.abs(before.image.data[i + 1] - after.image.data[j + 1]) +
        Math.abs(before.image.data[i + 2] - after.image.data[j + 2]);
      compared++;
      if (delta >= 30) changed++;
    }
  }
  return { compared, changed, before: a, after: b };
}

function expectPaint(check, expectation, before, after, name, exclude) {
  const paint = paintDifference(before, after, name, exclude);
  check(expectation, paint.changed >= 8, paint);
}

async function expectPalette(page, forcedColors, colorScheme) {
  const actual = await page.evaluate(() => ({
    forcedColors: matchMedia('(forced-colors: active)').matches ? 'active' : 'none',
    colorScheme: matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light',
  }));
  if (actual.forcedColors !== forcedColors || actual.colorScheme !== colorScheme) {
    throw new Error(`Unexpected Chromium palette: ${JSON.stringify(actual)}`);
  }
}

async function density(page, check, capture, tabTo, decode) {
  const table = page.getByRole('table', { name: 'Synthetic channel forecasts' });
  const mode = page.getByRole('group', { name: 'Table density' });
  const inspector = page.getByRole('region', { name: 'Selected forecast' });
  const nav = page.getByRole('link', { name: 'Density', exact: true });
  const online = button(table, 'online');
  const retail = button(table, 'retail');
  const targets = {
    onlineRow: table.getByRole('row').filter({ has: button(page, 'online') }), online,
    retailRow: table.getByRole('row').filter({ has: button(page, 'retail') }), retail,
    compact: button(mode, 'Compact'), comfortable: button(mode, 'Comfortable'), table, inspector,
  };
  for (const target of Object.values(targets)) await target.waitFor({ state: 'visible' });

  async function selected(channel, densityMode) {
    const state = {
      online: await online.getAttribute('aria-pressed'),
      retail: await retail.getAttribute('aria-pressed'),
      compact: await targets.compact.getAttribute('aria-pressed'),
      comfortable: await targets.comfortable.getAttribute('aria-pressed'),
      field: await inspector.getByRole('heading', { level: 3 }).innerText(),
      value: await inspector.locator('dt').filter({ hasText: /^Value$/ }).locator('xpath=following-sibling::dd').innerText(),
    };
    check(`Selection and inspector show ${channel} in ${densityMode}`,
      state.online === String(channel === 'online') && state.retail === String(channel === 'retail') &&
      state.compact === String(densityMode === 'compact') && state.comfortable === String(densityMode === 'comfortable') &&
      state.field === `combine_totals.${channel}` && state.value === (channel === 'online' ? '14' : '9'), state);
  }

  async function activate(target, key, label) {
    await tabTo(page, target);
    const before = await keyboardFocus(target);
    await page.keyboard.press(key);
    const after = await keyboardFocus(target);
    check(`Separate keyboard focus on ${label} before and after activation`,
      before.focused && before.outlined && before.visible && after.focused && after.outlined && after.visible, { before, after });
    await capture(`focus-${label}`);
    return documentBoxes(targets);
  }

  async function away(label, focusedBoxes) {
    await tabTo(page, nav, 'Shift+Tab');
    const state = await keyboardFocus(nav);
    check(`Focus moved off the controls for ${label}`, state.focused && state.outlined && state.visible, state);
    if (focusedBoxes) {
      const unfocusedBoxes = await documentBoxes(targets);
      check(`Moving focus away does not reflow ${label}`,
        JSON.stringify(focusedBoxes) === JSON.stringify(unfocusedBoxes), { focusedBoxes, unfocusedBoxes });
    }
    const geometry = await table.evaluate(node => {
      const inspector = document.querySelector('.density-grid .panel:nth-child(2)');
      const a = node.getBoundingClientRect();
      const b = inspector.getBoundingClientRect();
      const values = [...node.querySelectorAll('tr')].map(row => {
        const cell = row.lastElementChild;
        const rect = cell.getBoundingClientRect();
        const hit = document.elementFromPoint(rect.right - 5, rect.y + rect.height / 2);
        return { value: cell.textContent.trim(), exposed: cell.contains(hit) };
      });
      return {
        width: innerWidth, scrollWidth: document.documentElement.scrollWidth,
        overlap: a.left < b.right && a.right > b.left && a.top < b.bottom && a.bottom > b.top,
        tableInsideViewport: a.left >= 0 && a.right <= innerWidth, values,
      };
    });
    check(`Table and inspector fit without clipping or overlap for ${label}`,
      geometry.tableInsideViewport && !geometry.overlap && geometry.scrollWidth <= geometry.width &&
      geometry.values.every(value => value.exposed), geometry);
    return screenshotState(page, capture, decode, label, targets);
  }

  await selected('online', 'compact');
  const initial = await away('online-selected');
  const retailFocused = await activate(retail, 'Space', 'retail');
  await selected('retail', 'compact');
  const switched = await away('retail-selected', retailFocused);
  await selected('retail', 'compact');
  const onlineFocused = await activate(online, 'Enter', 'online');
  const restored = await away('online-reselected', onlineFocused);
  await selected('online', 'compact');

  for (const channel of ['online', 'retail']) {
    const row = `${channel}Row`;
    expectPaint(check, `${channel} row selection paints outside its unfocused toggle`, initial, switched, row, channel);
    expectPaint(check, `${channel} toggle selection remains visible with focus elsewhere`, initial, switched, channel);
  }
  const stableBoxes = Object.keys(targets);
  check('Switching rows and moving focus preserves layout', stableBoxes.every(name =>
    [switched, restored].every(state => JSON.stringify(state.boxes[name]) === JSON.stringify(initial.boxes[name]))),
    { initial: initial.boxes, switched: switched.boxes, restored: restored.boxes });
  check('Re-selecting online restores its original visible row and toggle',
    ['onlineRow', 'online', 'retailRow', 'retail'].every(name => paintDifference(initial, restored, name).changed === 0),
    { row: paintDifference(initial, restored, 'onlineRow'), toggle: paintDifference(initial, restored, 'online') });

  const comfortableFocused = await activate(targets.comfortable, 'Space', 'comfortable');
  const comfortable = await away('comfortable-selected', comfortableFocused);
  await selected('online', 'comfortable');
  check('Comfortable increases row height while retaining the selected record',
    comfortable.boxes.onlineRow.height > restored.boxes.onlineRow.height,
    { compact: restored.boxes.onlineRow.height, comfortable: comfortable.boxes.onlineRow.height });
  for (const name of ['compact', 'comfortable']) {
    expectPaint(check, `${name} mode selection remains visible with focus elsewhere`, restored, comfortable, name);
  }
  const compactFocused = await activate(targets.compact, 'Enter', 'compact');
  const compact = await away('compact-reselected', compactFocused);
  await selected('online', 'compact');
  check('Returning to Compact restores table geometry', stableBoxes.every(name =>
    JSON.stringify(compact.boxes[name]) === JSON.stringify(initial.boxes[name])), { initial: initial.boxes, compact: compact.boxes });
}

async function controls(page, check, capture, tabTo) {
  const examples = page.getByRole('region', { name: 'Focus and selection' });
  const pressed = button(examples, 'Online');
  await tabTo(page, pressed);
  const focused = await keyboardFocus(pressed);
  await capture('pressed-focused');
  await tabTo(page, button(examples, 'Focus ring'), 'Shift+Tab');
  const state = await pressed.getAttribute('aria-pressed');
  const away = await keyboardFocus(pressed);
  const icon = pressed.locator('svg');
  const glyph = await icon.isVisible() && await icon.evaluate(node => {
    const style = getComputedStyle(node);
    const box = node.getBoundingClientRect();
    return { stroke: style.stroke, width: box.width, height: box.height,
      visible: style.visibility === 'visible' && Number(style.opacity) > 0 };
  });
  check('Controls pressed check stays visible separately from keyboard focus',
    focused.focused && focused.outlined && focused.visible && !away.focused && state === 'true' &&
    glyph && glyph.visible && glyph.stroke !== 'none' && glyph.width > 0 && glyph.height > 0,
    { focused, away, state, glyph });
  await capture('pressed-unfocused');
}

export function densitySelectionCases(decode, tabTo) {
  return [1440, 640].flatMap(width => [
    { palette: 'standard', forcedColors: 'none', colorScheme: 'dark' },
    { palette: 'forced-light', forcedColors: 'active', colorScheme: 'light' },
    { palette: 'forced-dark', forcedColors: 'active', colorScheme: 'dark' },
  ].flatMap(({ palette, forcedColors, colorScheme }) => [
    ['density', density], ['controls', controls],
  ].map(([sheet, exercise]) => ({
    id: `${sheet}-${palette}-${width}`,
    story: `reference-${sheet}--sheet`,
    context: { viewport: { width, height: 900 }, forcedColors, colorScheme },
    async test(page, check, capture) {
      await expectPalette(page, forcedColors, colorScheme);
      await exercise(page, check, capture, tabTo, decode);
    },
  }))));
}
