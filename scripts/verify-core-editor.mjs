#!/usr/bin/env node
// Real pointer wiring -> saved Python -> installed GUI/API/CLI/Python parity.
// Maintainer verifier only. The installed consumer never starts Node or Vite.
import { spawn } from 'node:child_process';
import { createWriteStream } from 'node:fs';
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises';
import { createRequire } from 'node:module';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { setTimeout as delay } from 'node:timers/promises';

const root = fileURLToPath(new URL('../', import.meta.url));
const require = createRequire(new URL('../ui/package.json', import.meta.url));
const { chromium, expect } = require('@playwright/test');
const python = process.env.WEAVEM_EDITOR_PYTHON;
if (!python || process.env.WEAVEM_EDITOR_INSTALLED !== '1') {
  throw new Error('Set WEAVEM_EDITOR_PYTHON to an installed candidate and WEAVEM_EDITOR_INSTALLED=1.');
}
const output = path.resolve(process.env.WEAVEM_EDITOR_EVIDENCE || path.join(root, '.artifacts/node-editor/core-editor'));
await mkdir(output, { recursive: true });
const project = await mkdtemp(path.join(output, 'project-'));
const callsFile = path.join(output, 'calls.jsonl');
const inherited = Object.fromEntries(Object.entries(process.env).filter(([key]) =>
  !key.startsWith('PREFECT_') && !['PYTHONPATH', 'PYTHONHOME', 'WEAVEM_STORE'].includes(key)));
const environment = { ...inherited, WEAVEM_ARTIFACTS_DIR: path.join(output, 'runtime'),
  WEAVEM_ACCEPTANCE_CALLS: callsFile, PREFECT_HOME: path.join(output, 'prefect'),
  PREFECT_SERVER_ANALYTICS_ENABLED: 'false', PREFECT_LOGGING_LEVEL: 'WARNING',
  PYTHONDONTWRITEBYTECODE: '1', PIP_NO_INDEX: '1', TMPDIR: path.join(output, 'tmp') };
await mkdir(environment.TMPDIR, { recursive: true });
const serverLog = createWriteStream(path.join(output, 'server.log'));
let server, browser, page, url;
let serverOutput = '';
const pageErrors = [];
const dialogs = [];

function runPython(label, args) {
  return new Promise((resolve, reject) => {
    const child = spawn(python, ['-I', ...args], { cwd: output, env: environment, stdio: ['ignore', 'pipe', 'pipe'] });
    let stdout = '', stderr = '';
    child.stdout.on('data', chunk => { stdout += chunk; });
    child.stderr.on('data', chunk => { stderr += chunk; });
    child.on('error', reject);
    const timeout = setTimeout(() => { child.kill('SIGKILL'); reject(new Error(`${label} exceeded 180 seconds`)); }, 180_000);
    child.on('close', async code => {
      clearTimeout(timeout);
      await writeFile(path.join(output, `${label}.log`), `${stdout}\n${stderr}`);
      if (code === 0) resolve(stdout);
      else reject(new Error(`${label} failed (${code}): ${stderr || stdout}`));
    });
  });
}

async function stop() {
  if (browser) { await browser.close(); browser = undefined; page = undefined; }
  if (server && server.exitCode === null) {
    server.kill('SIGINT');
    for (let attempt = 0; attempt < 100 && server.exitCode === null; attempt++) await delay(100);
    if (server.exitCode === null) server.kill('SIGKILL');
  }
}

const recorder = `import json, os\nfrom pathlib import Path\ndef record(task, arguments):\n    with Path(os.environ['WEAVEM_ACCEPTANCE_CALLS']).open('a') as output:\n        output.write(json.dumps({'task': task, 'arguments': arguments}, sort_keys=True) + '\\n')\n`;
const sources = {
  root: `${recorder}\ndef run(seed: int = 7) -> int:\n    record('A', {'seed': seed})\n    return seed\n`,
  branch_b: `${recorder}\ndef run(value: int, factor: int = 2) -> int:\n    record('B', {'value': value, 'factor': factor})\n    return value * factor\n`,
  branch_c: `${recorder}\ndef run(value: int, offset: int = 4) -> int:\n    record('C', {'value': value, 'offset': offset})\n    return value + offset\n`,
  join: `${recorder}\ndef run(left: int, right: int) -> dict[str, int]:\n    record('D', {'left': left, 'right': right})\n    return {'total': left + right}\n`,
};

