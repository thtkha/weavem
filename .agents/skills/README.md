# Weavem Phase 1 skills

These four project skills are ready for local use. Open a Codex session with
its working directory in the Weavem checkout and use the explicit invocation
in the prompt. When the client supports a skill picker, select the matching
entry from the `$` menu or `/skills`. In a host without skill discovery, ask
the agent to read the corresponding file from the Weavem root.

| Skill | Explicit invocation example | Use for |
| --- | --- | --- |
| [weavem-ui-design](weavem-ui-design/SKILL.md) | `$weavem-ui-design Refine the layout of gallery task rows and their sheet.` | Visual composition and application of approved tokens |
| [weavem-ux](weavem-ux/SKILL.md) | `$weavem-ux Specify keyboard selection and Escape behavior for the gallery task picker.` | Interaction specification and state or recovery decisions |
| [weavem-ui-review](weavem-ui-review/SKILL.md) | `$weavem-ui-review Audit the existing gallery task picker for focus and accessible names.` | Prioritized critique or audit of existing evidence |
| [weavem-ui-testing](weavem-ui-testing/SKILL.md) | `$weavem-ui-testing Run the gallery picker keyboard regression and capture its open state.` | Executable checks, reproduction and derived visual evidence |

For ordinary prompts, route by the requested deliverable. For example, an
assessment of whether a layout reads clearly is review, and a request to
assert focus order in a browser is testing. Use no Phase 1 design skill for
backend, API, project discovery implementation, user data or release work.
Discovery and text invocation are documented behavior. Natural-language
selection depends on the client and model. [Codex skills guide](https://learn.chatgpt.com/docs/build-skills)

## Scope and handoff

The root [PRODUCT.md](../../PRODUCT.md) and [DESIGN.md](../../DESIGN.md) are
the sole product and design decision sources for all four skills. The
approved surface is shared design rules, an interactive component gallery
and sheets captured from that gallery. Use the same components and fixture
states across both formats. The skills supply workflows. The Writer owns
the two root documents and the Phase 1 decisions recorded there.

The verified editor base `68179af20c1ac901eea61b13b4f55c8411b58770` already
has both documents. They describe the earlier editor experiment, including
an olive-forward visual baseline. Use the Writer's Phase 1 versions when
integrating the gallery and sheets. Flag missing or unresolved decisions to
the Writer before treating a design as approved.

All four workflows operate with local files and available local tooling.
[External references](REFERENCES.md) records the source review and optional
reference routes.

## Validation

- The skill-creator `quick_validate.py` passed for all four folders.
- Codex CLI 0.174.0 app-server `skills/list` with `forceReload: true`
  returned each exact path as an enabled repository skill from the Weavem
  root and its `ui/` subdirectory. Listing from the parent projects folder
  returned zero Weavem skills. To reproduce, initialize a local app-server
  session and list those three working directories in the `cwds` array.
  [Skills API](https://learn.chatgpt.com/docs/app-server#skills)
- A routing read-through checked the invocation examples, adjacent purposes
  on the same control and unrelated backend or release prompts. The proof
  covers metadata, loader scope and intended routing. Live model selection,
  the Orca picker and the integrated gallery were outside this check.
