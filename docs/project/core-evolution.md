# Core evolution — implementation record

**Status: core and separate editor integration locally verified.** Approved on
2026-10-30. This is unreleased work, not the published 0.1.0a2 manual. No main
merge, push or release is implied.

## Outcome and invariants

Make the headless framework independently useful to Python developers, CLI,
CI, AI integrations and the optional visual editor. Saved Python is the
execution source of truth; Prefect owns orchestration. Task authors write
ordinary code, not duplicate UI schemas. No new runtime dependency, hosted
service, scheduler, mandatory item envelope, or automatic main merge/release.

The core supports general acyclic compositions, not just chains. Connections
are explicit argument bindings, not an implicit collection join or promise of
concurrency. Unknown interface information remains unknown. Unsupported Python
remains runnable and is not rewritten by the visual editor.

## Branches and ownership

- `feat/core-contracts` starts at `main` revision `f7758af`.
- `feat/editor-core-contracts` starts at `prototype/node-editor` revision
  `6fbe050` and integrates the completed core changes. UI code must not enter the
  core branch or main. The existing prototype stays preserved.
- Leader owns contract coordination, integration, evidence and final review.
- Lane A owns project inspection, configuration/discovery, diagnostics and
  related focused tests.
- Lane B owns callable interfaces, task manifests, build/store/runtime
  compatibility and related focused tests.
- Lane C owns composition and source persistence plus related focused tests.
- Shared CLI/runtime wiring, observations and editor integration are assigned
  serially after their prerequisite owners finish. Three active implementation
  agents maximum, plus the leader; no concurrent edits to shared modules.

## Delivery checkpoints

1. **Docs first:** record the [core contracts](../maintainers/core-contracts.md),
   semantics and acceptance cases before implementing them.
2. **Independent core slices:** inspection, interfaces/artifacts and
   composition/authoring; adapt proven prototype mechanics, not its UI types.
3. **Serial integration:** public discovery/interfaces, errors and opt-in
   observations through normal execution; preserve existing CLI contracts.
4. **Headless acceptance:** source/published/native and installed-wheel tests,
   backward compatibility and handwritten-reference parity.
5. **Separate editor integration:** public core APIs replace private metadata
   calls, interface heuristics, duplicated generation and persistence. Preserve
   the UI, local bridge security, opaque layout and supported source round-trip.
6. **Final acceptance:** real browser wiring through saved Python, CLI/Python
   parity, updated handoffs and explicit limitations. No release or main merge.

## Acceptance matrix

| Area | Required evidence |
| --- | --- |
| Inspection | Healthy/broken definitions coexist; fatal invalid project configuration; strict metadata unchanged; duplicate/unsafe roots; no imports, execution, network or writes |
| Interfaces | Parameter kinds/defaults/documentation/returns from source survive Python and native publication; decorated/rebound/dynamic cases honestly incomplete |
| Artifacts | Golden schema-1 bytes/digests unchanged; schema-2 strict decoding; mixed-version pinned flow dependencies; interface tampering invalidates pins; two-file layout retained |
| Composition | Handwritten-reference parity for literal/result/nested bindings, fan-out/in, diamonds, repeated joins/task instances; actual arguments/counts/order/results/exceptions checked |
| Rejection | Cycles, dangling references, duplicate identities/assignments and invalid arguments diagnosed; unknown types do not become fabricated guarantees |
| Persistence | Stale revisions/concurrent writers and interrupted transactions retain safety; custom paths/source names; opaque companion safety; unchanged/unsupported source preserved |
| Observation | Enabled, disabled and failing observers preserve results/exceptions/retries; no competing run-state authority; existing Prefect task-runner context remains valid |
| Editor | Actual wire gesture and fan-in save ordinary Python; same installed candidate works GUI/API/CLI/Python, including after browser/bridge stop |

## Evidence and current state

