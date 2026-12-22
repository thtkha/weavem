import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { expect, it } from 'vitest';
import { ResultTable, ResultViewer } from './ResultViewer';

it('distinguishes missing record fields from explicit null', () => {
  const html = renderToStaticMarkup(createElement(ResultTable, { rows: [{ a: null }, { b: 1 }] }));
  expect(html).toContain('Missing field');
  expect(html).toContain('<code>null</code>');
  expect(html.match(/Missing field/g)).toHaveLength(2);
});

it('summarizes named fields of a nested result and keeps the original keys inspectable', () => {
  const html = renderToStaticMarkup(createElement(ResultViewer, { summary: true, value: {
    kind: 'json', preview: '', truncated: false, value: { shipment_data: { package_count: 7, has_fragile_items: false } },
  } }));
  expect(html).toContain('Shipment data');
  expect(html).toContain('<dt title="package_count">Package count</dt><dd>7</dd>');
  expect(html).toContain('<dt title="has_fragile_items">Has fragile items</dt><dd>false</dd>');
  expect(html.indexOf('Full result')).toBeGreaterThan(html.indexOf('Package count'));
  expect(html).toContain('<dt>shipment_data</dt>');
});
