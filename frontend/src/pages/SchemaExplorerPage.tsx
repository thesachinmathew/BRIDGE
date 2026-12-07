import React, { useEffect, useMemo, useState } from 'react';
import { motion } from 'framer-motion';
import { GitBranch, Key, Link2, Search, Table2 } from 'lucide-react';
import { ERDiagram } from '../components/ERDiagram';
import { ResultsDataGrid } from '../components/ResultsDataGrid';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';
import type { DatabaseSchema } from '../types/bridge';

export const SchemaExplorerPage: React.FC<{ defaultTab?: 'diagram' | 'tables' }> = ({
  defaultTab = 'diagram',
}) => {
  const { status } = useSystemStatus();
  const [schema, setSchema] = useState<DatabaseSchema | null>(null);
  const [selectedTable, setSelectedTable] = useState<string | null>(null);
  const [search, setSearch] = useState('');
  const [tab, setTab] = useState<'diagram' | 'tables' | 'records'>(defaultTab);
  const [records, setRecords] = useState<{ columns: string[]; rows: Array<Record<string, unknown>> }>({
    columns: [],
    rows: [],
  });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setTab(defaultTab);
  }, [defaultTab]);

  useEffect(() => {
    if (!status?.database_connected) {
      setSchema(null);
      return;
    }
    api
      .getSchema()
      .then((data) => {
        setSchema(data);
        setSelectedTable((prev) =>
          prev && data.tables.some((t) => t.name === prev) ? prev : data.tables[0]?.name ?? null
        );
        setError(null);
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load schema'));
  }, [status?.active_database, status?.database_connected]);

  useEffect(() => {
    if (!selectedTable || !status?.database_connected) return;
    api
      .getTableRecords(selectedTable, 50, 0)
      .then((res) => setRecords({ columns: res.columns, rows: res.rows }))
      .catch(() => setRecords({ columns: [], rows: [] }));
  }, [selectedTable, status?.active_database, status?.database_connected]);

  const filteredTables = useMemo(() => {
    if (!schema) return [];
    const q = search.trim().toLowerCase();
    if (!q) return schema.tables;
    return schema.tables.filter(
      (t) =>
        t.name.toLowerCase().includes(q) ||
        t.columns.some((c) => c.name.toLowerCase().includes(q))
    );
  }, [schema, search]);

  const activeTableObj = schema?.tables.find((t) => t.name === selectedTable) ?? null;

  if (!status?.database_connected) {
    return (
      <div className="rounded-xl border border-[#252C39] bg-[#131722] p-10 text-center text-sm text-[#929BAB]">
        No active database connection. Connect or upload a SQLite database in Database Connections to inspect its schema.
      </div>
    );
  }

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-4"
    >
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">
            Schema Explorer — <span className="font-mono text-[#53D7E8]">{schema?.database_name}</span>
          </h2>
          <p className="text-xs text-[#929BAB]">
            {schema ? `${schema.table_count} tables · ${schema.total_records.toLocaleString()} records · ${schema.relationships.length} foreign keys` : 'Loading metadata...'}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="w-3.5 h-3.5 text-[#626C7C] absolute left-2.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Search tables or columns..."
              className="w-56 pl-8 pr-3 py-1.5 rounded-lg border border-[#252C39] bg-[#131722] text-xs text-[#F1F3F8] placeholder:text-[#626C7C] focus:outline-none focus:border-[#8B7CFF]"
            />
          </div>
          <div className="inline-flex rounded-lg border border-[#252C39] bg-[#131722] p-0.5 text-xs">
            {(['diagram', 'tables', 'records'] as const).map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTab(t)}
                className={`px-3 py-1 rounded-md capitalize cursor-pointer ${
                  tab === t ? 'bg-[#191F2B] text-[#F1F3F8] font-medium' : 'text-[#929BAB]'
                }`}
              >
                {t}
              </button>
            ))}
          </div>
        </div>
      </div>

      {error && <div className="text-xs text-red-400">{error}</div>}

      {schema && tab === 'diagram' && (
        <ERDiagram
          schema={schema}
          selectedTable={selectedTable}
          onSelectTable={(t) => setSelectedTable(t)}
        />
      )}

      {schema && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4">
          {/* Table List */}
          <div className="lg:col-span-4 rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
            <div className="px-4 py-2.5 border-b border-[#252C39] bg-[#191F2B] text-xs font-semibold text-[#F1F3F8] flex items-center gap-2">
              <Table2 className="w-3.5 h-3.5 text-[#8B7CFF]" />
              Tables ({filteredTables.length})
            </div>
            <div className="divide-y divide-[#252C39]/70 max-h-[460px] overflow-y-auto">
              {filteredTables.map((t) => (
                <button
                  key={t.name}
                  type="button"
                  onClick={() => setSelectedTable(t.name)}
                  className={`w-full px-4 py-2.5 text-left flex items-center justify-between text-xs transition-colors cursor-pointer ${
                    selectedTable === t.name ? 'bg-[#191F2B] text-[#F1F3F8]' : 'hover:bg-[#0E1118] text-[#929BAB]'
                  }`}
                >
                  <span className="font-mono font-medium">{t.name}</span>
                  <span className="font-mono text-[11px] text-[#626C7C]">
                    {t.columns.length} cols · {t.row_count} rows
                  </span>
                </button>
              ))}
            </div>
          </div>

          {/* Selected Table Details */}
          <div className="lg:col-span-8 space-y-4">
            {activeTableObj && tab !== 'records' && (
              <div className="rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
                <div className="px-4 py-2.5 border-b border-[#252C39] bg-[#191F2B] flex items-center justify-between">
                  <span className="text-xs font-semibold font-mono text-[#F1F3F8]">
                    {activeTableObj.name} — Columns &amp; Constraints
                  </span>
                  <span className="text-[11px] text-[#929BAB]">
                    {activeTableObj.indexes.length} indexes
                  </span>
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead className="border-b border-[#252C39] text-[11px] text-[#929BAB]">
                      <tr>
                        <th className="px-4 py-2">Column</th>
                        <th className="px-4 py-2">Type</th>
                        <th className="px-4 py-2">Key / Reference</th>
                        <th className="px-4 py-2">Nullable</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-[#252C39]/70">
                      {activeTableObj.columns.map((c) => (
                        <tr key={c.name} className="hover:bg-[#0E1118]/60">
                          <td className="px-4 py-2 font-mono text-[#F1F3F8]">{c.name}</td>
                          <td className="px-4 py-2 font-mono text-[#929BAB]">{c.data_type}</td>
                          <td className="px-4 py-2">
                            {c.is_primary_key && (
                              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-[#8B7CFF]/15 text-[#8B7CFF] text-[10px] font-mono mr-1.5">
                                <Key className="w-3 h-3" /> PK
                              </span>
                            )}
                            {c.is_foreign_key && (
                              <span className="inline-flex items-center gap-1 px-1.5 py-0.5 rounded bg-[#53D7E8]/10 text-[#53D7E8] text-[10px] font-mono">
                                <Link2 className="w-3 h-3" /> → {c.references_table}.{c.references_column}
                              </span>
                            )}
                          </td>
                          <td className="px-4 py-2 text-[#929BAB]">{c.notnull ? 'NOT NULL' : 'NULL'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {activeTableObj.indexes.length > 0 && (
                  <div className="px-4 py-2.5 border-t border-[#252C39] bg-[#0E1118] text-[11px] text-[#929BAB] flex flex-wrap gap-3">
                    <span className="inline-flex items-center gap-1 text-[#F1F3F8] font-medium">
                      <GitBranch className="w-3 h-3 text-[#8B7CFF]" />
                      Indexes:
                    </span>
                    {activeTableObj.indexes.map((ix) => (
                      <span key={ix.name} className="font-mono">
                        {ix.name} ({ix.columns.join(', ')})
                      </span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {activeTableObj && tab === 'records' && (
              <ResultsDataGrid
                columns={records.columns}
                rows={records.rows}
                emptyMessage={`Table '${activeTableObj.name}' contains 0 rows.`}
              />
            )}
          </div>
        </div>
      )}
    </motion.div>
  );
};
