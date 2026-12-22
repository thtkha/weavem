import type { Meta, StoryObj } from '@storybook/react-vite';
import { Check, Play, RotateCcw, Save, Search, Trash2 } from 'lucide-react';
import { useLayoutEffect, useRef, useState } from 'react';
import { Button, ConfirmDialog, Panel, ReferenceSheet, Status } from './primitives';

function Controls() {
  const [action, setAction] = useState('Choose a control to try it.');
  const [search, setSearch] = useState('');
  const [channel, setChannel] = useState('All channels');
  const [include, setInclude] = useState(true);
  const [deleted, setDeleted] = useState(false);
  const confirmation = useRef<HTMLDivElement>(null);
  const changedConfirmation = useRef(false);
  useLayoutEffect(() => {
    if (changedConfirmation.current) confirmation.current?.querySelector('button')?.focus();
  }, [deleted]);

  function changeRemoval(value: boolean) {
    changedConfirmation.current = true;
    setDeleted(value);
  }

  return <ReferenceSheet name="Controls" title="Controls"
    description="Action hierarchy, field behavior and confirmation for changes with consequences.">
    <div className="reference-columns">
      <Panel title="Action hierarchy">
        <div className="control-specimens">
          <div><Button variant="primary" onClick={() => setAction('Simulation requested.')}><Play size={15} aria-hidden="true" />Run saved</Button><span>Primary</span></div>
          <div><Button onClick={() => setAction('Draft saved locally.')}><Save size={15} aria-hidden="true" />Save draft</Button><span>Secondary</span></div>
          <div><Button variant="quiet" onClick={() => setAction('Input choices reset.')}><RotateCcw size={15} aria-hidden="true" />Reset inputs</Button><span>Quiet</span></div>
          <div><Button disabled>Run saved</Button><span>Disabled</span></div>
        </div>
        <p className="control-outcome small muted" role="status">{action}</p>
      </Panel>
      <Panel title="Form fields">
        <div className="control-fields">
          <label className="field">Task search
            <span className="search-field"><Search size={16} aria-hidden="true" />
              <input type="search" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Search tasks" />
            </span>
          </label>
          <label className="field">Channel<select value={channel} onChange={(event) => setChannel(event.target.value)}>
            <option>All channels</option><option>Online</option><option>Retail</option>
          </select></label>
          <label className="field">Source ID<input value="sales.sample_sales" readOnly /></label>
          <label className="check"><input type="checkbox" checked={include} onChange={(event) => setInclude(event.target.checked)} />Include simulated inputs</label>
        </div>
      </Panel>
    </div>
    <Panel title="Confirmation">
      <div className="dialog-sample">
        <div><h3>Remove a connection</h3><p className="muted">Confirm the effect on the input before removing its wire.</p></div>
        <div className="inline-group" ref={confirmation}>
          {deleted ? <><Status tone="success"><span role="status">Wire removed</span></Status>
            <Button onClick={() => changeRemoval(false)}>Restore example</Button></> :
            <ConfirmDialog title="Remove online wire?" variant="danger" confirmLabel="Remove wire" onConfirm={() => changeRemoval(true)}
              trigger={<><Trash2 size={15} aria-hidden="true" />Remove wire</>}>
              Forecast online’s sales input will be disconnected from Sample sales. The other three connections stay in place.
            </ConfirmDialog>}
        </div>
      </div>
    </Panel>
    <Panel title="Focus and selection">
      <div className="control-specimens control-specimens--states">
        <div><Button className="example-focus">Focus ring</Button><span>Tab to see the same ring in use.</span></div>
        <div><Button aria-pressed="true"><Check size={15} aria-hidden="true" />Online</Button><span>Pressed controls keep their selection.</span></div>
      </div>
    </Panel>
  </ReferenceSheet>;
}
const meta = { title: 'Reference/Controls', component: Controls } satisfies Meta<typeof Controls>;
export default meta;
export const Sheet: StoryObj<typeof meta> = {};
