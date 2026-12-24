import { useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { Html5QrcodeScanner } from 'html5-qrcode';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, QrCode } from 'lucide-react';
import { Button } from '../components/Button';
import { Card } from '../components/Card';
import { Input } from '../components/Input';
import { PageContainer } from '../components/PageContainer';
import { getBatchIdFromQr, isBatchId } from '../utils/batchPassportUrl';

export const ScanBatch = () => {
  const navigate = useNavigate();
  const scannerRef = useRef<Html5QrcodeScanner | null>(null);
  const handledScanRef = useRef(false);
  const [scanError, setScanError] = useState('');
  const [manualBatchId, setManualBatchId] = useState('');
  const [manualError, setManualError] = useState('');

  useEffect(() => {
    try {
      const scanner = new Html5QrcodeScanner(
        'batch-qr-reader',
        { fps: 10, qrbox: { width: 240, height: 240 } },
        false
      );
      scannerRef.current = scanner;
      scanner.render((decodedText) => {
        if (handledScanRef.current) return;

        const batchId = getBatchIdFromQr(decodedText);
        if (!batchId) {
          setScanError('That QR code is not an AyurVerify batch label. You can enter the batch ID below.');
          return;
        }

        handledScanRef.current = true;
        navigate(`/public/batch/${encodeURIComponent(batchId)}`);
      }, () => undefined);
    } catch (error) {
      setScanError('The camera scanner could not start. Enter the batch ID below instead.');
      console.error('Failed to initialize the batch QR scanner.', error);
    }

    return () => {
      const activeScanner = scannerRef.current;
      scannerRef.current = null;
      if (activeScanner) {
        void activeScanner.clear().catch((error: unknown) => {
          console.error('Failed to stop the batch QR scanner.', error);
        });
      }
    };
  }, [navigate]);

  const handleManualLookup = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const batchId = manualBatchId.trim();
    if (!isBatchId(batchId)) {
      setManualError('Enter a batch ID containing only letters, numbers, and hyphens.');
      return;
    }

    setManualError('');
    navigate(`/public/batch/${encodeURIComponent(batchId)}`);
  };

  return (
    <div className="max-w-3xl mx-auto px-4 py-8">
      <PageContainer
        title="Scan a Batch QR Code"
        description="Scan a packaging label to open its public batch passport, or enter the batch ID manually."
      >
        <div className="grid gap-6 md:grid-cols-2">
          <Card className="p-4 sm:p-6" hoverable={false}>
            <div className="mb-4 flex items-center gap-2">
              <QrCode className="h-5 w-5 text-ayur-green-700" aria-hidden="true" />
              <h2 className="text-base font-bold text-slate-900">Use your camera</h2>
            </div>
            <div
              id="batch-qr-reader"
              aria-label="Batch QR code camera scanner"
              className="w-full max-w-md mx-auto [&>div]:w-full"
            />
            <p className="mt-3 text-xs text-slate-600">
              Camera access requires permission and a secure connection (HTTPS or localhost).
            </p>
            {scanError && (
              <p role="alert" className="mt-3 text-sm font-medium text-rose-700">
                {scanError}
              </p>
            )}
          </Card>

          <Card className="p-4 sm:p-6" hoverable={false}>
            <h2 className="text-base font-bold text-slate-900">Enter a batch ID</h2>
            <p className="mt-1 mb-4 text-xs text-slate-600">
              Use this option if your camera is unavailable or the label is damaged.
            </p>
            <form onSubmit={handleManualLookup} className="flex flex-col gap-4">
              <Input
                id="batch-id"
                label="Batch ID"
                value={manualBatchId}
                onChange={(event) => {
                  setManualBatchId(event.target.value);
                  setManualError('');
                }}
                error={manualError}
                autoComplete="off"
                required
              />
              <Button type="submit" className="w-full gap-2">
                View batch passport
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </form>
            <Link to="/" className="mt-4 inline-block text-sm font-semibold text-ayur-green-700 underline">
              Return to home
            </Link>
          </Card>
        </div>
      </PageContainer>
    </div>
  );
};
