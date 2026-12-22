import {
  Activity, Box, Database, GitCommitHorizontal, Play, RotateCcw, Save, Search, SlidersHorizontal,
} from 'lucide-react';
import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { Dispatch, SetStateAction } from 'react';
import { ForecastGraph } from './ForecastGraph';
import { UnknownOutputExample } from './UnknownOutputExample';
import {
  fields, forecastTasks, hasChanges, initialDraft, isForecast, runForecast, sampleSales, siblingFlow,
  sourceFields, sourcePath, taskIdentifier, taskIds, taskPin, tasks, taskVersion, validateDraft,
} from './forecast';
import type { Draft, OutputTask, Snapshot, SourceField, Target, TaskId } from './forecast';
import { Button, ConfirmDialog, EmptyState, Notice, Panel, ReferenceSheet, RunProgress, Status } from './primitives';

type Run = { snapshot: Snapshot; attempt: number; phase: 'running' | 'failed' | 'succeeded'; progress: number };

function Library({ selected, onSelect }: { selected: TaskId; onSelect: (id: TaskId) => void }) {
  const [query, setQuery] = useState('');
  const term = query.trim().toLowerCase();
  const matches = taskIds.filter((id) =>
    [tasks[id].name, taskIdentifier(id), tasks[id].category].some((value) => value.toLowerCase().includes(term)),
  );
  return <Panel className="library-panel" title="Task library" icon={<Box size={17} />}>
    <label className="search-field">
      <Search size={16} aria-hidden="true" />
      <input type="search" aria-label="Search tasks" placeholder="Search tasks" value={query} onChange={(event) => setQuery(event.target.value)} />
    </label>
    <div className="library-list" aria-label="Matching tasks" role="group">
      {matches.map((id) => <button key={id} type="button" className="task-choice"
        aria-pressed={selected === id} onClick={() => onSelect(id)}>
        {id === 'sample_sales' ? <Database size={16} aria-hidden="true" /> : <SlidersHorizontal size={16} aria-hidden="true" />}
        <span><strong>{tasks[id].name}</strong><small>{tasks[id].category} · {id === 'forecast_retail' ? 'Pinned' : 'Local'}</small></span>
      </button>)}
      {!matches.length && <EmptyState title="No matching tasks">Try a task name or ID.</EmptyState>}
    </div>
    <p className="small muted" role="status">{matches.length} of {taskIds.length} tasks</p>
  </Panel>;
}

