import {
  Activity, ArrowRight, Box, Cable, Check, ChevronRight, Database, GitCommitHorizontal,
  Play, RotateCcw, Save, Search, SlidersHorizontal, Trash2,
} from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Button, ConfirmDialog, EmptyState, Notice, Panel, ReferenceSheet, RunProgress, Status } from './primitives';
import { channels, fieldPath, fields, hasChanges, initialDraft, readInputs, tasks } from './forecast';
import type { Channel, Draft, TaskId, Wires } from './forecast';

type Snapshot = { draft: Draft; revision: number };
type Run = { snapshot: Snapshot; phase: 'running' | 'failed' | 'succeeded'; progress: number; willFail: boolean };

const transferType = 'application/x-weavem-field';

function Library({ selected, onSelect }: { selected: TaskId; onSelect: (id: TaskId) => void }) {
  const [query, setQuery] = useState('');
  const matches = tasks.filter((task) =>
    [task.name, task.id, task.category].some((value) => value.toLowerCase().includes(query.trim().toLowerCase())),
  );
  return <Panel className="library-panel" title="Task library" icon={<Box size={17} />}>
    <label className="search-field">
      <Search size={16} aria-hidden="true" />
      <input type="search" aria-label="Search tasks" placeholder="Search tasks" value={query} onChange={(event) => setQuery(event.target.value)} />
    </label>
    <div className="library-list" aria-label="Matching tasks" role="group">
      {matches.map((task) => <button key={task.id} type="button" className="task-choice"
        aria-pressed={selected === task.id} onClick={() => onSelect(task.id)}>
        {task.category === 'Source' ? <Database size={16} aria-hidden="true" /> : <SlidersHorizontal size={16} aria-hidden="true" />}
        <span><strong>{task.name}</strong><small>{task.category}</small></span>
        <ChevronRight className="task-chevron" size={15} aria-hidden="true" />
      </button>)}
      {!matches.length && <EmptyState title="No matching tasks">Try a task name or category.</EmptyState>}
    </div>
    <p className="small muted" role="status">{matches.length} of {tasks.length} tasks</p>
  </Panel>;
}

function Wiring({ wires, setWire }: { wires: Wires; setWire: (target: Channel, source: Channel | null) => void }) {
  const [armed, setArmed] = useState<Channel | null>(null);
  const inputs = useRef<Partial<Record<Channel, HTMLButtonElement>>>({});
  const [announcement, setAnnouncement] = useState('');
  const connect = (target: Channel, source: Channel) => {
    setWire(target, source);
    setArmed(null);
    setAnnouncement(fieldPath(source) + ' connected to ' + target + '.');
  };
  return <Panel className="canvas-panel" title="Connection canvas" icon={<Cable size={17} />}
    aside={<span className="small mono muted">{fields.filter((field) => wires[field] !== null).length} / 2 wired</span>}>
    <div className="wiring" onKeyDown={(event) => {
      if (event.key === 'Escape' && armed) {
        setArmed(null);
        setAnnouncement('Connection cancelled.');
      }
    }}>
      <div className="graph">
        <div className="graph-node">
          <div className="node-heading"><Database size={15} aria-hidden="true" /><div><strong>Sales by channel</strong><small>Output fields</small></div></div>
          {fields.map((field) => <button className="wire-port wire-port--output" type="button"
            draggable key={field} aria-label={'Output ' + fieldPath(field)} aria-pressed={armed === field}
            onClick={() => {
              const next = armed === field ? null : field;
              setArmed(next);
              setAnnouncement(next ? fieldPath(next) + ' selected. Choose an input.' : 'Connection cancelled.');
            }}
            onDragStart={(event) => {
              event.dataTransfer.setData(transferType, field);
              event.dataTransfer.effectAllowed = 'link';
              setArmed(field);
            }}
            onDragEnd={() => setArmed(null)}>
            <code>{field}</code><span className="port-dot" />
          </button>)}
        </div>
        <svg className="wire-lines" viewBox="0 0 100 76" preserveAspectRatio="none" aria-hidden="true">
          {fields.map((target, targetIndex) => {
            const source = wires[target];
            if (source === null) return null;
            const yFrom = 19 + fields.indexOf(source) * 38;
            const yTo = 19 + targetIndex * 38;
            return <path key={target} d={'M0 ' + yFrom + ' C 44 ' + yFrom + ', 56 ' + yTo + ', 100 ' + yTo} />;
          })}
        </svg>
        <div className="graph-node">
          <div className="node-heading"><SlidersHorizontal size={15} aria-hidden="true" /><div><strong>Sum channels</strong><small>Required inputs</small></div></div>
          {fields.map((field) => <button className="wire-port wire-port--input" type="button" key={field}
            ref={(node) => { if (node) inputs.current[field] = node; }}
            aria-label={'Input ' + field} aria-disabled={!armed} data-connected={wires[field] !== null}
            onClick={() => { if (armed) connect(field, armed); }}
            onDragOver={(event) => {
              if (event.dataTransfer.types.includes(transferType)) {
                event.preventDefault();
                event.dataTransfer.dropEffect = 'link';
              }
            }}
            onDrop={(event) => {
              const source = event.dataTransfer.getData(transferType);
              if (source === 'online' || source === 'retail') {
                event.preventDefault();
                connect(field, source);
              }
            }}>
            <span className="port-dot" /><code>{field}</code>
          </button>)}
        </div>
      </div>
      <p className="wire-help small muted" role="status">{armed ? 'Choose an input for ' + fieldPath(armed) + '. Esc cancels.' :
        'Drag an output to an input, or select each port in order.'}</p>
      <span className="visually-hidden" role="status">{announcement}</span>
    </div>
    <ul className="wire-list" aria-label="Current connections">
      {fields.map((target) => {
        const source = wires[target];
        return <li key={target}>
          {source ? <><code>{fieldPath(source)}</code><ArrowRight size={13} aria-hidden="true" /><code>{target}</code>
            <Button className="icon-button" variant="quiet" aria-label={'Remove ' + target + ' wire'} onClick={() => {
              inputs.current[target]?.focus();
              setWire(target, null);
              setAnnouncement(target + ' wire removed.');
            }}><Trash2 size={15} aria-hidden="true" /></Button></> :
            <><code>{target}</code><span className="muted">Unconnected</span></>}
        </li>;
      })}
    </ul>
  </Panel>;
}

