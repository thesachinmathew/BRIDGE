import React, { useState } from 'react';
import { motion } from 'framer-motion';
import { Cpu, Play } from 'lucide-react';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';

export const NLPEnginePage: React.FC = () => {
  const { status } = useSystemStatus();
  const [sampleInput, setSampleInput] = useState('Show the top five departments with the highest average student marks');
  const [tokOutput, setTokOutput] = useState<Record<string, unknown> | null>(null);
  const [matchOutput, setMatchOutput] = useState<Record<string, unknown> | null>(null);

  const inspectPipeline = async () => {
    const [tok, mat] = await Promise.all([api.tokenizeNL(sampleInput), api.matchNL(sampleInput)]);
    setTokOutput(tok);
    setMatchOutput(mat);
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      <section className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-[#F1F3F8]">
          <Cpu className="w-4 h-4 text-[#8B7CFF]" />
          <span>{status?.nlp_engine_name ?? 'Rule-Based Natural Language Processing & Deterministic SQL Generation Engine'}</span>
        </div>
        <p className="text-xs text-[#929BAB] leading-relaxed">
          BRIDGE operates 100% locally without LLMs, external APIs, or cloud inference. Every sentence moves deterministically through normalization, morphological tokenization, priority-ordered multiword phrase matching, RapidFuzz typo tolerance, rule-based intent classification, dynamic foreign-key graph linking, AST validation via SQLGlot, and read-only SQLite execution.
        </p>
        <div className="flex flex-wrap gap-1.5 pt-2">
          {status?.supported_operations.map((op) => (
            <span
              key={op}
              className="px-2 py-0.5 rounded bg-[#0E1118] border border-[#252C39] font-mono text-[11px] text-[#53D7E8]"
            >
              {op}
            </span>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-[#252C39] bg-[#131722] p-5 space-y-3">
        <div className="text-xs font-semibold text-[#F1F3F8]">Live Stage Inspector (/api/nlp/tokenize &amp; /api/nlp/match)</div>
        <div className="flex flex-col sm:flex-row gap-2">
          <input
            type="text"
            value={sampleInput}
            onChange={(e) => setSampleInput(e.target.value)}
            className="flex-1 rounded-lg border border-[#252C39] bg-[#090B10] px-3 py-2 text-xs text-[#F1F3F8]"
          />
          <button
            type="button"
            onClick={inspectPipeline}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-[#8B7CFF] text-[#090B10] text-xs font-semibold cursor-pointer"
          >
            <Play className="w-3.5 h-3.5" />
            Inspect Tokens &amp; Matches
          </button>
        </div>

        {(tokOutput || matchOutput) && (
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2">
            <div>
              <div className="text-[11px] text-[#929BAB] mb-1">Normalization &amp; Tokens</div>
              <pre className="text-[11px] font-mono text-[#F1F3F8] bg-[#090B10] p-3 rounded border border-[#252C39] max-h-72 overflow-auto">
                {JSON.stringify(tokOutput, null, 2)}
              </pre>
            </div>
            <div>
              <div className="text-[11px] text-[#929BAB] mb-1">Priority Phrase &amp; Synonym Matches</div>
              <pre className="text-[11px] font-mono text-[#53D7E8] bg-[#090B10] p-3 rounded border border-[#252C39] max-h-72 overflow-auto">
                {JSON.stringify(matchOutput, null, 2)}
              </pre>
            </div>
          </div>
        )}
      </section>
    </motion.div>
  );
};
