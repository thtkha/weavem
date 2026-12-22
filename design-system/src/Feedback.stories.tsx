import type { Meta, StoryObj } from '@storybook/react-vite';
import { Activity, CircleAlert } from 'lucide-react';
import { siblingFlow, sourcePath } from './forecast';
import { EmptyState, Notice, Panel, ReferenceSheet, RunProgress, Status } from './primitives';

function Feedback() {
  return <ReferenceSheet name="Feedback" title="Execution feedback"
    description="State labels, explanations and recovery paths for simulated workflow operations.">
    <Panel title="State labels">
      <div className="state-tags">
        <Status tone="success">Succeeded</Status>
        <Status tone="info">Running</Status>
        <Status tone="warning">Unsaved draft</Status>
        <Status tone="danger">Failed</Status>
        <Status>Read-only</Status>
      </div>
    </Panel>
    <div className="reference-columns">
      <Panel title="Run lifecycle" icon={<Activity size={17} />}>
        <div className="stack">
          <EmptyState title="No run results">Run a saved revision to see inputs and output.</EmptyState>
          <RunProgress value={65} />
          <Notice tone="success" title="Simulation succeeded">Online 14 + retail 9 = 23.</Notice>
          <Notice tone="danger" title="Simulated source timeout">Retry runs the same saved revision.</Notice>
        </div>
      </Panel>
      <Panel title="Authoring feedback" icon={<CircleAlert size={17} />}>
        <div className="stack">
          <Notice tone="info" title="Read-only source">Inspect the selected source and its output fields.</Notice>
          <Notice tone="warning" title="Saved revision changed">
            Save is blocked if another workspace saved first. Use Compare changes to review its update. Keep your draft and refresh the comparison to save against the current revision.
          </Notice>
          <Notice tone="warning" title="Save changes to a shared source?">
            Save draft asks before updating a source used by <code>{siblingFlow}</code>. Cancel keeps your draft. Confirm saves only a simulated revision of <code>{sourcePath}</code>.
          </Notice>
        </div>
      </Panel>
    </div>
  </ReferenceSheet>;
}
const meta = { title: 'Reference/Feedback', component: Feedback } satisfies Meta<typeof Feedback>;
export default meta;
export const Sheet: StoryObj<typeof meta> = {};
