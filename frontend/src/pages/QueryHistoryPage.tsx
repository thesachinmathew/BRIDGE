import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import { Copy, Download, Play, Search, Trash2 } from 'lucide-react';
import { api } from '../services/api';
import type { QueryHistoryItem } from '../types/bridge';
import { downloadText } from '../utils/export';

export const QueryHistoryPage: React.FC = () => {
  const navigate = useNavigate();
  const [history, setHistory] = useState<QueryHistoryItem[]>([]);
  const [search, setSearch] = useState('');
  const [statusFilter, setStatusFilter] = useState('all');
  const [loading, setLoading] = useState(true);

  const loadHistory = async () => {
    setLoading(true);
    try {
      const res = await api.getHistory(search || undefined, statusFilter);
      setHistory(res.history);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadHistory();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [statusFilter]);

  const handleClear = async () => {
    await api.clearHistory();
    loadHistory();
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">Query History</h2>
          <p className="text-xs text-[#929BAB]">
            Persistent log of natural-language interpretations, generated SQL, and measured durations.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => downloadText(JSON.stringify(history, null, 2), 'bridge-query-history.json')}
            disabled={history.length === 0}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#131722] text-xs text-[#F1F3F8] disabled:opacity-40 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Export History
          </button>
          <button
            type="button"
            onClick={handleClear}
            disabled={history.length === 0}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-red-500/30 bg-red-500/10 text-xs text-red-300 disabled:opacity-40 cursor-pointer"
          >
            <Trash2 className="w-3.5 h-3.5" />
            Clear
          </button>
        </div>
      </div>

      <div className="flex flex-wrap items-center gap-2">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            loadHistory();
          }}
          className="flex gap-2 flex-1 min-w-[240px]"
        >
          <div className="relative flex-1">
            <Search className="w-3.5 h-3.5 text-[#626C7C] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search natural language or SQL..."
              className="w-full pl-8 pr-3 py-1.5 rounded-lg border border-[#252C39] bg-[#131722] text-xs text-[#F1F3F8]"
            />
          </div>
          <button
            type="submit"
            className="px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#191F2B] text-xs text-[#F1F3F8] cursor-pointer"
          >
            Filter
          </button>
        </form>

        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-lg border border-[#252C39] bg-[#131722] px-3 py-1.5 text-xs text-[#F1F3F8]"
        >
          <option value="all">All statuses</option>
          <option value="success">Success</option>
          <option value="rejected">Rejected</option>
          <option value="clarification_required">Clarification Required</option>
          <option value="error">Error</option>
        </select>
      </div>

      <div className="rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
        {loading ? (
          <div className="p-8 text-center text-xs text-[#929BAB]">Loading query history...</div>
        ) : history.length === 0 ? (
          <div className="p-10 text-center text-xs text-[#929BAB]">
            No history entries recorded yet. Execute queries in Query Studio to populate this log.
          </div>
        ) : (
          <div className="divide-y divide-[#252C39]">
            {history.map((item) => (
              <div key={item.id} className="p-4 space-y-2 hover:bg-[#0E1118]/60">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs font-semibold text-[#F1F3F8]">{item.original_input}</div>
                  <div className="flex items-center gap-2 text-[11px]">
                    <span
                      className={`px-2 py-0.5 rounded font-mono ${
                        item.execution_status === 'success'
                          ? 'bg-emerald-500/15 text-emerald-400'
                          : 'bg-amber-500/15 text-amber-300'
                      }`}
                    >
                      {item.execution_status}
                    </span>
                    <span className="text-[#929BAB] font-mono">
                      {item.row_count} rows · {item.execution_duration_ms.toFixed(2)} ms
                    </span>
                    <button
                      type="button"
                      onClick={() => navigator.clipboard.writeText(item.generated_sql || item.original_input)}
                      className="p-1 rounded border border-[#252C39] text-[#929BAB] hover:text-[#F1F3F8] cursor-pointer"
                      title="Copy SQL"
                    >
                      <Copy className="w-3 h-3" />
                    </button>
                    <button
                      type="button"
                      onClick={() => navigate('/studio', { state: { initialQuery: item.original_input } })}
                      className="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-[#8B7CFF]/15 text-[#8B7CFF] cursor-pointer"
                    >
                      <Play className="w-3 h-3" />
                      Reopen
                    </button>
                  </div>
                </div>
                {item.generated_sql && (
                  <pre className="text-[11px] font-mono text-[#53D7E8] bg-[#090B10] px-3 py-2 rounded border border-[#252C39] overflow-x-auto">
                    {item.generated_sql}
                  </pre>
                )}
                <div className="text-[11px] text-[#626C7C] flex flex-wrap gap-4">
                  <span>DB: {item.database_name}</span>
                  <span>Confidence: {Math.round(item.confidence_score * 100)}%</span>
                  <span>NLP: {item.nlp_duration_ms.toFixed(2)} ms</span>
                  <span>{new Date(item.created_at).toLocaleString()}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </motion.div>
  );
};
