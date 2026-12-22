import { useRef, useState } from 'react';
import type { JsonValue, ParameterHint, ValuePreview } from './types';
import { Button } from './components/Button';

type Path = Array<string | number>;
export function observedPaths(value: JsonValue, path: Path = [], depth = 0): Path[] {
  if (depth >= 6 || value === null || typeof value !== 'object') return [];
  return Object.entries(value).slice(0, 100).flatMap(([key, child]) => {
    const next = [...path, Array.isArray(value) ? Number(key) : key];
    return [next, ...observedPaths(child, next, depth + 1)];
  }).slice(0, 100);
}
function declaredPaths(fields: ParameterHint[], path: Path = [], depth = 0): Path[] {
  if (depth >= 6) return [];
  return fields.flatMap((field) => { const next = [...path, field.name]; return [next, ...declaredPaths(field.fields ?? [], next, depth + 1)]; }).slice(0, 100);
}
function fieldLabel(path: Path): string {
  return path.map((part, index) => {
    if (typeof part === 'string' && /^[A-Za-z_]\w*$/.test(part)) return index ? `.${part}` : part;
    return `[${JSON.stringify(part)}]`;
  }).join('');
}

export function FieldMapping({ path, fields = [], observed, route, selectId, disabled, onApply }: {
  path?: Path; fields?: ParameterHint[]; observed?: ValuePreview; route?: string; selectId?: string;
  disabled: boolean; onApply: (path: Path) => void;
}) {
  const [text, setText] = useState(JSON.stringify(path ?? []));
  const [error, setError] = useState('');
  const [advanced, setAdvanced] = useState(false);
  const disclosure = useRef<HTMLElement>(null);
  const current = JSON.stringify(path ?? []);
  const declared = declaredPaths(fields);
  const recognized = new Set(declared.map((item) => JSON.stringify(item)));
  const observedFields = observed?.kind === 'json' && !observed.truncated && observed.value !== undefined
    ? observedPaths(observed.value).filter((item) => !recognized.has(JSON.stringify(item))) : [];
  const listed = current === '[]' || recognized.has(current) || observedFields.some((item) => JSON.stringify(item) === current);
  const closeAdvanced = () => { setAdvanced(false); setText(current); setError(''); };
  const apply = () => {
    try {
      const parsed: unknown = JSON.parse(text);
      if (!Array.isArray(parsed) || parsed.length > 32 || parsed.some((part) => typeof part !== 'string' && !(typeof part === 'number' && Number.isSafeInteger(part) && part >= 0))) throw new Error('Use an array of string keys or non-negative integer indexes.');
      onApply(parsed as Path);
      setAdvanced(false);
      setError('');
      disclosure.current?.focus();
    } catch (cause) { setError(cause instanceof Error ? cause.message : String(cause)); }
  };
  return <section aria-label="Upstream field mapping">
    <label>{route ? <strong>{route}</strong> : 'Upstream field'}<select id={selectId} aria-label={route ? `Upstream field · ${route}` : 'Upstream field'} disabled={disabled} value={current} onChange={(event) => {
      const next = JSON.parse(event.target.value) as Path;
      onApply(next);
      setText(JSON.stringify(next));
      setError('');
    }}>
      <option value="[]">Whole result</option>
      {!listed && <option value={current}>{fieldLabel(path ?? [])} (custom path, unknown)</option>}
      {!!declared.length && <optgroup label="Recognized">{declared.map((item) => <option key={JSON.stringify(item)} value={JSON.stringify(item)}>{fieldLabel(item)}</option>)}</optgroup>}
      {!!observedFields.length && <optgroup label="Observed">{observedFields.map((item) => <option key={JSON.stringify(item)} value={JSON.stringify(item)}>{fieldLabel(item)}</option>)}</optgroup>}
    </select></label>
    {!!observedFields.length && <p className="field-help">Observed in the last run. Fields can vary between runs.</p>}
    {!declared.length && !observedFields.length && <p className="field-help">Output fields unknown.{observed?.truncated ? ' The recorded result was truncated.' : ''}</p>}
    <details open={advanced} onToggle={(event) => {
      if (event.currentTarget.open && !advanced) { setText(current); setAdvanced(true); }
      else if (!event.currentTarget.open && advanced) closeAdvanced();
    }}>
      <summary ref={disclosure}>Advanced field path</summary>
      {advanced && <div className="advanced-path">
        <label>Field path (JSON)<input aria-label="Upstream field path" aria-invalid={Boolean(error)} disabled={disabled} value={text} onChange={(event) => setText(event.target.value)} placeholder={'["customer", "email"]'} /></label>
        <p className="field-help">Use string keys or non-negative indexes. [] passes the whole result.</p>
        {error && <p role="alert">{error}</p>}
        <div className="feedback-actions"><Button disabled={disabled} onClick={apply}>Apply field path</Button><Button onClick={() => { closeAdvanced(); disclosure.current?.focus(); }}>Cancel</Button></div>
      </div>}
    </details>
  </section>;
}
