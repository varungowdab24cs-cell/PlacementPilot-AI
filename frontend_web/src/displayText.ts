// Format transport enums for display only; never transform student text,
// assessment content, code, provider replies, resource titles or API values.
export function enumLabel(value: string): string {
  const text = value.replaceAll('_', ' ').trim().toLowerCase();
  return text ? text[0].toUpperCase() + text.slice(1) : '';
}
