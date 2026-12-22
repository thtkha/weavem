import assert from 'node:assert/strict';
import { test } from 'node:test';
import { connections, hasChanges, initialDraft, runForecast, validateDraft } from './forecast.ts';
import type { Draft } from './forecast.ts';
import { readSimulatedAmount } from './unknown-mapping.ts';

test('remapping the saved online field changes the forecast without altering the reference snapshot', () => {
  const corrected: Draft = { ...initialDraft, samples: { ...initialDraft.samples, forecast_online: 'online' } };
  assert.equal(connections(corrected).length, 4);
  assert.equal(hasChanges(corrected, initialDraft), true);
  assert.deepEqual(runForecast(initialDraft), {
    forecast: { forecast_online: 12, forecast_retail: 9 }, online: 12, retail: 9, total: 21,
  });
  assert.deepEqual(runForecast(corrected), {
    forecast: { forecast_online: 14, forecast_retail: 9 }, online: 14, retail: 9, total: 23,
  });
});

test('numeric input changes and combine wires determine the result', () => {
  const draft: Draft = {
    ...initialDraft,
    growth: { ...initialDraft.growth, forecast_retail: 4 },
    totals: { online: 'forecast_retail', retail: 'forecast_retail' },
  };
  assert.deepEqual(runForecast(draft), {
    forecast: { forecast_online: 12, forecast_retail: 12 }, online: 12, retail: 12, total: 24,
  });
});

test('a disconnected or invalid draft cannot produce a run result', () => {
  const draft: Draft = {
    ...initialDraft,
    samples: { ...initialDraft.samples, forecast_online: null },
    growth: { ...initialDraft.growth, forecast_retail: 1.5 },
  };
  assert.deepEqual(validateDraft(draft), [
    'Connect Forecast online · sales.',
    'Enter whole-number growth from −100 to 100 for Forecast retail.',
  ]);
  assert.equal(connections(draft).length, 3);
  assert.equal(runForecast(draft), null);
  assert.equal(runForecast(initialDraft)?.total, 21);
});

test('an unknown scalar can supply the whole result to the numeric input', () => {
  assert.equal(readSimulatedAmount(12, 'whole'), 12);
  assert.equal(readSimulatedAmount(12, 'units'), null);
  assert.equal(readSimulatedAmount({ units: 12 }, 'units'), 12);
  assert.equal(readSimulatedAmount({ units: 12 }, 'whole'), null);
});
