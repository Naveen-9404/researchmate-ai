import React from 'react';
import { useAuth } from '../AuthContext';
import {
  LogOut,
  ChevronRight,
  Layers,
  Sparkles,
  ArrowRight,
  User,
  ExternalLink,
} from 'lucide-react';

export default function Navbar({
  workspace = null,
  onBackToDashboard = null,
  onAuthCtaClick = null,
}) {
  const { user, logout } = useAuth();

  const getInitials = (name) => {
    if (!name) return 'RM';
    const parts = name.trim().split(/\s+/);
    if (parts.length === 1) return parts[0].substring(0, 2).toUpperCase();
    return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
  };

  return (
    <header className="sticky top-0 z-50 h-16 w-full backdrop-blur-2xl bg-[#0D1528]/95 border-b border-white/[0.12] shadow-lg shadow-black/40 transition-all">
      <div className="max-w-7xl mx-auto h-full px-4 sm:px-6 lg:px-8 flex items-center justify-between">
        
        {/* Left: Brand Identity / Breadcrumbs */}
        <div className="flex items-center space-x-3 sm:space-x-4">
          <div
            onClick={onBackToDashboard ? onBackToDashboard : undefined}
            className={`flex items-center space-x-3 group ${onBackToDashboard ? 'cursor-pointer' : ''}`}
          >
            {/* Animated Vector Logo Mark */}
            <div className="relative w-9 h-9 rounded-xl bg-gradient-to-br from-indigo-500/25 via-blue-500/25 to-violet-500/25 border border-indigo-400/40 flex items-center justify-center shadow-lg shadow-indigo-500/20 group-hover:border-indigo-300 transition-all duration-300">
              <svg className="w-5 h-5 text-indigo-300 group-hover:scale-105 transition-transform" viewBox="0 0 32 32" fill="none">
                <defs>
                  <linearGradient id="nav-logo-grad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#6366F1" />
                    <stop offset="50%" stopColor="#38BDF8" />
                    <stop offset="100%" stopColor="#A855F7" />
                  </linearGradient>
                </defs>
                <polygon points="16,3 28,10 28,22 16,29 4,22 4,10" stroke="url(#nav-logo-grad)" strokeWidth="2" fill="rgba(99, 102, 241, 0.12)" />
                <circle cx="16" cy="16" r="3" fill="#38BDF8" />
                <line x1="16" y1="3" x2="16" y2="13" stroke="#6366F1" strokeWidth="1.5" strokeDasharray="2 2" />
                <line x1="28" y1="22" x2="19" y2="16" stroke="#A855F7" strokeWidth="1.5" />
                <line x1="4" y1="22" x2="13" y2="16" stroke="#38BDF8" strokeWidth="1.5" />
                <circle cx="16" cy="3" r="2" fill="#6366F1" />
                <circle cx="28" cy="10" r="2" fill="#38BDF8" />
                <circle cx="28" cy="22" r="2" fill="#A855F7" />
                <circle cx="4" cy="22" r="2" fill="#38BDF8" />
                <circle cx="4" cy="10" r="2" fill="#6366F1" />
              </svg>
            </div>

            <div className="flex items-center space-x-2">
              <span className="font-extrabold text-base sm:text-lg tracking-tight text-white group-hover:text-indigo-200 transition-colors">
                ResearchMate
              </span>
              <span className="font-bold text-base sm:text-lg bg-gradient-to-r from-indigo-400 via-sky-300 to-violet-400 bg-clip-text text-transparent">
                AI
              </span>
              <span className="hidden sm:inline-flex items-center px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-indigo-500/15 text-indigo-300 border border-indigo-500/35 shadow-sm shadow-indigo-500/10">
                v2.0 RAG
              </span>
            </div>
          </div>

          {/* Breadcrumb if within a workspace */}
          {workspace && (
            <div className="hidden md:flex items-center space-x-2 text-xs border-l border-white/[0.15] pl-3 ml-1">
              <button
                onClick={onBackToDashboard}
                className="text-slate-300 hover:text-white transition flex items-center space-x-1"
              >
                <Layers className="w-3.5 h-3.5 text-indigo-400" />
                <span>Workspaces</span>
              </button>
              <ChevronRight className="w-3.5 h-3.5 text-slate-500" />
              <div className="flex items-center space-x-2">
                <span className="font-semibold text-white max-w-[200px] truncate" title={workspace.name}>
                  {workspace.name}
                </span>
                {workspace.domain && (
                  <span className="px-2 py-0.5 rounded-md text-[10px] bg-indigo-500/15 text-indigo-300 font-mono font-medium border border-indigo-500/30">
                    {workspace.domain}
                  </span>
                )}
              </div>
            </div>
          )}
        </div>

        {/* Center: Navigation Links (when on landing or dashboard) */}
        {!workspace && (
          <nav className="hidden md:flex items-center space-x-1 lg:space-x-2 text-xs font-semibold text-slate-300">
            <a
              href="#overview"
              className="px-3 py-1.5 rounded-lg hover:text-white hover:bg-white/[0.08] transition-colors"
            >
              Overview
            </a>
            <a
              href="#features"
              className="px-3 py-1.5 rounded-lg hover:text-white hover:bg-white/[0.08] transition-colors"
            >
              Capabilities
            </a>
            <a
              href="#architecture"
              className="px-3 py-1.5 rounded-lg hover:text-white hover:bg-white/[0.08] transition-colors"
            >
              Architecture
            </a>
            <a
              href="#benchmarks"
              className="px-3 py-1.5 rounded-lg hover:text-white hover:bg-white/[0.08] transition-colors"
            >
              Benchmarks
            </a>
          </nav>
        )}

        {/* Right: Auth Profile or Action CTA */}
        <div className="flex items-center space-x-3">
          {user ? (
            <div className="flex items-center space-x-3">
              {workspace && (
                <button
                  onClick={onBackToDashboard}
                  className="hidden sm:inline-flex items-center space-x-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-slate-200 bg-[#131D35] hover:bg-[#182645] border border-white/[0.12] hover:border-cyan-400/40 shadow-sm transition"
                >
                  <Layers className="w-3.5 h-3.5 text-cyan-400" />
                  <span>All Workspaces</span>
                </button>
              )}

              {/* User Avatar Capsule */}
              <div className="flex items-center space-x-2.5 px-3 py-1.5 rounded-xl bg-[#131D35] border border-white/[0.12] shadow-sm">
                <div className="w-7 h-7 rounded-lg bg-gradient-to-tr from-cyan-500 via-blue-600 to-indigo-600 flex items-center justify-center text-white text-xs font-bold shadow-sm font-mono">
                  {getInitials(user.full_name)}
                </div>
                <div className="text-left hidden lg:block leading-tight pr-1">
                  <p className="text-xs font-semibold text-white max-w-[120px] truncate">{user.full_name || 'Researcher'}</p>
                  <p className="text-[10px] text-cyan-300 font-mono truncate max-w-[120px]">{user.email}</p>
                </div>
              </div>

              {/* Sign Out Button */}
              <button
                onClick={logout}
                className="p-2 rounded-xl text-slate-400 hover:text-rose-300 hover:bg-rose-500/15 border border-transparent hover:border-rose-500/30 transition"
                title="Sign out"
              >
                <LogOut className="w-4 h-4" />
              </button>
            </div>
          ) : (
            <div className="flex items-center space-x-2">
              <button
                onClick={onAuthCtaClick}
                className="px-3.5 py-1.5 rounded-xl text-xs font-semibold text-slate-200 hover:text-white hover:bg-white/[0.08] transition"
              >
                Sign In
              </button>
              <button
                onClick={onAuthCtaClick}
                className="inline-flex items-center space-x-1.5 px-4 py-2 rounded-xl text-xs font-bold bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-blue-500 text-white shadow-lg shadow-cyan-500/25 hover:shadow-cyan-500/40 transition-all duration-200 cursor-pointer"
              >
                <span>Launch Studio</span>
                <ArrowRight className="w-3.5 h-3.5" />
              </button>
            </div>
          )}
        </div>

      </div>
    </header>
  );
}
