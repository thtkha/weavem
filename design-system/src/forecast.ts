export const tasks = [
  { id: 'sales_by_channel', name: 'Sales by channel', category: 'Source', description: 'Read synthetic online and retail totals.' },
  { id: 'sum_channels', name: 'Sum channels', category: 'Transform', description: 'Add online and retail channel totals.' },
] as const;

export const channels = { online: 14, retail: 9 };
export type Channel = keyof typeof channels;
export type TaskId = typeof tasks[number]['id'];
export type Wires = Record<Channel, Channel | null>;

export const fields = Object.keys(channels) as Channel[];
export const initialWires: Wires = { online: 'online', retail: 'retail' };
export const fieldPath = (field: Channel) => 'sales.' + field;

export type Draft = { wires: Wires; resultLabel: string };
export const initialDraft: Draft = { wires: initialWires, resultLabel: 'Forecast total' };

export function hasChanges(draft: Draft, saved: Draft) {
  return draft.resultLabel !== saved.resultLabel || fields.some((field) => draft.wires[field] !== saved.wires[field]);
}

export function readInputs(draft: Draft) {
  const { online, retail } = draft.wires;
  return { online: online === null ? null : channels[online], retail: retail === null ? null : channels[retail] };
}
