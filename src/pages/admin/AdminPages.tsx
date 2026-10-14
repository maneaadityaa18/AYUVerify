import React from 'react';
import { useQuery } from '@tanstack/react-query';
import { PageContainer } from '../../components/PageContainer';
import { Card } from '../../components/Card';
import { Loading } from '../../components/Loading';
import { api } from '../../services/api';
import { Users, BookOpen, Cpu, Package, ClipboardCheck, BarChart3, ShieldCheck, ArrowRightLeft } from 'lucide-react';

interface AdminSummary {
  registeredParticipants: number;
  activeBatches: number;
  totalInferences: number;
  pendingReviews: number;
  totalTransfers: number;
  systemHealth: string;
}

interface AdminUser {
  participantId: string;
  name: string;
  email: string;
  role: string;
  organizationName: string;
  location: string;
  createdAt?: string;
}

// 1. Admin Dashboard
export const AdminDashboard: React.FC = () => {
  const { data: summary, isLoading, isError } = useQuery<AdminSummary>({
    queryKey: ['adminSummary'],
    queryFn: async () => {
      const res = await api.get('/admin/summary');
      return res.data;
    },
    refetchInterval: 15000,
  });

  return (
    <PageContainer
      title="System Admin Dashboard"
      description="Live overview of network health, active participants, neural prediction feeds, and audit trail metrics."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : isError ? (
        <Card className="p-6 text-center text-rose-600 bg-rose-50/50">
          <p className="text-sm font-bold">Failed to load real-time network metrics.</p>
        </Card>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-6">
          <Card className="p-5 flex items-center gap-4">
            <div className="p-3 rounded-xl bg-blue-50 text-blue-600 shrink-0">
              <Users className="h-5 w-5" />
            </div>
            <div className="text-left">
              <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Registered Participants</span>
              <h3 className="text-xl font-black text-slate-900 mt-1">{summary?.registeredParticipants ?? 0}</h3>
            </div>
          </Card>

          <Card className="p-5 flex items-center gap-4">
            <div className="p-3 rounded-xl bg-emerald-50 text-emerald-600 shrink-0">
              <Package className="h-5 w-5" />
            </div>
            <div className="text-left">
              <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Active Batches</span>
              <h3 className="text-xl font-black text-slate-900 mt-1">{summary?.activeBatches ?? 0}</h3>
            </div>
          </Card>

          <Card className="p-5 flex items-center gap-4">
            <div className="p-3 rounded-xl bg-purple-50 text-purple-600 shrink-0">
              <Cpu className="h-5 w-5" />
            </div>
            <div className="text-left">
              <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">AI Inferences Run</span>
              <h3 className="text-xl font-black text-slate-900 mt-1">{summary?.totalInferences ?? 0}</h3>
            </div>
          </Card>

          <Card className="p-5 flex items-center gap-4">
            <div className="p-3 rounded-xl bg-amber-50 text-amber-600 shrink-0">
              <ClipboardCheck className="h-5 w-5" />
            </div>
            <div className="text-left">
              <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Pending Expert Reviews</span>
              <h3 className="text-xl font-black text-slate-900 mt-1">{summary?.pendingReviews ?? 0}</h3>
            </div>
          </Card>

          <Card className="p-5 flex items-center gap-4">
            <div className="p-3 rounded-xl bg-indigo-50 text-indigo-600 shrink-0">
              <ArrowRightLeft className="h-5 w-5" />
            </div>
            <div className="text-left">
              <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Total Handoff Transfers</span>
              <h3 className="text-xl font-black text-slate-900 mt-1">{summary?.totalTransfers ?? 0}</h3>
            </div>
          </Card>

          <Card className="p-5 flex items-center gap-4">
            <div className="p-3 rounded-xl bg-teal-50 text-teal-600 shrink-0">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div className="text-left">
              <span className="text-[10px] text-slate-400 font-bold uppercase tracking-wider">Network Health</span>
              <h3 className="text-xl font-black text-slate-900 mt-1">{summary?.systemHealth ?? 'NORMAL'}</h3>
            </div>
          </Card>
        </div>
      )}
    </PageContainer>
  );
};

