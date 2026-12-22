import { ArrowDownLeft, ArrowRight, ArrowUpRight, Cable, Trash2 } from 'lucide-react';
import { useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { connections, isForecast, targets, tasks } from './forecast';
import type { Draft, OutputTask, Target, TaskId } from './forecast';
import { Button, Panel } from './primitives';

const transferType = 'application/x-weavem-forecast-output';
const targetLabel = (target: Target) => isForecast(target) ? tasks[target].name + ' · sales' : tasks.combine_totals.name + ' · ' + target;
const accepts = (target: Target, source: OutputTask) => isForecast(target) === (source === 'sample_sales');

function EdgePath({ from, to }: { from: number; to: number }) {
  return <path d={'M0 ' + from + ' C 46 ' + from + ', 54 ' + to + ', 100 ' + to} />;
}

export function ForecastGraph({ draft, selected, onSelect, onWire }: {
  draft: Draft;
  selected: TaskId;
  onSelect: (task: TaskId) => void;
  onWire: (target: Target, source: OutputTask | null) => void;
}) {
  const [armed, setArmed] = useState<OutputTask | null>(null);
  const [announcement, setAnnouncement] = useState('');
  const inputPorts = useRef<Partial<Record<Target, HTMLButtonElement>>>({});
  const edges = connections(draft);

  function connect(target: Target, source: OutputTask) {
    if (!accepts(target, source)) return;
    onWire(target, source);
    setArmed(null);
    setAnnouncement(tasks[source].name + ' connected to ' + targetLabel(target) + '.');
  }

  function output(task: OutputTask) {
    return <button type="button" className="graph-port graph-port--output" draggable
      aria-label={'Output ' + tasks[task].name} aria-pressed={armed === task}
      title={'Output ' + tasks[task].name}
      onClick={() => {
        setArmed(armed === task ? null : task);
        setAnnouncement(armed === task ? 'Connection cancelled.' : tasks[task].name + ' output selected.');
      }}
      onDragStart={(event) => {
        event.dataTransfer.setData(transferType, task);
        event.dataTransfer.effectAllowed = 'link';
        setArmed(task);
      }}
      onDragEnd={() => setArmed(null)}>
      <ArrowUpRight size={14} aria-hidden="true" />
    </button>;
  }

  function input(target: Target) {
    const connected = isForecast(target) ? draft.samples[target] !== null : draft.totals[target] !== null;
    const available = !!armed && accepts(target, armed);
    return <button type="button" className={'graph-port graph-port--input graph-port--' + target}
      ref={(node) => { if (node) inputPorts.current[target] = node; }}
      aria-label={'Input ' + targetLabel(target)} title={'Input ' + targetLabel(target)}
      aria-disabled={!available} data-connected={connected}
      onClick={() => { if (armed) connect(target, armed); }}
      onDragOver={(event) => {
        if (available && event.dataTransfer.types.includes(transferType)) {
          event.preventDefault();
          event.dataTransfer.dropEffect = 'link';
        }
      }}
      onDrop={(event) => {
        const source = event.dataTransfer.getData(transferType);
        if (source !== 'sample_sales' && !isForecast(source)) return;
        event.preventDefault();
        connect(target, source);
      }}>
      <ArrowDownLeft size={14} aria-hidden="true" />
    </button>;
  }

  function node(task: TaskId, detail: string, ports: ReactNode) {
    return <div className={'forecast-node forecast-node--' + task}>
      <button type="button" className="forecast-node-select" aria-pressed={selected === task}
        onClick={() => onSelect(task)}>
        <strong>{tasks[task].name}</strong>
        <small>{detail}</small>
      </button>
      {ports}
    </div>;
  }

  return <Panel className="canvas-panel" title="Connection canvas" icon={<Cable size={17} />}
    aside={<span className="small mono muted">{edges.length} / 4 wired</span>}>
    <div className="wiring" onKeyDown={(event) => {
      if (event.key === 'Escape' && armed) {
        setArmed(null);
        setAnnouncement('Connection cancelled.');
      }
    }}>
      <div className="forecast-graph" aria-label="Sales forecast task graph" role="group">
        {node('sample_sales', '3 sample fields', output('sample_sales'))}
        <svg className="forecast-edges forecast-edges--samples" viewBox="0 0 100 232" preserveAspectRatio="none" aria-hidden="true">
          {draft.samples.forecast_online && <EdgePath from={116} to={55} />}
          {draft.samples.forecast_retail && <EdgePath from={116} to={177} />}
        </svg>
        {node('forecast_online', 'Sales · ' + (draft.samples.forecast_online ?? 'unconnected'), <>
          {input('forecast_online')}{output('forecast_online')}
        </>)}
        {node('forecast_retail', 'Sales · ' + (draft.samples.forecast_retail ?? 'unconnected'), <>
          {input('forecast_retail')}{output('forecast_retail')}
        </>)}
        <svg className="forecast-edges forecast-edges--totals" viewBox="0 0 100 232" preserveAspectRatio="none" aria-hidden="true">
          {draft.totals.online && <EdgePath from={draft.totals.online === 'forecast_online' ? 55 : 177} to={97} />}
          {draft.totals.retail && <EdgePath from={draft.totals.retail === 'forecast_online' ? 55 : 177} to={135} />}
        </svg>
        {node('combine_totals', 'Online + retail', <>{input('online')}{input('retail')}</>)}
      </div>
      <p className="wire-help small muted" role="status">{armed ? 'Choose a compatible input for ' + tasks[armed].name + '. Esc cancels.' :
        'Drag between ports or activate an output and then an input.'}</p>
      <span className="visually-hidden" role="status">{announcement}</span>
    </div>
    <ul className="wire-list" aria-label="Current connections">
      {targets.map((target) => {
        const edge = edges.find(({ to }) => to === target);
        return <li key={target}>
          {edge && <><span>{tasks[edge.from].name} <code>{edge.field}</code></span><ArrowRight size={13} aria-hidden="true" /></>}
          <span>{targetLabel(target)}{!edge && <span className="muted"> · Unconnected</span>}</span>
          {edge && <Button className="icon-button" variant="quiet" aria-label={'Remove wire to ' + targetLabel(target)}
            onClick={() => {
              inputPorts.current[target]?.focus();
              onWire(target, null);
              setAnnouncement('Removed wire to ' + targetLabel(target) + '.');
            }}><Trash2 size={15} aria-hidden="true" /></Button>}
        </li>;
      })}
    </ul>
  </Panel>;
}
