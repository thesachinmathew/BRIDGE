import React, { useEffect, useState } from 'react';
import { motion } from 'framer-motion';
import { CheckCircle2, Database, PlugZap, Unplug, Upload } from 'lucide-react';
import { useSystemStatus } from '../hooks/useSystemStatus';
import { api } from '../services/api';
import type { AvailableDatabase } from '../types/bridge';
import { formatBytes } from '../utils/export';

export const DatabaseConnectionsPage: React.FC = () => {
  const { status, refreshStatus } = useSystemStatus();
  const [info, setInfo] = useState<{
    connected: boolean;
    active_database: string | null;
    table_count: number;
    total_records: number;
    available_databases: AvailableDatabase[];
  } | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);

  const load = async () => {
    try {
      const data = await api.getDatabaseInfo();
      setInfo(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to inspect databases');
    }
  };

  useEffect(() => {
    load();
  }, []);

  const handleConnect = async (path: string) => {
    setError(null);
    try {
      const res = await api.connectDatabase(path);
      setMessage(`Connected to ${res.schema.database_name} (${res.schema.table_count} tables).`);
      await load();
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Connection failed');
    }
  };

  const handleDisconnect = async () => {
    setError(null);
    await api.disconnectDatabase();
    setMessage('Database disconnected.');
    await load();
    await refreshStatus();
  };

  const handleUpload = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError(null);
    try {
      const res = await api.uploadDatabase(file);
      setMessage(`Uploaded and connected to ${res.schema.database_name} (${res.schema.table_count} tables).`);
      await load();
      await refreshStatus();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed');
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 6 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.18 }}
      className="space-y-5"
    >
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-base font-semibold text-[#F1F3F8]">Database Connections</h2>
          <p className="text-xs text-[#929BAB]">
            Connect to the sample database, upload custom SQLite files, or switch active schemas dynamically.
          </p>
        </div>

        <div className="flex items-center gap-2">
          <label className="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-[#8B7CFF] hover:bg-[#7A6AF5] text-[#090B10] text-xs font-semibold cursor-pointer">
            <Upload className="w-3.5 h-3.5" />
            {uploading ? 'Validating SQLite...' : 'Upload SQLite Database'}
            <input type="file" accept=".db,.sqlite,.sqlite3" onChange={handleUpload} className="hidden" />
          </label>
          {info?.connected && (
            <button
              type="button"
              onClick={handleDisconnect}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-lg border border-red-500/30 bg-red-500/10 text-xs text-red-300 cursor-pointer"
            >
              <Unplug className="w-3.5 h-3.5" />
              Disconnect
            </button>
          )}
        </div>
      </div>

      {status?.deployment?.demo_readonly && (
        <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
          Protected demonstration mode is active: read-only SQL querying on the sample database is enabled, while database uploads and switching are restricted unless an Admin Token is configured on the server.
        </div>
      )}

      {error && (
        <div className="rounded-lg border border-red-500/30 bg-red-500/10 px-4 py-2.5 text-xs text-red-300">
          {error}
        </div>
      )}
      {message && (
        <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 px-4 py-2.5 text-xs text-emerald-300 flex items-center gap-2">
          <CheckCircle2 className="w-4 h-4" />
          <span>{message}</span>
        </div>
      )}

      {/* Active Connection Summary */}
      <section className="rounded-xl border border-[#252C39] bg-[#131722] p-5 grid grid-cols-1 sm:grid-cols-4 gap-4 text-xs">
        <div>
          <div className="text-[#929BAB]">Status</div>
          <div className={`text-sm font-semibold mt-1 ${info?.connected ? 'text-emerald-400' : 'text-amber-400'}`}>
            {info?.connected ? 'Connected (Read-Only Exec)' : 'Disconnected'}
          </div>
        </div>
        <div>
          <div className="text-[#929BAB]">Active File</div>
          <div className="text-sm font-mono text-[#F1F3F8] mt-1">{info?.active_database ?? 'None'}</div>
        </div>
        <div>
          <div className="text-[#929BAB]">Tables Inspected</div>
          <div className="text-sm font-mono text-[#F1F3F8] mt-1">{info?.table_count ?? 0}</div>
        </div>
        <div>
          <div className="text-[#929BAB]">Total Records</div>
          <div className="text-sm font-mono text-[#F1F3F8] mt-1">
            {(info?.total_records ?? 0).toLocaleString()}
          </div>
        </div>
      </section>

      {/* Available SQLite Databases */}
      <section className="rounded-xl border border-[#252C39] bg-[#131722] overflow-hidden">
        <div className="px-4 py-3 border-b border-[#252C39] bg-[#191F2B] text-xs font-semibold text-[#F1F3F8]">
          Available Local SQLite Databases
        </div>
        <div className="divide-y divide-[#252C39]">
          {info?.available_databases.map((db) => (
            <div
              key={db.path}
              className="px-4 py-3 flex flex-wrap items-center justify-between gap-3 hover:bg-[#0E1118]/60"
            >
              <div className="flex items-center gap-3">
                <Database className="w-4 h-4 text-[#53D7E8]" />
                <div>
                  <div className="text-xs font-mono font-medium text-[#F1F3F8] flex items-center gap-2">
                    {db.name}
                    {db.is_sample && (
                      <span className="px-1.5 py-0.5 rounded bg-[#8B7CFF]/15 text-[#8B7CFF] text-[10px]">
                        Sample DB
                      </span>
                    )}
                    {db.is_active && (
                      <span className="px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 text-[10px]">
                        Active
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] text-[#626C7C] font-mono">
                    {db.table_count} tables · {formatBytes(db.size_bytes)}
                  </div>
                </div>
              </div>

              {!db.is_active && (
                <button
                  type="button"
                  onClick={() => handleConnect(db.path)}
                  className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border border-[#252C39] bg-[#191F2B] hover:border-[#8B7CFF] text-xs text-[#F1F3F8] cursor-pointer"
                >
                  <PlugZap className="w-3.5 h-3.5 text-[#8B7CFF]" />
                  Connect
                </button>
              )}
            </div>
          ))}
        </div>
      </section>
    </motion.div>
  );
};
