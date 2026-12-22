/** Humanize identifiers for display while preserving the original values in data. */
export function readableName(value: string): string {
  const words = value.replace(/([a-z0-9])([A-Z])/g, '$1 $2').replace(/[_-]+/g, ' ').trim();
  return words ? words[0].toLocaleUpperCase() + words.slice(1) : value;
}

export function taskName(id: string): string {
  return readableName(id.split('.').at(-1) || id);
}
