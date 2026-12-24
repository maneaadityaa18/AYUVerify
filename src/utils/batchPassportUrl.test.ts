import { describe, expect, it } from 'vitest';
import { getBatchIdFromQr, getPublicBatchUrl, isBatchId } from './batchPassportUrl';

describe('batch passport URLs', () => {
  it('uses the configured public app origin for printable QR links', () => {
    expect(
      getPublicBatchUrl('AYV-2026-00042', 'https://ayurverify.example/app', 'http://localhost:5173')
    ).toBe('https://ayurverify.example/public/batch/AYV-2026-00042');
  });

  it('falls back to the current origin and encodes batch IDs', () => {
    expect(getPublicBatchUrl('AYV-2026-00042', '', 'http://localhost:5173'))
      .toBe('http://localhost:5173/public/batch/AYV-2026-00042');
    expect(getPublicBatchUrl('AYV 42', 'https://ayurverify.example'))
      .toBe('https://ayurverify.example/public/batch/AYV%2042');
  });

  it('rejects non-web public origins', () => {
    expect(() => getPublicBatchUrl('AYV-42', 'javascript:alert(1)')).toThrow('HTTP or HTTPS');
  });
});

describe('batch QR parsing', () => {
  it('accepts a public batch URL regardless of which app generated the label', () => {
    expect(getBatchIdFromQr('https://ayurverify.example/public/batch/AYV-2026-00042'))
      .toBe('AYV-2026-00042');
  });

  it('supports manual IDs while rejecting unrelated URLs and malformed IDs', () => {
    expect(getBatchIdFromQr(' AYV-2026-00042 ')).toBe('AYV-2026-00042');
    expect(getBatchIdFromQr('https://example.com/other/path')).toBeNull();
    expect(getBatchIdFromQr('javascript:/public/batch/AYV-42')).toBeNull();
    expect(getBatchIdFromQr('https://example.com/public/batch/not%2Fan-id')).toBeNull();
    expect(isBatchId('AYV-2026-00042')).toBe(true);
    expect(isBatchId('https://example.com/public/batch/AYV-2026-00042')).toBe(false);
  });
});
