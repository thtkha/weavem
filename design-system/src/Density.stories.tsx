import type { Meta, StoryObj } from '@storybook/react-vite';
import { Database, List, Table2 } from 'lucide-react';
import { useState } from 'react';
import { channels, fieldPath, fields } from './forecast';
import type { Channel } from './forecast';
import { Button, EmptyState, Panel, ReferenceSheet, Status } from './primitives';

function Density() {
  const [density, setDensity] = useState<'compact' | 'comfortable'>('compact');
  const [selected, setSelected] = useState<Channel>('online');
  return <ReferenceSheet name="Density" title="Workbench density"
    description="Compare row spacing and inspect a selected record while its surrounding context stays visible.">
    <div className="density-grid">
      <Panel title="Channel forecasts" icon={<Table2 size={17} />} aside={
        <div className="segmented" role="group" aria-label="Table density">
          <Button variant="quiet" aria-pressed={density === 'compact'} onClick={() => setDensity('compact')}>Compact</Button>
          <Button variant="quiet" aria-pressed={density === 'comfortable'} onClick={() => setDensity('comfortable')}>Comfortable</Button>
        </div>}>
        <table className={'data-table data-table--' + density}>
          <caption className="visually-hidden">Synthetic channel forecasts</caption>
          <thead><tr><th scope="col">Channel</th><th scope="col">Field path</th><th scope="col">Type</th><th scope="col" className="number">Value</th></tr></thead>
          <tbody>{fields.map((field) => <tr key={field} data-selected={selected === field}>
            <th scope="row"><Button variant="quiet" aria-pressed={selected === field} onClick={() => setSelected(field)}>{field}</Button></th>
            <td><code>{fieldPath(field)}</code></td><td>Number</td><td className="number mono">{channels[field]}</td>
          </tr>)}</tbody>
          <tfoot><tr><th scope="row" colSpan={3}>Total</th><td className="number mono">{channels.online + channels.retail}</td></tr></tfoot>
        </table>
      </Panel>
      <Panel title="Selected forecast" icon={<Database size={17} />} aside={<Status>Read-only</Status>}>
        <h3 className="mono">{fieldPath(selected)}</h3>
        <p className="small muted">Synthetic sales · Combine totals output</p>
        <dl className="key-values"><dt>Type</dt><dd>Number</dd><dt>Value</dt><dd>{channels[selected]}</dd></dl>
      </Panel>
    </div>
    <div className="reference-columns">
      <Panel title="Empty canvas"><EmptyState title="No tasks on the canvas">Choose a task in the library to start a flow.</EmptyState></Panel>
      <Panel title="No selection"><EmptyState title="No task selected">Select a task to inspect its fields and connections.</EmptyState></Panel>
    </div>
    <Panel title="Long identifiers">
      <p className="small muted">Task field path</p>
      <code className="long-identifier">sales.forecast_online.adjustments.previous_reporting_period_online_channel_forecast_units</code>
    </Panel>
    <Panel title="Panel hierarchy" icon={<List size={17} />}>
      <div className="surface-samples">
        <div><strong>Canvas</strong><p>Groups the example and its supporting panels.</p></div>
        <div><strong>Panel</strong><p>Holds a task list, table or inspector.</p></div>
        <div><strong>Surface</strong><p>Gives a node or summary emphasis within a panel.</p></div>
      </div>
    </Panel>
  </ReferenceSheet>;
}
const meta = { title: 'Reference/Density', component: Density } satisfies Meta<typeof Density>;
export default meta;
export const Sheet: StoryObj<typeof meta> = {};
