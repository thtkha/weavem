import type { ProjectFlow, RunState } from './types';
import { ResultViewer } from './ResultViewer';

type Snapshot = {
  flowName: string;
  revision: string;
  startedAt?: string | null;
  graph?: ProjectFlow['graph'];
  source?: string | null;
  params?: Record<string, unknown>;
  catalog?: { metadata?: { tasks?: Array<{ taskId?: string }> } };
};

export type RunInspectionRecord = { runId: string; tracking?: 'active' | 'untracked'; snapshot: Snapshot; state?: RunState | null };

type Props = { inspection: RunInspectionRecord | null; savedRevision?: string | null; loading?: boolean; error?: string | null; onClose: () => void };

/** Read-only evidence for a saved flow run; never edits the current draft. */
export function RunInspection({ inspection, savedRevision, loading, error, onClose }: Props) {
  const { snapshot, state } = inspection ?? {};
  const graph = snapshot?.graph;
  const status = state?.status === 'running' && inspection?.tracking === 'untracked'
    ? 'Last observed running (tracking ended)' : state?.status ?? 'Outcome unavailable';
  return <section className="run-inspection" aria-label="Last run">
    <header className="run-heading"><h2>Last run{snapshot ? ` · ${snapshot.flowName}` : ''}</h2><button className="icon-button" aria-label="Close last run" onClick={onClose}>×</button></header>
    {loading && <p role="status">Loading last run…</p>}
    {error && <p role="alert">{error}</p>}
    {!snapshot && !loading && !error && <p>No recorded run for this flow.</p>}
    {snapshot && <>
      <dl className="run-identifiers">
        <div><dt>Executed revision</dt><dd><code>{snapshot.revision}</code></dd></div>
        <div><dt>Run ID</dt><dd><code>{inspection?.runId}</code></dd></div>
        <div><dt>Status</dt><dd className={`run-label ${state?.status ?? ''}`}>{status}</dd></div>
      </dl>
      {savedRevision && snapshot.revision !== savedRevision && <p className="field-help">The project has a newer or different saved revision.</p>}
      <section aria-label="Flow result"><h3>Result</h3><ResultViewer value={state?.resultValue} fallback={state?.result} /></section>
      {state?.error && <p role="alert">{state.error}</p>}
      {state?.errorDetails && <pre>{JSON.stringify(state.errorDetails, null, 2)}</pre>}
      <details><summary>Execution inputs</summary><pre>{JSON.stringify(snapshot.params ?? {}, null, 2)}</pre></details>
      {graph && <details><summary>Executed tasks ({graph.nodes.length})</summary><ol>{graph.nodes.map((node) => <li key={node.id}><strong>{node.id}</strong> · <code>{node.taskKey}</code><br /><code>{JSON.stringify(node.parameters)}</code><p>{state?.nodes?.[node.id]?.status ?? 'Unknown'}</p><ResultViewer value={state?.nodes?.[node.id]?.value} fallback={state?.nodes?.[node.id]?.preview} />{state?.nodes?.[node.id]?.error && <p>{state.nodes[node.id].error}</p>}</li>)}</ol></details>}
      {graph && <details><summary>Executed connections</summary><pre>{JSON.stringify(graph.edges, null, 2)}</pre></details>}
      {state?.logs && <details><summary>Run log</summary><pre>{state.logs}</pre></details>}
      {snapshot.source && <details><summary>Executed source</summary><pre>{snapshot.source}</pre></details>}
    </>}
  </section>;
}