function Inspector({ selected, draft, setWire, setLabel }: {
  selected: TaskId; draft: Draft; setWire: (target: Channel, source: Channel | null) => void; setLabel: (value: string) => void;
}) {
  const task = tasks.find((item) => item.id === selected)!;
  return <Panel className="inspector-panel" title="Task inspector" icon={<SlidersHorizontal size={17} />}>
    <div className="inspector-title"><h3>{task.name}</h3><p className="mono small muted">{task.id}</p></div>
    <p className="small muted">{task.description}</p>
    {selected === 'sales_by_channel' ? <div className="stack">
      <Status>Read-only source</Status>
      <label className="field">Source reference<input value="shared/sales_by_channel" readOnly /></label>
      <dl className="key-values"><dt>Online</dt><dd>{channels.online}</dd><dt>Retail</dt><dd>{channels.retail}</dd></dl>
    </div> : <div className="stack">
      <label className="field">Result label<input value={draft.resultLabel} maxLength={42}
        onChange={(event) => setLabel(event.target.value)} /></label>
      {fields.map((field) => <label className="field" key={field}>
        {field === 'online' ? 'Online input field' : 'Retail input field'}
        <select value={draft.wires[field] ?? ''} onChange={(event) => {
          const value = event.target.value;
          setWire(field, value === 'online' || value === 'retail' ? value : null);
        }}>
          <option value="">Unconnected</option>
          <option value="online">Sales › Online</option><option value="retail">Sales › Retail</option>
        </select>
      </label>)}
    </div>}
  </Panel>;
}

