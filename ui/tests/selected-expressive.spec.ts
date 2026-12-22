import { expect, test } from './fixtures';

test('workbench uses the Phase 1 palette on rendered surfaces', async ({ page }) => {
  await page.goto('/');
  await page.locator('[data-node-id="demo-normalize"]').click();
  const colors = await page.evaluate(() => {
    const color = (selector: string, property: 'backgroundColor' | 'color' | 'borderTopColor') => getComputedStyle(document.querySelector(selector)!)[property];
    return {
      canvas: color('.canvas-area', 'backgroundColor'),
      panel: color('.inspector', 'backgroundColor'),
      task: color('.task-node', 'backgroundColor'),
      run: color('.run-actions button', 'backgroundColor'),
      runInk: color('.run-actions button', 'color'),
      metadata: color('.field-help', 'color'),
      inputBorder: color('.toolbar-flow-name input', 'borderTopColor'),
    };
  });
  expect(colors).toEqual({ canvas: 'rgb(21, 24, 22)', panel: 'rgb(28, 32, 29)', task: 'rgb(36, 41, 37)', run: 'rgb(144, 169, 110)', runInk: 'rgb(25, 33, 18)', metadata: 'rgb(174, 185, 175)', inputBorder: 'rgb(127, 139, 128)' });

});

test('toolbar control baselines and right-aligned execution remain usable at supported widths', async ({ page }) => {
  for (const width of [1100, 1280, 1440, 1920, 2512]) {
    await page.setViewportSize({ width, height: 1100 });
    await page.goto('/');
    const geometry = await page.evaluate(() => {
      const rect = (selector: string) => document.querySelector(selector)!.getBoundingClientRect();
      const name = rect('.toolbar-flow-name input');
      const runInput = rect('.run-parameters input');
      const run = rect('.run-actions button');
      const pickerStyle = getComputedStyle(document.querySelector('.flow-picker select')!);
      const controls = [...document.querySelectorAll('.toolbar-group-flow > .button, .flow-picker select')].map(element => element.getBoundingClientRect());
      return { flowBaselineOffsets: controls.filter(control => control.top < name.bottom && control.bottom > name.top).map(control => Math.abs(control.bottom - name.bottom)), runInputGap: run.left - runInput.right, runBaselineOffset: Math.abs(run.bottom - runInput.bottom), runRightGutter: innerWidth - run.right, pickerWeight: pickerStyle.fontWeight, runInputSize: getComputedStyle(document.querySelector('.run-parameters input')!).fontSize, overflow: document.documentElement.scrollWidth - innerWidth };
    });
    expect(geometry.flowBaselineOffsets, `flow control baselines at ${width}px`).toEqual(geometry.flowBaselineOffsets.map(() => 0));
    expect(geometry.pickerWeight).toBe('650');
    expect(geometry.runInputSize).toBe('12px');
    expect(geometry.runInputGap, `run parameters remain grouped at ${width}px`).toBeLessThanOrEqual(24);
    expect(geometry.runInputGap).toBeGreaterThanOrEqual(6);
    expect(geometry.runBaselineOffset, `run control baseline at ${width}px`).toBeLessThanOrEqual(1);
    expect(geometry.runRightGutter, `Run right gutter at ${width}px`).toBe(12);
    expect(geometry.overflow).toBeLessThanOrEqual(0);
  }
});

test('selected wire field-path input uses the same themed control recipe as its selector', async ({ page }) => {
  await page.goto('/');
  await page.locator('.react-flow__edge').first().click({ force: true });
  await page.locator('summary', { hasText: 'Advanced field path' }).click();
  const input = page.getByLabel('Upstream field path', { exact: true });
  const select = page.getByLabel('Upstream field', { exact: true });
  await expect(input).toBeVisible();
  const styles = await Promise.all([input, select].map(control => control.evaluate(element => {
    const style = getComputedStyle(element);
    return { height: element.getBoundingClientRect().height, background: style.backgroundColor, color: style.color, border: style.borderTopColor, radius: style.borderTopLeftRadius, fontSize: style.fontSize };
  })));
  expect(styles[0]).toEqual(styles[1]);
  expect(styles[0].height).toBeGreaterThanOrEqual(32);
});
