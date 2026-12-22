# Weavem Phase 1 component gallery

This private Storybook package is the review entry for the Weavem workbench design system. It builds independently of the editor. The workflow stories use synthetic data and all edits, saves and runs live in browser memory until a reload.

## Local review

Use Node.js 24 and run these commands from `design-system/`.

```sh
npm ci
npm run storybook
```

[Open the Foundations sheet](http://127.0.0.1:6006/?path=/story/reference-foundations--sheet) or [open the interactive Workflow sheet](http://127.0.0.1:6006/?path=/story/reference-workflow--sheet). Each sheet links to the other four. The development server listens on private loopback.

For a static review, run:

```sh
npm run typecheck
npm run build-storybook
python3 -m http.server 6106 --bind 127.0.0.1 --directory storybook-static
```

[Open the static gallery](http://127.0.0.1:6106/?path=/story/reference-foundations--sheet). To save the build elsewhere, use `npm run build-storybook -- --output-dir <path>`. The direct sheet URL takes the form `/iframe.html?id=<story-id>&viewMode=story`.

| Story title | Story name | Stable ID |
| --- | --- | --- |
| Reference/Foundations | Sheet | `reference-foundations--sheet` |
| Reference/Controls | Sheet | `reference-controls--sheet` |
| Reference/Workflow | Sheet | `reference-workflow--sheet` |
| Reference/Density | Sheet | `reference-density--sheet` |
| Reference/Feedback | Sheet | `reference-feedback--sheet` |

## Workflow walkthrough

1. Search for a source or transform. Select **Sales by channel** to inspect the shared read-only values. Select **Sum channels** to configure its result label and map the two input fields.
2. Remove an existing wire. Drag an output port to an input port to reconnect it. With the keyboard, focus an output and activate it with Space or Enter, then move to the desired input and activate it. Escape cancels a pending connection. The inspector selects the same fields through labelled controls.
3. Edit the result label, choose **Simulate external save**, then choose **Save draft**. The gallery surfaces the revision conflict. **Refresh baseline** preserves the draft and refreshes the comparison revision. Save again to write the draft to the in-memory snapshot.
4. Save the original field mapping and choose **Run saved**. Review the shared-source warning and confirm. The saved inputs produce online 14 + retail 9 = 23. Enable **Fail next run** to exercise recovery. **Retry simulation** uses the snapshot of the failed attempt even if the draft has changed.

## Implementation and handoff

The gallery starts from editor commit `68179af20c1ac901eea61b13b4f55c8411b58770`. [The runtime stylesheet](src/tokens.css) defines the palette, typography, spacing and motion values. [Shared primitives](src/primitives.tsx) provide the sheet shell, panels, controls, dialogs and feedback, while [the Workflow story](src/Workflow.tsx) owns the bounded authoring and execution simulation.

The author verified the production build and the five direct sheets using headless Chromium at 1280, 1440 and 1920 pixels. Browser checks cover search, task configuration, keyboard and pointer wiring, dialog focus, stale saves, progress, failure, retry, the synthetic result, density and Storybook navigation. The local run stores full sheet captures and verification logs outside Git. Separate review and visual verification can use the generated `index.json` and direct sheet URLs.