export function Workflow() {
  const [selected, setSelected] = useState<TaskId>('sum_channels');
  const [draft, setDraft] = useState(initialDraft);
  const [saved, setSaved] = useState<Snapshot>({ draft: initialDraft, revision: 3 });
  const [baseRevision, setBaseRevision] = useState(3);
  const [saveMessage, setSaveMessage] = useState('');
  const [stale, setStale] = useState(false);
  const [simulateFailure, setSimulateFailure] = useState(false);
  const [run, setRun] = useState<Run | null>(null);
  const [lastSuccess, setLastSuccess] = useState<Snapshot | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current !== null) clearTimeout(timer.current); }, []);

  const unsaved = hasChanges(draft, saved.draft);
  const running = run?.phase === 'running';
  const savedInputs = readInputs(saved.draft);
  const draftInputs = readInputs(draft);
  const runnable = savedInputs.online !== null && savedInputs.retail !== null;
  const validLabel = draft.resultLabel.trim() !== '';
  const setWire = (target: Channel, source: Channel | null) =>
    setDraft((current) => ({ ...current, wires: { ...current.wires, [target]: source } }));

  function save() {
    if (baseRevision !== saved.revision) {
      setStale(true);
      setSaveMessage('');
      return;
    }
    const revision = saved.revision + 1;
    setSaved({ draft, revision });
    setBaseRevision(revision);
    setSaveMessage('Saved revision ' + revision + '.');
  }

  function startRun(snapshot: Snapshot, fail: boolean) {
    setSimulateFailure(false);
    const attempt: Run = { snapshot, phase: 'running', progress: 10, willFail: fail };
    setRun(attempt);
    const steps = [40, 75, 100];
    function tick(index: number) {
      timer.current = setTimeout(() => {
        const progress = steps[index];
        if (progress === 100) {
          setRun({ ...attempt, progress, phase: attempt.willFail ? 'failed' : 'succeeded' });
          if (!attempt.willFail) setLastSuccess(snapshot);
          timer.current = null;
        } else {
          setRun({ ...attempt, progress });
          tick(index + 1);
        }
      }, 520);
    }
    tick(0);
  }

  const lastInputs = lastSuccess ? readInputs(lastSuccess.draft) : null;

  return <ReferenceSheet name="Workflow" title="Compose and run a workflow"
    description="Configure tasks, map fields and inspect the saved snapshot in a bounded example.">
    <div className="workflow-bar">
      <div className="workflow-identity"><span className="workflow-icon"><Cable size={20} aria-hidden="true" /></span>
        <div><h2 className="mono">sales_forecast</h2><p className="small muted">Synthetic sales · simulated locally</p></div>
      </div>
      <div className="workflow-actions">
        <Status tone={unsaved ? 'warning' : 'neutral'}>{unsaved ? 'Unsaved draft' : 'Draft matches saved'}</Status>
        <Button onClick={save} disabled={!unsaved || !validLabel || stale}><Save size={15} aria-hidden="true" />Save draft</Button>
        <ConfirmDialog title="Run with a shared source?" confirmLabel="Run simulation" disabled={!runnable || running}
          trigger={<><Play size={15} aria-hidden="true" />Run saved</>} onConfirm={() => startRun(saved, simulateFailure)}>
          Revision {saved.revision} reads shared/sales_by_channel using synthetic values. The simulation makes no backend requests and cannot change the shared source.
        </ConfirmDialog>
      </div>
    </div>
    <div className="workbench-grid">
      <Library selected={selected} onSelect={setSelected} />
      <Wiring wires={draft.wires} setWire={setWire} />
      <Inspector selected={selected} draft={draft} setWire={setWire}
        setLabel={(resultLabel) => setDraft((current) => ({ ...current, resultLabel }))} />
    </div>
    <div className="execution-grid">
      <Panel title="Draft and saved state" icon={<GitCommitHorizontal size={17} />}>
        <dl className="key-values state-list">
          <dt>Draft inputs</dt><dd>{draftInputs.online ?? '—'} + {draftInputs.retail ?? '—'}</dd>
          <dt>Saved inputs · r{saved.revision}</dt><dd>{savedInputs.online ?? '—'} + {savedInputs.retail ?? '—'}</dd>
          <dt>Last run</dt><dd>{run ? 'r' + run.snapshot.revision + ' · ' + run.phase : 'None yet'}</dd>
        </dl>
        <p className="small muted">Running uses the saved revision. Draft edits stay here until saved.</p>
        {!validLabel && <p className="small validation" role="alert">Enter a result label before saving.</p>}
        <p className="small muted" role="status">{saveMessage}</p>
        {stale ? <Notice tone="warning" title="Saved revision changed" alert>
          <p>Refresh the baseline to revision {saved.revision}. Your draft edits will remain in place.</p>
          <Button onClick={() => {
            setBaseRevision(saved.revision);
            setStale(false);
            setSaveMessage('Baseline refreshed. Draft kept. Save again to write your edits.');
          }}><RotateCcw size={14} aria-hidden="true" />Refresh baseline</Button>
        </Notice> : <Button variant="quiet" disabled={baseRevision !== saved.revision} onClick={() => {
          setSaved((current) => ({ ...current, revision: current.revision + 1 }));
          setSaveMessage('Simulated a newer saved revision. Your draft is unchanged.');
        }}>Simulate external save</Button>}
      </Panel>
      <Panel title="Run details" icon={<Activity size={17} />}
        aside={<label className="check small"><input type="checkbox" checked={simulateFailure} disabled={running}
          onChange={(event) => setSimulateFailure(event.target.checked)} />Fail next run</label>}>
        {!runnable && <Notice tone="warning" title="Saved inputs are incomplete">Wire both inputs and save the draft to run it.</Notice>}
        {!run && <EmptyState title="No run results">Run the saved revision to see inputs and output.</EmptyState>}
        {run?.phase === 'running' && <RunProgress value={run.progress} />}
        {run?.phase === 'failed' && <Notice tone="danger" title="Simulated source timeout" alert>
          <p>Revision {run.snapshot.revision} did not finish. Retry the same saved snapshot.</p>
          <Button onClick={() => startRun(run.snapshot, false)}><RotateCcw size={14} aria-hidden="true" />Retry simulation</Button>
        </Notice>}
        {lastSuccess && lastInputs?.online != null && lastInputs.retail != null &&
          <div className="run-result" role="status">
            <div><span className="result-label"><Check size={15} aria-hidden="true" />{lastSuccess.draft.resultLabel}</span>
              <p className="small muted">Revision {lastSuccess.revision} · Online {lastInputs.online} + Retail {lastInputs.retail}</p></div>
            <strong className="result-value mono">{lastInputs.online + lastInputs.retail}</strong>
          </div>}
      </Panel>
    </div>
  </ReferenceSheet>;
}
