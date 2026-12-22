import { createHash } from 'node:crypto';
import { createServer } from 'node:http';
import { mkdir, readFile, readdir, realpath, writeFile } from 'node:fs/promises';
import { basename, dirname, extname, join, relative, resolve, sep } from 'node:path';
import { parseArgs } from 'node:util';
import { chromium } from 'playwright';
import { captureSheet, captureSettings, browserMetadata } from './browser.mjs';
import { compareSheet, loadBaseline, writeReport } from './report.mjs';

const titles = ['Foundations', 'Controls', 'Workflow', 'Density', 'Feedback'];
const widths = [1280, 1440, 1920];
const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');

function discoverSheets(index) {
  const entries = Object.values(index.entries ?? {});
  const sheets = titles.map((title) => {
    const matches = entries.filter((entry) => entry?.type === 'story' &&
      entry.title === `Reference/${title}` && entry.name === 'Sheet');
    if (matches.length !== 1 || typeof matches[0].id !== 'string' || !matches[0].id) {
      throw new Error(`Expected one story with an ID for Reference/${title} → Sheet, found ${matches.length}`);
    }
    return { title, slug: title.toLowerCase(), id: matches[0].id };
  });
  if (new Set(sheets.map(({ id }) => id)).size !== sheets.length) {
    throw new Error('Sheet IDs must be unique');
  }
  return sheets;
}

async function buildInventory(root) {
  const files = Object.create(null);
  const entries = await readdir(root, { withFileTypes: true, recursive: true });
  const paths = entries.map((entry) => {
    const file = relative(root, join(entry.parentPath, entry.name)).split(sep).join('/');
    if (entry.isDirectory()) return null;
    if (!entry.isFile()) throw new Error(`Build contains a non-regular file: ${file}`);
    return file;
  }).filter(Boolean).sort();
  for (const file of paths) files[file] = sha256(await readFile(join(root, file)));
  for (const required of ['index.json', 'iframe.html']) {
    if (!Object.hasOwn(files, required)) throw new Error(`Build is missing ${required}`);
  }
  return { sha256: sha256(JSON.stringify(files)), files };
}

const mimeTypes = {
  '.css': 'text/css', '.html': 'text/html; charset=utf-8', '.js': 'text/javascript',
  '.mjs': 'text/javascript', '.json': 'application/json', '.svg': 'image/svg+xml',
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg', '.gif': 'image/gif',
  '.webp': 'image/webp', '.avif': 'image/avif', '.ico': 'image/x-icon',
  '.woff': 'font/woff', '.woff2': 'font/woff2', '.ttf': 'font/ttf', '.otf': 'font/otf',
  '.wasm': 'application/wasm', '.mp4': 'video/mp4', '.webm': 'video/webm',
};

async function serveBuild(root, inventory) {
  const server = createServer(async (req, res) => {
    try {
      const path = decodeURIComponent(new URL(req.url, 'http://127.0.0.1').pathname).slice(1);
      if (!Object.hasOwn(inventory.files, path)) {
        res.writeHead(404).end();
        return;
      }
      const bytes = await readFile(join(root, path));
      if (sha256(bytes) !== inventory.files[path]) {
        res.writeHead(409).end('Build file changed during capture');
        return;
      }
      res.writeHead(200, {
        'Content-Type': mimeTypes[extname(path)] ?? 'application/octet-stream',
        'Cache-Control': 'no-store',
      }).end(bytes);
    } catch (error) {
      res.writeHead(500).end(error.code ?? 'Could not serve build file');
    }
  });
  await new Promise((ready, fail) => {
    server.once('error', fail);
    server.listen(0, '127.0.0.1', ready);
  });
  return server;
}

function loopbackOrigin(value) {
  if (!/^http:\/\/127\.0\.0\.1:[0-9]+\/?$/.test(value)) {
    throw new Error('--url must be an HTTP origin on 127.0.0.1 with an explicit port');
  }
  return new URL(value).origin;
}

async function verifyServedBuild(origin, build) {
  for (const [file, digest] of Object.entries(build.files)) {
    const path = file.split('/').map(encodeURIComponent).join('/');
    const response = await fetch(`${origin}/${path}`, {
      redirect: 'error', signal: AbortSignal.timeout(15_000),
    });
    if (!response.ok || sha256(Buffer.from(await response.arrayBuffer())) !== digest) {
      throw new Error(`Served build does not match local file: ${file} (HTTP ${response.status})`);
    }
  }
}

