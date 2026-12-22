import { useState } from 'react';
import { Button, Notice } from './primitives';
import { readSimulatedAmount } from './unknown-mapping';
import type { UnknownMapping } from './unknown-mapping';

const mappingNames = { units: 'Existing field · units', whole: 'Whole result' } as const;

export function UnknownOutputExample() {
  const [draft, setDraft] = useState<UnknownMapping>('units');
  const [saved, setSaved] = useState<{ mapping: UnknownMapping; revision: number }>({ mapping: 'units', revision: 1 });
  const [message, setMessage] = useState('');
  const [lastRun, setLastRun] = useState<{ revision: number; mapping: UnknownMapping; amount: number | null }>();

  return <details className="panel unknown-output">
    <summary className="panel-heading">Try mapping an unknown output</summary>
    <div className="panel-body stack">
      <Notice tone="info" title="No declared output fields">
        An earlier revision mapped <code>units</code>.
        Keep that mapping or explicitly pass the whole output to the numeric input.
      </Notice>
      <label className="field">Map unknown sample → amount
        <select value={draft} onChange={(event) => {
          setDraft(event.target.value === 'whole' ? 'whole' : 'units');
          setMessage('');
        }}>
          <option value="units">{mappingNames.units}</option>
          <option value="whole">{mappingNames.whole}</option>
        </select>
      </label>
      <p className="small muted">Saved r{saved.revision} · {mappingNames[saved.mapping]}. Reopen replaces the draft with this saved mapping.</p>
      <div className="inline-group">
        <Button onClick={() => {
          const revision = saved.revision + (draft === saved.mapping ? 0 : 1);
          setSaved({ mapping: draft, revision });
          setMessage('Mapping saved in r' + revision + '.');
        }}>Save mapping</Button>
        <Button onClick={() => {
          setDraft(saved.mapping);
          setMessage('Reopened saved mapping r' + saved.revision + '.');
        }}>Reopen saved mapping</Button>
        <Button variant="primary" onClick={() => {
          setLastRun({ ...saved, amount: readSimulatedAmount(12, saved.mapping) });
        }}>Run saved mapping</Button>
      </div>
      {message && <p className="small muted" role="status">{message}</p>}
      {lastRun?.amount === null && <Notice tone="danger" title="The saved mapping did not produce a number" alert>
        The synthetic runtime returned a single value without the <code>units</code> field. Review the mapping and save any edits.
      </Notice>}
      {lastRun?.amount != null && <p role="status">
        Simulated r{lastRun.revision} · {mappingNames[lastRun.mapping]} → amount {lastRun.amount}
      </p>}
    </div>
  </details>;
}
