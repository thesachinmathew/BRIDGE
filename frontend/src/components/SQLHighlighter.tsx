import React, { useState } from 'react';
import { Highlight, themes } from 'prism-react-renderer';
import { Check, ChevronDown, ChevronUp, Copy, ShieldAlert, ShieldCheck } from 'lucide-react';

interface SQLHighlighterProps {
  sql: string;
  valid?: boolean;
  validationErrors?: string[];
  validationWarnings?: string[];
  collapsible?: boolean;
  title?: string;
}

export const SQLHighlighter: React.FC<SQLHighlighterProps> = ({
  sql,
  valid,
  validationErrors = [],
  validationWarnings = [],
  collapsible = true,
  title = 'Generated SQLite Query',
}) => {
  const [copied, setCopied] = useState(false);
  const [collapsed, setCollapsed] = useState(false);

  const handleCopy = async () => {
    if (!sql) return;
    await navigator.clipboard.writeText(sql);
    setCopied(true);
    setTimeout(() => setCopied(false), 1600);
  };

  return (
    <div className="rounded-lg border border-[#252C39] bg-[#0E1118] overflow-hidden">
      <div className="flex items-center justify-between px-3.5 py-2.5 border-b border-[#252C39] bg-[#131722]">
        <div className="flex items-center gap-2.5">
          <span className="text-xs font-medium text-[#F1F3F8] tracking-tight">{title}</span>
          {typeof valid === 'boolean' && (
            valid ? (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                <ShieldCheck className="w-3 h-3" />
                AST Validated (Read-Only)
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-medium bg-red-500/10 text-red-400 border border-red-500/20">
                <ShieldAlert className="w-3 h-3" />
                Validation Failed
              </span>
            )
          )}
        </div>
        <div className="flex items-center gap-1.5">
          <button
            type="button"
            onClick={handleCopy}
            disabled={!sql}
            className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded text-xs text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] border border-[#252C39] transition-colors disabled:opacity-40 cursor-pointer"
          >
            {copied ? <Check className="w-3.5 h-3.5 text-emerald-400" /> : <Copy className="w-3.5 h-3.5" />}
            {copied ? 'Copied' : 'Copy SQL'}
          </button>
          {collapsible && (
            <button
              type="button"
              onClick={() => setCollapsed((c) => !c)}
              className="p-1 rounded text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] border border-[#252C39] transition-colors cursor-pointer"
              aria-label={collapsed ? 'Expand SQL' : 'Collapse SQL'}
            >
              {collapsed ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronUp className="w-3.5 h-3.5" />}
            </button>
          )}
        </div>
      </div>

      {!collapsed && (
        <div className="p-3 overflow-x-auto text-[13px] leading-relaxed">
          {sql ? (
            <Highlight theme={themes.nightOwl} code={sql.trim()} language="sql">
              {({ style, tokens, getLineProps, getTokenProps }) => (
                <pre style={{ ...style, background: 'transparent', margin: 0 }} className="font-mono">
                  {tokens.map((line, i) => (
                    <div key={i} {...getLineProps({ line })} className="table-row">
                      <span className="table-cell pr-4 text-right select-none text-[#626C7C] text-xs w-8">
                        {i + 1}
                      </span>
                      <span className="table-cell">
                        {line.map((token, key) => (
                          <span key={key} {...getTokenProps({ token })} />
                        ))}
                      </span>
                    </div>
                  ))}
                </pre>
              )}
            </Highlight>
          ) : (
            <div className="text-xs text-[#626C7C] py-2 font-mono">No SQL generated yet.</div>
          )}
        </div>
      )}

      {validationErrors.length > 0 && (
        <div className="px-3.5 py-2 border-t border-red-500/20 bg-red-500/5 text-xs text-red-400 space-y-0.5">
          {validationErrors.map((err, idx) => (
            <div key={idx}>{err}</div>
          ))}
        </div>
      )}

      {validationWarnings.length > 0 && (
        <div className="px-3.5 py-2 border-t border-[#252C39] bg-[#131722]/60 text-[11px] text-[#929BAB]">
          {validationWarnings.join(' · ')}
        </div>
      )}
    </div>
  );
};
