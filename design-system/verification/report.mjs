import { createHash } from 'node:crypto';
import { readFile, writeFile } from 'node:fs/promises';
import { join } from 'node:path';
import { isDeepStrictEqual } from 'node:util';
import { PNG } from 'pngjs';

const sha256 = (bytes) => createHash('sha256').update(bytes).digest('hex');

export async function loadBaseline(path, run) {
  const bytes = await readFile(join(path, 'manifest.json'));
  const manifest = JSON.parse(bytes);
  if (manifest.schema !== 1 || manifest.kind !== run.kind ||
      !isDeepStrictEqual(manifest.environment, run.environment) ||
      !isDeepStrictEqual(manifest.settings, run.settings)) {
    throw new Error('Baseline source type or capture environment differs from this run');
  }
  if (manifest.issues.length || manifest.captures.some((capture) => capture.issues.length)) {
    throw new Error('Baseline contains failures; supply a passing, reviewed run');
  }
  return { path, manifest, sha256: sha256(bytes) };
}

export async function compareSheet(baseline, capture, output) {
  const previous = baseline.manifest.captures.find((entry) => entry.title === capture.title &&
    entry.width === capture.width && entry.image === capture.image);
  if (!previous) {
    capture.issues.push('Baseline is missing this sheet and viewport');
    return;
  }
  const before = await readFile(join(baseline.path, previous.image));
  if (sha256(before) !== previous.imageSha256) {
    capture.issues.push('Baseline PNG checksum does not match its manifest');
    return;
  }
  const old = PNG.sync.read(before);
  const current = PNG.sync.read(await readFile(join(output, capture.image)));
  const width = Math.max(old.width, current.width);
  const height = Math.max(old.height, current.height);
  const sizeChanged = old.width !== current.width || old.height !== current.height;
  const diff = new PNG({ width, height });
  let changedPixels = 0;
  for (let y = 0; y < height; y++) {
    for (let x = 0; x < width; x++) {
      const oldPresent = x < old.width && y < old.height;
      const currentPresent = x < current.width && y < current.height;
      const source = (y * current.width + x) * 4;
      const previousSource = (y * old.width + x) * 4;
      const target = (y * width + x) * 4;
      const changed = oldPresent !== currentPresent || (currentPresent &&
        old.data.readUInt32BE(previousSource) !== current.data.readUInt32BE(source));
      if (changed) {
        changedPixels++;
        diff.data.writeUInt32BE(currentPresent ? 0xf64da2ff : 0x43c5e1ff, target);
      } else {
        const shade = currentPresent ? 20 + Math.round(current.data[source + 1] * 0.32) : 20;
        diff.data.fill(shade, target, target + 3);
        diff.data[target + 3] = 255;
      }
    }
  }
  capture.comparison = { changedPixels, comparedPixels: width * height, sizeChanged };
  if (changedPixels || sizeChanged) {
    const stem = capture.image.slice(0, -4);
    capture.comparison.before = `${stem}-before.png`;
    capture.comparison.diff = `${stem}-diff.png`;
    await writeFile(join(output, capture.comparison.before), before);
    await writeFile(join(output, capture.comparison.diff), PNG.sync.write(diff));
    capture.issues.push(`${changedPixels.toLocaleString('en-US')} changed pixels${sizeChanged ? ' with image size change' : ''}`);
  }
}

const escape = (text) => String(text).replace(/[&<>"']/g, (c) => ({
  '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;',
}[c]));

