# Editor core-contract integration handoff

Continuation: `feat/editor-core-contracts`, based on preserved
`prototype/node-editor` revision `6fbe050`, integrating the independent
`feat/core-contracts` branch at `d429c71`. Neither main nor the prototype branch
is changed. Earlier prototype decisions and acceptance remain in Git history
and [editor integration](docs/project/editor-integration.md).

**Status: core merged; editor adapter migration and fresh acceptance pending.**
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