function Inspector({ selected, draft, onEdit }: {
  selected: TaskId; draft: Draft; onEdit: Dispatch<SetStateAction<Draft>>;
}) {
  const [fieldsKnown, setFieldsKnown] = useState(true);
  const task = tasks[selected];
  const pinned = selected === 'forecast_retail';
  const growth = isForecast(selected) ? draft.growth[selected] : null;
  const invalidGrowth = growth === null || !Number.isInteger(growth) || growth < -100 || growth > 100;
  return <Panel className="inspector-panel" title="Task inspector" icon={<SlidersHorizontal size={17} />}>
    <div className="inspector-title">
      <h3>{task.name}</h3><p className="mono small muted">{taskIdentifier(selected)}</p>
    </div>
    <p className="small muted">{task.description}</p>
    <div className="inline-group">
      <Status tone={pinned ? 'info' : 'neutral'}>{pinned ? 'Pinned fixture' : 'Local · unpinned'}</Status>
      <code className="small muted">{taskVersion}</code>
    </div>
    {pinned && <details className="pin-details"><summary>Pin provenance</summary>
      <p className="small muted">Synthetic release ID</p><code>{taskPin}</code>
    </details>}
    {selected === 'sample_sales' && <div className="stack">
      <Status>Read-only sample data</Status>
      <dl className="key-values">
        {sourceFields.map((field) => <div className="key-value-pair" key={field}><dt>{field}</dt><dd>{sampleSales[field]}</dd></div>)}
      </dl>
      <p className="small muted">Outputs feed Forecast online and Forecast retail. Current mappings appear in the canvas.</p>
    </div>}
    {isForecast(selected) && <div className="stack">
      <label className="check small"><input type="checkbox" checked={fieldsKnown} onChange={(event) => setFieldsKnown(event.target.checked)} />Show sample fields</label>
      {fieldsKnown ? <label className="field">
        <span>Sample sales → <code>sales</code> (required)</span>
        <select value={draft.samples[selected] ?? ''} aria-describedby="sample-source-help" onChange={(event) => {
          const field = sourceFields.find((value) => value === event.target.value) ?? null;
          onEdit((current) => ({ ...current, samples: { ...current.samples, [selected]: field } }));
        }}>
          <option value="">Unconnected</option>
          {sourceFields.map((field) => <option key={field} value={field}>{field} · {sampleSales[field]}</option>)}
          <option value="whole-result" disabled>Whole result · object</option>
        </select>
      </label> : <div className="small">
        <strong>Output fields unknown</strong>
        <p>Current mapping: <code>{draft.samples[selected] ?? 'Unconnected'}</code> → <code>sales</code></p>
      </div>}
      <p id="sample-source-help" className="small muted">The <code>sales</code> input takes one number. {fieldsKnown ? 'Fields are from a synthetic sample.' : 'Show sample fields to choose a numeric field.'}</p>
      <label className="field">Growth (units)
        <input type="number" min={-100} max={100} step={1} value={growth ?? ''}
          aria-invalid={invalidGrowth} aria-describedby={invalidGrowth ? 'growth-error' : undefined}
          onChange={(event) => {
            const value = Number.isFinite(event.target.valueAsNumber) ? event.target.valueAsNumber : null;
            onEdit((current) => ({ ...current, growth: { ...current.growth, [selected]: value } }));
          }} />
      </label>
      {invalidGrowth && <p id="growth-error" className="small validation">Enter a whole number from −100 to 100.</p>}
    </div>}
    {selected === 'combine_totals' && <div className="stack">
      <p className="small muted">Forecast outputs are numbers. Whole result binds the output without needing field details.</p>
      {fields.map((field) => <label className="field" key={field}>
        <span>{field} input (required)</span>
        <select value={draft.totals[field] ?? ''} onChange={(event) => {
          const value = event.target.value;
          onEdit((current) => ({ ...current, totals: { ...current.totals, [field]: isForecast(value) ? value : null } }));
        }}>
          <option value="">Unconnected</option>
          {forecastTasks.map((taskId) => <option key={taskId} value={taskId}>{tasks[taskId].name} · Whole result</option>)}
        </select>
      </label>)}
    </div>}
  </Panel>;
}

function RunResult({ run }: { run: Run }) {
  const result = runForecast(run.snapshot.draft);
  if (!result) return null;
  const { draft, revision } = run.snapshot;
  return <div className="run-inspection">
    <div className="run-result" role="status">
      <div><strong>Last successful result</strong><p className="small muted">Revision {revision} · Attempt {run.attempt}</p></div>
      <dl className="forecast-result-values">
        <div><dt>Online</dt><dd>{result.online}</dd></div>
        <div><dt>Retail</dt><dd>{result.retail}</dd></div>
        <div><dt>Total</dt><dd className="result-value">{result.total}</dd></div>
      </dl>
    </div>
    <details className="run-task-details">
      <summary>4 completed tasks and executed mappings</summary>
      <dl className="key-values small">
        <div className="key-value-pair">
          <dt>Sample sales</dt><dd>{sourceFields.map((field) => field + ' ' + sampleSales[field]).join(' · ')}</dd>
        </div>
        {forecastTasks.map((task) => <div className="key-value-pair" key={task}>
          <dt>{tasks[task].name}</dt><dd>{draft.samples[task]} → sales · {result.forecast[task]}</dd>
        </div>)}
        <div className="key-value-pair"><dt>Combine totals</dt><dd>{result.online} + {result.retail} = {result.total}</dd></div>
      </dl>
    </details>
  </div>;
}

