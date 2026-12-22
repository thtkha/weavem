import assert from 'node:assert/strict';
import { execFile } from 'node:child_process';
import { createHash } from 'node:crypto';
import { cp, mkdir, mkdtemp, readFile, writeFile } from 'node:fs/promises';
import { createServer } from 'node:http';
import { join } from 'node:path';
import { test } from 'node:test';
import { fileURLToPath } from 'node:url';
import { promisify } from 'node:util';
import { PNG } from 'pngjs';

const run = promisify(execFile);
const titles = ['Foundations', 'Controls', 'Workflow', 'Density', 'Feedback'];
const entry = (title, i) => ({ id: `fixture-story-${i}`, title: `Reference/${title}`, type: 'story', name: 'Sheet' });
const entries = Object.fromEntries(titles.map((title, i) => [`entry-${i}`, entry(title, i)]));
const captureScript = fileURLToPath(new URL('./capture.mjs', import.meta.url));
const readManifest = async (dir) => JSON.parse(await readFile(join(dir, 'manifest.json'), 'utf8'));

test('capture, compare and diagnose five iframe stories at desktop widths', { timeout: 100_000 }, async (t) => {
  const parent = process.env.WEAVEM_SHEETS_TEST_DIR;
  assert.ok(parent, 'Set WEAVEM_SHEETS_TEST_DIR to an existing private artifact directory');
  const evidence = await mkdtemp(join(parent, 'fixture-'));
  t.diagnostic(`Tooling fixture evidence: ${evidence}`);
  const build = join(evidence, 'static');
  const first = join(evidence, 'initial');
  const repeated = join(evidence, 'repeated');
  const broken = join(evidence, 'findings');
  await mkdir(build);
  const index = {
    v: 5,
    entries: { ...entries, docs: { ...entry('Foundations', 'docs'), type: 'docs' } },
  };
  await writeFile(join(build, 'index.json'), JSON.stringify(index));
  await writeFile(join(build, 'iframe.html'), `<!doctype html><meta charset="utf-8">
    <style>body{margin:0;background:#202421;color:white;font:16px sans-serif}
    main{padding:24px} h1{margin:0} .space{height:930px} img{display:block;width:40px;height:40px}
    </style><div id="storybook-root"></div><script src="/fixture.js"></script>`);
  await writeFile(join(build, 'pixel.svg'), '<svg xmlns="http://www.w3.org/2000/svg" width="40" height="40"><rect width="40" height="40" fill="#90a96e"/></svg>');
  const script = `const params = new URLSearchParams(location.search);
    if (params.get('viewMode') !== 'story') throw new Error('Expected story mode');
    const id = params.get('id');
    document.querySelector('#storybook-root').innerHTML = '<main data-weavem-sheet><h1>Tooling fixture ' + id
      + '</h1><div class="space"></div><img loading="lazy" src="/pixel.svg" alt="Sage square"></main>';`;
  await writeFile(join(build, 'fixture.js'), script);
  const capture = (input, out, ...extra) => run(process.execPath, [captureScript,
    '--build', input, '--out', out, '--fixture', ...extra], { timeout: 35_000 });

  await capture(build, first);
  const initial = await readManifest(first);
  assert.equal(initial.kind, 'fixture');
  assert.equal(initial.galleryCommit, null);
  assert.equal(initial.captures.length, 15);
  assert.deepEqual(initial.captures.filter(({ width }) => width === 1280).map(({ id }) => id),
    titles.map((_, i) => `fixture-story-${i}`));
  for (const sheet of initial.captures) {
    assert.deepEqual(sheet.issues, []);
    assert.equal(sheet.pixels.width, sheet.width);
    assert.ok(sheet.pixels.height > 1000);
    assert.equal(sheet.layout.viewport.height, 900);
    const png = PNG.sync.read(await readFile(join(first, sheet.image)));
    assert.equal(png.data.readUInt32BE((1000 * png.width + 30) * 4), 0x90a96eff, 'Lazy asset below the viewport appears in the PNG');
  }
  assert.match(await readFile(join(first, 'index.html'), 'utf8'), /Phase 1 · Tooling fixture/);
  for (const line of (await readFile(join(first, 'SHA256SUMS'), 'utf8')).trim().split('\n')) {
    const [sha, file] = line.split('  ');
    assert.equal(createHash('sha256').update(await readFile(join(first, file))).digest('hex'), sha);
  }

  let serveWrongBytes = true;
  const types = { 'fixture.js': 'text/javascript', 'iframe.html': 'text/html', 'index.json': 'application/json', 'pixel.svg': 'image/svg+xml' };
  const server = createServer(async (req, res) => {
    const filename = new URL(req.url, 'http://127.0.0.1').pathname.slice(1);
    if (!Object.hasOwn(types, filename)) return res.writeHead(404).end();
    const bytes = serveWrongBytes && filename === 'index.json' ? '{}' : await readFile(join(build, filename));
    res.writeHead(200, { 'Content-Type': types[filename] }).end(bytes);
  });
  await new Promise((ready) => server.listen(0, '127.0.0.1', ready));
  t.after(() => new Promise((done) => server.close(done)));
  const origin = `http://127.0.0.1:${server.address().port}`;
  await assert.rejects(capture(build, repeated, '--url', origin), (error) => {
    assert.match(error.stderr, /Served build does not match local file: index.json/);
    return true;
  });
  serveWrongBytes = false;
  await capture(build, repeated, '--url', origin, '--baseline', first);
  const unchanged = await readManifest(repeated);
  assert.equal(unchanged.build.servedFrom, origin);
  assert.equal(unchanged.build.sha256, initial.build.sha256);
  assert.ok(unchanged.captures.every(({ comparison }) => comparison.changedPixels === 0));
  assert.deepEqual(unchanged.captures.map(({ imageSha256 }) => imageSha256),
    initial.captures.map(({ imageSha256 }) => imageSha256));

  const changedBuild = join(evidence, 'changed-static');
  await cp(build, changedBuild, { recursive: true });
  await writeFile(join(changedBuild, 'fixture.js'), `${script}
    const root = document.querySelector('[data-weavem-sheet]');
    if (id === 'fixture-story-0') root.insertAdjacentHTML('beforeend', '<div style="width:2200px">Too wide</div>');
    if (id === 'fixture-story-1') root.insertAdjacentHTML('beforeend', '<aside style="height:12px;overflow:hidden">Line one<br>Line two</aside>');
    if (id === 'fixture-story-2') {
      const style = document.createElement('style');
      style.textContent = '@font-face{font-family:Missing;src:url(/missing.woff2)} h1{font-family:Missing,sans-serif}';
      document.head.append(style);
      root.querySelector('img').src = '/missing.svg';
      setTimeout(() => { throw new Error('fixture page error'); }, 50);
    }
    if (id === 'fixture-story-3') root.querySelector('h1').style.color = '#90a96e';`);
  await assert.rejects(capture(changedBuild, broken, '--baseline', first), { code: 1 });
  const findings = await readManifest(broken);
  assert.notEqual(findings.build.sha256, initial.build.sha256);
  for (const width of [1280, 1440, 1920]) {
    const sheets = findings.captures.filter((sheet) => sheet.width === width);
    assert.match(sheets[0].issues.join('\n'), /Page horizontal overflow/);
    assert.match(sheets[1].issues.join('\n'), /Content vertical overflow/);
    assert.ok(sheets[1].comparison.sizeChanged);
    assert.match(sheets[2].issues.join('\n'), /HTTP 404: \/missing\.svg/);
    assert.match(sheets[2].issues.join('\n'), /(?:Font failed to load: Missing|HTTP 404: \/missing\.woff2)/);
    assert.match(sheets[2].issues.join('\n'), /Page error: fixture page error/);
    assert.ok(sheets[3].comparison.changedPixels > 0);
    assert.deepEqual(sheets[4].issues, []);
  }
  const { comparison } = findings.captures.find(({ title }) => title === 'Density');
  assert.ok((await readFile(join(broken, comparison.before))).length);
  assert.ok((await readFile(join(broken, comparison.diff))).length);

  const ambiguousBuild = join(evidence, 'ambiguous-static');
  await cp(build, ambiguousBuild, { recursive: true });
  index.entries.duplicate = entry('Foundations', 'duplicate');
  await writeFile(join(ambiguousBuild, 'index.json'), JSON.stringify(index));
  await assert.rejects(capture(ambiguousBuild, join(evidence, 'ambiguous')), (error) => {
    assert.equal(error.code, 1);
    assert.match(error.stderr, /Reference\/Foundations → Sheet, found 2/);
    return true;
  });
});
