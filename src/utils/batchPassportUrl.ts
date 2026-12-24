const BATCH_ID_PATTERN = /^[A-Za-z0-9][A-Za-z0-9-]{0,63}$/;

export const isBatchId = (value: string): boolean => BATCH_ID_PATTERN.test(value);

export const getPublicBatchUrl = (
  batchId: string,
  configuredAppUrl = import.meta.env.VITE_PUBLIC_APP_URL,
  currentOrigin = window.location.origin
): string => {
  const baseUrl = configuredAppUrl?.trim() || currentOrigin;
  const parsedBaseUrl = new URL(baseUrl);

  if (parsedBaseUrl.protocol !== 'http:' && parsedBaseUrl.protocol !== 'https:') {
    throw new Error('The public app URL must use HTTP or HTTPS.');
  }

  return new URL(`/public/batch/${encodeURIComponent(batchId)}`, parsedBaseUrl.origin).toString();
};

export const getBatchIdFromQr = (value: string): string | null => {
  const decodedValue = value.trim();
  if (isBatchId(decodedValue)) return decodedValue;

  try {
    const url = new URL(decodedValue);
    if (url.protocol !== 'http:' && url.protocol !== 'https:') return null;

    const match = url.pathname.match(/^\/public\/batch\/([^/]+)\/?$/);
    if (!match) return null;

    const batchId = decodeURIComponent(match[1]);
    return isBatchId(batchId) ? batchId : null;
  } catch {
    return null;
  }
};