export function Workflow() {
  const [selected, setSelected] = useState<TaskId>('forecast_online');
  const [draft, setDraft] = useState(initialDraft);
  const [saved, setSaved] = useState<Snapshot>({ draft: initialDraft, revision: 3, sourceNote: 'Initial example' });
  const [baseRevision, setBaseRevision] = useState(3);
  const [saveMessage, setSaveMessage] = useState('');
  const [stale, setStale] = useState(false);
  const [simulateFailure, setSimulateFailure] = useState(false);
  const [run, setRun] = useState<Run | null>(null);
  const [lastSuccess, setLastSuccess] = useState<Run | null>(null);
  const runHeading = useRef<HTMLHeadingElement>(null);
  const draftHeading = useRef<HTMLHeadingElement>(null);
  const attempt = run?.attempt;
  useLayoutEffect(() => {
    if (attempt) runHeading.current?.focus();
  }, [attempt]);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  useEffect(() => () => { if (timer.current !== null) clearTimeout(timer.current); }, []);

  const unsaved = hasChanges(draft, saved.draft);
  const running = run?.phase === 'running';
  const issues = validateDraft(draft);

  function wire(target: Target, source: OutputTask | null) {
    setDraft((current) => {
      if (isForecast(target)) {
        const sample = source ? (current.samples[target] ?? initialDraft.samples[target]) : null;
        return { ...current, samples: { ...current.samples, [target]: sample } };
      }
      return { ...current, totals: { ...current.totals, [target]: source === 'sample_sales' ? null : source } };
    });
  }

  function canSave() {
    if (validateDraft(draft).length) return false;
    if (baseRevision !== saved.revision) {
      draftHeading.current?.focus();
      setStale(true);
      setSaveMessage('');
      return false;
    }
    return true;
  }

  function save() {
    if (!canSave()) return;
    draftHeading.current?.focus();
    const revision = saved.revision + 1;
    setSaved({ ...saved, draft, revision });
    setBaseRevision(revision);
    setSaveMessage('Saved revision ' + revision + '.');
  }

  function reopen() {
    draftHeading.current?.focus();
    setDraft(saved.draft);
    setBaseRevision(saved.revision);
    setStale(false);
    setSaveMessage('Reopened saved revision ' + saved.revision + '.');
  }

  function startRun(snapshot: Snapshot, fail: boolean) {
    if (running || validateDraft(snapshot.draft).length) return;
    setSimulateFailure(false);
    const attempt: Run = { snapshot, attempt: (run?.attempt ?? 0) + 1, phase: 'running', progress: 10 };
    setRun(attempt);
    const steps = [40, 75, 100];
    function tick(index: number) {
      timer.current = setTimeout(() => {
        const progress = steps[index];
        if (progress === 100) {
          const finished = { ...attempt, progress, phase: fail ? 'failed' as const : 'succeeded' as const };
          setRun(finished);
          if (!fail) setLastSuccess(finished);
          timer.current = null;
        } else {
          setRun({ ...attempt, progress });
          tick(index + 1);
        }
      }, 520);
    }
    tick(0);
  }

  return <ReferenceSheet name="Workflow" title="Compose and run a workflow"
    description="Change Forecast online’s sales field from previous_online to online, then save the draft and run the saved forecast.">
    <div className="workflow-bar">
      <div className="workflow-identity"><span className="workflow-icon"><GitCommitHorizontal size={20} aria-hidden="true" /></span>
        <div><h2 className="mono">sales_forecast</h2><p className="small muted">Offline simulation · synthetic data</p></div>
      </div>
      <div className="workflow-actions">
        <Status tone={unsaved ? 'warning' : 'success'}>{unsaved ? 'Unsaved browser draft' : 'Draft matches saved'}</Status>
        <ConfirmDialog title="Save changes to a shared source?" confirmLabel="Save revision" variant="secondary"
          trigger={<><Save size={15} aria-hidden="true" />Save draft</>} beforeOpen={canSave}
          disabled={!unsaved || !!issues.length || stale} onConfirm={save}>
          In the editor, saving edits <code>{sourcePath}</code>, also used by <code>{siblingFlow}</code>.
          This example saves a revision in browser memory. If you cancel, your draft stays here.
        </ConfirmDialog>
        <ConfirmDialog title="Run with a shared source?" confirmLabel="Run simulation" disabled={running}
          trigger={<><Play size={15} aria-hidden="true" />Run saved r{saved.revision}</>} onConfirm={() => startRun(saved, simulateFailure)}>
          Revision {saved.revision} models <code>{sourcePath}</code>, a source also used by <code>{siblingFlow}</code>.
          This simulation reads the saved snapshot in memory. It cannot change the source or the sibling flow.
        </ConfirmDialog>
      </div>
    </div>
    <div className="workbench-grid">
      <Library selected={selected} onSelect={setSelected} />
      <ForecastGraph draft={draft} selected={selected} onSelect={setSelected} onWire={wire} />
      <Inspector selected={selected} draft={draft} onEdit={setDraft} />
    </div>
    <div className="execution-grid">
      <Panel title="Draft and saved state" headingRef={draftHeading} icon={<GitCommitHorizontal size={17} />}>
        <dl className="key-values state-list">
          <div className="key-value-pair"><dt>Online field · draft</dt><dd>{draft.samples.forecast_online ?? 'Unconnected'}</dd></div>
          <div className="key-value-pair"><dt>Online field · saved r{saved.revision}</dt><dd>{saved.draft.samples.forecast_online ?? 'Unconnected'}</dd></div>
          <div className="key-value-pair"><dt>Last run</dt><dd>{run ? 'r' + run.snapshot.revision + ' · ' + run.phase : 'None yet'}</dd></div>
        </dl>
        {!!issues.length && <div role="status" className="small validation"><strong>Draft cannot be saved</strong>
          <ul>{issues.map((issue) => <li key={issue}>{issue}</li>)}</ul>
          <p>Run saved still uses revision {saved.revision}.</p>
        </div>}
        <p className="small muted" role="status">{saveMessage}</p>
        {stale ? <Notice tone="warning" title="Saved revision changed" alert>
          <p><code>{sourcePath}</code> is at r{saved.revision}. Another simulated workspace updated the source note to “{saved.sourceNote}”. The draft still uses r{baseRevision} as its baseline.</p>
          <ConfirmDialog title="Refresh saved baseline?" trigger="Compare changes" confirmLabel="Keep draft and refresh"
            onConfirm={() => {
              draftHeading.current?.focus();
              setBaseRevision(saved.revision);
              setStale(false);
              setSaveMessage('Your draft is safe. Save it when you’re ready to apply your edits to the current revision.');
            }}>
            <dl className="key-values conflict-comparison">
              <div className="key-value-pair"><dt>Draft online field</dt><dd>{draft.samples.forecast_online ?? 'Unconnected'}</dd></div>
              <div className="key-value-pair"><dt>Saved online field · r{saved.revision}</dt><dd>{saved.draft.samples.forecast_online}</dd></div>
              <div className="key-value-pair"><dt>Competing source note</dt><dd>{saved.sourceNote}</dd></div>
            </dl>
            <p>Keep your edits and use r{saved.revision} for the next save. No edits are saved here.</p>
          </ConfirmDialog>
        </Notice> : <div className="inline-group">
          <Button variant="quiet" disabled={baseRevision !== saved.revision} onClick={() => {
            setSaved((current) => ({ ...current, revision: current.revision + 1, sourceNote: 'Reviewed by another workspace' }));
            setSaveMessage('Simulated a newer saved revision. Your draft is unchanged.');
          }}>Simulate external save</Button>
          <ConfirmDialog title="Reopen saved revision?" trigger="Reopen saved" confirmLabel="Replace draft" variant="danger"
            disabled={!unsaved} onConfirm={reopen}>
            Replace the browser draft with saved revision {saved.revision}.
          </ConfirmDialog>
        </div>}
        <p className="small muted">Shared source <code>{sourcePath}</code> · also used by <code>{siblingFlow}</code>.</p>
        <details className="source-details"><summary>Saved source and headless execution</summary>
          <p>In the editor, Save updates editable Python in <code>{sourcePath}</code>. This example models a file shared with <code>{siblingFlow}</code>.</p>
          <p>Saved source note: {saved.sourceNote}.</p>
          <p>From the same project, <code>weavem flow run sales_forecast</code> executes that saved Python headlessly. Run records link outputs to the revision they used.</p>
          <p>The gallery keeps revisions in browser memory and resets them on reload.</p>
        </details>
      </Panel>
      <Panel title="Run details" headingRef={runHeading} icon={<Activity size={17} />}
        aside={<label className="check small"><input type="checkbox" checked={simulateFailure} disabled={running}
          onChange={(event) => setSimulateFailure(event.target.checked)} />Fail next run</label>}>
        {!run && <EmptyState title="No run results">Run the saved revision to see inputs and output.</EmptyState>}
        {run?.phase === 'running' && <RunProgress value={run.progress} />}
        {run?.phase === 'failed' && <Notice tone="danger" title="Simulated source timeout" alert>
          <p>Sample sales stopped attempt {run.attempt} for revision {run.snapshot.revision}. Retry uses that same snapshot.</p>
          <Button onClick={() => startRun(run.snapshot, false)}><RotateCcw size={14} aria-hidden="true" />Retry simulation</Button>
        </Notice>}
        {lastSuccess && <RunResult run={lastSuccess} />}
      </Panel>
    </div>
    <UnknownOutputExample />
  </ReferenceSheet>;
}
