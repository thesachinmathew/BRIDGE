import React, { useState } from 'react';
import { NavLink, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BookOpen,
  Bookmark,
  ChevronLeft,
  ChevronRight,
  Cpu,
  Database,
  FileCode2,
  FlaskConical,
  GitBranch,
  History,
  LayoutDashboard,
  Library,
  Network,
  PanelLeft,
  Settings,
  SlidersHorizontal,
  TerminalSquare,
} from 'lucide-react';
import { BridgeLogo } from '../components/BridgeLogo';
import { useSystemStatus } from '../hooks/useSystemStatus';

interface NavSection {
  title: string;
  items: Array<{
    label: string;
    to: string;
    icon: React.ComponentType<{ className?: string }>;
  }>;
}

const NAV_SECTIONS: NavSection[] = [
  {
    title: 'WORKSPACE',
    items: [
      { label: 'Overview', to: '/', icon: LayoutDashboard },
      { label: 'Query Studio', to: '/studio', icon: TerminalSquare },
      { label: 'Query History', to: '/history', icon: History },
      { label: 'Saved Queries', to: '/saved', icon: Bookmark },
    ],
  },
  {
    title: 'DATA',
    items: [
      { label: 'Database Connections', to: '/connections', icon: Database },
      { label: 'Schema Explorer', to: '/schema', icon: Network },
      { label: 'Tables & Relationships', to: '/relationships', icon: GitBranch },
      { label: 'Vocabulary Database', to: '/vocabulary', icon: Library },
    ],
  },
  {
    title: 'ANALYTICS',
    items: [
      { label: 'Query Performance', to: '/performance', icon: Activity },
      { label: 'Query Plans', to: '/plans', icon: FileCode2 },
      { label: 'Evaluation & Testing', to: '/evaluation', icon: FlaskConical },
    ],
  },
  {
    title: 'SYSTEM',
    items: [
      { label: 'NLP Engine', to: '/engine', icon: Cpu },
      { label: 'Vocabulary Management', to: '/vocabulary-management', icon: SlidersHorizontal },
      { label: 'Settings', to: '/settings', icon: Settings },
      { label: 'Documentation', to: '/docs', icon: BookOpen },
    ],
  },
];

const PAGE_TITLES: Record<string, string> = {
  '/': 'Overview',
  '/studio': 'Query Studio',
  '/history': 'Query History',
  '/saved': 'Saved Queries',
  '/connections': 'Database Connections',
  '/schema': 'Schema Explorer',
  '/relationships': 'Tables & Relationships',
  '/vocabulary': 'Vocabulary Database',
  '/performance': 'Query Performance',
  '/plans': 'Query Plans',
  '/evaluation': 'Evaluation & Testing',
  '/engine': 'NLP Engine',
  '/vocabulary-management': 'Vocabulary Management',
  '/settings': 'Settings',
  '/docs': 'Documentation',
};

