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
npm test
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

1. Search for `forecast_online` and select **Forecast online**. Its **Sample sales → sales** field initially reads `previous_online` (10). Choose `online` (12) in the visual picker. **Sample sales** has read-only sample values, and **Forecast retail** has a synthetic pin listed in its inspector.
2. Select **Save draft**, review the shared-source warning for `flows/sales_forecast.py` and `sales_dashboard`, and confirm **Save revision**. The gallery keeps this revision in memory. In the actual editor, the saved revision is editable Python. From the same project, `weavem flow run sales_forecast` executes that saved file headlessly.
3. Enable **Fail next run**, choose **Run saved**, and confirm. **Retry simulation** uses the exact saved snapshot from the failed attempt. With the original growth and the corrected field it returns online 14, retail 9 and total 23. Expand the completed tasks to inspect the executed mappings. With the original `previous_online` field, the result is 21.
4. Remove a wire from the connection list, then reconnect it by dragging between ports or activating the output and input with clicks or the keyboard. Escape cancels a pending connection. An incomplete draft cannot replace the last valid saved revision. Change growth or either Combine totals input, save, and run again to see the result change.
5. To try the conflict path, edit the draft and choose **Simulate external save**. **Save draft** stops at the conflict. **Compare changes** shows the draft alongside the newer saved revision. Cancel keeps the draft intact. **Keep draft and refresh** preserves the draft and the new source note. Save when ready. **Reopen saved** explicitly replaces local edits after confirmation.

Open **Try mapping an unknown output** for a separate, no-code example. It starts with an existing field from a prior revision and lists no declared output fields. Choose **Whole result**, save, reopen and run the saved mapping to pass the synthetic numeric result of 12 to the amount input. The walkthrough above has its own draft and saved flow.

## Implementation and handoff

The gallery starts from editor commit `68179af20c1ac901eea61b13b4f55c8411b58770`. This four-task successor builds on gallery commit `5a1c2d78f1c3b33d536c4a70ab25c85226847083`. [The runtime stylesheet](src/tokens.css) defines the palette, typography, spacing and motion values. [Shared primitives](src/primitives.tsx) provide the sheet shell, panels, controls, dialogs and feedback, while [the Workflow story](src/Workflow.tsx) owns the bounded authoring and execution simulation.

The forecast model tests cover remapping, numeric growth, wiring and validation. Browser checks cover five direct sheets at 1280, 1440 and 1920 pixels, plus the 640-pixel workflow and density layouts. The browser evidence includes focus, pin details, invalid drafts, stale-save recovery, shared-source confirmation, retry, saved revision identity, and flow from inputs to results. Each build has its own evidence directory. Independent review can discover the sheets from the generated `index.json`.