async function run(args) {
  const buildDir = await realpath(args.build);
  const outPath = resolve(args.out);
  const output = join(await realpath(dirname(outPath)), basename(outPath));
  const relativeOutput = relative(buildDir, output);
  if (!relativeOutput || (relativeOutput !== '..' && !relativeOutput.startsWith(`..${sep}`))) {
    throw new Error('Output must be outside the Storybook build');
  }

  const build = await buildInventory(buildDir);
  const indexBytes = await readFile(join(buildDir, 'index.json'));
  if (sha256(indexBytes) !== build.files['index.json']) throw new Error('Storybook index changed');
  const index = JSON.parse(indexBytes);
  const sheets = discoverSheets(index);
  const externalOrigin = args.url === undefined ? null : loopbackOrigin(args.url);
  const server = externalOrigin ? null : await serveBuild(buildDir, build);
  const origin = externalOrigin ?? `http://127.0.0.1:${server.address().port}`;
  try {
    if (externalOrigin) await verifyServedBuild(origin, build);
    const browser = await chromium.launch({ headless: true });
    try {
      const environment = await browserMetadata(browser);
      const settings = { ...captureSettings, widths };
      const kind = args.fixture ? 'fixture' : 'gallery';
      const baseline = args.baseline && await loadBaseline(args.baseline, { kind, settings, environment });
      await mkdir(output, { mode: 0o700 });
      const captures = [];
      for (const sheet of sheets) {
        for (const width of widths) {
          const url = new URL('/iframe.html', origin);
          url.search = new URLSearchParams({ id: sheet.id, viewMode: 'story' });
          const capture = await captureSheet(browser, url, sheet, width, output);
          if (baseline && capture.image) await compareSheet(baseline, capture, output);
          captures.push(capture);
          const status = capture.issues.length ? 'FAIL' : 'PASS';
          console.log(`${status} ${sheet.title} ${width} × ${settings.viewportHeight}`);
        }
      }
      const issues = [];
      try {
        if ((await buildInventory(buildDir)).sha256 !== build.sha256) {
          issues.push('Storybook build changed during capture');
        }
        if (externalOrigin) await verifyServedBuild(origin, build);
      } catch (error) {
        issues.push(`Could not verify the build after capture: ${error.message}`);
      }
      const manifest = {
        schema: 1,
        kind,
        galleryCommit: args['gallery-commit'] ?? null,
        build: { ...build, indexVersion: index.v ?? null, servedFrom: origin },
        environment,
        settings,
        baseline: baseline ? {
          manifestSha256: baseline.sha256,
          buildSha256: baseline.manifest.build.sha256,
          galleryCommit: baseline.manifest.galleryCommit,
        } : null,
        issues,
        captures,
      };
      const files = await writeReport(output, manifest);
      const sums = [];
      for (const file of files.sort()) sums.push(`${sha256(await readFile(join(output, file)))}  ${file}`);
      await writeFile(join(output, 'SHA256SUMS'), `${sums.join('\n')}\n`);
      console.log(`Report ${join(output, 'index.html')}`);
      if (issues.length || captures.some((capture) => capture.issues.length)) process.exitCode = 1;
    } finally {
      await browser.close();
    }
  } finally {
    if (server) await new Promise((done) => server.close(done));
  }
}

const usage = `Usage: node capture.mjs --build <static-storybook> --out <new-directory>
       (--gallery-commit <full-git-sha> | --fixture) [--baseline <previous-output>]
       [--url <http://127.0.0.1:port>]`;

try {
  const { values } = parseArgs({ options: {
    build: { type: 'string' }, out: { type: 'string' }, baseline: { type: 'string' }, url: { type: 'string' },
    'gallery-commit': { type: 'string' }, fixture: { type: 'boolean' }, help: { type: 'boolean' },
  } });
  if (values.help) {
    console.log(usage);
  } else {
    const commit = values['gallery-commit'];
    if (!values.build || !values.out || (values.fixture ? commit !== undefined : !/^[0-9a-f]{40}$/i.test(commit ?? ''))) {
      throw new Error(usage);
    }
    await run(values);
  }
} catch (error) {
  console.error(error.message);
  process.exitCode = 1;
}