function renderIndex(run) {
  const { captures, build, environment, settings } = run;
  const groups = Map.groupBy(captures, ({ title }) => title);
  const failed = captures.filter(({ issues }) => issues.length).length;
  const baseline = run.baseline ? `Reference build ${run.baseline.buildSha256.slice(0, 12)}` : 'Visual baseline pending review';
  const links = [...groups].map(([title]) => `<a href="#${title.toLowerCase()}">${title}</a>`).join('');
  const sections = [...groups].map(([title, sheets]) => `<section id="${title.toLowerCase()}">
    <h2>${title}</h2><p class="story">${escape(sheets[0].id)}</p><div class="sheets">
    ${sheets.map((sheet) => {
      const diff = sheet.comparison?.diff;
      const issues = sheet.issues.map((issue) => `<li>${escape(issue)}</li>`).join('');
      return `<article><div class="card-head"><h3>${sheet.width} × ${settings.viewportHeight}</h3>
        <span class="${issues ? 'failed' : 'passed'}">${issues ? 'Review needed' : 'Checks passed'}</span></div>
        ${sheet.image ? `<a class="preview" href="${sheet.image}"><img loading="lazy" src="${sheet.image}"
          width="${sheet.pixels.width}" height="${sheet.pixels.height}" alt="${title} at ${sheet.width} pixels"></a>
          <div class="actions"><a href="${sheet.image}">Open full PNG ↗</a><span>${sheet.pixels.width} × ${sheet.pixels.height} PNG</span></div>`
          : '<p class="missing">Capture unavailable</p>'}
        ${diff ? `<div class="actions diff"><a href="${sheet.comparison.before}">Previous PNG</a><a href="${diff}">Pixel diff</a></div>` : ''}
        ${issues ? `<ul class="issues">${issues}</ul>` : ''}</article>`;
    }).join('')}</div></section>`).join('');
  return `<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Weavem · Phase 1 visual sheets</title>
<style>
  :root{color-scheme:dark;--bg:#181b19;--surface:#222623;--line:#3a423c;--text:#edf0ea;--muted:#b7c0b7;--sage:#aec78d;--error:#ffb6ac}
  *{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px/1.55 system-ui,sans-serif}
  main{max-width:1550px;margin:auto;padding:clamp(20px,4vw,60px)} header{border-top:3px solid #90a96e;padding:30px 0 24px}
  h1,h2,h3,p{margin:0}h1{font-size:clamp(30px,5vw,56px);letter-spacing:-.045em;line-height:1.04}h2{font-size:26px;letter-spacing:-.025em}h3{font-size:16px}
  .eyebrow{color:var(--sage);font-size:13px;font-weight:650;margin-bottom:12px}.summary{color:var(--muted);margin:14px 0 8px}
  a{color:var(--sage);text-underline-offset:3px}a:focus-visible{outline:2px solid var(--sage);outline-offset:4px}
  nav{display:flex;flex-wrap:wrap;gap:8px;padding:4px 0 16px}nav a{border:1px solid var(--line);border-radius:4px;padding:5px 12px;text-decoration:none}
  nav a:hover,article a:hover{color:var(--text)}.meta{display:flex;flex-wrap:wrap;gap:4px 18px;font-size:13px;color:var(--muted);overflow-wrap:anywhere}
  section{padding:24px 0 30px;border-top:1px solid var(--line)}.story{color:var(--muted);font:12px/1.6 ui-monospace,monospace;margin:2px 0 12px;overflow-wrap:anywhere}
  .sheets{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,260px),1fr));gap:12px;align-items:start}
  article{min-width:0;background:var(--surface);border:1px solid var(--line);border-radius:6px;overflow:hidden}
  .card-head,.actions{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap;padding:10px 12px}
  .actions,.passed,.failed{font-size:12px}.actions{color:var(--muted)}.passed{color:var(--sage)}.failed,.issues{color:var(--error)}
  .preview{display:block;max-height:300px;overflow:hidden;border-block:1px solid var(--line)}.preview:focus-visible{outline-offset:-3px}
  img{display:block;width:100%;height:auto}.diff{justify-content:flex-start;border-top:1px solid var(--line)}
  .issues{padding:0 12px 0 30px;margin:10px 0;font-size:13px;overflow-wrap:anywhere}.missing{padding:12px;color:var(--muted)}
  footer{border-top:1px solid var(--line);padding-top:16px;color:var(--muted);font-size:13px}
</style>
<main><header><p class="eyebrow">Weavem · Phase 1${run.kind === 'fixture' ? ' · Tooling fixture' : ''}</p>
<h1>Desktop visual sheets</h1>
<p class="summary">${captures.length} captures · ${failed} with findings · ${escape(baseline)}${run.issues.length ? ' · Build integrity failed' : ''}</p>
<div class="meta"><span>Chromium ${escape(environment.version)} · DPR ${settings.context.deviceScaleFactor}</span>
<span>Static build ${build.sha256.slice(0, 12)}</span>${run.galleryCommit ? `<span>Gallery commit <code>${escape(run.galleryCommit)}</code></span>` : ''}
<a href="manifest.json">Manifest</a><a href="SHA256SUMS">Checksums</a></div></header>
${run.issues.length ? `<ul class="issues">${run.issues.map((issue) => `<li>${escape(issue)}</li>`).join('')}</ul>` : ''}
<nav aria-label="Reference sheets">${links}</nav>${sections}
<footer>Open a PNG to inspect the whole sheet at native resolution.${run.baseline ? ' In pixel diffs, magenta marks changed or added pixels and cyan marks removed pixels.' : ''}</footer>
</main></html>\n`;
}

export async function writeReport(output, manifest) {
  const files = ['index.html', 'manifest.json'];
  for (const capture of manifest.captures) {
    if (!capture.image) continue;
    capture.imageSha256 = sha256(await readFile(join(output, capture.image)));
    files.push(capture.image);
    if (capture.comparison?.diff) files.push(capture.comparison.before, capture.comparison.diff);
  }
  await writeFile(join(output, 'index.html'), renderIndex(manifest));
  await writeFile(join(output, 'manifest.json'), `${JSON.stringify(manifest, null, 2)}\n`);
  return files;
}