export const AppShell: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);
  const location = useLocation();
  const navigate = useNavigate();
  const { status, error } = useSystemStatus();

  const currentTitle = PAGE_TITLES[location.pathname] ?? 'BRIDGE';

  return (
    <div className="min-h-screen flex bg-[#090B10] text-[#F1F3F8]">
      {/* Mobile backdrop */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 lg:hidden"
          onClick={() => setMobileOpen(false)}
        />
      )}

      {/* Persistent Collapsible Sidebar */}
      <aside
        className={`fixed lg:sticky top-0 left-0 z-40 h-screen flex flex-col border-r border-[#252C39] bg-[#0E1118] transition-all duration-200 ${
          collapsed ? 'w-16' : 'w-60'
        } ${mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'}`}
      >
        <div className="h-14 flex items-center justify-between px-3.5 border-b border-[#252C39] shrink-0">
          <button
            type="button"
            onClick={() => navigate('/')}
            className="flex items-center gap-2.5 overflow-hidden cursor-pointer"
          >
            <BridgeLogo size={24} />
            {!collapsed && (
              <div className="flex flex-col text-left">
                <span className="text-sm font-semibold tracking-tight text-[#F1F3F8]">BRIDGE</span>
                <span className="text-[10px] text-[#626C7C] leading-none">Local NL2SQL</span>
              </div>
            )}
          </button>
          <button
            type="button"
            onClick={() => setCollapsed((c) => !c)}
            className="hidden lg:inline-flex p-1 rounded text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#191F2B] cursor-pointer"
            title={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronRight className="w-4 h-4" /> : <ChevronLeft className="w-4 h-4" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto py-3 px-2 space-y-5">
          {NAV_SECTIONS.map((section) => (
            <div key={section.title}>
              {!collapsed && (
                <div className="px-2.5 mb-1.5 text-[10px] font-semibold tracking-wider text-[#626C7C] uppercase">
                  {section.title}
                </div>
              )}
              <div className="space-y-0.5">
                {section.items.map((item) => {
                  const Icon = item.icon;
                  return (
                    <NavLink
                      key={item.to}
                      to={item.to}
                      end={item.to === '/'}
                      onClick={() => setMobileOpen(false)}
                      title={collapsed ? item.label : undefined}
                      className={({ isActive }) =>
                        `flex items-center gap-2.5 px-2.5 py-1.5 rounded-md text-[13px] transition-colors ${
                          isActive
                            ? 'bg-[#191F2B] text-[#F1F3F8] border border-[#252C39] font-medium'
                            : 'text-[#929BAB] hover:text-[#F1F3F8] hover:bg-[#131722] border border-transparent'
                        }`
                      }
                    >
                      <Icon className="w-4 h-4 shrink-0 text-[#8B7CFF]" />
                      {!collapsed && <span className="truncate">{item.label}</span>}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          ))}
        </nav>

        {!collapsed && (
          <div className="p-3 border-t border-[#252C39] text-[11px] text-[#626C7C]">
            <div className="font-medium text-[#929BAB]">Zero-LLM Local Mode</div>
            <div className="mt-0.5">Deterministic NLP + SQLite</div>
          </div>
        )}
      </aside>

      {/* Main Content Column */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Status Navigation Bar */}
        <header className="sticky top-0 z-20 h-14 border-b border-[#252C39] bg-[#090B10]/95 backdrop-blur px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded border border-[#252C39] text-[#929BAB] hover:text-[#F1F3F8]"
              aria-label="Open navigation"
            >
              <PanelLeft className="w-4 h-4" />
            </button>
            <div className="flex items-center gap-2 lg:hidden">
              <BridgeLogo size={20} />
              <span className="text-xs font-semibold">BRIDGE</span>
            </div>
            <span className="text-xs text-[#626C7C] hidden sm:inline">/</span>
            <h1 className="text-sm font-medium text-[#F1F3F8] truncate">{currentTitle}</h1>
          </div>

          <div className="flex items-center gap-2 sm:gap-3 overflow-x-auto">
            {/* Active Database + Connection Status */}
            <button
              type="button"
              onClick={() => navigate('/connections')}
              className="inline-flex items-center gap-2 px-2.5 py-1 rounded-md border border-[#252C39] bg-[#131722] hover:bg-[#191F2B] text-xs transition-colors cursor-pointer shrink-0"
            >
              <span
                className={`w-1.5 h-1.5 rounded-full ${
                  error
                    ? 'bg-red-400'
                    : status?.database_connected
                    ? 'bg-emerald-400'
                    : 'bg-amber-400'
                }`}
              />
              <Database className="w-3.5 h-3.5 text-[#929BAB]" />
              <span className="font-mono text-[#F1F3F8]">
                {error
                  ? 'Backend Offline'
                  : status?.database_connected
                  ? status.active_database
                  : 'Disconnected'}
              </span>
            </button>

            {/* NLP Engine Status */}
            <button
              type="button"
              onClick={() => navigate('/engine')}
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-[#252C39] bg-[#131722] hover:bg-[#191F2B] text-xs cursor-pointer shrink-0"
            >
              <Cpu className="w-3.5 h-3.5 text-[#8B7CFF]" />
              <span className="text-[#929BAB]">NLP:</span>
              <span className={error ? 'text-red-400' : 'text-emerald-400'}>
                {error ? 'Offline' : status?.nlp_engine_status === 'ready' ? 'Active' : 'Initializing'}
              </span>
            </button>

            {/* Vocabulary Entry Count */}
            <button
              type="button"
              onClick={() => navigate('/vocabulary')}
              className="hidden sm:inline-flex items-center gap-1.5 px-2.5 py-1 rounded-md border border-[#252C39] bg-[#131722] hover:bg-[#191F2B] text-xs cursor-pointer shrink-0"
            >
              <Library className="w-3.5 h-3.5 text-[#53D7E8]" />
              <span className="font-mono text-[#F1F3F8]">{status?.vocabulary_count ?? 0}</span>
              <span className="text-[#929BAB]">terms</span>
            </button>

            {/* Settings */}
            <button
              type="button"
              onClick={() => navigate('/settings')}
              className="p-1.5 rounded-md border border-[#252C39] bg-[#131722] hover:bg-[#191F2B] text-[#929BAB] hover:text-[#F1F3F8] cursor-pointer shrink-0"
              title="Application Settings"
            >
              <Settings className="w-4 h-4" />
            </button>
          </div>
        </header>

        <main className="flex-1 p-4 lg:p-6 max-w-[1440px] w-full mx-auto">{children}</main>
      </div>
    </div>
  );
};
