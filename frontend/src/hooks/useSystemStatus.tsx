import React, { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';
import type { SystemStatus } from '../types/bridge';

interface SystemContextValue {
  status: SystemStatus | null;
  loading: boolean;
  error: string | null;
  refreshStatus: () => Promise<void>;
}

const SystemContext = createContext<SystemContextValue>({
  status: null,
  loading: true,
  error: null,
  refreshStatus: async () => {},
});

export const SystemProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const refreshStatus = useCallback(async () => {
    try {
      const data = await api.getSystemStatus();
      setStatus(data);
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Backend unavailable');
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshStatus();
  }, [refreshStatus]);

  return (
    <SystemContext.Provider value={{ status, loading, error, refreshStatus }}>
      {children}
    </SystemContext.Provider>
  );
};

export function useSystemStatus() {
  return useContext(SystemContext);
}
