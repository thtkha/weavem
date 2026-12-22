#!/usr/bin/env node
// Real-browser/native-runtime smoke. No wheel build, publication, or mock API.
import { spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { cp, mkdir, mkdtemp, readdir, readFile, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';

const root = fileURLToPath(new URL('../', import.meta.url));
const require = createRequire(new URL('../ui/package.json', import.meta.url));
const { chromium, expect } = require('@playwright/test');
const output = path.resolve(process.env.WEAVEM_EDITOR_EVIDENCE || path.join(root, '.artifacts/node-editor/live'));
await mkdir(output, { recursive: true });
const serverLog = createWriteStream(path.join(output, 'server.log'));
let server;
let browser;
let page;
let serverOutput = '';
let url;
const project = await mkdtemp(path.join(output, 'project-'));
await cp(path.join(root, 'examples/editor-local'), project, { recursive: true,
  filter: (source) => path.basename(source) !== '.artifacts' });
const python = process.env.WEAVEM_EDITOR_PYTHON || 'python';
const installed = process.env.WEAVEM_EDITOR_INSTALLED === '1';
const environment = { ...process.env, ...(installed ? {} : { PYTHONPATH: path.join(root, 'src') }),
  WEAVEM_ARTIFACTS_DIR: path.join(output, 'runtime') };
if (installed) delete environment.PYTHONPATH;
const dialogs = [];
const pageErrors = [];
const expected = { summarize: 'Document: 2 words, 12 characters' };

async function flowFiles() {
  const directory = path.join(project, 'flows');
  const files = {};
  for (const name of await readdir(directory)) {
    if (/\.(py|toml|layout\.json)$/.test(name)) files[name] = await readFile(path.join(directory, name), 'utf8');
  }
  return files;
}

async function stop() {
  if (browser) await browser.close();
  if (server && server.exitCode === null) {
    server.kill('SIGINT');
    for (let attempt = 0; attempt < 50 && server.exitCode === null; attempt++) await delay(100);
    if (server.exitCode === null) server.kill('SIGKILL');
  }
  serverLog.end();
}

try {
  if (!url) {
    server = spawn(python, [
      ...(installed ? ['-I'] : []), '-m', 'weavem', 'editor', '--project', project, '--port', '0',
    ], {
      cwd: installed ? output : root,
      env: environment,
      stdio: ['ignore', 'pipe', 'pipe'],
    });
    server.on('error', (error) => { serverOutput += String(error); });
    for (const stream of [server.stdout, server.stderr]) stream.on('data', (chunk) => {
      serverOutput += chunk.toString(); serverLog.write(chunk);
    });
    for (let attempt = 0; attempt < 100; attempt++) {
      url = serverOutput.match(/Weavem editor: (http:\/\/127\.0\.0\.1:\d+)/)?.[1];
      if (url) break;
      if (server.exitCode !== null) throw new Error(`Editor failed to start: ${serverOutput}`);
      await delay(100);
    }
    if (!url) throw new Error(`No editor URL after 10 seconds: ${serverOutput}`);
  }
  browser = await chromium.launch({ headless: true });
  page = await browser.newPage({ viewport: { width: 1800, height: 1100 } });
  const posts = [];
  page.on('request', (request) => {
    if (request.method() === 'POST') posts.push(new URL(request.url()).pathname);
  });
  const clickForPost = async (button, endpoint) => {
    const [response] = await Promise.all([
      page.waitForResponse((response) => response.url() === url + endpoint && response.request().method() === 'POST'),
      button.click(),
    ]);
    expect(response.ok()).toBe(true);
    return response;
  };
  page.on('pageerror', (error) => pageErrors.push(error.message));
  page.on('dialog', (dialog) => { dialogs.push(dialog.message()); void dialog.dismiss(); });
  await page.goto(url);
  const picker = page.getByLabel('Open project flow', { exact: true });
  const flowName = page.getByLabel('Flow name', { exact: true });
  const replace = page.getByRole('button', { name: 'Replace draft', exact: true });
  const storedDraft = () => page.evaluate(() => JSON.parse(localStorage.getItem('weavem.node-editor.draft.v1')));
  const original = await flowFiles();
  await expect(picker).toBeEnabled();
  await picker.selectOption('document_summary');
  await replace.click();
  await expect(page.getByTestId('task-node')).toHaveCount(3);
  await expect(flowName).toHaveValue('document_summary');
  await expect.poll(storedDraft).toMatchObject({ name: 'document_summary' });
  const openedDraft = await storedDraft();
  // Save a visually authored copy into normal flows/, not the checked-in example.
  await page.getByRole('button', { name: 'Save as', exact: true }).click();
  await page.getByLabel('New flow name', { exact: true }).fill('visual_summary');
  await page.getByRole('dialog').getByRole('button', { name: 'Save as', exact: true }).click();
  const review = page.getByRole('dialog', { name: 'Review project changes', exact: true });
  await expect(review).toBeVisible();
  await expect(review.locator('summary')).toHaveText([
    'flows/visual_summary.py', 'flows/visual_summary.toml', 'flows/visual_summary.layout.json',
  ]);
  await expect(flowName).toHaveValue('document_summary');
  expect(await storedDraft()).toEqual(openedDraft);
  expect(await flowFiles()).toEqual(original);
  const copyPath = '/api/flows/visual_summary';
  expect(posts).toEqual([copyPath]);
  const applied = await clickForPost(review.getByRole('button', { name: 'Confirm save', exact: true }), copyPath);
  const saved = await applied.json();
  expect(saved).toMatchObject({ name: 'visual_summary', revision: expect.stringMatching(/\S/), editable: true });
  await expect(flowName).toHaveValue('visual_summary');
  await expect.poll(storedDraft).toEqual({ ...openedDraft, name: 'visual_summary' });
  const savedFiles = await flowFiles();
  expect(savedFiles).toMatchObject(original);
  const savedSource = savedFiles['visual_summary.py'];
  expect(savedSource).toBe(saved.source);
  expect(savedFiles['visual_summary.toml']).toBe(saved.metadata);
  expect(JSON.parse(savedFiles['visual_summary.layout.json'])).toEqual(saved.layout);
  expect(savedSource).toContain('from weavem import flow, task');
  expect(savedSource).not.toContain('editor_worker');
  await page.getByRole('button', { name: 'Fit View', exact: true }).click();
  // This fixture starts at the origin. Wait for Fit's browser autosave before Run.
  await expect.poll(async () => (await storedDraft()).viewport).not.toEqual(saved.layout.viewport);
  const fittedDraft = await storedDraft();
  const node = (task) => page.getByTestId('task-node').filter({ hasText: task });
  await expect(node('text.normalize').getByText('cython', { exact: true })).toBeVisible();
  const started = await clickForPost(page.getByRole('button', { name: 'Run saved', exact: true }), '/api/runs');
  expect(started.status()).toBe(202);
  expect(started.request().postDataJSON()).toEqual({ flowName: saved.name, revision: saved.revision, params: {} });
  const { runId } = await started.json();
  const checkRun = async (region) => {
    await expect(region.getByRole('region', { name: 'Flow result' }).getByText(expected.summarize, { exact: true })).toBeVisible();
    await region.getByText('Run details', { exact: true }).click();
    await expect(region.getByText(saved.revision, { exact: true })).toBeVisible();
    await expect(region.getByText(runId, { exact: true })).toBeVisible();
  };
  const log = page.getByRole('region', { name: 'Run log', exact: true });
  await expect(log.getByRole('heading', { name: 'Run completed', exact: true })).toBeVisible({ timeout: 180_000 });
  await checkRun(log);
  for (const task of ['text.normalize', 'text.count_words', 'text.summarize']) {
    await expect(node(task).getByText('completed', { exact: true })).toBeVisible();
  }
  await node('text.summarize').click();
  await expect(page.getByRole('region', { name: 'Run result' })).toContainText(expected.summarize);
  const preview = page.locator('.run-result pre, .run-result code').first();
  await preview.scrollIntoViewIfNeeded();
  expect(await preview.evaluate((element) => {
    // The center of a wrapped inline result can fall in the gap between lines.
    const boxes = Array.from(element.getClientRects()).filter(({ width, height }) => width > 0 && height > 0);
    return boxes.length > 0 && boxes.every(({ x, y, width, height }) => {
      const hit = document.elementFromPoint(x + width / 2, y + height / 2);
      return element.contains(hit);
    });
  })).toBe(true);
  const session = await (await page.request.get(`${url}/api/session`)).json();
  const response = await page.request.get(`${url}/api/runs/${runId}`, { headers: { 'X-Weavem-Token': session.token } });
  expect(response.ok()).toBe(true);
  const state = await response.json();
  expect(state).toMatchObject({ runId, flowName: saved.name, revision: saved.revision, status: 'completed' });
  expect(state.resultValue.value).toEqual(expected);
  expect(Object.values(state.nodes).map((entry) => entry.status)).toEqual(['completed', 'completed', 'completed']);
  expect(state.logs).not.toMatch(/Error emitting event|Service 'EventsWorker' failed|Traceback \(most recent call last\)/);
  const inspectionResponse = await page.request.get(`${url}/api/flows/visual_summary/last-run`, { headers: { 'X-Weavem-Token': session.token } });
  expect(inspectionResponse.ok()).toBe(true);
  const inspection = await inspectionResponse.json();
  expect(inspection.runId).toBe(runId);
  expect(inspection.snapshot).toMatchObject({ flowName: saved.name, revision: saved.revision, source: savedSource, metadata: saved.metadata });
  expect(inspection.snapshot.graph).toEqual(saved.graph);
  expect(inspection.snapshot.layout).toEqual(saved.layout);
  expect(inspection.state).toMatchObject({ runId, revision: saved.revision, status: 'completed' });
  expect(inspection.state.resultValue.value).toEqual(expected);
  expect(inspection.snapshot.graph.nodes).toHaveLength(3);
  await page.screenshot({ path: path.join(output, 'completed.png'), fullPage: true });
  await page.getByRole('button', { name: 'Last run', exact: true }).click();
  const lastRun = page.getByRole('region', { name: 'Last run', exact: true });
  await expect(lastRun).toBeVisible();
  await checkRun(lastRun);
  await page.screenshot({ path: path.join(output, 'last-run.png'), fullPage: true });
  await page.getByRole('button', { name: 'Close last run', exact: true }).click();
  expect(await storedDraft()).toEqual(fittedDraft);
  await expect(page.getByText('In sync', { exact: true })).toBeVisible();
  expect(await flowFiles()).toEqual(savedFiles);
  await page.reload();
  await expect(picker).toBeEnabled();
  await expect(flowName).toHaveValue('visual_summary');
  await picker.selectOption('visual_summary');
  await replace.click();
  await expect(page.getByTestId('task-node')).toHaveCount(3);
  await expect(flowName).toHaveValue('visual_summary');
  await expect(page.locator('#saved-revision code')).toHaveText(saved.revision);
  await expect.poll(storedDraft).toEqual({ ...openedDraft, name: saved.name });
  expect(posts).toEqual([copyPath, copyPath, '/api/runs']);
  expect(pageErrors).toEqual([]);
  expect(dialogs).toEqual([]);
  await writeFile(path.join(output, 'result.json'), `${JSON.stringify({ url, runId, state, pageErrors, posts }, null, 2)}\n`);
  // Prove a saved source flow is independent of both browser and bridge.
  await browser.close(); browser = undefined; page = undefined;
  await stop();
  expect(server.exitCode).toBe(0);
  const runPython = (args) => new Promise((resolve, reject) => {
    const child = spawn(python, installed ? ['-I', ...args] : args, {
      cwd: installed ? output : root, env: environment, stdio: ['ignore', 'pipe', 'pipe'],
    });
    let stdout = ''; let stderr = '';
    child.stdout.on('data', (chunk) => { stdout += chunk; });
    child.stderr.on('data', (chunk) => { stderr += chunk; });
    child.on('error', reject);
    const timeout = setTimeout(() => { child.kill('SIGKILL'); reject(new Error('Headless flow timed out')); }, 180_000);
    child.on('close', (code) => { clearTimeout(timeout); code === 0 ? resolve(stdout) : reject(new Error(stderr || stdout)); });
  });
  const cli = await runPython(['-m', 'weavem', '--project', project, 'flow', 'run', 'visual_summary']);
  const cliResult = JSON.parse(cli.trim().split('\n').at(-1));
  expect(cliResult).toEqual(expected);
  const pythonResult = await runPython(['-c', 'import json,sys; from weavem.flows import load_local_flow; print(json.dumps(load_local_flow("visual_summary", project=sys.argv[1])()))', project]);
  const directResult = JSON.parse(pythonResult.trim().split('\n').at(-1));
  expect(directResult).toEqual(expected);
  expect(await flowFiles()).toEqual(savedFiles);
  await writeFile(path.join(output, 'headless.json'), JSON.stringify({
    project, runId, revision: saved.revision, bridgeExitCode: server.exitCode, result: state.resultValue.value, cliResult, directResult,
  }, null, 2));
  console.log(`PASS: saved native flow ${runId}; GUI, CLI, and Python agree. Evidence: ${output}`);
} catch (error) {
  if (page) await page.screenshot({ path: path.join(output, 'failed.png'), fullPage: true }).catch(() => {});
  throw error;
} finally {
  await stop();
}
