# Editor core-contract integration handoff

Continuation: `feat/editor-core-contracts`, based on preserved
`prototype/node-editor` revision `6fbe050`, integrating the independent
`feat/core-contracts` branch at `d429c71`. Neither main nor the prototype branch
is changed. Earlier prototype decisions and acceptance remain in Git history
and [editor integration](docs/project/editor-integration.md).

**Status: adapter migration implemented; final installed/browser acceptance pending.**
Core merge `f2fea5f` and revision-guard follow-up merge `1598573` preserve the
prototype's editor commands, packaging and security alongside the new core.

Fresh checks: 48 focused adapter/persistence/interface/discovery tests and 38
actual HTTP/worker/Prefect/saved-flow tests passed. Frontend typecheck, lint,
build and 41 unit tests passed. The complete Chromium regression rerun passed
all 77 tests; one earlier mock fixture was corrected to supply a core declaration
rather than pretend legacy prose proves a callable signature. Evidence is under the approved
`.artifacts/node-editor/core-evolution/editor-acceptance/` directory in the main
checkout, not a claim of installed candidate or real browser fan-in acceptance.

Catalogs use public resilient inspection. Native forms use schema-2 interfaces;
wire suggestions use only complete declarations. Core composition emits ordinary
Python and authoring persists source/metadata/opaque layout atomically. Unchanged
visual saves preserve raw source; unsupported source is not rewritten. Legacy
pending prototype journals fail closed for recovery with the prior prototype;
the new adapter does not silently ignore or reinterpret an old transaction.
See [core contracts](docs/maintainers/core-contracts.md) and
[core evolution](docs/project/core-evolution.md). The prior core branch's
headless acceptance does not prove the integrated editor works.

The editor must use public inspection/interfaces/composition/authoring while
retaining HTTP token/origin/loopback security, the launcher's interpreter,
ordinary saved-Python execution, source-only preservation, and revision-safe
atomic source/metadata/layout saves. No visual redesign or dropdown changes.

The leader coordinates integration and final evidence. Keep the main
conversation available. No push, release, main merge, prototype overwrite,
dependency changes or historical branch deletion is authorized.
