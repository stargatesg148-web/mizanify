import { useState } from 'react';
import { api } from '../services/api';

export default function ApprovalCard({ approval, onRefresh }: { approval: any; onRefresh: () => void }) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleConfirm = async () => {
    setLoading(true);
    setError(null);
    try {
      await api.confirmApproval(approval.id);
      onRefresh();
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed');
    } finally {
      setLoading(false);
    }
  };

  const handleReject = async () => {
    setLoading(true);
    setError(null);
    try {
      await api.rejectApproval(approval.id);
      onRefresh();
    } catch (e: any) {
      setError(e?.response?.data?.detail || 'Failed');
    } finally {
      setLoading(false);
    }
  };

  const canAct = approval.status === 'pending';

  return (
    <div className="border border-secondary-200 rounded-lg p-4 my-2 bg-white">
      <div className="flex items-center justify-between mb-2">
        <span className="font-semibold text-secondary-900">{approval.tool_name}</span>
        <span className={`text-xs px-2 py-1 rounded ${approval.status === 'executed' ? 'bg-green-100 text-green-700' : approval.status === 'rejected' ? 'bg-red-100 text-red-700' : approval.status === 'expired' ? 'bg-gray-100 text-gray-700' : 'bg-yellow-100 text-yellow-700'}`}>
          {approval.status}
        </span>
      </div>
      {approval.summary && <p className="text-sm text-secondary-600 mb-2">{approval.summary}</p>}
      <pre className="text-xs bg-secondary-50 p-2 rounded overflow-x-auto">{approval.arguments}</pre>
      {error && <p className="text-sm text-red-600 mt-2">{error}</p>}
      {approval.status === 'executed' && approval.result && (
        <pre className="text-xs bg-green-50 p-2 rounded mt-2 overflow-x-auto">{approval.result}</pre>
      )}
      {canAct && (
        <div className="flex gap-2 mt-3">
          <button onClick={handleConfirm} disabled={loading} className="px-4 py-2 bg-green-600 text-white rounded-lg disabled:opacity-50">
            Confirm
          </button>
          <button onClick={handleReject} disabled={loading} className="px-4 py-2 bg-red-600 text-white rounded-lg disabled:opacity-50">
            Reject
          </button>
        </div>
      )}
    </div>
  );
}
