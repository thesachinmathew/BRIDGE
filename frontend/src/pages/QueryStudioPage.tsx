import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  AlertTriangle,
  BookmarkPlus,
  CheckCircle2,
  ChevronDown,
  ChevronRight,
  Clock,
  Eraser,
  Play,
  ShieldAlert,
  Sparkles,
  Wrench,
} from 'lucide-react';
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { ResultsDataGrid } from '../components/ResultsDataGrid';
import { SQLHighlighter } from '../components/SQLHighlighter';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';
import type { NLPRunResponse } from '../types/bridge';

const EXAMPLE_QUERIES = [
  'Retrieve student data',
  'Show all learners',
  'Find students who scored more than 80 marks',
  'Count students in each department',
  'Show departments with more than 20 students',
  'Show the top five departments with the highest average student marks',
  'Show students who have no enrollments',
  'Find students with attendance below 75',
  'Find students admitted after 2023-01-01',
  'Show all unique cities',
  'Find student names starting with A',
  'Show students without an email',
];

export const QueryStudioPage: React.FC = () => {
  const location = useLocation();
  const { status, refreshStatus } = useSystemStatus();

  const initialQuery = (location.state as { initialQuery?: string } | null)?.initialQuery ?? '';
  const [queryText, setQueryText] = useState(initialQuery);
  const [processing, setProcessing] = useState(false);
  const [executingOnly, setExecutingOnly] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<NLPRunResponse | null>(null);
  const [expandedStages, setExpandedStages] = useState<Record<string, boolean>>({
    intent: true,
    entities: true,
    ir: false,
    confidence: true,
  });

  // Save query modal state
  const [saveOpen, setSaveOpen] = useState(false);
  const [saveTitle, setSaveTitle] = useState('');
  const [saveCategory, setSaveCategory] = useState('Analytics');
  const [saveDesc, setSaveDesc] = useState('');
  const [saveFeedback, setSaveFeedback] = useState<string | null>(null);

  useEffect(() => {
    if (initialQuery) {
      setQueryText(initialQuery);
    }
  }, [initialQuery]);

  const handleInterpretAndRun = async (overrideQuery?: string) => {
    const q = (overrideQuery ?? queryText).trim();
    if (!q) {
      setError('Enter a natural-language query to process.');
      return;
    }
    setProcessing(true);
    setError(null);
    try {
      const data = await api.runNLPipeline(q);
      setResult(data);
      refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Query processing failed');
    } finally {
      setProcessing(false);
    }
  };

  const handleInterpretOnly = async () => {
    const q = queryText.trim();
    if (!q) {
      setError('Enter a natural-language query to interpret.');
      return;
    }
    setProcessing(true);
    setError(null);
    try {
      const data = await api.interpretNL(q);
      setResult(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Interpretation failed');
    } finally {
      setProcessing(false);
    }
  };

  const handleExecuteGeneratedSQL = async () => {
    if (!result?.generated_sql) return;
    setExecutingOnly(true);
    setError(null);
    try {
      const execRes = await api.executeSQL(
        result.parameterized_sql || result.generated_sql,
        result.params || [],
        result.original_input
      );
      setResult({
        ...result,
        validation: execRes.validation,
        execution: {
          columns: execRes.columns,
          rows: execRes.rows,
          row_count: execRes.row_count,
          execution_time_ms: execRes.execution_time_ms,
        },
        query_plan: execRes.query_plan,
        advisories: execRes.advisories,
      });
      refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Execution failed');
    } finally {
      setExecutingOnly(false);
    }
  };

  const handleSaveQuery = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!result?.generated_sql || !saveTitle.trim()) return;
    try {
      await api.createSavedQuery({
        title: saveTitle.trim(),
        description: saveDesc.trim(),
        category: saveCategory,
        natural_language: result.original_input,
        sql_query: result.generated_sql,
      });
      setSaveFeedback('Saved to Saved Queries.');
      setTimeout(() => {
        setSaveOpen(false);
        setSaveFeedback(null);
        setSaveTitle('');
        setSaveDesc('');
      }, 900);
    } catch (err) {
      setSaveFeedback(err instanceof Error ? err.message : 'Save failed');
    }
  };

  const toggleStage = (key: string) =>
    setExpandedStages((prev) => ({ ...prev, [key]: !prev[key] }));

  const confidenceChartData = result
    ? Object.entries(result.confidence.components).map(([k, v]) => ({
        factor: k.replace(/_/g, ' '),
        score: Math.round(v * 100),
      }))
    : [];

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      {/* Natural Language Editor Card */}
      <section className="rounded-xl border border-[#252C39] bg-[#131722] p-4 lg:p-5 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-[#F1F3F8]">Natural Language Query Editor</h2>
            <p className="text-xs text-[#929BAB]">
              Deterministic local NLP pipeline connected to{' '}
              <span className="font-mono text-[#53D7E8]">
                {status?.active_database ?? 'No database connected'}
              </span>
            </p>
          </div>
          <div className="flex items-center gap-2 text-[11px] text-[#626C7C]">
            <span className="px-2 py-0.5 rounded border border-[#252C39] bg-[#0E1118] font-mono">
              Ctrl + Enter
            </span>
            <span>to run</span>
          </div>
        </div>

        <textarea
          rows={3}
          value={queryText}
          onChange={(e) => setQueryText(e.target.value)}
          onKeyDown={(e) => {
            if ((e.ctrlKey || e.metaKey) && e.key === 'Enter') {
              e.preventDefault();
              handleInterpretAndRun();
            }
          }}
          placeholder="Describe the data you want to retrieve..."
          className="w-full rounded-lg border border-[#252C39] bg-[#090B10] px-3.5 py-2.5 text-sm text-[#F1F3F8] placeholder:text-[#626C7C] focus:outline-none focus:border-[#8B7CFF] resize-y"
        />

        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={() => handleInterpretAndRun()}
              disabled={processing || !status?.database_connected}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-[#8B7CFF] hover:bg-[#7A6AF5] text-[#090B10] text-xs font-semibold transition-colors disabled:opacity-40 cursor-pointer"
            >
              <Play className="w-3.5 h-3.5" />
              {processing ? 'Processing Pipeline...' : 'Translate & Execute'}
            </button>

            <button
              type="button"
              onClick={handleInterpretOnly}
              disabled={processing || !status?.database_connected}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#252C39] bg-[#191F2B] hover:bg-[#222A3A] text-xs text-[#F1F3F8] disabled:opacity-40 cursor-pointer"
            >
              <Wrench className="w-3.5 h-3.5 text-[#53D7E8]" />
              Interpret Only
            </button>

            {result?.generated_sql && (
              <button
                type="button"
                onClick={handleExecuteGeneratedSQL}
                disabled={executingOnly}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-emerald-500/30 bg-emerald-500/10 hover:bg-emerald-500/20 text-xs text-emerald-300 cursor-pointer"
              >
                <Play className="w-3.5 h-3.5" />
                {executingOnly ? 'Executing...' : 'Execute SQL'}
              </button>
            )}

            {result?.generated_sql && (
              <button
                type="button"
                onClick={() => setSaveOpen(true)}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-[#252C39] bg-[#0E1118] hover:bg-[#191F2B] text-xs text-[#929BAB] hover:text-[#F1F3F8] cursor-pointer"
              >
                <BookmarkPlus className="w-3.5 h-3.5" />
                Save Query
              </button>
            )}
          </div>

          <button
            type="button"
            onClick={() => {
              setQueryText('');
              setResult(null);
              setError(null);
            }}
            className="inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg text-xs text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] cursor-pointer"
          >
            <Eraser className="w-3.5 h-3.5" />
            Clear
          </button>
        </div>

        {/* Example Prompts */}
        <div className="pt-2 border-t border-[#252C39] flex flex-wrap items-center gap-1.5">
          <span className="text-[11px] text-[#626C7C] mr-1 inline-flex items-center gap-1">
            <Sparkles className="w-3 h-3 text-[#8B7CFF]" />
            Examples:
          </span>
          {EXAMPLE_QUERIES.map((ex) => (
            <button
              key={ex}
              type="button"
              onClick={() => {
                setQueryText(ex);
                handleInterpretAndRun(ex);
              }}
              className="px-2 py-0.5 rounded border border-[#252C39] bg-[#0E1118] hover:border-[#8B7CFF]/60 text-[11px] text-[#929BAB] hover:text-[#F1F3F8] transition-colors cursor-pointer"
            >
              {ex}
            </button>
          ))}
        </div>
      </section>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-3 text-xs text-red-300 flex items-center gap-2">
          <ShieldAlert className="w-4 h-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      {/* Real Measured Processing Pipeline Timings */}
      {result && (
        <section className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Clock className="w-4 h-4 text-[#53D7E8]" />
              <span className="text-xs font-semibold text-[#F1F3F8]">
                Measured Local Pipeline Stages
              </span>
            </div>
            <span className="text-xs font-mono text-[#929BAB]">
              Total NLP: {result.timings.total_nlp_ms?.toFixed(2) ?? 0} ms
              {typeof result.timings.db_execution_ms === 'number'
                ? ` · DB Exec: ${result.timings.db_execution_ms.toFixed(2)} ms`
                : ''}
            </span>
          </div>
          <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2">
            {[
              ['1. Preprocess', result.timings.preprocessing_ms],
              ['2. Vocabulary', result.timings.vocabulary_matching_ms],
              ['3. Intent', result.timings.intent_extraction_ms],
              ['4. Schema Link', result.timings.schema_linking_ms],
              ['5. SQL Gen & Val', (result.timings.sql_generation_ms ?? 0) + (result.timings.validation_ms ?? 0)],
              ['6. DB Execution', result.timings.db_execution_ms ?? 0],
            ].map(([label, ms]) => (
              <div
                key={String(label)}
                className="rounded-lg border border-[#252C39] bg-[#0E1118] px-3 py-2"
              >
                <div className="flex items-center justify-between text-[11px] text-[#929BAB]">
                  <span>{label}</span>
                  <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                </div>
                <div className="text-xs font-mono text-[#F1F3F8] mt-1">
                  {Number(ms ?? 0).toFixed(2)} ms
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Clarification or Security Rejection Banner */}
      {result && result.status !== 'ready' && (
        <section
          className={`rounded-xl border p-5 space-y-3 ${
            result.status === 'rejected'
              ? 'border-red-500/30 bg-red-500/10'
              : 'border-amber-500/30 bg-amber-500/10'
          }`}
        >
          <div className="flex items-start gap-3">
            {result.status === 'rejected' ? (
              <ShieldAlert className="w-5 h-5 text-red-400 shrink-0 mt-0.5" />
            ) : (
              <AlertTriangle className="w-5 h-5 text-amber-400 shrink-0 mt-0.5" />
            )}
            <div className="space-y-2 flex-1">
              <div className="text-sm font-semibold text-[#F1F3F8]">
                {result.status === 'rejected'
                  ? 'Unsafe Request Rejected by Security Policy'
                  : 'Clarification Required — Query Not Executed'}
              </div>
              <p className="text-xs text-[#F1F3F8]/90 leading-relaxed">{result.explanation}</p>

              {result.confidence.candidate_mappings.length > 0 && (
                <div className="pt-2 space-y-1.5">
                  <div className="text-[11px] uppercase tracking-wider text-[#929BAB]">
                    Suggested Clarifications
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {result.confidence.candidate_mappings.map((cand) => (
                      <button
                        key={cand.suggested_query}
                        type="button"
                        onClick={() => {
                          setQueryText(cand.suggested_query);
                          handleInterpretAndRun(cand.suggested_query);
                        }}
                        className="px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#0E1118] hover:border-[#8B7CFF] text-xs text-[#F1F3F8] cursor-pointer"
                      >
                        {cand.label}: <span className="font-mono text-[#8B7CFF]">{cand.suggested_query}</span>
                      </button>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </section>
      )}

      {/* Generated SQL + Deterministic Explanation + Results Grid */}
      {result && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
          {/* Left 7 cols: SQL, Explanation, Results */}
          <div className="lg:col-span-7 space-y-4">
            <SQLHighlighter
              sql={result.generated_sql}
              valid={result.validation?.valid}
              validationErrors={result.validation?.errors}
              validationWarnings={result.validation?.warnings}
            />

            {/* Deterministic Explanation */}
            <div className="rounded-lg border border-[#252C39] bg-[#131722] p-4 space-y-1.5">
              <div className="text-[11px] font-semibold uppercase tracking-wider text-[#8B7CFF]">
                Deterministic Query Explanation
              </div>
              <p className="text-xs text-[#F1F3F8] leading-relaxed">{result.explanation}</p>
            </div>

            {/* Results Table */}
            {result.execution && (
              <ResultsDataGrid
                columns={result.execution.columns}
                rows={result.execution.rows}
                executionTimeMs={result.execution.execution_time_ms}
              />
            )}
          </div>

          {/* Right 5 cols: Vocabulary Matching + Interpretation Breakdown + Confidence */}
          <div className="lg:col-span-5 space-y-4">
            {/* Vocabulary Matching Panel */}
            <div className="rounded-lg border border-[#252C39] bg-[#131722] overflow-hidden">
              <div className="px-4 py-2.5 border-b border-[#252C39] bg-[#191F2B] flex items-center justify-between">
                <span className="text-xs font-semibold text-[#F1F3F8]">
                  Local Vocabulary Matches ({result.matched_vocabulary.length})
                </span>
                <span className="text-[11px] text-[#929BAB]">Dictionary Lookup</span>
              </div>
              {result.matched_vocabulary.length === 0 ? (
                <div className="p-4 text-xs text-[#626C7C]">No dictionary entries matched.</div>
              ) : (
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-[#252C39] text-[11px] text-[#929BAB]">
                    <tr>
                      <th className="px-3.5 py-2 font-medium">Matched Term</th>
                      <th className="px-3.5 py-2 font-medium">Type</th>
                      <th className="px-3.5 py-2 font-medium">Canonical Mapping</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#252C39]/70">
                    {result.matched_vocabulary.map((m, idx) => (
                      <tr key={idx}>
                        <td className="px-3.5 py-2 font-mono text-[#F1F3F8]">{m.matched_text}</td>
                        <td className="px-3.5 py-2">
                          <span className="px-1.5 py-0.5 rounded bg-[#0E1118] border border-[#252C39] text-[10px] text-[#929BAB]">
                            {m.match_type}
                          </span>
                        </td>
                        <td className="px-3.5 py-2 font-mono text-[#53D7E8]">{m.target_mapping}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              )}
            </div>

            {/* Expandable Interpretation Stages */}
            <div className="rounded-lg border border-[#252C39] bg-[#131722] divide-y divide-[#252C39]">
              <StageSection
                title="Intent & Operations"
                badge={result.intent.primary_intent}
                open={expandedStages.intent}
                onToggle={() => toggleStage('intent')}
              >
                <div className="space-y-2 text-xs">
                  <div className="flex flex-wrap gap-1.5">
                    {result.intent.operations.map((op) => (
                      <span
                        key={op}
                        className="px-2 py-0.5 rounded bg-[#8B7CFF]/15 border border-[#8B7CFF]/30 text-[#8B7CFF] font-mono text-[11px]"
                      >
                        {op}
                      </span>
                    ))}
                  </div>
                  <div className="text-[#929BAB]">
                    Normalized: <span className="font-mono text-[#F1F3F8]">{result.normalized_text}</span>
                  </div>
                </div>
              </StageSection>

              <StageSection
                title="Schema Linking & Conditions"
                badge={result.schema_links.primary_table ?? 'Unlinked'}
                open={expandedStages.entities}
                onToggle={() => toggleStage('entities')}
              >
                <div className="space-y-2 text-xs">
                  <div>
                    <span className="text-[#929BAB]">Tables: </span>
                    <span className="font-mono text-[#F1F3F8]">
                      {result.schema_links.required_tables.join(', ') || 'None'}
                    </span>
                  </div>
                  {result.schema_links.joins.length > 0 && (
                    <div>
                      <span className="text-[#929BAB]">FK Joins: </span>
                      <span className="font-mono text-[#53D7E8]">
                        {result.schema_links.joins
                          .map((j) => `${j.left_table}.${j.left_column} = ${j.right_table}.${j.right_column}`)
                          .join(' | ')}
                      </span>
                    </div>
                  )}
                  {result.conditions.length > 0 && (
                    <div>
                      <span className="text-[#929BAB]">Conditions: </span>
                      <div className="mt-1 space-y-1">
                        {result.conditions.map((c, idx) => (
                          <div
                            key={idx}
                            className="font-mono text-[11px] px-2 py-1 rounded bg-[#0E1118] border border-[#252C39]"
                          >
                            [{c.clause}] {c.target} {c.operator} {c.value !== null && c.value !== undefined ? String(c.value) : ''}
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              </StageSection>

              <StageSection
                title="Confidence Breakdown"
                badge={`${Math.round(result.confidence.overall_score * 100)}%`}
                open={expandedStages.confidence}
                onToggle={() => toggleStage('confidence')}
              >
                <div className="h-44">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={confidenceChartData} layout="vertical" margin={{ left: 10, right: 16 }}>
                      <XAxis type="number" domain={[0, 100]} tick={{ fill: '#626C7C', fontSize: 10 }} />
                      <YAxis
                        type="category"
                        dataKey="factor"
                        width={118}
                        tick={{ fill: '#929BAB', fontSize: 10 }}
                      />
                      <Tooltip
                        contentStyle={{
                          backgroundColor: '#0E1118',
                          borderColor: '#252C39',
                          fontSize: '11px',
                        }}
                      />
                      <Bar dataKey="score" fill="#53D7E8" radius={[0, 3, 3, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </StageSection>

              <StageSection
                title="Intermediate Structured Query (IR)"
                badge="JSON"
                open={expandedStages.ir}
                onToggle={() => toggleStage('ir')}
              >
                <pre className="text-[11px] font-mono text-[#929BAB] bg-[#090B10] p-2.5 rounded border border-[#252C39] overflow-x-auto">
                  {JSON.stringify(result.structured_query, null, 2)}
                </pre>
              </StageSection>
            </div>
          </div>
        </div>
      )}

      {/* Save Query Modal */}
      {saveOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleSaveQuery}
            className="w-full max-w-md rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-4"
          >
            <h3 className="text-sm font-semibold text-[#F1F3F8]">Save Query</h3>
            <div className="space-y-3 text-xs">
              <div>
                <label className="block text-[#929BAB] mb-1">Title</label>
                <input
                  type="text"
                  required
                  value={saveTitle}
                  onChange={(e) => setSaveTitle(e.target.value)}
                  placeholder="e.g., High-scoring students above 80"
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
                />
              </div>
              <div>
                <label className="block text-[#929BAB] mb-1">Category</label>
                <input
                  type="text"
                  value={saveCategory}
                  onChange={(e) => setSaveCategory(e.target.value)}
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
                />
              </div>
              <div>
                <label className="block text-[#929BAB] mb-1">Description</label>
                <textarea
                  rows={2}
                  value={saveDesc}
                  onChange={(e) => setSaveDesc(e.target.value)}
                  placeholder="Optional notes..."
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
                />
              </div>
              {saveFeedback && <div className="text-emerald-400">{saveFeedback}</div>}
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setSaveOpen(false)}
                className="px-3 py-1.5 rounded border border-[#252C39] text-xs text-[#929BAB] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-3.5 py-1.5 rounded bg-[#8B7CFF] text-[#090B10] text-xs font-semibold cursor-pointer"
              >
                Save Query
              </button>
            </div>
          </form>
        </div>
      )}
    </motion.div>
  );
};

const StageSection: React.FC<{
  title: string;
  badge: string;
  open: boolean;
  onToggle: () => void;
  children: React.ReactNode;
}> = ({ title, badge, open, onToggle, children }) => (
  <div>
    <button
      type="button"
      onClick={onToggle}
      className="w-full flex items-center justify-between px-4 py-2.5 text-left hover:bg-[#191F2B]/50 transition-colors cursor-pointer"
    >
      <span className="inline-flex items-center gap-2 text-xs font-semibold text-[#F1F3F8]">
        {open ? <ChevronDown className="w-3.5 h-3.5 text-[#929BAB]" /> : <ChevronRight className="w-3.5 h-3.5 text-[#929BAB]" />}
        {title}
      </span>
      <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-[#0E1118] border border-[#252C39] text-[#53D7E8]">
        {badge}
      </span>
    </button>
    {open && <div className="px-4 pb-3 pt-1">{children}</div>}
  </div>
);
