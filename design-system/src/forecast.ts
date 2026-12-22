export const tasks = {
  sample_sales: { name: 'Sample sales', category: 'Source', description: 'Read the synthetic sales figures.' },
  forecast_online: { name: 'Forecast online', category: 'Forecast', description: 'Add growth to the selected sales figure.' },
  forecast_retail: { name: 'Forecast retail', category: 'Forecast', description: 'Add growth to the selected sales figure.' },
  combine_totals: { name: 'Combine totals', category: 'Combine', description: 'Return the two channel forecasts and their total.' },
} as const;

export const channels = { online: 14, retail: 9 };
export const fields = ['online', 'retail'] as const;
export type Channel = typeof fields[number];
export const fieldPath = (field: Channel) => 'combine_totals.' + field;

export const sampleSales = { previous_online: 10, online: 12, retail: 8 };
export type SourceField = keyof typeof sampleSales;
export type TaskId = keyof typeof tasks;
export type ForecastTask = 'forecast_online' | 'forecast_retail';
export type OutputTask = Exclude<TaskId, 'combine_totals'>;
export type Target = ForecastTask | Channel;

export const taskIds = Object.keys(tasks) as TaskId[];
export const sourceFields = Object.keys(sampleSales) as SourceField[];
export const forecastTasks: ForecastTask[] = ['forecast_online', 'forecast_retail'];
export const targets: Target[] = [...forecastTasks, ...fields];
export const taskVersion = '1.0.0';
export const taskPin = 'fixture://sales.forecast_retail@' + taskVersion;
export const sourcePath = 'flows/sales_forecast.py';
export const siblingFlow = 'sales_dashboard';
export const taskIdentifier = (task: TaskId) => 'sales.' + task;
export const isForecast = (task: string): task is ForecastTask => task === 'forecast_online' || task === 'forecast_retail';

export type Draft = {
  samples: Record<ForecastTask, SourceField | null>;
  totals: Record<Channel, ForecastTask | null>;
  growth: Record<ForecastTask, number | null>;
};
export type Snapshot = { draft: Draft; revision: number; sourceNote: string };

export const initialDraft: Draft = {
  samples: { forecast_online: 'previous_online', forecast_retail: 'retail' },
  totals: { online: 'forecast_online', retail: 'forecast_retail' },
  growth: { forecast_online: 2, forecast_retail: 1 },
};

export function hasChanges(draft: Draft, saved: Draft) {
  return forecastTasks.some((task) => draft.samples[task] !== saved.samples[task] || draft.growth[task] !== saved.growth[task]) ||
    fields.some((field) => draft.totals[field] !== saved.totals[field]);
}

export function connections(draft: Draft) {
  return [
    ...forecastTasks.flatMap((target) => {
      const field = draft.samples[target];
      return field === null ? [] : [{ from: 'sample_sales' as const, to: target, field }];
    }),
    ...fields.flatMap((to) => {
      const from = draft.totals[to];
      return from === null ? [] : [{ from, to, field: 'Whole result' as const }];
    }),
  ];
}

export function validateDraft(draft: Draft) {
  const missing = targets.filter((target) => (isForecast(target) ? draft.samples[target] : draft.totals[target]) === null);
  const invalidGrowth = forecastTasks.filter((task) => {
    const value = draft.growth[task];
    return value === null || !Number.isInteger(value) || value < -100 || value > 100;
  });
  return [
    ...missing.map((target) => isForecast(target) ? 'Connect ' + tasks[target].name + ' · sales.' : 'Connect Combine totals · ' + target + '.'),
    ...invalidGrowth.map((task) => 'Enter whole-number growth from −100 to 100 for ' + tasks[task].name + '.'),
  ];
}

export function runForecast(draft: Draft) {
  const { forecast_online: onlineField, forecast_retail: retailField } = draft.samples;
  const { forecast_online: onlineGrowth, forecast_retail: retailGrowth } = draft.growth;
  const { online: onlineSource, retail: retailSource } = draft.totals;
  if (onlineField === null || retailField === null || onlineGrowth === null || retailGrowth === null ||
      onlineSource === null || retailSource === null || validateDraft(draft).length) return null;
  const forecast = {
    forecast_online: sampleSales[onlineField] + onlineGrowth,
    forecast_retail: sampleSales[retailField] + retailGrowth,
  };
  const online = forecast[onlineSource];
  const retail = forecast[retailSource];
  return { forecast, online, retail, total: online + retail };
}
