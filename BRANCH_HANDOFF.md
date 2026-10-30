# Editor core-contract integration handoff

Continuation: `feat/editor-core-contracts`, based on preserved
`prototype/node-editor` revision `6fbe050`, integrating the independent
`feat/core-contracts` branch at `d429c71`. Neither main nor the prototype branch
is changed. Earlier prototype decisions and acceptance remain in Git history
and [editor integration](docs/project/editor-integration.md).

**Status: final local core/editor acceptance passed.**
Core merge `f2fea5f` and revision-guard follow-up merge `1598573` preserve the
prototype's editor commands, packaging and security alongside the new core.

Fresh checks: 48 focused adapter/persistence/interface/discovery tests and 38
actual HTTP/worker/Prefect/saved-flow tests passed. Frontend typecheck, lint,
build and 41 unit tests passed. The complete Chromium regression rerun passed
all 77 tests; one earlier mock fixture was corrected to supply a core declaration
rather than pretend legacy prose proves a callable signature. Evidence is under the approved
`.artifacts/node-editor/core-evolution/editor-acceptance/` directory in the main
checkout. These lane results are superseded by the independent final
[installed/browser acceptance](docs/project/core-editor-final-acceptance.md):
314 combined Python, 41 frontend unit and 77 Chromium tests passed. The retained
candidate passed the 32-command installed gate, no-Node reconstruction and real
four-wire fan-out/fan-in GUI/API/CLI/Python parity, including a source-free native
task and correct traces with canvas order different from source order.

Final verification commit `56e19aa` retains evidence and the reusable verifier.
A real scaffold/snapshot merge defect was fixed in `123c7f1` and the complete
suite rerun; its earlier failure remains recorded. The final candidate SHA-256
is `3ea914823024ebf49526645c0e666bf8dc61f3964f6102ad4bdc35e4259ca4dc`.
Evidence: `.artifacts/node-editor/core-evolution/final-editor-acceptance/`.
Local coverage is Linux x86_64/Python 3.14.8 with explicit dependency reuse;
hosted CI and fresh network installation are not newly proven.

Catalogs use public resilient inspection. Native forms use schema-2 interfaces;
wire suggestions use only complete declarations. Core composition emits ordinary
Python and authoring persists source/metadata/opaque layout atomically. Unchanged
visual saves preserve raw source; unsupported source is not rewritten. Legacy
pending prototype journals fail closed for recovery with the prior prototype;
the new adapter does not silently ignore or reinterpret an old transaction.
See [core contracts](docs/maintainers/core-contracts.md) and
[core evolution](docs/project/core-evolution.md). The prior core branch's
headless acceptance alone was not counted as integrated-editor proof.

The editor must use public inspection/interfaces/composition/authoring while
retaining HTTP token/origin/loopback security, the launcher's interpreter,
ordinary saved-Python execution, source-only preservation, and revision-safe
atomic source/metadata/layout saves. No visual redesign or dropdown changes.

The leader coordinates integration and final evidence. Keep the main
conversation available. No push, release, main merge, prototype overwrite,
dependency changes or historical branch deletion is authorized.
