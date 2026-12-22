# Weavem project skills

Start Codex from the Weavem checkout and invoke the matching skill in the prompt
or skill picker. If the client lacks project skill discovery, open the skill
file from the checkout.

| Skill | Explicit invocation example | Use for |
| --- | --- | --- |
| [weavem-ui-design](weavem-ui-design/SKILL.md) | `$weavem-ui-design Refine live task rows beside the canvas.` | Visual composition and approved token roles |
| [weavem-ux](weavem-ux/SKILL.md) | `$weavem-ux Specify keyboard reconnect and conflict recovery in the live inspector.` | Interaction specification and state or recovery decisions |
| [weavem-ui-review](weavem-ui-review/SKILL.md) | `$weavem-ui-review Audit the live inspector for focus and draft/source clarity.` | Prioritized critique of existing work and evidence |
| [weavem-ui-testing](weavem-ui-testing/SKILL.md) | `$weavem-ui-testing Verify a keyboard remap, save, reopen and headless parity on the live candidate.` | Executable checks, reproduction and captures |

Route by the requested deliverable. A visual assessment is review. An
assertion about focus order in a browser is testing. The skills cover the
workbench and its synthetic gallery reference. Backend, public API and
release work follow their own project routes.

## Scope and handoff

The root product and design documents own decisions for all four skills.
The live editor uses real project bindings, Python source and the normal
loader. The gallery and visual sheets demonstrate the shared design with
synthetic data. Check against the criteria for the selected surface and
refer unresolved design decisions to Writer. [Product](../../PRODUCT.md) ·
[Design](../../DESIGN.md) · [Unreleased editor guide](../../ui/README.md)

All four workflows operate with local files and available local tooling.
[External references](REFERENCES.md) records optional reference routes.

## Validation

Run the skill-creator `quick_validate.py` for the four folders. To check
discovery in Codex CLI, initialize a local app-server session and request
`skills/list` with `forceReload: true`. The Weavem root and its `ui/`
directory should expose these four enabled repository skills. Listing from
the parent projects directory should expose none of them. Review a prompt
for each deliverable and one unrelated backend or release prompt against the
routing table. Discovery and routing guidance are separate from a live
client's automatic selection. [Skills API](https://learn.chatgpt.com/docs/app-server#skills)
