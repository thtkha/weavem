import { useId, type ChangeEvent, type ReactNode, type Ref } from 'react';
import type { FlowSummary } from '../types';
import { Button } from './Button';
import { parseParameters } from '../model';

export type EditorToolbarProps = {
  busy: boolean; isProjectFlow: boolean; canEdit: boolean; flowName: string;
  onFlowNameChange: (name: string) => void; onFlowNameBlur?: () => void; onNew: () => void; onImportMetadata: () => void;
  onOpenFlow: (name: string) => void; flows: readonly FlowSummary[]; onSave: () => void; onSaveAs: () => void;
  openFlowRef?: Ref<HTMLSelectElement>;
  onOpenDraft: () => void; onExportDraft: () => void; onConnectProject: () => void; connected: boolean;
  canUndo: boolean; canRedo: boolean; canCopy: boolean; canPaste: boolean;
  onUndo: () => void; onRedo: () => void; onCopy: () => void; onPaste: () => void;
  runParameters: string; onRunParametersChange: (value: string) => void; canRun: boolean; runControl: ReactNode;
  icons?: Partial<Record<'plus' | 'file' | 'folder' | 'download' | 'undo' | 'redo' | 'copy' | 'paste' | 'refresh', ReactNode>>;
};
function icon(icons: EditorToolbarProps['icons'], name: keyof NonNullable<EditorToolbarProps['icons']>): ReactNode {
  if (icons?.[name]) return icons[name];
  const paths: Record<string, string> = {
    undo: 'M9 5 4 10l5 5M4 10h9a6 6 0 0 1 0 12',
    redo: 'm15 5 5 5-5 5m5-5h-9a6 6 0 0 0 0 12',
    copy: 'M9 9h12v12H9zM5 15H3V3h12v2',
    paste: 'M8 5H5v17h14V5h-3M8 2h8v6H8z',
    refresh: 'M20 8a8 8 0 1 0 0 8m0-13v6h-6',
  };
  return <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d={paths[name] ?? paths.copy} /></svg>;
}

function RunParameters({ value, onChange, disabled }: { value: string; onChange: (value: string) => void; disabled: boolean }) {
  const help = useId();
  let count = 0;
  let error: string | null = null;
  try { count = Object.keys(parseParameters(value)).length; }
  catch (cause) { error = cause instanceof Error ? cause.message : String(cause); }
  return <details className="run-settings">
    <summary>Run parameters{error ? <span className="run-settings-count invalid">Check JSON</span> : count > 0 && <span className="run-settings-count">{count} set</span>}</summary>
    <div className="run-settings-content">
      <label className="field"><span>Arguments for this run</span>
        <textarea aria-label="Run parameters JSON" aria-describedby={help} aria-invalid={Boolean(error)}
          disabled={disabled} value={value} onChange={(event) => onChange(event.target.value)} spellCheck={false} rows={5} />
      </label>
      <p id={help} className={error ? 'parameter-error' : 'field-help'} role={error ? 'alert' : undefined}>
        {error ?? 'Enter a JSON object of keyword arguments. These values apply to execution only.'}
      </p>
    </div>
  </details>;
}

/** Presentational toolbar; its host owns persistence, dialogs, shortcuts, and execution. */
export function EditorToolbar(props: EditorToolbarProps) {
  const { busy, isProjectFlow, canEdit, flowName, onFlowNameChange, onNew, onImportMetadata, onOpenFlow, flows, onSave, onSaveAs, onOpenDraft, onExportDraft, onConnectProject, connected, canUndo, canRedo, canCopy, canPaste, onUndo, onRedo, onCopy, onPaste, runParameters, onRunParametersChange, canRun, runControl, icons } = props;
  const disabledFlowEdit = busy || !canEdit;
  return <div className="editor-toolbar" role="group" aria-label="Flow actions">
    <section className="toolbar-group toolbar-group-flow" aria-label="Flow authoring">
      <label className="toolbar-flow-name" onBlur={props.onFlowNameBlur}><span>Flow name</span><input aria-label="Flow name" disabled={disabledFlowEdit} value={flowName} onChange={(event: ChangeEvent<HTMLInputElement>) => onFlowNameChange(event.target.value)} /></label>
      <Button disabled={busy || !canEdit} onClick={onNew}>{icon(icons, 'plus')} {isProjectFlow ? 'New flow' : 'New draft'}</Button>
      <label className="flow-picker"><span className="visually-hidden">Open project flow</span><select ref={props.openFlowRef} aria-label="Open project flow" disabled={busy || !isProjectFlow || flows.length === 0} value="" onChange={(event) => { if (event.target.value) onOpenFlow(event.target.value); }}><option value="">Open flow…</option>{flows.map((item) => <option key={item.name} value={item.name}>{item.name}{item.editable ? '' : ' (source only)'}</option>)}</select></label>
      <Button variant="secondary" disabled={disabledFlowEdit || !isProjectFlow} onClick={onSave}>{icon(icons, 'file')} Save</Button>
      <Button disabled={disabledFlowEdit || !isProjectFlow} onClick={onSaveAs}>{icon(icons, 'copy')} Save as</Button>
    </section>
    <section className="toolbar-group toolbar-group-edit" aria-label="Edit history">
      <Button aria-label="Undo" title="Undo (Ctrl/Cmd+Z)" disabled={busy || !canUndo} onClick={onUndo}>{icon(icons, 'undo')} Undo</Button>
      <Button aria-label="Redo" title="Redo (Ctrl/Cmd+Shift+Z)" disabled={busy || !canRedo} onClick={onRedo}>{icon(icons, 'redo')} Redo</Button>
      <Button aria-label="Copy selection" title="Copy selection (Ctrl/Cmd+C)" disabled={busy || !canCopy} onClick={onCopy}>{icon(icons, 'copy')} Copy</Button>
      <Button aria-label="Paste selection" title="Paste selection (Ctrl/Cmd+V)" disabled={busy || !canPaste} onClick={onPaste}>{icon(icons, 'paste')} Paste</Button>
    </section>
    <details className="toolbar-overflow"><summary aria-label="More flow actions">More</summary><div className="toolbar-overflow-menu" onClick={(event) => {
      if (!(event.target instanceof Element) || !event.target.closest('button:not(:disabled)')) return;
      const menu = event.currentTarget.closest('details');
      if (menu) { menu.open = false; menu.querySelector('summary')?.focus(); }
    }}><Button disabled={busy} onClick={onImportMetadata}>{icon(icons, 'file')} Import metadata</Button><Button disabled={busy} onClick={onOpenDraft}>{icon(icons, 'folder')} Open draft</Button><Button onClick={onExportDraft}>{icon(icons, 'download')} Export draft</Button><Button disabled={busy} onClick={onConnectProject}>{icon(icons, 'refresh')} {connected ? 'Refresh project' : 'Connect project'}</Button></div></details>
    <section className="toolbar-group toolbar-group-run" aria-label="Flow execution"><RunParameters value={runParameters} onChange={onRunParametersChange} disabled={busy || !isProjectFlow} /><div className="run-actions" aria-disabled={!canRun && !busy}>{runControl}</div></section>
  </div>;
}
