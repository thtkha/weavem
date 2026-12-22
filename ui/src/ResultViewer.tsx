import { useState } from 'react';
import type { JsonObject, JsonValue, ValuePreview } from './types';
import { readableName } from './displayNames';

type Props = { value?: ValuePreview; fallback?: string; summary?: boolean };

function isObject(value: JsonValue): value is JsonObject {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function Tree({ value }: { value: JsonValue }) {
  if (Array.isArray(value)) return <details open><summary>List ({value.length})</summary><ol className="result-tree">{value.map((item, index) => <li key={index}><Tree value={item} /></li>)}</ol></details>;
  if (isObject(value)) return <details open><summary>Object ({Object.keys(value).length} fields)</summary><dl className="result-tree">{Object.entries(value).map(([key, item]) => <div key={key}><dt>{key}</dt><dd><Tree value={item} /></dd></div>)}</dl></details>;
  return <code>{JSON.stringify(value)}</code>;
}

function briefValue(value: JsonValue): string {
  if (Array.isArray(value)) return `${value.length} ${value.length === 1 ? 'item' : 'items'}`;
  if (isObject(value)) {
    const count = Object.keys(value).length;
    return `${count} ${count === 1 ? 'field' : 'fields'}`;
  }
  if (typeof value === 'string') return value.length > 100 ? `${value.slice(0, 100)}…` : value || 'Empty string';
  return String(value);
}

function ResultSummary({ value }: { value: JsonValue }) {
  const groups: string[] = [];
  let contents = value;
  for (let depth = 0; depth < 3 && isObject(contents); depth++) {
    const entries = Object.entries(contents);
    if (entries.length !== 1 || !isObject(entries[0][1])) break;
    groups.push(readableName(entries[0][0]));
    contents = entries[0][1];
  }
  const fields = isObject(contents) ? Object.entries(contents).slice(0, 8) : [];
  return <div className="result-summary">
    {groups.length > 0 && <p className="result-group-name">{groups.join(' / ')}</p>}
    {fields.length > 0 ? <dl className="result-metrics">
      {fields.map(([name, item]) => <div key={name}><dt title={name}>{readableName(name) || 'Empty key'}</dt><dd>{briefValue(item)}</dd></div>)}
    </dl> : <p className="result-value">{briefValue(contents)}</p>}
  </div>;
}

export function ResultTable({ rows }: { rows: JsonObject[] }) {
  const keys = [...new Set(rows.flatMap((row) => Object.keys(row)))];
  return <table className="result-table"><thead><tr>{keys.map((key) => <th key={key}>{key}</th>)}</tr></thead><tbody>
    {rows.map((row, index) => <tr key={index}>{keys.map((key) => <td key={key}>{Object.hasOwn(row, key) ? <Tree value={row[key]} /> : <span className="field-help">Missing field</span>}</td>)}</tr>)}
  </tbody></table>;
}

/** Displays only the bounded, server-provided result envelope. */
export function ResultViewer({ value, fallback, summary }: Props) {
  const [table, setTable] = useState(false);
  if (!value) return fallback ? <pre className="result-viewer">{fallback}</pre> : null;
  if (value.kind === 'json' && value.value !== undefined) {
    const data = value.value;
    const rows = Array.isArray(data) && data.every(isObject) ? data : null;
    const fullResult = <section className="result-viewer" aria-label="Structured result">{rows && <button type="button" onClick={() => setTable((current) => !current)}>{table ? "Tree view" : "Table view"}</button>}{rows && table ? <ResultTable rows={rows} /> : <Tree value={data} />}</section>;
    return <>
      {summary ? <><ResultSummary value={data} /><details><summary>Full result</summary>{fullResult}</details></> : fullResult}
      {value.truncated && <small>Preview truncated.</small>}
    </>;
  }
  return <pre className="result-viewer">{value.preview}{value.truncated ? '\\n[truncated]' : ''}</pre>;
}
