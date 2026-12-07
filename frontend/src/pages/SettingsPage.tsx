import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, Save } from 'lucide-react';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';

export const SettingsPage: React.FC = () => {
  const { refreshStatus } = useSystemStatus();
  const [defaultLimit, setDefaultLimit] = useState(100);
  const [confidenceThreshold, setConfidenceThreshold] = useState(0.48);
  const [fuzzyThreshold, setFuzzyThreshold] = useState(82);
  const [queryTimeoutMs, setQueryTimeoutMs] = useState(5000);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    api.getSettings().then((res) => {
      const s = res.settings;
      if (s.default_limit) setDefaultLimit(Number(s.default_limit));
      if (s.confidence_threshold) setConfidenceThreshold(Number(s.confidence_threshold));
      if (s.fuzzy_threshold) setFuzzyThreshold(Number(s.fuzzy_threshold));
      if (s.query_timeout_ms) setQueryTimeoutMs(Number(s.query_timeout_ms));
    });
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    await api.updateSettings({
      default_limit: defaultLimit,
      confidence_threshold: confidenceThreshold,
      fuzzy_threshold: fuzzyThreshold,
      query_timeout_ms: queryTimeoutMs,
    });
    await refreshStatus();
    setSaved(true);
    setTimeout(() => setSaved(false), 1800);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="max-w-2xl space-y-5"
    >
      <div>
        <h2 className="text-base font-semibold text-[#F1F3F8]">Application Settings</h2>
        <p className="text-xs text-[#929BAB]">
          Persisted locally in SQLite (bridge_app.db) and applied across NLP processing and query execution.
        </p>
      </div>

      <form onSubmit={handleSave} className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-4 text-xs">
        <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-[#929BAB] mb-1">Default Row Limit (1 - 1000)</label>
            <input
              type="number"
              min={1}
              max={1000}
              value={defaultLimit}
              onChange={(e) => setDefaultLimit(Number(e.target.value))}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
            />
          </div>
          <div>
            <label className="block text-[#929BAB] mb-1">Confidence Threshold (0.10 - 0.95)</label>
            <input
              type="number"
              step={0.02}
              min={0.1}
              max={0.95}
              value={confidenceThreshold}
              onChange={(e) => setConfidenceThreshold(Number(e.target.value))}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
            />
          </div>
          <div>
            <label className="block text-[#929BAB] mb-1">RapidFuzz Similarity Threshold (50 - 100)</label>
            <input
              type="number"
              min={50}
              max={100}
              value={fuzzyThreshold}
              onChange={(e) => setFuzzyThreshold(Number(e.target.value))}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
            />
          </div>
          <div>
            <label className="block text-[#929BAB] mb-1">Query Timeout (ms)</label>
            <input
              type="number"
              min={500}
              max={30000}
              step={500}
              value={queryTimeoutMs}
              onChange={(e) => setQueryTimeoutMs(Number(e.target.value))}
              className="w-full rounded border border-[#252C39] bg-[#090B10] px-3 py-2 text-[#F1F3F8] font-mono"
            />
          </div>
        </div>

        <div className="flex items-center justify-between pt-2">
          {saved ? (
            <span className="inline-flex items-center gap-1.5 text-emerald-400">
              <CheckCircle2 className="w-4 h-4" />
              Settings saved locally.
            </span>
          ) : (
            <span />
          )}
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#8B7CFF] text-[#090B10] font-semibold cursor-pointer"
          >
            <Save className="w-3.5 h-3.5" />
            Save Settings
          </button>
        </div>
      </form>
    </motion.div>
  );
};
