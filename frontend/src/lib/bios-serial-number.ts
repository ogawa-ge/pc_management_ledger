const MANUFACTURER_PLACEHOLDER_SERIAL_NUMBERS = new Set([
  'TO BE FILLED BY O.E.M.',
  'DEFAULT STRING',
  'SYSTEM SERIAL NUMBER',
  'NOT SPECIFIED',
  'NONE',
  'N/A',
  'NOT APPLICABLE',
  'CHASSIS SERIAL NUMBER',
  '0123456789',
]);

const ZEROS_ONLY = /^0+$/;

export const toSerialNumberMatchKey = (value: string | null | undefined): string =>
  (value ?? '').trim().toUpperCase();

export const matchesSerialNumber = (serialNumber: string | null | undefined, query: string): boolean => {
  const queryMatchKey = toSerialNumberMatchKey(query);
  if (!queryMatchKey) return true;
  const serialNumberMatchKey = toSerialNumberMatchKey(serialNumber);
  return Boolean(serialNumberMatchKey) && serialNumberMatchKey.includes(queryMatchKey);
};

const isManufacturerPlaceholder =(serialNumber: string): boolean => {
  const matchKey = toSerialNumberMatchKey(serialNumber);
  return MANUFACTURER_PLACEHOLDER_SERIAL_NUMBERS.has(matchKey) || ZEROS_ONLY.test(matchKey);
};

export const extractBiosSerialNumber = (parsedJson: unknown): string | null => {
  if (typeof parsedJson !== 'object' || parsedJson === null || !('BiosSerialNumber' in parsedJson)) return null;
  const rawSerialNumber = (parsedJson as { BiosSerialNumber?: unknown }).BiosSerialNumber;
  if (typeof rawSerialNumber !== 'string') return null;
  const serialNumber = rawSerialNumber.trim();
  if (!serialNumber || isManufacturerPlaceholder(serialNumber)) return null;
  return serialNumber;
};
