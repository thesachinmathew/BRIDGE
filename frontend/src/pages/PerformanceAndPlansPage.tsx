import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { Activity, CheckCircle2, FileCode2, Info, Play, AlertTriangle } from 'lucide-react';
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { api } from '../services/api';
import type { PlanAdvisory, QueryPlanStep } from '../types/bridge';

export const PerformanceAndPlansPage: React.FC<{ defaultTab?: 'performance' | 'plans' }> = ({
  defaultTab = 'performance',
}) => {
  const [tab, setTab] = useState<'performance' | 'plans'>(defaultTab);
  const [perf, setPerf] = useState<{
    summary: Record<string, unknown>;
    stage_averages: Record<string, number>;
    recent_measurements: Array<{
      id: number;
      query: string;
      nlp_ms: number;
      execution_ms: number;
      total_ms: number;
      status: string;
      rows: number;
    }>;
  } | null>(null);

  const [sqlInput, setSqlInput] = useState(
    'SELECT s.student_name, d.department_name, m.marks\nFROM students s\nINNER JOIN departments d ON s.department_id = d.department_id\nINNER JOIN marks m ON s.student_id = m.student_id\nWHERE m.marks > 80\nORDER BY m.marks DESC\nLIMIT 50;'
  );
  const [planResult, setPlanResult] = useState<{
    sql: string;
    query_plan: QueryPlanStep[];
    advisories: PlanAdvisory[];
  } | null>(null);
  const [planError, setPlanError] = useState<string | null>(null);

  useEffect(() => {
    setTab(defaultTab);
  }, [defaultTab]);

  useEffect(() => {
    api.getPerformance().then(setPerf).catch(() => {});
  }, []);

  const handleAnalyse = async () => {
    setPlanError(null);
    try {
      const res = await api.analyseSQL(sqlInput);
      setPlanResult({ sql: res.sql, query_plan: res.query_plan, advisories: res.advisories });
    } catch (err) {
      setPlanError(err instanceof Error ? err.message : 'Query plan analysis failed');
    }
  };

  useEffect(() => {
    if (tab === 'plans' && !planResult) {
      handleAnalyse();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [tab]);

  const stageData = perf
    ? Object.entries(perf.stage_averages)
        .filter(([k]) => k !== 'total_request_ms')
        .map(([k, v]) => ({
          stage: k.replace(/_ms$/, '').replace(/_/g, ' '),
          ms: v,
        }))
    : [];

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">
            {tab === 'performance' ? 'Query Performance Telemetry' : 'SQLite Execution Plan Analyzer'}
          </h2>
          <p className="text-xs text-[#929BAB]">
            Measured per-stage NLP timings and real SQLite EXPLAIN QUERY PLAN inspection.
          </p>
        </div>

        <div className="inline-flex rounded-lg border border-[#252C39] bg-[#131722] p-0.5 text-xs">
          <button
            type="button"
            onClick={() => setTab('performance')}
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-md cursor-pointer ${
              tab === 'performance' ? 'bg-[#191F2B] text-[#F1F3F8] font-medium' : 'text-[#929BAB]'
            }`}
          >
            <Activity className="w-3.5 h-3.5 text-[#8B7CFF]" />
            Performance Metrics
          </button>
          <button
            type="button"
            onClick={() => setTab('plans')}
            className={`inline-flex items-center gap-1.5 px-3 py-1 rounded-md cursor-pointer ${
              tab === 'plans' ? 'bg-[#191F2B] text-[#F1F3F8] font-medium' : 'text-[#929BAB]'
            }`}
          >
            <FileCode2 className="w-3.5 h-3.5 text-[#53D7E8]" />
            EXPLAIN QUERY PLAN
          </button>
        </div>
      </div>

      {tab === 'performance' && (
        <div className="space-y-5">
          <div className="grid grid-cols-2 md:grid-cols-4 gap-3">
            {[
              ['Preprocessing Avg', `${(perf?.stage_averages.preprocessing_ms ?? 0).toFixed(3)} ms`],
              ['Vocabulary Match Avg', `${(perf?.stage_averages.vocabulary_matching_ms ?? 0).toFixed(3)} ms`],
              ['Schema Linking Avg', `${(perf?.stage_averages.schema_linking_ms ?? 0).toFixed(3)} ms`],
              ['DB Execution Avg', `${(perf?.stage_averages.db_execution_ms ?? 0).toFixed(3)} ms`],
            ].map(([label, val]) => (
              <div key={label} className="rounded-xl border border-[#252C39] bg-[#131722] p-4">
                <div className="text-[11px] text-[#929BAB]">{label}</div>
                <div className="text-lg font-mono font-semibold text-[#F1F3F8] mt-1">{val}</div>
              </div>
            ))}
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <div className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-2">
              <div className="text-xs font-semibold text-[#F1F3F8]">Average Stage Latency (ms)</div>
              {perf && perf.recent_measurements.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={stageData} margin={{ bottom: 28 }}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#252C39" />
                      <XAxis dataKey="stage" tick={{ fill: '#929BAB', fontSize: 10 }} angle={-18} textAnchor="end" height={56} />
                      <YAxis tick={{ fill: '#929BAB', fontSize: 10 }} />
                      <Tooltip contentStyle={{ backgroundColor: '#0E1118', borderColor: '#252C39', fontSize: '11px' }} />
                      <Bar dataKey="ms" fill="#8B7CFF" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-64 flex items-center justify-center text-xs text-[#626C7C]">
                  Execute queries in Query Studio to populate stage timings.
                </div>
              )}
            </div>

            <div className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-2">
              <div className="text-xs font-semibold text-[#F1F3F8]">Recent Query Execution Trend (ms)</div>
              {perf && perf.recent_measurements.length > 0 ? (
                <div className="h-64">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={perf.recent_measurements}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#252C39" />
                      <XAxis dataKey="id" tick={{ fill: '#929BAB', fontSize: 10 }} />
                      <YAxis tick={{ fill: '#929BAB', fontSize: 10 }} />
                      <Tooltip contentStyle={{ backgroundColor: '#0E1118', borderColor: '#252C39', fontSize: '11px' }} />
                      <Legend wrapperStyle={{ fontSize: '11px' }} />
                      <Line type="monotone" dataKey="nlp_ms" name="NLP Engine (ms)" stroke="#8B7CFF" strokeWidth={2} />
                      <Line type="monotone" dataKey="execution_ms" name="SQLite Exec (ms)" stroke="#53D7E8" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="h-64 flex items-center justify-center text-xs text-[#626C7C]">
                  No query latency measurements recorded yet.
                </div>
              )}
            </div>
          </div>
        </div>
      )}

      {tab === 'plans' && (
        <div className="space-y-4">
          <div className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-semibold text-[#F1F3F8]">
                Inspect SQLite EXPLAIN QUERY PLAN
              </span>
              <button
                type="button"
                onClick={handleAnalyse}
                className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg bg-[#8B7CFF] text-[#090B10] text-xs font-semibold cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                Run EXPLAIN QUERY PLAN
              </button>
            </div>
            <textarea
              rows={5}
              value={sqlInput}
              onChange={(e) => setSqlInput(e.target.value)}
              className="w-full rounded-lg border border-[#252C39] bg-[#090B10] p-3 text-xs font-mono text-[#F1F3F8]"
            />
            {planError && <div className="text-xs text-red-400">{planError}</div>}
          </div>

          {planResult && (
            <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
              <div className="rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
                <div className="px-4 py-2.5 border-b border-[#252C39] bg-[#191F2B] text-xs font-semibold text-[#F1F3F8]">
                  SQLite Query Plan Steps
                </div>
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[#252C39] text-[11px] text-[#929BAB]">
                    <tr>
                      <th className="px-4 py-2">ID</th>
                      <th className="px-4 py-2">Parent</th>
                      <th className="px-4 py-2">Execution Detail</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#252C39]/70 font-mono">
                    {planResult.query_plan.map((step) => (
                      <tr key={step.id}>
                        <td className="px-4 py-2 text-[#929BAB]">{step.id}</td>
                        <td className="px-4 py-2 text-[#929BAB]">{step.parent}</td>
                        <td className="px-4 py-2 text-[#53D7E8]">{step.detail}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              <div className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-2.5">
                <div className="text-xs font-semibold text-[#F1F3F8]">
                  Deterministic Plan Advisories
                </div>
                {planResult.advisories.length === 0 ? (
                  <div className="text-xs text-[#929BAB]">No advisories emitted for this plan.</div>
                ) : (
                  planResult.advisories.map((adv, idx) => (
                    <div
                      key={idx}
                      className="rounded-lg border border-[#252C39] bg-[#0E1118] p-3 flex items-start gap-2.5 text-xs"
                    >
                      {adv.severity === 'good' ? (
                        <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                      ) : adv.severity === 'warning' ? (
                        <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                      ) : (
                        <Info className="w-4 h-4 text-[#53D7E8] shrink-0 mt-0.5" />
                      )}
                      <div>
                        <div className="font-semibold text-[#F1F3F8]">{adv.title}</div>
                        <div className="text-[#929BAB] mt-0.5 leading-relaxed">{adv.detail}</div>
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>
      )}
    </motion.div>
  );
};
