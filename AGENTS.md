# Working in Weavem

Follow the repository's [context and handoff policy](docs/maintainers/context-policy.md).
Important decisions and continuation context must not exist only in a chat,
agent message, local cache, or ignored artifact. Update the relevant tracked
instructions/records before handing off or claiming completion.

Start with the [documentation audience map](docs/index.md). Current usage,
maintainer instructions, and historical project evidence serve different purposes.
Do not promote unreleased or branch-only behavior into the released user manual.

## Agent-led execution

Keep the main conversation available for decisions and progress. Delegate bounded
implementation, investigation and long verification runs to native agents when
available. The leader coordinates ownership/interfaces, reviews and integrates
results, and performs direct work only when it is the appropriate narrow lane.
Do not invent background activity: report actual agent state and verification.

## Phase 1 design work

Start from [PRODUCT.md](PRODUCT.md) for user jobs and scope and
[DESIGN.md](DESIGN.md) for authoritative design decisions, tokens and checks.
Use the local component gallery to try the rules and generate visual sheets
from its rendered stories. Keep the product docs, gallery and sheets aligned
using the signoff checks in DESIGN.md. Keep Phase 1 edits scoped to the shared
rules, gallery and its verification. Editor, backend, public API and release
changes require separate scope.

Start Codex with its working directory inside the Weavem checkout and invoke
the matching project skill when the repo-local skills are present. All four
use the root PRODUCT.md and DESIGN.md.

| Work | Invoke | Skill file |
| --- | --- | --- |
| Approved visual composition and token application | `$weavem-ui-design` | `.agents/skills/weavem-ui-design/SKILL.md` |
| Interactions, selection, feedback and recovery | `$weavem-ux` | `.agents/skills/weavem-ux/SKILL.md` |
| Critique or audit of an existing surface | `$weavem-ui-review` | `.agents/skills/weavem-ui-review/SKILL.md` |
| Executable verification and reproducible captures | `$weavem-ui-testing` | `.agents/skills/weavem-ui-testing/SKILL.md` |

Codex CLI 0.174.0 discovered all four skills from the Weavem root and `ui/`.
The parent projects directory returned no Weavem skills. If the client lacks
project skill discovery, read the matching file from the checkout. If the
skill files have yet to be integrated, follow the product and design
documents and record that the skills were unavailable.

The integrated skills describe usage in `.agents/skills/README.md`, pin the
external references in `.agents/skills/REFERENCES.md`, and document the opt-in
Impeccable audit in
`.agents/skills/weavem-ui-review/references/impeccable-audit.md`.

## Live editor design work

Apply the [product contract](PRODUCT.md#live-editor-rework) and [live
acceptance criteria](DESIGN.md#live-editor-acceptance) to the real project
workbench. Reuse the same four project skills for design, UX, review or
testing. Match the deliverable to the route above. The Phase 1 gallery remains
the synthetic reference and has its own acceptance evidence.

Use the [unreleased editor guide](ui/README.md) for workflow status. Keep
candidate checks tied to a real project, an exact Git revision and the normal
Python loader. Verify visual authoring, source review and refusal, draft
recovery, saved-revision runs and headless parity before updating user-facing
instructions. Keep project fixtures, run records and captures in the agreed
private evidence location. Orchestrator owns integration.
