# Weavem Phase 1 visual sheets

Capture the five Storybook reference sheets for desktop review. Each run produces 15 full-page PNGs and a portable `index.html` that links to their native-resolution images, findings, manifest, and checksums. Capture runs locally against an immutable static Storybook build.

## Gallery contract

The runner reads Storybook `index.json` and requires exactly one story named `Sheet` under each title.

- `Reference/Foundations`
- `Reference/Controls`
- `Reference/Workflow`
- `Reference/Density`
- `Reference/Feedback`

The canonical index IDs select `/iframe.html?id=<id>&viewMode=story`. Each story supplies a single `[data-weavem-sheet]` root inside `#storybook-root` in natural vertical flow. If a deliberately scrollable or cropped subcomponent is part of the design, mark its smallest container `data-sheet-allow-overflow` in the gallery so the runner can still check its surroundings.

## Install and capture

Use Node 24 and a private artifact directory outside the source checkouts. The following commands run from the Weavem checkout that contains `design-system/verification/`. Set `gallery_build` and `gallery_commit` from the Builder's exact static build and source revision. To build an approved gallery revision yourself, run `npm ci` and `npm run build-storybook -- --output-dir <private-build-directory>` from `design-system` in a separate clean gallery checkout.

```bash
umask 077
sheets_parent=/home/thtkha/projects/.artifacts/weavem-phase1-sheets
mkdir -p "$sheets_parent"
sheets_run=$(mktemp -d "$sheets_parent/sheets-review.XXXXXXXX")
export npm_config_cache="$sheets_run/npm-cache"
export PLAYWRIGHT_BROWSERS_PATH="$sheets_run/browsers"
npm --prefix design-system/verification ci
npm --prefix design-system/verification exec -- playwright install chromium --only-shell

npm --prefix design-system/verification run capture -- \
  --build "$gallery_build" --gallery-commit "$gallery_commit" \
  --out "$sheets_run/gallery"
(cd "$sheets_run/gallery" && sha256sum -c SHA256SUMS)
```

`--out` creates a fresh directory within an existing parent. The build is served read-only on a random `127.0.0.1` port for the duration of the command. Captures use pinned Playwright Chromium headless shell, viewports of 1280 × 900, 1440 × 900 and 1920 × 900 CSS pixels, DPR 1, dark color scheme, reduced motion, English (US), and UTC. Each story uses a fresh browser context with service workers blocked. The runner waits for the sheet, images including lazy images, fonts, and network and layout readiness before capturing. The PNG height can extend below the viewport. The manifest records the requested settings, exact browser, per-image dimensions, measured layout, Storybook IDs, declared gallery commit, and SHA-256 hashes of all static build files. The commit comes from the build handoff. The build digest identifies the bytes captured and independently detects changes to them.

To capture through an existing read-only loopback server, add `--url "http://127.0.0.1:$gallery_port"` and keep `--build` set to the absolute static directory served there. The runner compares all served files against the local build inventory before and after capture.

## Review and compare

Open the generated `index.html` directly, keeping the images and checksums in the same folder. Open the full PNGs to review charcoal surface separation, restrained sage primary and selection states, distinct semantic colors, type at native resolution, and the density of the technical workbench examples. Open the manifest for precise dimensions and capture failures. Nonzero exit status indicates findings or a runner error. On individual capture findings the report still contains the usable images.

Approve a passing run after review. Pass its output directory as `--baseline` on a subsequent capture with a new `--out`. Use the same host fonts and browser environment. The comparison checks exact decoded RGBA pixels and dimensions. Differences fail the run and link a copy of the previous PNG, the new PNG, and a diff overlay. Magenta marks changed or added pixels and cyan marks removed pixels. First captures have no approved reference and require review. Keep the approved baseline immutable and verify its `SHA256SUMS` before comparison.

Layout checks cover page-wide horizontal overflow, clipped pages or sheet bounds, and spilling or clipped sheet content. Gallery markup controls which intentional scroll containers are exempt. Loading checks record browser errors, failed requests, HTTP errors, off-origin loads, and failed images and fonts. The screenshots cover the five initial story states. Interactive states, browser differences, and the accessibility of the component gallery require separate review.

## Tooling fixture

From the same checkout and with the local browser installed, run the focused integration test with an existing private artifact directory.

```bash
WEAVEM_SHEETS_TEST_DIR="$sheets_run" npm --prefix design-system/verification test
```

The fixture exercises story ID discovery, below-fold assets, desktop dimensions, PNG repeatability, missing assets and fonts, overflow, and exact-pixel diffs. The report is explicitly labeled as a tooling fixture. The editor base for this verification lane is `68179af20c1ac901eea61b13b4f55c8411b58770`. Gallery integration and approval of the first visual baseline are separate handoff steps.

The verification branch ran the fixture with Node 24.24.0, Playwright 1.64.1, and Chromium Headless Shell 156.0.8078.4 on Linux x86-64. All 15 clean captures repeated pixel-identically, and the failure fixture produced the expected overflow, loading, script error, and visual diff findings. The local fixture bundle is under `/home/thtkha/projects/.artifacts/weavem-phase1-sheets/sheets-1456bb5b53ae-KBxkpNOk/fixture-npfjG8`.
