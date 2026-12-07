import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import {
  CheckCircle2,
  Download,
  FlaskConical,
  Pencil,
  Plus,
  Search,
  Trash2,
  Upload,
} from 'lucide-react';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';
import type { VocabularyEntry, VocabularyStats } from '../types/bridge';
import { downloadText } from '../utils/export';

export const VocabularyPage: React.FC<{ defaultTab?: 'browse' | 'manage' }> = ({
  defaultTab = 'browse',
}) => {
  const { refreshStatus } = useSystemStatus();
  const [entries, setEntries] = useState<VocabularyEntry[]>([]);
  const [stats, setStats] = useState<VocabularyStats | null>(null);
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('All');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [feedback, setFeedback] = useState<string | null>(null);

  // Live vocabulary tester
  const [testSentence, setTestSentence] = useState('Show highest scoring learners from Chennai');
  const [testResult, setTestResult] = useState<{
    original: string;
    normalized: string;
    recognized_words: Array<Record<string, unknown>>;
    recognized_phrases: Array<Record<string, unknown>>;
    all_matches: Array<Record<string, unknown>>;
    canonical_operations: string[];
    unrecognized_words: string[];
    schema_matches: Array<Record<string, unknown>>;
  } | null>(null);

  // Add / Edit modal
  const [modalOpen, setModalOpen] = useState(false);
  const [editingId, setEditingId] = useState<number | null>(null);
  const [formTerm, setFormTerm] = useState('');
  const [formOp, setFormOp] = useState('SELECT');
  const [formCat, setFormCat] = useState('Retrieval');
  const [formSynonyms, setFormSynonyms] = useState('');
  const [formTarget, setFormTarget] = useState('SELECT');
  const [formPriority, setFormPriority] = useState(70);

  const loadVocabulary = async (s = search, c = category) => {
    setLoading(true);
    try {
      const data = await api.listVocabulary(s, c);
      setEntries(data.entries);
      setStats(data.stats);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load vocabulary');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadVocabulary();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [category, defaultTab]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadVocabulary(search, category);
  };

  const handleTestPhrase = async () => {
    if (!testSentence.trim()) return;
    try {
      const res = await api.testVocabulary(testSentence.trim());
      setTestResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Vocabulary test failed');
    }
  };

  const openAddModal = () => {
    setEditingId(null);
    setFormTerm('');
    setFormOp('ENTITY_ALIAS');
    setFormCat('Database entities');
    setFormSynonyms('');
    setFormTarget('students');
    setFormPriority(75);
    setModalOpen(true);
  };

  const openEditModal = (entry: VocabularyEntry) => {
    setEditingId(entry.id);
    setFormTerm(entry.term);
    setFormOp(entry.canonical_operation);
    setFormCat(entry.category);
    setFormSynonyms(entry.synonyms.join(', '));
    setFormTarget(entry.target_mapping);
    setFormPriority(entry.priority);
    setModalOpen(true);
  };

  const handleSaveEntry = async (e: React.FormEvent) => {
    e.preventDefault();
    const payload = {
      term: formTerm.trim(),
      canonical_operation: formOp.trim(),
      category: formCat,
      synonyms: formSynonyms
        .split(',')
        .map((s) => s.trim())
        .filter(Boolean),
      target_mapping: formTarget.trim() || formOp.trim(),
      priority: Number(formPriority),
    };
    try {
      if (editingId !== null) {
        await api.updateVocabulary(editingId, payload);
        setFeedback(`Updated '${payload.term}' and reloaded NLP matcher.`);
      } else {
        await api.createVocabulary(payload);
        setFeedback(`Added '${payload.term}' and reloaded NLP matcher.`);
      }
      setModalOpen(false);
      await loadVocabulary();
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to save entry');
    }
  };

  const handleDelete = async (entry: VocabularyEntry) => {
    try {
      await api.deleteVocabulary(entry.id);
      setFeedback(`Deleted '${entry.term}'.`);
      await loadVocabulary();
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Delete failed');
    }
  };

  const handleExport = async () => {
    const res = await api.exportVocabulary();
    downloadText(JSON.stringify(res.entries, null, 2), 'bridge-vocabulary.json');
  };

  const handleImportFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      const list = Array.isArray(parsed) ? parsed : parsed.entries;
      if (!Array.isArray(list)) {
        throw new Error('JSON must be an array of vocabulary entries or { entries: [...] }.');
      }
      const res = await api.importVocabulary(list, true);
      setFeedback(`Imported vocabulary: ${res.inserted} inserted, ${res.updated} updated, ${res.skipped} skipped.`);
      await loadVocabulary();
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Import failed');
    }
    e.target.value = '';
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      {/* Header & Dynamic Counts */}
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">
            Local Vocabulary &amp; Synonym Dictionary
          </h2>
          <p className="text-xs text-[#929BAB]">
            {stats
              ? `${stats.total_entries} registered entries (${stats.phrase_entries} multiword phrases, ${stats.single_word_entries} single terms, ${stats.total_synonym_links} synonym links)`
              : 'Loading vocabulary metadata...'}
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={openAddModal}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#8B7CFF] hover:bg-[#7A6AF5] text-[#090B10] text-xs font-semibold cursor-pointer"
          >
            <Plus className="w-3.5 h-3.5" />
            Add Entry
          </button>
          <label className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#131722] hover:bg-[#191F2B] text-xs text-[#F1F3F8] cursor-pointer">
            <Upload className="w-3.5 h-3.5 text-[#53D7E8]" />
            Import JSON
            <input type="file" accept=".json" onChange={handleImportFile} className="hidden" />
          </label>
          <button
            type="button"
            onClick={handleExport}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#131722] hover:bg-[#191F2B] text-xs text-[#F1F3F8] cursor-pointer"
          >
            <Download className="w-3.5 h-3.5 text-[#929BAB]" />
            Export JSON
          </button>
        </div>
      </div>

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
          {error}
        </div>
      )}
      {feedback && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          <span>{feedback}</span>
        </div>
      )}

      {/* Live Vocabulary Testing Panel */}
      <section className="rounded-xl border border-[#252C39] bg-[#131722] p-4 space-y-3">
        <div className="flex items-center gap-2 text-xs font-semibold text-[#F1F3F8]">
          <FlaskConical className="w-4 h-4 text-[#53D7E8]" />
          <span>Live Vocabulary &amp; Phrase Tester</span>
        </div>
        <div className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            value={testSentence}
            onChange={(e) => setTestSentence(e.target.value)}
            placeholder="Enter a sentence to test phrase recognition, synonyms, and schema matches..."
            className="flex-1 rounded-lg border border-[#252C39] bg-[#090B10] px-3 py-2 text-xs text-[#F1F3F8]"
          />
          <button
            type="button"
            onClick={handleTestPhrase}
            className="px-4 py-2 rounded-lg border border-[#53D7E8]/40 bg-[#53D7E8]/10 hover:bg-[#53D7E8]/20 text-xs font-medium text-[#53D7E8] cursor-pointer"
          >
            Test Against Vocabulary
          </button>
        </div>

        {testResult && (
          <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 text-xs">
            <div className="rounded-lg border border-[#252C39] bg-[#0E1118] p-3 space-y-1.5">
              <div className="text-[11px] font-semibold text-[#8B7CFF] uppercase">
                Phrases &amp; Canonical Ops
              </div>
              <div className="flex flex-wrap gap-1.5">
                {testResult.canonical_operations.map((op) => (
                  <span
                    key={op}
                    className="px-2 py-0.5 rounded bg-[#8B7CFF]/15 text-[#8B7CFF] font-mono text-[11px]"
                  >
                    {op}
                  </span>
                ))}
                {testResult.canonical_operations.length === 0 && (
                  <span className="text-[#626C7C]">None matched</span>
                )}
              </div>
            </div>
            <div className="rounded-lg border border-[#252C39] bg-[#0E1118] p-3 space-y-1.5">
              <div className="text-[11px] font-semibold text-[#53D7E8] uppercase">
                Recognized Terms ({testResult.all_matches.length})
              </div>
              <div className="space-y-1 max-h-28 overflow-y-auto">
                {testResult.all_matches.map((m, i) => (
                  <div key={i} className="font-mono text-[11px] text-[#F1F3F8]">
                    {String(m.matched_text)} → <span className="text-[#53D7E8]">{String(m.target_mapping)}</span> ({String(m.match_type)})
                  </div>
                ))}
              </div>
            </div>
            <div className="rounded-lg border border-[#252C39] bg-[#0E1118] p-3 space-y-1.5">
              <div className="text-[11px] font-semibold text-[#929BAB] uppercase">
                Schema &amp; Unrecognized
              </div>
              <div className="text-[11px] text-[#F1F3F8] font-mono">
                Schema: {testResult.schema_matches.map((s) => `${String(s.table_name)}${s.column_name ? '.' + String(s.column_name) : ''}`).join(', ') || 'None'}
              </div>
              <div className="text-[11px] text-amber-400 font-mono">
                Unrecognized: {testResult.unrecognized_words.join(', ') || 'None'}
              </div>
            </div>
          </div>
        )}
      </section>

      {/* Filters & Search */}
      <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {['All', ...(stats?.available_categories ?? [])].map((cat) => (
            <button
              key={cat}
              type="button"
              onClick={() => setCategory(cat)}
              className={`px-2.5 py-1 rounded-md text-[11px] border transition-colors cursor-pointer ${
                category === cat
                  ? 'border-[#8B7CFF] bg-[#8B7CFF]/15 text-[#F1F3F8] font-medium'
                  : 'border-[#252C39] bg-[#131722] text-[#929BAB] hover:text-[#F1F3F8]'
              }`}
            >
              {cat}
            </button>
          ))}
        </div>

        <form onSubmit={handleSearchSubmit} className="flex gap-2 shrink-0">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#626C7C] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search term, synonym, op..."
              className="w-56 pl-8 pr-3 py-1.5 rounded-lg border border-[#252C39] bg-[#131722] text-xs text-[#F1F3F8]"
            />
          </div>
          <button
            type="submit"
            className="px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#191F2B] text-xs text-[#F1F3F8] cursor-pointer"
          >
            Search
          </button>
        </form>
      </div>

      {/* Vocabulary Table */}
      <div className="rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
        <div className="overflow-x-auto max-h-[540px]">
          <table className="w-full text-left text-xs">
            <thead className="sticky top-0 bg-[#191F2B] border-b border-[#252C39] text-[11px] uppercase tracking-wider text-[#929BAB]">
              <tr>
                <th className="px-4 py-2.5">Term / Phrase</th>
                <th className="px-4 py-2.5">Category</th>
                <th className="px-4 py-2.5">Canonical Op</th>
                <th className="px-4 py-2.5">Target Mapping</th>
                <th className="px-4 py-2.5">Synonyms</th>
                <th className="px-4 py-2.5">Priority</th>
                <th className="px-4 py-2.5 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-[#252C39]/70">
              {loading ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#929BAB]">
                    Loading vocabulary entries...
                  </td>
                </tr>
              ) : entries.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-8 text-center text-[#929BAB]">
                    No vocabulary entries match the current filter.
                  </td>
                </tr>
              ) : (
                entries.map((e) => (
                  <tr key={e.id} className="hover:bg-[#0E1118]/70">
                    <td className="px-4 py-2 font-mono font-medium text-[#F1F3F8]">
                      {e.term}
                      {e.is_phrase && (
                        <span className="ml-2 px-1.5 py-0.5 rounded bg-[#8B7CFF]/15 text-[#8B7CFF] text-[10px]">
                          phrase
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-2 text-[#929BAB]">{e.category}</td>
                    <td className="px-4 py-2 font-mono text-[#53D7E8]">{e.canonical_operation}</td>
                    <td className="px-4 py-2 font-mono text-[#F1F3F8]">{e.target_mapping}</td>
                    <td className="px-4 py-2 text-[#929BAB] max-w-xs truncate">
                      {e.synonyms.join(', ') || '—'}
                    </td>
                    <td className="px-4 py-2 font-mono text-[#929BAB]">{e.priority}</td>
                    <td className="px-4 py-2 text-right whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => openEditModal(e)}
                        className="p-1.5 rounded text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] cursor-pointer"
                        title="Edit entry"
                      >
                        <Pencil className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        onClick={() => handleDelete(e)}
                        className="p-1.5 rounded text-[#929BAB] hover:text-red-400 hover:bg-[#191F2B] cursor-pointer ml-1"
                        title="Delete entry"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Vocabulary Entry Modal */}
      {modalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4">
          <form
            onSubmit={handleSaveEntry}
            className="w-full max-w-lg rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-4 text-xs"
          >
            <h3 className="text-sm font-semibold text-[#F1F3F8]">
              {editingId !== null ? 'Edit Vocabulary Entry' : 'Add Vocabulary Entry'}
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[#929BAB] mb-1">Term or Phrase</label>
                <input
                  type="text"
                  required
                  value={formTerm}
                  onChange={(e) => setFormTerm(e.target.value)}
                  placeholder="e.g., undergrads"
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
                />
              </div>
              <div>
                <label className="block text-[#929BAB] mb-1">Category</label>
                <select
                  value={formCat}
                  onChange={(e) => setFormCat(e.target.value)}
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
                >
                  {(stats?.available_categories ?? ['Database entities', 'Retrieval']).map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="block text-[#929BAB] mb-1">Canonical Operation</label>
                <input
                  type="text"
                  required
                  value={formOp}
                  onChange={(e) => setFormOp(e.target.value)}
                  placeholder="e.g., ENTITY_ALIAS, SELECT, COUNT"
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
                />
              </div>
              <div>
                <label className="block text-[#929BAB] mb-1">Target Mapping</label>
                <input
                  type="text"
                  required
                  value={formTarget}
                  onChange={(e) => setFormTarget(e.target.value)}
                  placeholder="e.g., students or SELECT"
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
                />
              </div>
              <div className="sm:col-span-2">
                <label className="block text-[#929BAB] mb-1">Synonyms (comma-separated)</label>
                <input
                  type="text"
                  value={formSynonyms}
                  onChange={(e) => setFormSynonyms(e.target.value)}
                  placeholder="e.g., undergrad, freshmen"
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8]"
                />
              </div>
              <div>
                <label className="block text-[#929BAB] mb-1">Priority (1-100)</label>
                <input
                  type="number"
                  min={1}
                  max={100}
                  value={formPriority}
                  onChange={(e) => setFormPriority(Number(e.target.value))}
                  className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
                />
              </div>
            </div>
            <div className="flex justify-end gap-2 pt-2">
              <button
                type="button"
                onClick={() => setModalOpen(false)}
                className="px-3 py-1.5 rounded border border-[#252C39] text-[#929BAB] cursor-pointer"
              >
                Cancel
              </button>
              <button
                type="submit"
                className="px-4 py-1.5 rounded bg-[#8B7CFF] text-[#090B10] font-semibold cursor-pointer"
              >
                Save Entry
              </button>
            </div>
          </form>
        </div>
      )}
    </motion.div>
  );
};
