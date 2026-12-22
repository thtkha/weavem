export type UnknownMapping = 'units' | 'whole';

export function readSimulatedAmount(output: unknown, mapping: UnknownMapping) {
  if (mapping === 'units') {
    if (typeof output !== 'object' || output === null || !('units' in output)) return null;
    output = output.units;
  }
  return typeof output === 'number' && Number.isFinite(output) ? output : null;
}