// 2. Admin Users Manager
export const AdminUsers: React.FC = () => {
  const { data: users = [], isLoading } = useQuery<AdminUser[]>({
    queryKey: ['adminUsers'],
    queryFn: async () => {
      const res = await api.get('/admin/users');
      return res.data;
    },
  });

  return (
    <PageContainer
      title="Participant Registry Manager"
      description="Audit authorized supply-chain participants, roles, and cryptographic participant IDs."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : (
        <div className="overflow-x-auto bg-white rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4 font-bold">Participant ID</th>
                <th className="py-3 px-4 font-bold">Name</th>
                <th className="py-3 px-4 font-bold">Email</th>
                <th className="py-3 px-4 font-bold">Role</th>
                <th className="py-3 px-4 font-bold">Organization</th>
                <th className="py-3 px-4 font-bold">Location</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {users.map((u) => (
                <tr key={u.participantId} className="hover:bg-slate-50/50">
                  <td className="py-3 px-4 font-mono font-bold text-ayur-green-700">{u.participantId}</td>
                  <td className="py-3 px-4 font-medium text-slate-800">{u.name}</td>
                  <td className="py-3 px-4 text-slate-500">{u.email}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 font-bold text-[10px] text-slate-700">
                      {u.role}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-600">{u.organizationName}</td>
                  <td className="py-3 px-4 text-slate-400">{u.location}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PageContainer>
  );
};


interface AdminMaterial {
  materialId: string;
  materialName: string;
  scientificName: string;
  materialType: string;
  description: string;
  commonAdulterants?: string[];
  morphologicalFeatures?: string[];
}

interface AdminPrediction {
  _id: string;
  identificationId: string;
  userId: string;
  material?: {
    id: string;
    name: string;
    scientificName: string;
  };
  confidence: number;
  riskLevel: string;
  status: string;
  inference_time_ms?: number;
  device?: string;
  createdAt: string;
}

interface AdminBatch {
  _id: string;
  batchId: string;
  material: string;
  scientificName: string;
  currentOwnerName?: string;
  currentOwner: string;
  createdBy: string;
  status: string;
  riskLevel: string;
  sourceLocation: string;
  createdAt: string;
}

interface AdminReviewItem {
  batchId: string;
  materialName: string;
  scientificName: string;
  status: string;
  reportedIssue?: {
    reason: string;
    description: string;
    reportedByName: string;
    reportedByRole: string;
    createdAt: string;
  };
  createdAt: string;
}

// 3. Admin Materials Manager
export const AdminMaterials: React.FC = () => {
  const { data: materials = [], isLoading } = useQuery<AdminMaterial[]>({
    queryKey: ['adminMaterials'],
    queryFn: async () => {
      const res = await api.get('/materials');
      return res.data;
    },
  });

  return (
    <PageContainer
      title="Herbal Classification Catalog"
      description="Botanical classification parameters and identification reference metadata."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : materials.length === 0 ? (
        <Card className="p-8 text-center text-slate-400">
          <BookOpen className="h-8 w-8 text-slate-300 mx-auto mb-2" />
          <p className="text-xs">No botanical materials configured in database.</p>
        </Card>
      ) : (
        <div className="overflow-x-auto bg-white rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4 font-bold">Material ID</th>
                <th className="py-3 px-4 font-bold">Species Name</th>
                <th className="py-3 px-4 font-bold">Scientific Name</th>
                <th className="py-3 px-4 font-bold">Type</th>
                <th className="py-3 px-4 font-bold">Key Morphological Features</th>
                <th className="py-3 px-4 font-bold">Common Adulterants</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {materials.map((m) => (
                <tr key={m.materialId} className="hover:bg-slate-50/50">
                  <td className="py-3 px-4 font-mono font-bold text-ayur-green-700">{m.materialId}</td>
                  <td className="py-3 px-4 font-bold text-slate-900">{m.materialName}</td>
                  <td className="py-3 px-4 italic text-slate-500">{m.scientificName}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 font-bold text-[10px]">
                      {m.materialType}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-600 max-w-xs truncate">
                    {m.morphologicalFeatures?.join(', ') || 'Standard botanical traits'}
                  </td>
                  <td className="py-3 px-4 text-rose-600 text-[11px] max-w-xs truncate">
                    {m.commonAdulterants?.join(', ') || 'None reported'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PageContainer>
  );
};

// 4. Admin Predictions Feed
export const AdminPredictions: React.FC = () => {
  const { data: predictions = [], isLoading } = useQuery<AdminPrediction[]>({
    queryKey: ['adminPredictions'],
    queryFn: async () => {
      const res = await api.get('/predictions/history', { params: { limit: 50 } });
      return res.data;
    },
    refetchInterval: 15000,
  });

  return (
    <PageContainer
      title="AI Inferences Feed"
      description="Live audit feed of YOLOv8 neural network identification triggers across the network."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : predictions.length === 0 ? (
        <Card className="p-8 text-center text-slate-400">
          <Cpu className="h-8 w-8 text-slate-300 mx-auto mb-2" />
          <p className="text-xs">No AI inferences recorded yet.</p>
        </Card>
      ) : (
        <div className="overflow-x-auto bg-white rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4 font-bold">Identification ID</th>
                <th className="py-3 px-4 font-bold">Participant ID</th>
                <th className="py-3 px-4 font-bold">Identified Species</th>
                <th className="py-3 px-4 font-bold">Confidence</th>
                <th className="py-3 px-4 font-bold">Risk Level</th>
                <th className="py-3 px-4 font-bold">Latency</th>
                <th className="py-3 px-4 font-bold">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {predictions.map((p) => (
                <tr key={p.identificationId || p._id} className="hover:bg-slate-50/50">
                  <td className="py-3 px-4 font-mono font-bold text-ayur-green-700">{p.identificationId}</td>
                  <td className="py-3 px-4 font-mono text-slate-600">{p.userId}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">
                    {p.material?.name || 'Medicinal Material'}
                  </td>
                  <td className="py-3 px-4">
                    <span className="font-bold text-ayur-green-700">
                      {Math.round((p.confidence || 0) * 100)}%
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                        p.riskLevel === 'LOW'
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {p.riskLevel}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-400 font-mono text-[11px]">
                    {p.inference_time_ms ? `${Math.round(p.inference_time_ms)} ms` : 'N/A'}
                  </td>
                  <td className="py-3 px-4 text-slate-400 text-[11px]">
                    {p.createdAt ? new Date(p.createdAt).toLocaleString() : 'Recent'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PageContainer>
  );
};

// 5. Admin Batches
export const AdminBatches: React.FC = () => {
  const { data: batches = [], isLoading } = useQuery<AdminBatch[]>({
    queryKey: ['adminBatches'],
    queryFn: async () => {
      const res = await api.get('/batches');
      return res.data;
    },
    refetchInterval: 15000,
  });

  return (
    <PageContainer
      title="Global Batches Ledger"
      description="Inspect all supply chain raw material batch digital passports."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : batches.length === 0 ? (
        <Card className="p-8 text-center text-slate-400">
          <Package className="h-8 w-8 text-slate-300 mx-auto mb-2" />
          <p className="text-xs">No batches currently registered in system.</p>
        </Card>
      ) : (
        <div className="overflow-x-auto bg-white rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4 font-bold">Batch ID</th>
                <th className="py-3 px-4 font-bold">Material</th>
                <th className="py-3 px-4 font-bold">Current Custodian</th>
                <th className="py-3 px-4 font-bold">Origin Location</th>
                <th className="py-3 px-4 font-bold">Status</th>
                <th className="py-3 px-4 font-bold">Risk Level</th>
                <th className="py-3 px-4 font-bold">Created Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {batches.map((b) => (
                <tr key={b.batchId || b._id} className="hover:bg-slate-50/50">
                  <td className="py-3 px-4 font-mono font-bold text-ayur-green-700">{b.batchId}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">{b.material}</td>
                  <td className="py-3 px-4 text-slate-600">{b.currentOwnerName || b.currentOwner}</td>
                  <td className="py-3 px-4 text-slate-500">{b.sourceLocation}</td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 font-bold text-[10px] text-slate-700">
                      {b.status}
                    </span>
                  </td>
                  <td className="py-3 px-4">
                    <span
                      className={`px-2 py-0.5 rounded-full font-bold text-[10px] ${
                        b.riskLevel === 'LOW'
                          ? 'bg-emerald-50 text-emerald-700'
                          : 'bg-amber-50 text-amber-700'
                      }`}
                    >
                      {b.riskLevel}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-400 text-[11px]">
                    {b.createdAt ? new Date(b.createdAt).toLocaleDateString() : 'Recent'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PageContainer>
  );
};

// 6. Admin Reviews
export const AdminReviews: React.FC = () => {
  const { data: reviews = [], isLoading } = useQuery<AdminReviewItem[]>({
    queryKey: ['adminReviews'],
    queryFn: async () => {
      const res = await api.get('/expert/reviews');
      return res.data;
    },
    refetchInterval: 15000,
  });

  return (
    <PageContainer
      title="Botanists Reviews Ledger"
      description="Monitor active escalations, botanist review timelines, and species audit records."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : reviews.length === 0 ? (
        <Card className="p-8 text-center text-slate-400">
          <ClipboardCheck className="h-8 w-8 text-emerald-500 mx-auto mb-2" />
          <h4 className="text-sm font-bold text-slate-800">All Reviews Clear</h4>
          <p className="text-xs text-slate-400 mt-1">There are no batches currently flagged for expert botanical review.</p>
        </Card>
      ) : (
        <div className="overflow-x-auto bg-white rounded-2xl border border-slate-200">
          <table className="min-w-full text-left text-xs">
            <thead className="bg-slate-50 text-slate-500 uppercase text-[10px] tracking-wider border-b border-slate-200">
              <tr>
                <th className="py-3 px-4 font-bold">Batch ID</th>
                <th className="py-3 px-4 font-bold">Species</th>
                <th className="py-3 px-4 font-bold">Escalation Reason</th>
                <th className="py-3 px-4 font-bold">Reported By</th>
                <th className="py-3 px-4 font-bold">Status</th>
                <th className="py-3 px-4 font-bold">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {reviews.map((r) => (
                <tr key={r.batchId} className="hover:bg-slate-50/50">
                  <td className="py-3 px-4 font-mono font-bold text-ayur-green-700">{r.batchId}</td>
                  <td className="py-3 px-4 font-medium text-slate-900">{r.materialName}</td>
                  <td className="py-3 px-4 text-amber-700 font-medium">{r.reportedIssue?.reason || 'Audit Required'}</td>
                  <td className="py-3 px-4 text-slate-600">
                    {r.reportedIssue ? `${r.reportedIssue.reportedByName} (${r.reportedIssue.reportedByRole})` : 'System'}
                  </td>
                  <td className="py-3 px-4">
                    <span className="px-2 py-0.5 rounded-full bg-amber-50 text-amber-700 font-bold text-[10px]">
                      {r.status}
                    </span>
                  </td>
                  <td className="py-3 px-4 text-slate-400 text-[11px]">
                    {r.createdAt ? new Date(r.createdAt).toLocaleDateString() : 'Recent'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PageContainer>
  );
};

// 7. Admin Analytics
export const AdminAnalytics: React.FC = () => {
  const { data: summary, isLoading } = useQuery<AdminSummary>({
    queryKey: ['adminSummary'],
    queryFn: async () => {
      const res = await api.get('/admin/summary');
      return res.data;
    },
  });

  return (
    <PageContainer
      title="Supply Chain Analytics & Telemetry"
      description="Live empirical telemetry across network transactions and model execution."
    >
      {isLoading ? (
        <div className="flex justify-center items-center py-16">
          <Loading />
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <Card className="p-6">
            <h4 className="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
              <BarChart3 className="h-4 w-4 text-ayur-green-600" />
              Network Ledger Activity
            </h4>
            <div className="space-y-3 text-xs">
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Registered Participants</span>
                <span className="font-bold text-slate-800">{summary?.registeredParticipants ?? 0}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Active Supply Chain Batches</span>
                <span className="font-bold text-slate-800">{summary?.activeBatches ?? 0}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Total Custody Handoff Transfers</span>
                <span className="font-bold text-slate-800">{summary?.totalTransfers ?? 0}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Pending Botanical Expert Reviews</span>
                <span className="font-bold text-amber-600">{summary?.pendingReviews ?? 0}</span>
              </div>
            </div>
          </Card>

          <Card className="p-6">
            <h4 className="text-sm font-bold text-slate-900 mb-4 flex items-center gap-2">
              <Cpu className="h-4 w-4 text-purple-600" />
              Machine Learning Pipeline Telemetry
            </h4>
            <div className="space-y-3 text-xs">
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Total Model Inferences Executed</span>
                <span className="font-bold text-slate-800">{summary?.totalInferences ?? 0}</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Active Architecture</span>
                <span className="font-mono text-purple-700 font-bold">Ultralytics YOLOv8n</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Classification Targets</span>
                <span className="font-bold text-slate-800">Aloevera, Amla (2-Class)</span>
              </div>
              <div className="flex justify-between py-2 border-b border-slate-100">
                <span className="text-slate-500">Infrastructure Node Health</span>
                <span className="font-bold text-emerald-600">{summary?.systemHealth ?? 'OPERATIONAL'}</span>
              </div>
            </div>
          </Card>
        </div>
      )}
    </PageContainer>
  );
};
