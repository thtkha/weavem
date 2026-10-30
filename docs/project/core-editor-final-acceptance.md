# Core-backed editor acceptance

**Status: final integrated acceptance passed.** This records unreleased work on
`feat/editor-core-contracts`, not behavior shipped in `0.1.0a2`.

## What this acceptance proves

The visual editor authors ordinary Python through the shared core composition
and authoring APIs. The browser is not an alternate execution engine. The same
saved source must run after both the browser and its Python bridge have stopped.

The dedicated fixture contains four tasks:

```text
       ┌── B: native multiply ──┐
A: 7 ──┤                       ├── D: combine → {total: 32}
       └── C: Python increment ─┘
```

- A returns 7; B receives `value=7, factor=3`; C receives `value=7, offset=4`;
  D receives `left=21, right=11`.
- B is built and published as a schema-2 native task. Its authored directory is
  removed before the consumer starts. Its manifest, not source inspection or
  legacy descriptive `inputs`, supplies the parameter names, annotations and
  default factor 2 shown in the inspector.
- The browser adds nodes in D/C/B/A order, then creates all four connections
  using actual pointer gestures on the React Flow handles. Incoming argument
  mappings are selected through the inspector, not injected as graph JSON.
- Saving creates the normal Python source and metadata under the configured
  `pipelines/` directory. Emitted order is A/C/B/D, independent of canvas
  insertion order. It remains sequential; no implicit concurrency is introduced.

## Verification results

| Check | Result |
| --- | --- |
| Frontend typecheck, lint and production build | Passed |
| Frontend unit tests | 41 passed |
| Chromium frontend regressions | 77 passed in 59.6 seconds |
| Real pointer-wired installed-package fixture | Passed |
| GUI and direct bridge API runs | Same result, exact arguments, four calls, A/C/B/D order |
| CLI and direct Python after browser/bridge shutdown | Same result, exact arguments, four calls, A/C/B/D order |
| Native parameter form | Declared numeric fields/default read from published schema-2 interface |
| Step identity regression | Passed with reversed canvas order and `weavem-step` markers |
| Full combined Python suite after integration fix | 314 passed in 419.651 seconds |
| Exact final candidate installed-wheel handoff gate | 32 commands passed with no Node/npm on PATH |
| Source-distribution reconstruction without Node/npm | Passed; all 42 package files and three UI assets byte-identical |

The real installed flow also checks completed status and the correct value for
each individual node. Last-run inspection retains the exact saved source.
No page errors or browser dialogs occurred during the successful run.

## Candidate and retained evidence

The final candidate is built from source revision `123c7f1` with the verified
production assets staged into the wheel. The framework version remains
`0.1.0a2`; this is a local unreleased candidate, not a replaced published release.

```text
SHA-256: 3ea914823024ebf49526645c0e666bf8dc61f3964f6102ad4bdc35e4259ca4dc
```

Local evidence is retained under the root checkout's gitignored
`.artifacts/node-editor/core-evolution/final-editor-acceptance/` directory:

- `frontend/`: type/lint/unit/build output and Chromium regression evidence.
- `package-v2/`: final wheel, installation identity and packaging evidence.
  Its installed-wheel gate covers native authoring, immutable publication,
  source removal, version coexistence and a separate consumer project.
- `wire-final/`: controlled project, saved source, screenshots, bridge logs,
  native interface, run identifiers, captured arguments and parity result.
- `full-suite-v2.log`: fresh combined core/editor Python suite output.

The final installed candidate lives in a new consumer environment; the imported
package and distribution paths are asserted to belong to that environment.
Existing Python dependencies are explicitly reused through a local `.pth`
file. This is not evidence of a fresh network dependency installation.

## Failures found and preserved

The first combined Python run executed 313 tests and found one real integration
regression: the editor branch retained a generated scaffold test that used
`Path(__file__).resolve().parents[3]`. After tests were copied into a build
snapshot, that expression selected a directory outside the captured project.
Commit `123c7f1` restores the core's portable loader-based scaffold test, with a
strengthened regression. Its focused RED/GREEN and 40-test acceptance passed.
The fresh final 314-test suite passed rather than discounting this failure.

Earlier browser-attempt evidence is also retained. Those attempts exposed
verifier assumptions, not product fixes: an empty handwritten flow is
source-only; annotated controls have annotated accessible names; and handles
must be fitted into the viewport before pointer wiring. The successful verifier
uses fresh project authoring, the actual numeric controls and the visible Fit
View button. No mocked API or synthetic graph state is used to bypass behavior.

## Limits and continuation

- Local execution covers Linux x86_64 and Python 3.14.8. Other supported Python
  versions and fresh-machine installation remain CI/distribution gates.
- This does not certify arbitrary Python-to-canvas conversion. Unsupported code
  remains source-only, and the supported DAG generator does not add concurrency.
- Only verifier-owned transient browser/bridge processes are stopped. The
  existing editor preview and unrelated services are untouched.
- No main/prototype merge, push, tag, release or version bump is performed by
  this acceptance work.

Reusable checks are tracked in
[`scripts/verify-core-editor.mjs`](../../scripts/verify-core-editor.mjs) and
[`tests/test_core_editor_acceptance.py`](../../tests/test_core_editor_acceptance.py).
The browser verifier requires an installed candidate selected by
`WEAVEM_EDITOR_PYTHON`, `WEAVEM_EDITOR_INSTALLED=1`, a project-local evidence
directory selected by `WEAVEM_EDITOR_EVIDENCE`, and contributor Playwright
tooling. Node is a verifier/build tool, not a requirement of the installed
editor's Python bridge or its bundled production frontend.
