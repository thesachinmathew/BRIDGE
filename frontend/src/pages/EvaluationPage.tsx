import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, Download, FlaskConical, Play, XCircle } from 'lucide-react';
import { api } from '../services/api';
import type { EvaluationCaseResult, EvaluationRun } from '../types/bridge';
import { downloadText } from '../utils/export';

export const EvaluationPage: React.FC = () => {
  const [cases, setCases] = useState<
    Array<{
      test_id: string;
      category: string;
      natural_language: string;
      expected_intent: string;
      expected_tables: string[];
      reference_sql: string;
    }>
  >([]);
  const [latestRun, setLatestRun] = useState<EvaluationRun | null>(null);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [expandedId, setExpandedId] = useState<string | null>(null);

  const load = async () => {
    try {
      const res = await api.getEvaluation();
      setCases(res.cases);
      setLatestRun(res.latest_run);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load evaluation suite');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleRunSuite = async (testIds?: string[]) => {
    setRunning(true);
    setError(null);
    try {
      const res = await api.runEvaluation(testIds);
      setLatestRun(res.run);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Evaluation run failed');
    } finally {
      setRunning(false);
    }
  };

  const resultById = new Map<string, EvaluationCaseResult>();
  latestRun?.results.forEach((r) => resultById.set(r.test_id, r));

  const m = latestRun?.metrics;

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">Evaluation &amp; Testing Suite</h2>
          <p className="text-xs text-[#929BAB]">
            Live execution benchmark across {cases.length} curated test cases covering retrieval, joins, grouping, ranking, ambiguity, and safety rejection.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => handleRunSuite()}
            disabled={running}
            className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#8B7CFF] hover:bg-[#7A6AF5] text-[#090B10] text-xs font-semibold disabled:opacity-40 cursor-pointer"
          >
            <FlaskConical className="w-3.5 h-3.5" />
            {running ? 'Running Suite...' : 'Run Complete Test Suite'}
          </button>
          <button
            type="button"
            onClick={() => latestRun && downloadText(JSON.stringify(latestRun, null, 2), 'bridge-evaluation-results.json')}
            disabled={!latestRun}
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#252C39] bg-[#131722] text-xs text-[#F1F3F8] disabled:opacity-40 cursor-pointer"
          >
            <Download className="w-3.5 h-3.5" />
            Export Results
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
          {error}
        </div>
      )}

      {/* Metrics Grid — genuinely displays "Not evaluated" until a real run exists */}
      <section className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-7 gap-3">
        {[
          ['Execution Accuracy', m ? `${m.query_execution_accuracy}%` : 'Not evaluated'],
          ['SQL Validity', m ? `${m.sql_validity_rate}%` : 'Not evaluated'],
          ['Intent Accuracy', m ? `${m.intent_recognition_accuracy}%` : 'Not evaluated'],
          ['Schema Linking', m ? `${m.schema_linking_accuracy}%` : 'Not evaluated'],
          ['Exact SQL Match', m ? `${m.exact_sql_match_rate}%` : 'Not evaluated'],
          ['Safety Rejection', m ? `${m.safety_rejection_rate}%` : 'Not evaluated'],
          ['Avg Latency', m ? `${m.avg_processing_time_ms.toFixed(2)} ms` : 'Not evaluated'],
        ].map(([label, val]) => (
          <div key={label} className="rounded-xl border border-[#252C39] bg-[#131722] p-3.5">
            <div className="text-[11px] text-[#929BAB]">{label}</div>
            <div className={`text-sm font-mono font-semibold mt-1 ${m ? 'text-[#53D7E8]' : 'text-[#626C7C]'}`}>
              {val}
            </div>
          </div>
        ))}
      </section>

      {/* Test Cases Table */}
      <div className="rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-[#252C39] bg-[#191F2B] text-[11px] uppercase tracking-wider text-[#929BAB]">
              <tr>
                <th className="px-4 py-2.5">ID</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5">Natural Language Input</th>
                <th className="px-4 py-2.5">Expected Intent</th>
                <th className="px-4 py-2.5">Execution Result</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#252C39]/70">
              {cases.map((tc) => {
                const r = resultById.get(tc.test_id);
                const isExpanded = expandedId === tc.test_id;
                return (
                  <React.Fragment key={tc.test_id}>
                    <tr
                      onClick={() => setExpandedId(isExpanded ? null : tc.test_id)}
                      className="hover:bg-[#0E1118]/70 cursor-pointer"
                    >
                      <td className="px-4 py-2.5 font-mono text-[#8B7CFF] whitespace-nowrap">{tc.test_id}</td>
                      <td className="px-4 py-2.5 text-[#929BAB] whitespace-nowrap">{tc.category}</td>
                      <td className="px-4 py-2.5 text-[#F1F3F8] font-medium">{tc.natural_language}</td>
                      <td className="px-4 py-2.5 font-mono text-[#929BAB] whitespace-nowrap">{tc.expected_intent}</td>
                      <td className="px-4 py-2.5 text-[#929BAB]">
                        {r ? r.execution_result : 'Not evaluated'}
                      </td>
                      <td className="px-4 py-2.5 whitespace-nowrap">
                        {!r ? (
                          <span className="text-[#626C7C]">Pending</span>
                        ) : r.correct ? (
                          <span className="inline-flex items-center gap-1 text-emerald-400">
                            <CheckCircle2 className="w-3.5 h-3.5" />
                            Pass ({r.processing_time_ms.toFixed(1)} ms)
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-red-400">
                            <XCircle className="w-3.5 h-3.5" />
                            {r.error_category || 'Fail'}
                          </span>
                        )}
                      </td>
                      <td className="px-4 py-2.5 text-right" onClick={(e) => e.stopPropagation()}>
                        <button
                          type="button"
                          onClick={() => handleRunSuite([tc.test_id])}
                          disabled={running}
                          className="inline-flex items-center gap-1 px-2.5 py-1 rounded border border-[#252C39] bg-[#0E1118] hover:border-[#8B7CFF] text-[11px] text-[#F1F3F8] cursor-pointer"
                        >
                          <Play className="w-3 h-3" />
                          Run
                        </button>
                      </td>
                    </tr>
                    {isExpanded && (
                      <tr className="bg-[#090B10]">
                        <td colSpan={7} className="px-4 py-3 space-y-2">
                          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 text-[11px]">
                            <div>
                              <div className="text-[#929BAB] mb-1">Reference SQL</div>
                              <pre className="font-mono text-[#929BAB] bg-[#131722] p-2.5 rounded border border-[#252C39] overflow-x-auto">
                                {tc.reference_sql || '(Expect clarification or rejection)'}
                              </pre>
                            </div>
                            <div>
                              <div className="text-[#53D7E8] mb-1">Actual Generated SQL</div>
                              <pre className="font-mono text-[#53D7E8] bg-[#131722] p-2.5 rounded border border-[#252C39] overflow-x-auto">
                                {r ? r.generated_sql || `(${r.status}: ${r.execution_result})` : 'Not evaluated yet'}
                              </pre>
                            </div>
                          </div>
                        </td>
                      </tr>
                    )}
                  </React.Fragment>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </motion.div>
  );
};
