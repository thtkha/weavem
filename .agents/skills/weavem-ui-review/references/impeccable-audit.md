# Optional Impeccable audit

Use this route only when a Weavem reviewer explicitly requests the detector.
The ordinary [review workflow](../SKILL.md) works with local evidence.
[PRODUCT.md](../../../../PRODUCT.md) and [DESIGN.md](../../../../DESIGN.md)
own product and design decisions.

## Checked engine and prerequisites

The standalone Linux x86-64 engine is `0.1.55+engine`, release
`engine-v0.1.55`, at Git commit
`1a6aada734b710b06fb6affab411faaf114d8dd0`. Its binary SHA-256 is
`54f0abcb38e1c05e61af8374ecec9bb9e44138f7f7defa1b63d9ebec0669c295`.
The GitHub release digest, release checksum sidecar and locally computed
digest agreed. The engine is a separate release track from the old 4.8.0
skill or CLI. [Engine release and assets](https://github.com/pbakaus/impeccable/releases/tag/engine-v0.1.55)
[Apache 2.0](https://github.com/pbakaus/impeccable/blob/1a6aada734b710b06fb6affab411faaf114d8dd0/LICENSE)

Use Bash, `curl` and `sha256sum` for one-time acquisition on Linux x86-64.
The verified engine runs directly, with no npm or Node prerequisite. For
rendered scans, also supply Python 3 to serve the static files and an
approved local Chromium-based browser with its system libraries. The host
probe verified the engine, source mode and rendered mode in a read-only
network-isolated sandbox. Default browser discovery failed. The rendered
scan used Builder's private Chrome Headless Shell 161.0.8219.4 (Playwright
revision 1260), passed explicitly via `IMPECCABLE_BROWSER`.

## Project-scoped acquisition

Set `weavem_audit_dir` to an approved private evidence directory outside
skill discovery, such as a new subdirectory of the review checkout's ignored
`.artifacts/`. Run this block in Bash to acquire the engine and scope each
invocation to that directory. The explicit digest is required even if the
binary is already available locally.

```bash
(
  set -eu
  mkdir -m 700 -p "$weavem_audit_dir/engine-v0.1.55"
  cd "$weavem_audit_dir/engine-v0.1.55"
  if [ ! -f impeccable-linux-x64 ]; then
    curl -fsSL --max-time 60 \
      'https://github.com/pbakaus/impeccable/releases/download/engine-v0.1.55/impeccable-linux-x64' \
      -o impeccable-linux-x64
  fi
  printf '%s  %s\n' \
    '54f0abcb38e1c05e61af8374ecec9bb9e44138f7f7defa1b63d9ebec0669c295' \
    impeccable-linux-x64 | sha256sum --check -
  chmod 700 impeccable-linux-x64
)
```

Continue after checksum success. Set up a shell function for the verified
binary. The invocation leaves browser sandboxing available, disables Pro
engine dispatch and telemetry or update paths, and puts Impeccable account
state under the private evidence directory.
[Pro routing](https://github.com/pbakaus/impeccable/blob/1a6aada734b710b06fb6affab411faaf114d8dd0/crates/account/src/pro/mod.rs)
[State location](https://github.com/pbakaus/impeccable/blob/1a6aada734b710b06fb6affab411faaf114d8dd0/crates/account/src/config.rs)

```bash
weavem_detect() {
  env -u CI -u PUPPETEER_DANGEROUS_NO_SANDBOX \
    IMPECCABLE_HOME="$weavem_audit_dir/impeccable-state" IMPECCABLE_PRO=off \
    IMPECCABLE_OFFLINE=1 IMPECCABLE_NO_TELEMETRY=1 IMPECCABLE_NO_UPDATE_CHECK=1 \
    "$weavem_audit_dir/engine-v0.1.55/impeccable-linux-x64" "$@"
}
weavem_detect --version
```

## Audit the approved gallery inputs

Run from the approved Weavem checkout so the detector can read the local
design contract. Set `weavem_gallery_source` to the approved authored
gallery source directory, for example `design-system/src`. Set
`weavem_storybook_static` to the matching output directory from Builder.

```bash
weavem_detect detect --json --no-inline-ignores "$weavem_gallery_source" \
  > "$weavem_audit_dir/source.json" 2> "$weavem_audit_dir/source.stderr"
```

In a separate terminal, serve the approved static directory over loopback.
If port 8765 is occupied, choose a free port and use it in the scan URL.
Stop the server after review.

```bash
python3 -m http.server 8765 --bind 127.0.0.1 --directory "$weavem_storybook_static"
```

In the audit shell, set `weavem_browser` to the approved browser's absolute
executable path. Set `weavem_story_id` to an exact story ID from
`storybook-static/index.json` and `weavem_viewport` to the approved size
such as `1440x900`. Target each story's iframe so manager chrome stays out
of the measurement. Run repeated observations for approved scenes and
viewports, with unique output names.

```bash
IMPECCABLE_BROWSER="$weavem_browser" \
  weavem_detect detect --json --no-inline-ignores --viewport "$weavem_viewport" \
  "http://127.0.0.1:8765/iframe.html?id=${weavem_story_id}&viewMode=story" \
  > "$weavem_audit_dir/${weavem_story_id}-${weavem_viewport}.json" \
  2> "$weavem_audit_dir/${weavem_story_id}-${weavem_viewport}.stderr"
```

## Audit an approved live candidate

Use the approved revision's `ui/src` for the source scan. For a rendered
scan, use a private fixture project and the normal loopback launcher. Record
the candidate revision, fixture, loaded flow, viewport and actual rendered
state. If the detector browser opens a disconnected or empty state, limit
its findings to that state. Use the live browser walkthrough for connected
behavior. Keep the bridge on loopback and credentials out of the scan.
[Live acceptance criteria](../../../../DESIGN.md#live-editor-acceptance)

## Read the evidence

- **Automated source pass.** CSS, JSX and TSX get pattern checks. This
  engine passed a synthetic HTML check and returned a known CSS finding.
  Its exit codes for `detect` are 0 for no primary findings, 2 for completed
  with primary findings, and 1 for an operational or partial scan failure.
  Advisories can accompany exit 0.
- **Automated rendered pass.** A browser draws the selected scene so the
  engine can evaluate rendered properties such as text contrast. The local
  scan used the checksum-verified static build for gallery commit
  `5a1c2d78f1c3b33d536c4a70ab25c85226847083`. The source scan exited 0 with
  no findings. The `reference-workflow--sheet` iframe at 1440 × 900 exited 2
  with two `nested-cards` warnings on a graph node and an empty state.
  This verifies the audit route for one story and viewport. Record source
  commit, static build, story, viewport, engine digest, browser version,
  exit status, stderr and JSON. Confirm that the story loaded before
  interpreting the result.
- **Manual review.** Judge hierarchy, legibility, semantics and the fit to
  the Weavem workbench in context. Verify keyboard paths, focus restoration
  and state transitions with actual interactions. Check sheet provenance
  against the captured story and state. Check live behavior against the
  recorded fixture and candidate. A detector hit is a review input,
  and a clean run supports only the rules and states it exercised.
  [Detector contract](https://github.com/pbakaus/impeccable/blob/1a6aada734b710b06fb6affab411faaf114d8dd0/docs/CLI-CONTRACT.md)
  [Browser discovery](https://github.com/pbakaus/impeccable/blob/1a6aada734b710b06fb6affab411faaf114d8dd0/crates/browser/src/discovery.rs)
