import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  Activity,
  ArrowRight,
  CheckCircle2,
  Cpu,
  Database,
  Library,
  Sparkles,
  TerminalSquare,
  XCircle,
} from 'lucide-react';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';
import type { QueryHistoryItem } from '../types/bridge';

export const OverviewPage: React.FC = () => {
  const navigate = useNavigate();
  const { status, loading, refreshStatus } = useSystemStatus();
  const [recentHistory, setRecentHistory] = useState<QueryHistoryItem[]>([]);

  useEffect(() => {
    refreshStatus();
    api
      .getHistory()
      .then((res) => setRecentHistory(res.history.slice(0, 6)))
      .catch(() => setRecentHistory([]));
  }, [refreshStatus]);

  const qs = status?.query_stats;
  const vs = status?.vocabulary_stats;

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.2 }}
      className="space-y-6"
    >
      {/* Hero Banner */}
      <section className="rounded-xl border border-[#252C39] bg-[#131722] p-6 lg:p-8 flex flex-col lg:flex-row lg:items-center lg:justify-between gap-6">
        <div className="space-y-2.5 max-w-2xl">
          <div className="inline-flex items-center gap-2 px-2.5 py-1 rounded-md border border-[#252C39] bg-[#0E1118] text-[11px] text-[#929BAB]">
            <Cpu className="w-3.5 h-3.5 text-[#8B7CFF]" />
            <span>Rule-Based Natural Language Processing &amp; Deterministic SQL Generation Engine</span>
          </div>
          <h2 className="text-2xl lg:text-3xl font-semibold tracking-tight text-[#F1F3F8]">
            Your data. Your language.
          </h2>
          <p className="text-sm text-[#929BAB] leading-relaxed">
            Translate everyday questions into structured database queries. No SQL expertise or AI services required.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3 shrink-0">
          <button
            type="button"
            onClick={() => navigate('/studio')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg bg-[#8B7CFF] hover:bg-[#7A6AF5] text-[#090B10] font-medium text-sm transition-colors cursor-pointer"
          >
            <TerminalSquare className="w-4 h-4" />
            Open Query Studio
            <ArrowRight className="w-4 h-4" />
          </button>
          <button
            type="button"
            onClick={() => navigate('/schema')}
            className="inline-flex items-center gap-2 px-4 py-2.5 rounded-lg border border-[#252C39] bg-[#191F2B] hover:bg-[#212838] text-[#F1F3F8] font-medium text-sm transition-colors cursor-pointer"
          >
            <Database className="w-4 h-4 text-[#53D7E8]" />
            Inspect Schema
          </button>
        </div>
      </section>

      {/* Top Metrics Grid */}
      <section className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {/* System Status */}
        <div className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#929BAB]">
              System Status
            </span>
            <Database className="w-4 h-4 text-[#53D7E8]" />
          </div>
          <div className="space-y-2 text-xs">
            <StatusRow
              label="Backend API"
              value={status ? 'Online' : loading ? 'Checking...' : 'Offline'}
              ok={Boolean(status)}
            />
            <StatusRow
              label="Database Connection"
              value={status?.database_connected ? 'Connected' : 'Disconnected'}
              ok={Boolean(status?.database_connected)}
            />
            <StatusRow
              label="Active Database"
              value={status?.active_database ?? 'None'}
              mono
            />
            <StatusRow
              label="Tables / Records"
              value={status ? `${status.table_count} tables · ${status.total_records.toLocaleString()} rows` : '—'}
              mono
            />
            <StatusRow
              label="Vocabulary DB"
              value={status?.vocabulary_status === 'ready' ? 'Loaded' : 'Empty'}
              ok={status?.vocabulary_status === 'ready'}
            />
          </div>
        </div>

        {/* Query Statistics */}
        <div className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#929BAB]">
              Query Statistics
            </span>
            <Activity className="w-4 h-4 text-[#8B7CFF]" />
          </div>
          <div className="grid grid-cols-2 gap-3 pt-1">
            <StatMini label="Total Queries" value={String(qs?.total_queries ?? 0)} />
            <StatMini
              label="Success Rate"
              value={qs && qs.total_queries > 0 ? `${qs.success_rate}%` : '0%'}
            />
            <StatMini label="Successful" value={String(qs?.successful_queries ?? 0)} accent="emerald" />
            <StatMini label="Failed / Blocked" value={String(qs?.failed_queries ?? 0)} accent="red" />
          </div>
          <div className="pt-2 border-t border-[#252C39] flex items-center justify-between text-xs">
            <span className="text-[#929BAB]">Avg Execution Time</span>
            <span className="font-mono text-[#F1F3F8]">
              {qs && qs.successful_queries > 0 ? `${qs.avg_execution_time_ms.toFixed(2)} ms` : '0.00 ms'}
            </span>
          </div>
        </div>

        {/* NLP Engine Statistics */}
        <div className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <span className="text-xs font-semibold uppercase tracking-wider text-[#929BAB]">
              NLP Engine Statistics
            </span>
            <Library className="w-4 h-4 text-[#53D7E8]" />
          </div>
          <div className="grid grid-cols-2 gap-3 pt-1">
            <StatMini label="Vocabulary Entries" value={String(vs?.total_entries ?? 0)} />
            <StatMini label="Phrase Patterns" value={String(vs?.phrase_entries ?? 0)} />
            <StatMini label="Supported Ops" value={String(status?.supported_operations.length ?? 0)} />
            <StatMini label="Processed Requests" value={String(qs?.total_queries ?? 0)} />
          </div>
          <div className="pt-2 border-t border-[#252C39] flex items-center justify-between text-xs">
            <span className="text-[#929BAB]">Avg Interpretation Time</span>
            <span className="font-mono text-[#F1F3F8]">
              {qs && qs.total_queries > 0 ? `${qs.avg_interpretation_time_ms.toFixed(2)} ms` : '0.00 ms'}
            </span>
          </div>
        </div>
      </section>

      {/* Suggested Queries & Recent Activity */}
      <section className="grid grid-cols-1 lg:grid-cols-12 gap-4">
        <div className="lg:col-span-5 rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F1F3F8]">Suggested Schema Queries</h3>
            <Sparkles className="w-4 h-4 text-[#8B7CFF]" />
          </div>
          <p className="text-xs text-[#929BAB]">
            Generated from the active schema ({status?.active_database ?? 'disconnected'}). Click any prompt to open it in Query Studio.
          </p>
          {status?.suggested_queries?.length ? (
            <div className="space-y-2 pt-1">
              {status.suggested_queries.map((item) => (
                <button
                  key={item.query}
                  type="button"
                  onClick={() => navigate('/studio', { state: { initialQuery: item.query } })}
                  className="w-full text-left px-3 py-2.5 rounded-lg border border-[#252C39] bg-[#0E1118] hover:border-[#8B7CFF]/60 hover:bg-[#191F2B] transition-colors flex items-center justify-between gap-3 cursor-pointer"
                >
                  <div className="min-w-0">
                    <div className="text-[11px] uppercase tracking-wider text-[#8B7CFF] font-medium">
                      {item.label}
                    </div>
                    <div className="text-xs text-[#F1F3F8] truncate mt-0.5">{item.query}</div>
                  </div>
                  <ArrowRight className="w-3.5 h-3.5 text-[#626C7C] shrink-0" />
                </button>
              ))}
            </div>
          ) : (
            <div className="rounded-lg border border-dashed border-[#252C39] p-6 text-center text-xs text-[#626C7C]">
              Connect a SQLite database to generate schema-aware query suggestions.
            </div>
          )}
        </div>

        <div className="lg:col-span-7 rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-[#F1F3F8]">Recent Query Activity</h3>
            <button
              type="button"
              onClick={() => navigate('/history')}
              className="text-xs text-[#8B7CFF] hover:underline cursor-pointer"
            >
              View all history
            </button>
          </div>
          {recentHistory.length === 0 ? (
            <div className="rounded-lg border border-dashed border-[#252C39] p-10 text-center space-y-2">
              <div className="text-sm font-medium text-[#F1F3F8]">No queries executed yet</div>
              <p className="text-xs text-[#929BAB]">
                Run a natural-language query in Query Studio to record real timings, SQL output, and execution metrics.
              </p>
            </div>
          ) : (
            <div className="divide-y divide-[#252C39] border border-[#252C39] rounded-lg bg-[#0E1118]">
              {recentHistory.map((item) => (
                <div
                  key={item.id}
                  onClick={() => navigate('/studio', { state: { initialQuery: item.original_input } })}
                  className="p-3 hover:bg-[#191F2B]/70 transition-colors cursor-pointer space-y-1"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-xs font-medium text-[#F1F3F8] truncate">
                      {item.original_input}
                    </span>
                    <span className="inline-flex items-center gap-1 text-[11px] shrink-0">
                      {item.execution_status === 'success' ? (
                        <span className="inline-flex items-center gap-1 text-emerald-400">
                          <CheckCircle2 className="w-3 h-3" />
                          {item.row_count} rows · {item.execution_duration_ms.toFixed(2)} ms
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-1 text-amber-400">
                          <XCircle className="w-3 h-3" />
                          {item.execution_status}
                        </span>
                      )}
                    </span>
                  </div>
                  {item.generated_sql && (
                    <div className="text-[11px] font-mono text-[#929BAB] truncate">
                      {item.generated_sql.replace(/\s+/g, ' ')}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </section>
    </motion.div>
  );
};

const StatusRow: React.FC<{ label: string; value: string; ok?: boolean; mono?: boolean }> = ({
  label,
  value,
  ok,
  mono,
}) => (
  <div className="flex items-center justify-between py-0.5">
    <span className="text-[#929BAB]">{label}</span>
    <span
      className={`${mono ? 'font-mono' : 'font-medium'} ${
        ok === true ? 'text-emerald-400' : ok === false ? 'text-amber-400' : 'text-[#F1F3F8]'
      }`}
    >
      {value}
    </span>
  </div>
);

const StatMini: React.FC<{ label: string; value: string; accent?: 'emerald' | 'red' }> = ({
  label,
  value,
  accent,
}) => (
  <div className="rounded-lg border border-[#252C39] bg-[#0E1118] px-3 py-2">
    <div className="text-[11px] text-[#929BAB]">{label}</div>
    <div
      className={`text-lg font-semibold font-mono mt-0.5 ${
        accent === 'emerald'
          ? 'text-emerald-400'
          : accent === 'red'
          ? 'text-red-400'
          : 'text-[#F1F3F8]'
      }`}
    >
      {value}
    </div>
  </div>
);
