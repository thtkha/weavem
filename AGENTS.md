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

Invoke the matching project skill explicitly from the Weavem root when the
repo-local skills are present.

| Work | Skill |
| --- | --- |
| Visual design, tokens or component composition | `$weavem-ui-design` |
| User tasks, interaction states or recovery | `$weavem-ux` |
| Critique or audit of an existing surface | `$weavem-ui-review` |
| Executable browser checks or gallery capture evidence | `$weavem-ui-testing` |

If a client lacks project skill discovery, read
`.agents/skills/<skill-name>/SKILL.md` from the Weavem root for the selected
workflow. If the skill files have yet to be integrated, follow the linked
product and design documents and record that skill discovery was unavailable.
External design resources are opt-in references under the project skills.