async function authorTask(directory, alias, backend = 'python') {
  await mkdir(directory, { recursive: true });
  await writeFile(path.join(directory, 'task.toml'), `[task]\nschema=1\ntask_id="acceptance.${alias}"\nversion="1.0.0"\nbackend="${backend}"\ninputs=["legacy prose is not a parameter"]\noutput="descriptive only"\n`);
  await writeFile(path.join(directory, 'implementation.py'), sources[alias]);
}

async function readCalls() {
  return (await readFile(callsFile, 'utf8')).trim().split('\n').filter(Boolean).map(line => JSON.parse(line));
}

async function connect(from, to, argument, sourceLabel, edgeCount) {
  await expect(from).toBeInViewport();
  await expect(to).toBeInViewport();
  await to.locator('.target').hover();
  await from.locator('.source').hover();
  const start = await from.locator('.source').boundingBox();
  const end = await to.locator('.target').boundingBox();
  if (!start || !end) throw new Error('Cannot locate source/target handles');
  await page.mouse.move(start.x + start.width / 2, start.y + start.height / 2);
  await page.mouse.down();
  await page.mouse.move(end.x + end.width / 2, end.y + end.height / 2, { steps: 24 });
  await page.mouse.up();
  await expect(page.locator('.react-flow__edge')).toHaveCount(edgeCount);
  await to.locator('.node-title').click();
  const section = page.locator('details.inspector-section').filter({ has: page.locator('summary', { hasText: 'Connections' }) });
  if (await section.getAttribute('open') === null) await section.locator('summary').click();
  const field = page.getByLabel(`Connection target argument to ${sourceLabel}`, { exact: true });
  const list = await field.getAttribute('list');
  const choices = await page.locator(`datalist[id="${list}"] option`).evaluateAll(options => options.map(option => option.value));
  expect(choices).toContain(argument);
  expect(choices).not.toContain('legacy');
  await field.fill(argument);
  await field.press('Tab');
  await expect(field).toHaveValue(argument);
}

