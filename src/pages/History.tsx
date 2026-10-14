import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { History as HistoryIcon, Clock, CheckCircle2, AlertTriangle, Cpu, Tag, ExternalLink } from 'lucide-react';
import { Link } from 'react-router-dom';
import { PageContainer } from '../components/PageContainer';
import { Card } from '../components/Card';
import { Loading } from '../components/Loading';
import { Button } from '../components/Button';
import { predictionService, type PredictionRecord } from '../services/predictionService';

export const History: React.FC = () => {
  const { data: records = [], isLoading, isError, error, refetch } = useQuery<PredictionRecord[]>({
    queryKey: ['predictionHistory'],
    queryFn: () => predictionService.getHistory(50),
    refetchInterval: 15000,
  });

  const formatDate = (isoString?: string) => {
    if (!isoString) return 'Recent';
    try {
      const d = new Date(isoString);
      return d.toLocaleDateString(undefined, {
        month: 'short',
        day: 'numeric',
        year: 'numeric',
        hour: '2-digit',
        minute: '2-digit',
      });
    } catch {
      return isoString;
    }
  };

  return (
    <PageContainer
      title="Identification History"
      description="Audit feed of AI botanical identification scans, confidence ratings, and recorded coordinates."
    >
      <div className="max-w-5xl mx-auto flex flex-col gap-6">
        {isLoading && (
          <div className="flex flex-col items-center justify-center py-20 text-slate-400">
            <Loading />
            <p className="text-xs mt-3">Loading identification history records...</p>
          </div>
        )}

        {isError && (
          <Card className="p-8 text-center text-rose-600 bg-rose-50/50 border border-rose-200">
            <AlertTriangle className="h-8 w-8 mx-auto mb-2 text-rose-500" />
            <h3 className="text-sm font-bold">Failed to load identification history</h3>
            <p className="text-xs text-rose-500 mt-1">
              {error instanceof Error ? error.message : 'Could not retrieve history logs from backend.'}
            </p>
            <Button size="sm" variant="secondary" className="mt-4 text-xs" onClick={() => refetch()}>
              Try Again
            </Button>
          </Card>
        )}

        {!isLoading && !isError && records.length === 0 && (
          <Card className="p-12 text-center text-slate-400 flex flex-col items-center justify-center" hoverable={false}>
            <div className="p-4 bg-slate-50 text-slate-400 rounded-full mb-3">
              <HistoryIcon className="h-10 w-10 text-slate-300" />
            </div>
            <h3 className="text-sm font-bold text-slate-700">No Identification Records Yet</h3>
            <p className="text-xs text-slate-400 mt-1 max-w-sm">
              You haven't scanned any medicinal raw materials yet. Scans will be logged here with confidence ratings and bounding boxes.
            </p>
            <Link to="/app/identify" className="mt-5">
              <Button size="sm" className="text-xs font-bold">
                Start New Scan
              </Button>
            </Link>
          </Card>
        )}

        {!isLoading && !isError && records.length > 0 && (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {records.map((rec) => (
              <Card key={rec.identificationId || rec._id} className="p-5 flex flex-col justify-between gap-4" hoverable={true}>
                <div className="flex items-start gap-4">
                  {rec.imageUrl ? (
                    <div className="w-20 h-20 rounded-xl bg-slate-100 overflow-hidden shrink-0 border border-slate-200">
                      <img
                        src={rec.imageUrl}
                        alt={rec.material?.name || 'Scanned crop'}
                        className="w-full h-full object-cover"
                        onError={(e) => {
                          // Fallback icon on broken image
                          (e.currentTarget as HTMLElement).style.display = 'none';
                        }}
                      />
                    </div>
                  ) : (
                    <div className="w-20 h-20 rounded-xl bg-slate-100 flex items-center justify-center text-slate-300 shrink-0">
                      <Tag className="h-6 w-6" />
                    </div>
                  )}

                  <div className="flex-1 min-w-0">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] font-mono font-bold text-slate-400 uppercase tracking-wider">
                        {rec.identificationId}
                      </span>
                      <span
                        className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                          rec.riskLevel === 'LOW'
                            ? 'bg-emerald-50 text-emerald-700 border border-emerald-200'
                            : 'bg-amber-50 text-amber-700 border border-amber-200'
                        }`}
                      >
                        {rec.riskLevel || 'STANDARD'} RISK
                      </span>
                    </div>

                    <h4 className="text-base font-bold text-slate-900 mt-1 truncate">
                      {rec.material?.name || 'Medicinal Material'}
                    </h4>
                    <p className="text-xs text-slate-400 italic truncate">
                      {rec.material?.scientificName || 'Botanical sample'}
                    </p>

                    <div className="flex items-center gap-3 mt-2 text-xs text-slate-500">
                      <span className="flex items-center gap-1 font-semibold text-ayur-green-700">
                        <CheckCircle2 className="h-3.5 w-3.5" />
                        {Math.round((rec.confidence || 0) * 100)}% Match
                      </span>
                      {rec.inference_time_ms && (
                        <span className="flex items-center gap-1 text-[11px] text-slate-400">
                          <Cpu className="h-3 w-3" />
                          {Math.round(rec.inference_time_ms)} ms
                        </span>
                      )}
                    </div>
                  </div>
                </div>

                <div className="pt-3 border-t border-slate-100 flex items-center justify-between text-[11px] text-slate-400">
                  <span className="flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {formatDate(rec.createdAt)}
                  </span>
                  <Link
                    to={`/app/batches?createFrom=${rec.identificationId}&materialId=${rec.material?.id || 'MAT-001'}`}
                    className="text-ayur-green-600 hover:text-ayur-green-700 font-bold flex items-center gap-1"
                  >
                    Create Passport
                    <ExternalLink className="h-3 w-3" />
                  </Link>
                </div>
              </Card>
            ))}
          </div>
        )}
      </div>
    </PageContainer>
  );
};