Documentation checkpoint committed as `3cb220a`; the independent core slices
and serial execution integration have landed:

| Commit | Work | Lane verification (not final integrated acceptance) |
| --- | --- | --- |
| `0e49a56` | Resilient inspection, shared discovery/binding validation, diagnostics/errors | 37 focused and legacy tests |
| `bcfef00` | Callable interfaces and schema-2 task artifacts | 41 compatibility/Prefect checks; 11 final interface/manifest checks |
| `fbdabce` | Composition and revision-safe source authoring | 23 unit checks; 4 real Prefect handwritten/generated parity checks including native fan-in |
| `e97ccc3` | Public observations, CLI custom-root integration and consistent loader snapshots | 71 affected integration checks; 8 final focused checks; Python 3.12 import smoke |

Independent core acceptance passed: 224 Python tests at `e97ccc3`, a core-only
wheel archived at documentation checkpoint `d429c71`, its 32-command installed
gate and a native diamond-flow Python/CLI parity probe. Dependencies were
explicitly reused in the isolated consumer, not freshly resolved from a package
index. Evidence: `.artifacts/node-editor/core-evolution/acceptance/`.

Commit `eea6d2f` subsequently added exact-byte metadata/source hash guards to the
normal local-flow loader for all consumers, retaining the authoring snapshot
lock; four focused snapshot/hash tests passed. The combined editor verification
below includes this addition.

## Separate editor integration acceptance

`feat/editor-core-contracts` is locally complete at `56e19aa`, starting from the
preserved prototype `6fbe050` and integrating the core branch. It uses public
inspection/interfaces, shared composition generation and transactional source
authoring. The root checkout remains core-only.

Fresh local integrated evidence:

- 314 combined Python tests, 41 frontend unit tests and 77 Chromium tests passed;
  typecheck, lint and production build passed.
- Actual pointer gestures authored A→B, A→C, B→D and C→D. B was a published
  schema-2 native task with its author source removed. UI inputs/defaults came
  from the manifest, not prose metadata.
- GUI/API and CLI/Python after browser/bridge shutdown returned the same total
  32, exact arguments, four calls and A/C/B/D order despite reversed canvas
  insertion order. Correct step identities and traced values were checked.
- The exact final installed candidate passed the 32-command handoff gate.
  No-Node source-distribution reconstruction retained all 42 package files and
  three UI assets byte-for-byte.
- An initial 313-test run found a real scaffold/snapshot merge regression;
  `123c7f1` corrected it, with RED/GREEN evidence and a fresh 314-test pass. The
  original failure and earlier verifier-assumption failures remain recorded.

Final candidate SHA-256:
`3ea914823024ebf49526645c0e666bf8dc61f3964f6102ad4bdc35e4259ca4dc`.
Evidence: `.artifacts/node-editor/core-evolution/final-editor-acceptance/`.
The detailed record and reusable verifier live on the integration branch:
`docs/project/core-editor-final-acceptance.md` and
`scripts/verify-core-editor.mjs`.

This is Linux x86_64 / Python 3.14.8 evidence, with dependency reuse explicitly
recorded. Hosted CI, other supported Python/OS environments and fresh network
installation are not newly proven. Main and the original prototype are unchanged;
owner review and explicit merge/release authorization remain separate gates.

## Evidence retention and remaining gates

Earlier sandbox socket failures are retained; host-permission reruns passed.
Previous prototype counts were not counted as proof for these changes.
Retain new disposable evidence under the already
approved gitignored `.artifacts/node-editor/core-evolution/` directory, with
separate lane directories and isolated Prefect state. Never overwrite earlier
reports or use legacy graph-executor tests as saved-Python parity proof.

Existing CI verifies Python 3.12–3.15 using one candidate wheel and separate
native consumer runners. Keep those gates; local results do not prove remote CI
or cross-platform support. Record actual commands, revisions, outcomes and gaps
here and in each active branch handoff before declaring completion.