try {
  const producer = path.join(output, 'native-author');
  await authorTask(producer, 'branch_b', 'cython');
  await mkdir(path.join(producer, 'tests'));
  await writeFile(path.join(producer, 'tests/test_behavior.py'), 'import unittest\nfrom implementation import run\nclass Behavior(unittest.TestCase):\n    def test_default_factor(self): self.assertEqual(10, run(5))\n');
  for (const alias of ['root', 'branch_c', 'join']) await authorTask(path.join(project, 'tasks', alias), alias);
  const released = JSON.parse((await runPython('publish-native', ['-c', `import json,sys\nfrom weavem.build import build,publish\nfrom weavem.bindings import manifest_digest\nfrom weavem.contracts import Manifest\ncandidate=build(sys.argv[1],work_dir=sys.argv[3],project=sys.argv[2])\nref=publish(candidate,store=sys.argv[2]+'/task-store')\nmanifest=Manifest.from_json_bytes(ref.manifest_path.read_bytes())\nassert manifest.schema==2 and manifest.backend=='cython' and manifest.interface['complete']\nprint(json.dumps({'digest':manifest_digest(ref.manifest_path),'interface':manifest.to_mapping()['interface']}))`, producer, project, path.join(output, 'native-build')])).trim().split('\n').at(-1));
  // The consumer has no authored implementation or source binding for this task.
  await rm(producer, { recursive: true });
  await writeFile(path.join(output, 'native-interface.json'), JSON.stringify(released.interface, null, 2));
  await writeFile(path.join(project, 'weavem.toml'), `[weavem]\nflow_paths=["pipelines"]\n[tasks.root]\npath="tasks/root"\n[tasks.branch_b]\nrelease="acceptance.branch_b==1.0.0"\nsource="task-store"\nmanifest_sha256="${released.digest}"\n[tasks.branch_c]\npath="tasks/branch_c"\n[tasks.join]\npath="tasks/join"\n`);
  await mkdir(path.join(project, 'pipelines'));
  await writeFile(callsFile, '');
  server = spawn(python, ['-I', '-m', 'weavem', 'editor', '--project', project, '--port', '0'], { cwd: output, env: environment, stdio: ['ignore', 'pipe', 'pipe'] });
  server.on('error', error => { serverOutput += String(error); });
  for (const stream of [server.stdout, server.stderr]) stream.on('data', chunk => { serverOutput += chunk; serverLog.write(chunk); });
  for (let attempt = 0; attempt < 100; attempt++) {
    url = serverOutput.match(/Weavem editor: (http:\/\/127\.0\.0\.1:\d+)/)?.[1];
    if (url) break;
    if (server.exitCode !== null) throw new Error(`Installed editor did not start: ${serverOutput}`);
    await delay(100);
  }
  if (!url) throw new Error('Installed editor startup timed out');
  browser = await chromium.launch({ headless: true });
  page = await browser.newPage({ viewport: { width: 2200, height: 1400 } });
  page.on('pageerror', error => pageErrors.push(error.message));
  page.on('dialog', dialog => { dialogs.push(dialog.message()); void dialog.dismiss(); });
  await page.goto(url);
  await expect(page.getByRole('button', { name: 'Add task acceptance.join', exact: true })).toBeEnabled();
  await page.getByLabel('Flow name', { exact: true }).fill('diamond');
  await expect(page.getByTestId('task-node')).toHaveCount(0);
  // Deliberately insert join first: canvas insertion and emitted source orders differ.
  const insertion = ['join', 'branch_c', 'branch_b', 'root'];
  for (const [index, alias] of insertion.entries()) {
    await page.getByRole('button', { name: `Add task acceptance.${alias}`, exact: true }).click();
    await expect(page.getByTestId('task-node')).toHaveCount(index + 1);
  }
  const article = alias => page.getByTestId('task-node').filter({ has: page.locator('.node-id', { hasText: `acceptance.${alias}` }) });
  const ids = Object.fromEntries(await Promise.all(insertion.map(async alias => [alias, await article(alias).getAttribute('data-node-id')])));
  // Library additions can extend beyond the initial viewport. Use the same
  // visible Fit View control a person would use, not synthetic graph positions.
  await page.getByRole('button', { name: 'Fit View', exact: true }).click();
  for (const alias of insertion) await expect(article(alias)).toBeInViewport();
  await article('branch_b').locator('.node-title').click();
  const parameters = page.getByRole('region', { name: 'Draft parameters', exact: true });
  await expect(parameters.getByRole('spinbutton', { name: /^value\b/ })).toBeVisible();
  await expect(parameters.getByRole('spinbutton', { name: /^factor\b/ })).toBeVisible();
  await expect(parameters.getByText('Default: 2', { exact: true })).toBeVisible();
  await parameters.getByRole('spinbutton', { name: /^factor\b/ }).fill('3');
  await page.getByRole('button', { name: 'Apply parameters', exact: true }).click();
  await connect(article('root'), article('branch_b'), 'value', 'acceptance.root', 1);
  await connect(article('root'), article('branch_c'), 'value', 'acceptance.root', 2);
  await connect(article('branch_b'), article('join'), 'left', 'acceptance.branch_b', 3);
  await connect(article('branch_c'), article('join'), 'right', 'acceptance.branch_c', 4);
  const saving = page.waitForResponse(response => response.url().endsWith('/api/flows/diamond') && response.request().method() === 'POST');
  await page.getByRole('button', { name: 'Save', exact: true }).click();
  const savedResponse = await saving;
  expect(savedResponse.ok()).toBe(true);
  const saved = await savedResponse.json();
  const source = await readFile(path.join(project, 'pipelines/diamond.py'), 'utf8');
  const emitted = [...source.matchAll(/# weavem-step: ("[^"\n]+")/g)].map(match => JSON.parse(match[1]));
  expect(emitted).toEqual([ids.root, ids.branch_c, ids.branch_b, ids.join]);
  expect(emitted).not.toEqual(insertion.map(alias => ids[alias]));
  expect(source).not.toContain('editor_worker');
  expect(source).not.toContain('.submit(');
  const expected = { [ids.join]: { total: 32 } };
  const expectedCalls = [
    { task: 'A', arguments: { seed: 7 } }, { task: 'C', arguments: { value: 7, offset: 4 } },
    { task: 'B', arguments: { value: 7, factor: 3 } }, { task: 'D', arguments: { left: 21, right: 11 } },
  ];
  await page.screenshot({ path: path.join(output, 'wired.png'), fullPage: true });
  const session = await (await page.request.get(`${url}/api/session`)).json();
  const headers = { 'X-Weavem-Token': session.token };
  const nativeKey = Object.keys(session.bindings).find(key => session.bindings[key] === 'branch_b');
  expect(session.interfaces[nativeKey].parameters.map(parameter => parameter.name)).toEqual(['value', 'factor']);
  await writeFile(callsFile, '');
  await page.getByRole('button', { name: 'Run flow', exact: true }).click();
  const log = page.getByRole('region', { name: 'Run log', exact: true });
  await expect(log.getByRole('heading', { name: 'completed', exact: true })).toBeVisible({ timeout: 180_000 });
  const guiRunId = (await log.locator(':scope > code').innerText()).split(' · ')[0];
  const guiState = await (await page.request.get(`${url}/api/runs/${guiRunId}`, { headers })).json();
  expect(guiState.resultValue.value).toEqual(expected);
  expect(await readCalls()).toEqual(expectedCalls);
  for (const alias of insertion) {
    expect(guiState.nodes[ids[alias]].status).toBe('completed');
    await expect(article(alias).getByText('completed', { exact: true })).toBeVisible();
  }
  expect(guiState.nodes[ids.root].value.value).toBe(7);
  expect(guiState.nodes[ids.branch_b].value.value).toBe(21);
  expect(guiState.nodes[ids.branch_c].value.value).toBe(11);
  expect(guiState.nodes[ids.join].value.value).toEqual({ total: 32 });
  const inspection = await (await page.request.get(`${url}/api/flows/diamond/last-run`, { headers })).json();
  expect(inspection.snapshot.source).toBe(source);
  await page.screenshot({ path: path.join(output, 'completed.png'), fullPage: true });
  await expect.poll(async () => (await (await page.request.get(`${url}/api/session`)).json()).activeRunId, { timeout: 30_000 }).toBe(null);
  await writeFile(callsFile, '');
  const apiResponse = await page.request.post(`${url}/api/runs`, { headers, data: { flowName: 'diamond', revision: saved.revision, params: {} } });
  expect(apiResponse.status()).toBe(202);
  const apiRun = await apiResponse.json();
  let apiState;
  await expect.poll(async () => {
    apiState = await (await page.request.get(`${url}/api/runs/${apiRun.runId}`, { headers })).json();
    return apiState.status;
  }, { timeout: 180_000, intervals: [100, 250, 500] }).toBe('completed');
  expect(apiState.resultValue.value).toEqual(expected);
  expect(await readCalls()).toEqual(expectedCalls);
  expect(pageErrors).toEqual([]);
  expect(dialogs).toEqual([]);
  await stop();
  // Neither the browser nor its Python bridge exists for these two executions.
  expect(server.exitCode).not.toBe(null);
  await writeFile(callsFile, '');
  const cli = await runPython('headless-cli', ['-m', 'weavem', '--project', project, 'flow', 'run', 'diamond']);
  expect(JSON.parse(cli.trim().split('\n').at(-1))).toEqual(expected);
  expect(await readCalls()).toEqual(expectedCalls);
  await writeFile(callsFile, '');
  const direct = await runPython('headless-python', ['-c', 'import json,sys; from weavem.flows import load_local_flow; print(json.dumps(load_local_flow("diamond", project=sys.argv[1])()))', project]);
  expect(JSON.parse(direct.trim().split('\n').at(-1))).toEqual(expected);
  expect(await readCalls()).toEqual(expectedCalls);
  await writeFile(path.join(output, 'result.json'), JSON.stringify({ status: 'passed', project, guiRunId, apiRunId: apiRun.runId,
    result: expected, calls: expectedCalls, insertedNodeIds: insertion.map(alias => ids[alias]), emittedNodeIds: emitted,
    guiNodes: guiState.nodes, publishedNativeSchema: 2, nativeAuthorRemoved: true, pageErrors,
    bridgeStoppedBeforeHeadless: true, consumerPython: python }, null, 2));
  console.log(`PASS: four real pointer wires, native schema-2 task, GUI/API/CLI/Python parity. Evidence: ${output}`);
} catch (error) {
  if (page) await page.screenshot({ path: path.join(output, 'failed.png'), fullPage: true }).catch(() => {});
  await writeFile(path.join(output, 'failure.txt'), String(error.stack || error));
  throw error;
} finally {
  await stop();
  serverLog.end();
}
