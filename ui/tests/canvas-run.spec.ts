import { expect, test, type Page } from '@playwright/test';
import { readFile } from 'node:fs/promises';
import { STORAGE_KEY } from '../src/model';

const positions = [
  { id: 'sample', label: 'Sample sales', position: { x: 12, y: 251 } },
  { id: 'online', label: 'Forecast online', position: { x: 285, y: 140 } },
  { id: 'retail', label: 'Forecast retail', position: { x: 285, y: 362 } },
  { id: 'combine', label: 'Combine totals', position: { x: 558, y: 251 } },
];

async function reachableNodesAndPorts(page: Page) {
  return page.getByTestId('task-node').evaluateAll((nodes) => nodes.map((node) => {
    const reachable = (element: Element) => {
      const box = element.getBoundingClientRect();
      const target = document.elementFromPoint(box.x + box.width / 2, box.y + box.height / 2);
      return box.width > 0 && box.height > 0 && target !== null && element.contains(target);
    };
    return {
      id: node.getAttribute('data-node-id'),
      node: reachable(node),
      ports: Array.from(node.querySelectorAll('.react-flow__handle'), reachable),
    };
  }));
}

for (const width of [1280, 1440, 1920]) {
  for (const kind of ['generated', 'selected'] as const) {
    test(`completed result leaves the ${kind} canvas reachable at ${width}px`, async ({ page }) => {
      await page.setViewportSize({ width, height: 900 });
      const metadata = JSON.parse(await readFile(new URL('./metadata.json', import.meta.url), 'utf8'));
      const taskKey = `local:${metadata.tasks[0].path}`;
      const name = `sales_${kind}`;
      const graph = {
        kind: 'weavem.graph', schema: 1, name,
        nodes: positions.map(({ id }) => ({ id, taskKey, parameters: {} })),
        edges: [
          { id: 'a', source: 'sample', target: 'online', argument: 'sales' },
          { id: 'b', source: 'sample', target: 'retail', argument: 'sales' },
          { id: 'c', source: 'online', target: 'combine', argument: 'online' },
          { id: 'd', source: 'retail', target: 'combine', argument: 'retail' },
        ],
      };
      const response = {
        name, revision: 'saved-r1', editable: true, graph,
        layout: {
          schema: 1,
          viewport: { x: 25.809523809523853, y: 50.27777777777777, zoom: 1.0158730158730158 },
          nodes: positions,
        },
      };
      const posts: string[] = [];
      let finish = false;
      const run = () => ({
        runId: 'run-test', status: finish ? 'completed' : 'running', revision: 'saved-r1', flowName: name,
        nodes: finish ? Object.fromEntries(positions.map(({ id }) => [id, { status: 'completed' }])) : {},
        logs: finish ? 'Finished all four tasks' : '',
        ...(finish ? { resultValue: { kind: 'json', preview: '', truncated: false, value: { combine_totals: { online: 12, retail: 9, total: 21 } } } } : {}),
      });
      await page.route('**/api/**', (route) => {
        const request = route.request();
        const path = new URL(request.url()).pathname;
        if (request.method() === 'POST') posts.push(path);
        if (path === '/api/session') return route.fulfill({ json: {
          token: 'test', project: metadata.project.root, metadata, bindings: { [taskKey]: 'normalize' },
          flows: [{ name, revision: 'saved-r1', editable: true }],
        } });
        if (path === `/api/flows/${name}`) return route.fulfill({ json: response });
        if (path === `/api/flows/${name}/last-run`) return route.fulfill({ json: finish ? {
          runId: 'run-test', snapshot: { flowName: name, revision: 'saved-r1' }, state: run(),
        } : { inspection: null } });
        if (path === '/api/runs' || path === '/api/runs/run-test') return route.fulfill({ json: run() });
        return route.fulfill({ status: 404, json: { error: 'Unexpected request' } });
      });
      await page.goto('/');
      await page.getByLabel('Open project flow').selectOption(name);
      await page.getByRole('button', { name: 'Replace draft' }).click();
      await expect(page.getByTestId('task-node')).toHaveCount(4);
      if (kind === 'selected') await page.getByRole('button', { name: /^Forecast online,/ }).click();
      const savedDraft = () => page.evaluate((key) => JSON.parse(localStorage.getItem(key) ?? 'null')?.viewport, STORAGE_KEY);
      await expect.poll(savedDraft).toBeTruthy();
      const originalViewport = await savedDraft();
      await page.getByRole('button', { name: 'Run saved', exact: true }).click();
      await expect(page.getByRole('button', { name: 'Cancel run', exact: true })).toBeVisible();
      finish = true;
      await expect(page.getByRole('heading', { name: 'Run completed' })).toBeVisible();

      const expected = positions.map(({ id }) => ({ id, node: true, ports: [true, true] }));
      await expect.poll(() => reachableNodesAndPorts(page)).toEqual(expected);
      const map = page.getByRole('button', { name: 'Show minimap', exact: true });
      await map.click();
      await expect(page.getByRole('img', { name: 'Mini Map' })).toBeVisible();
      await expect.poll(() => reachableNodesAndPorts(page)).toEqual(expected);

      await page.getByRole('button', { name: /^Forecast retail,/ }).click();
      await expect(page.getByRole('complementary', { name: 'Node inspector' }).getByRole('heading', { name: 'Forecast retail' })).toBeVisible();
      const combine = page.getByRole('button', { name: /^Combine totals,/ });
      await combine.press('Enter');
      await expect(combine).toHaveAttribute('aria-pressed', 'true');
      await page.getByRole('button', { name: 'Hide run log', exact: true }).first().click();
      await page.getByRole('button', { name: 'Show run log', exact: true }).click();
      await expect.poll(() => reachableNodesAndPorts(page)).toEqual(expected);
      await expect(page.getByText('In sync', { exact: true })).toBeVisible();
      expect(await savedDraft()).toEqual(originalViewport);
      if (width === 1440) {
        const transform = () => page.locator('.react-flow__viewport').evaluate((viewport) => (viewport as HTMLElement).style.transform);
        const fitted = await transform();
        await page.getByRole('button', { name: /Zoom Out/i }).click();
        await expect.poll(transform).not.toEqual(fitted);
        const manual = await transform();
        await page.getByRole('button', { name: 'Hide minimap', exact: true }).click();
        await page.getByRole('button', { name: 'Show minimap', exact: true }).click();
        await expect.poll(transform).toEqual(manual);
        await expect(page.getByText('In sync', { exact: true })).toBeVisible();
      }
      expect(posts).toEqual(['/api/runs']);
    });
  }
}
