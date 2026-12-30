import { useState } from 'react';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { api } from '../services/api';
import { useLanguage } from '../contexts/LanguageContext';
import ApprovalCard from '../components/ApprovalCard';

const PROVIDER_MSG: Record<string, string> = {
  '503': 'خدمة المساعد الذكي مشغولة مؤقتاً. رسالتك محفوظة، فيك تحاول مرة ثانية.',
  '429': 'تم تجاوز حد الطلبات. الرجاء المحاولة لاحقاً.',
  '401': 'خطأ في إعدادات المساعد الذكي. يرجى مراجعة المسؤول.',
  '403': 'خطأ في إعدادات المساعد الذكي. يرجى مراجعة المسؤول.',
};

export default function AgentChat() {
  const { t } = useLanguage();
  const qc = useQueryClient();
  const [selected, setSelected] = useState<number | null>(null);
  const [input, setInput] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [aiStatus, setAiStatus] = useState<string | null>(null);
  const [emergencyServices, setEmergencyServices] = useState<any[] | null>(null);
  const [emergencyPrompt, setEmergencyPrompt] = useState<string | null>(null);
  const [retryMsgId, setRetryMsgId] = useState<number | null>(null);
  const [retrying, setRetrying] = useState(false);

  const { data: convs } = useQuery({
    queryKey: ['agent-conversations'],
    queryFn: () => api.listConversations(),
  });

  const { data: approvals } = useQuery({
    queryKey: ['agent-approvals'],
    queryFn: () => api.listApprovals(),
  });

  const { data: messages } = useQuery({
    queryKey: ['agent-messages', selected],
    queryFn: () => (selected ? api.listMessages(selected) : Promise.resolve([])),
    enabled: !!selected,
  });

  const createConv = useMutation({
    mutationFn: () => api.createConversation('New conversation'),
    onSuccess: (c: any) => {
      setError(null);
      qc.invalidateQueries({ queryKey: ['agent-conversations'] });
      if (c && c.id) setSelected(c.id);
    },
    onError: (e: any) => setError(e?.response?.data?.detail?.message || e?.response?.data?.detail || 'Failed to create conversation'),
  });

  const sendMsg = useMutation({
    mutationFn: (content: string) => api.addMessage(selected!, 'user', content),
    onSuccess: (res: any) => {
      qc.invalidateQueries({ queryKey: ['agent-messages', selected] });
      qc.refetchQueries({ queryKey: ['agent-messages', selected] });
      setInput('');
      setAiStatus(res?.ai_status || null);
      setEmergencyServices(res?.emergency_services || null);
      setEmergencyPrompt(res?.emergency_prompt || null);
      setError(null);
      setRetryMsgId(null);
    },
    onError: (e: any) => {
      qc.invalidateQueries({ queryKey: ['agent-messages', selected] });
      const d = e?.response?.data?.detail;
      const ps = typeof d === 'object' ? d?.provider_status : null;
      setRetryMsgId(null);
      const msgs = qc.getQueryData(['agent-messages', selected]) as any[];
      const lastUser = msgs?.filter((m:any)=>m.role==='user').pop();
      if (lastUser) setRetryMsgId(lastUser.id);
      setError(ps ? (PROVIDER_MSG[String(ps)] || 'AI provider error') : (typeof d === 'string' ? d : 'Failed to send message'));
    },
  });

  const doRetry = async (msgId: number) => {
    if (retrying) return;
    setRetrying(true);
    setError(null);
    try {
      const res = await api.retryMessage(selected!, msgId);
      qc.invalidateQueries({ queryKey: ['agent-messages', selected] });
      qc.refetchQueries({ queryKey: ['agent-messages', selected] });
      setAiStatus(res?.ai_status || null);
      setRetryMsgId(null);
    } catch (e: any) {
      const d = e?.response?.data?.detail;
      const ps = typeof d === 'object' ? d?.provider_status : null;
      setError(ps ? (PROVIDER_MSG[String(ps)] || 'AI provider error') : (typeof d === 'string' ? d : 'Retry failed'));
    } finally {
      setRetrying(false);
    }
  };

  return (
    <div className="flex h-[calc(100vh-4rem)]">
      <aside className="w-64 border-r border-secondary-200 p-4 overflow-y-auto">
        <button onClick={() => { setError(null); createConv.mutate(); }} disabled={createConv.isPending} className="w-full mb-4 px-4 py-2 bg-primary-600 text-white rounded-lg disabled:opacity-50">
          {createConv.isPending ? '...' : (t('newConversation') || 'New conversation')}
        </button>
        {error && <p className="text-sm text-red-600 mb-2">{error}</p>}
        {(convs || []).map((c: any) => (
          <button key={c.id} onClick={() => setSelected(c.id)}
            className={`w-full text-left px-3 py-2 rounded mb-1 ${selected === c.id ? 'bg-primary-100' : 'hover:bg-secondary-100'}`}>
            {c.title || `Conversation ${c.id}`}
          </button>
        ))}
      </aside>
      <main className="flex-1 flex flex-col">
        <div className="flex-1 overflow-y-auto p-4 space-y-3">
          {(messages || []).map((m: any) => (
            <div key={m.id} className={`flex ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
              <div className={`max-w-[70%] px-4 py-2 rounded-lg ${m.role === 'user' ? 'bg-primary-600 text-white' : 'bg-secondary-100 text-secondary-900'}`}>
                <p className="whitespace-pre-wrap">{m.content}</p>
                <span className="text-xs opacity-70">{new Date(m.created_at).toLocaleTimeString()}</span>
                {m.role === 'user' && retryMsgId === m.id && (
                  <button onClick={() => doRetry(m.id)} disabled={retrying}
                    className="mt-2 px-3 py-1 text-xs bg-white text-primary-600 rounded disabled:opacity-50">
                    {retrying ? '...' : (t('retry') || 'Retry')}
                  </button>
                )}
              </div>
            </div>
          ))}
          {emergencyPrompt && <p className="text-sm text-amber-600 mt-2">{emergencyPrompt}</p>}
          {emergencyServices && emergencyServices.length > 0 && (
            <div className="mt-2 p-3 border border-red-300 rounded bg-red-50">
              <p className="font-semibold text-red-700">{t('emergencyServices') || 'Verified emergency services'}</p>
              {emergencyServices.map((s: any, i: number) => (
                <p key={i} className="text-sm">{s.type}: {s.number}</p>
              ))}
            </div>
          )}
          {selected && (approvals || []).map((a: any) => (
            <ApprovalCard key={a.id} approval={a} onRefresh={() => qc.invalidateQueries({ queryKey: ['agent-approvals'] })} />
          ))}
          {!selected && <p className="text-center text-secondary-500 mt-10">{t('selectConversation') || 'Select or create a conversation'}</p>}
        </div>
        <div className="border-t border-secondary-200 p-4 flex gap-2">
          <textarea
            value={input}
            onChange={(e) => { setInput(e.target.value); setError(null); }}
            onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); if (input.trim() && selected && !sendMsg.isPending) sendMsg.mutate(input); } }}
            className="flex-1 border border-secondary-300 rounded-lg px-3 py-2"
            placeholder={t('typeMessage') || 'Type a message...'}
            disabled={!selected || sendMsg.isPending}
          />
          <button onClick={() => { if (input.trim() && selected && !sendMsg.isPending) sendMsg.mutate(input); }}
            disabled={!selected || sendMsg.isPending || !input.trim()}
            className="px-4 py-2 bg-primary-600 text-white rounded-lg disabled:opacity-50">
            {sendMsg.isPending ? (t('sending') || 'Sending...') : (t('send') || 'Send')}
          </button>
        </div>
        <p className="text-xs text-secondary-400 px-4 pb-2">
          {aiStatus === 'AI_UNAVAILABLE' ? 'Agent is disabled.' : aiStatus === 'AI_NOT_CONFIGURED' ? 'Gemini is not configured.' : aiStatus === 'AI_PROVIDER_ERROR' ? 'Gemini request failed.' : (t('agentNotConnected') || 'Conversational AI execution is not connected yet. Messages are stored for later retrieval.')}
        </p>
      </main>
    </div>
  );
}