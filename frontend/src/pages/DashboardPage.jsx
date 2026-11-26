import React, { useState, useEffect } from 'react';
import { useAuth } from '../AuthContext';
import { listWorkspaces, createWorkspace, deleteWorkspace } from '../api/client';
import Navbar from '../components/Navbar';
import {
  FolderPlus,
  BookOpen,
  Trash2,
  ExternalLink,
  Loader2,
  Layers,
  Sparkles,
  Calendar,
  Search,
  Plus,
  Cpu,
  Database,
  ArrowRight,
  X,
  FileText,
  AlertCircle,
  Globe,
} from 'lucide-react';

export default function DashboardPage({ onSelectWorkspace }) {
  const { user } = useAuth();
  const [workspaces, setWorkspaces] = useState([]);
  const [loading, setLoading] = useState(true);
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [searchQuery, setSearchQuery] = useState('');

  // New workspace form fields
  const [name, setName] = useState('');
  const [domain, setDomain] = useState('');
  const [description, setDescription] = useState('');
  const [creating, setCreating] = useState(false);
  const [error, setError] = useState(null);

  const fetchWorkspacesList = async () => {
    try {
      setLoading(true);
      const data = await listWorkspaces();
      setWorkspaces(data);
    } catch (err) {
      console.error('Failed to load workspaces:', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchWorkspacesList();
  }, []);

  const handleCreate = async (e) => {
    e.preventDefault();
    setCreating(true);
    setError(null);
    try {
      const created = await createWorkspace({ name, domain, description });
      setName('');
      setDomain('');
      setDescription('');
      setIsModalOpen(false);
      
      // Auto-navigate immediately into newly created workspace with autoDiscover flag!
      if (onSelectWorkspace) {
        onSelectWorkspace({ ...created, autoDiscover: true });
      } else {
        await fetchWorkspacesList();
      }
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to create workspace');
    } finally {
      setCreating(false);
    }
  };

  const handleDelete = async (id, e) => {
    e.stopPropagation();
    if (!window.confirm('Delete this research workspace and all uploaded papers?')) return;
    try {
      await deleteWorkspace(id);
      await fetchWorkspacesList();
    } catch (err) {
      alert('Failed to delete workspace');
    }
  };

  // Domain styling helper
  const getDomainColor = (domainName) => {
    const d = (domainName || '').toLowerCase();
    if (d.includes('quantum') || d.includes('physic')) {
      return {
        badge: 'bg-cyan-500/10 text-cyan-300 border-cyan-500/30',
        bar: 'from-cyan-500 via-teal-400 to-blue-500',
        glow: 'hover:border-cyan-500/40',
      };
    }
    if (d.includes('ai') || d.includes('learn') || d.includes('nlp') || d.includes('data')) {
      return {
        badge: 'bg-indigo-500/10 text-indigo-300 border-indigo-500/30',
        bar: 'from-indigo-500 via-purple-400 to-pink-500',
        glow: 'hover:border-indigo-500/40',
      };
    }
    if (d.includes('bio') || d.includes('med') || d.includes('health') || d.includes('iot')) {
      return {
        badge: 'bg-emerald-500/10 text-emerald-300 border-emerald-500/30',
        bar: 'from-emerald-500 via-teal-400 to-cyan-500',
        glow: 'hover:border-emerald-500/40',
      };
    }
    return {
      badge: 'bg-purple-500/10 text-purple-300 border-purple-500/30',
      bar: 'from-blue-500 via-indigo-500 to-purple-500',
      glow: 'hover:border-purple-500/40',
    };
  };

  const filteredWorkspaces = workspaces.filter((ws) => {
    if (!searchQuery.trim()) return true;
    const q = searchQuery.toLowerCase();
    return (
      ws.name.toLowerCase().includes(q) ||
      (ws.domain && ws.domain.toLowerCase().includes(q)) ||
      (ws.description && ws.description.toLowerCase().includes(q))
    );
  });

  return (
    <div className="min-h-screen bg-[#080D1A] text-slate-100 flex flex-col font-sans ambient-glow relative">
      {/* Top Navbar */}
      <Navbar />

      <main className="flex-1 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 sm:py-10 w-full space-y-8">
        
        {/* Workspace Hub Hero Banner */}
        <div className="p-6 sm:p-8 rounded-3xl bg-[#0D1527]/90 border border-white/[0.12] backdrop-blur-2xl relative overflow-hidden shadow-2xl">
          <div className="absolute -right-16 -top-16 w-80 h-80 bg-cyan-500/15 rounded-full blur-3xl pointer-events-none"></div>
          <div className="absolute right-40 -bottom-20 w-80 h-80 bg-indigo-500/15 rounded-full blur-3xl pointer-events-none"></div>

          <div className="relative z-10 flex flex-col md:flex-row md:items-center justify-between gap-6">
            <div className="space-y-3">
              <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full text-xs font-mono bg-cyan-500/15 border border-cyan-500/35 text-cyan-300 font-semibold shadow-sm shadow-cyan-500/10">
                <Sparkles className="w-3.5 h-3.5 text-cyan-400" />
                <span>Multi-Project Scientific Repository</span>
              </div>
              <h1 className="text-3xl sm:text-4xl font-extrabold text-white tracking-tight">
                Research Workspaces Hub
              </h1>
              <p className="text-slate-300 text-xs sm:text-sm max-w-2xl leading-relaxed">
                Partition your literature corpora into dedicated workspaces. Each workspace maintains an isolated <strong className="text-white">pgvector</strong> index for page-cited RAG Q&A, structured synthesis, and automated scholarly literature discovery.
              </p>

              {/* Live telemetry badges */}
              <div className="flex flex-wrap items-center gap-2 pt-1 font-mono text-xs">
                <span className="px-3 py-1 rounded-xl bg-[#080D1A] border border-white/[0.12] text-slate-200 flex items-center space-x-1.5 shadow-sm">
                  <Layers className="w-3.5 h-3.5 text-cyan-400" />
                  <span>Workspaces: <strong className="text-white">{workspaces.length}</strong></span>
                </span>
                <span className="px-3 py-1 rounded-xl bg-[#080D1A] border border-white/[0.12] text-slate-200 flex items-center space-x-1.5 shadow-sm">
                  <Database className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Engine: <strong className="text-indigo-300">pgvector 1536d</strong></span>
                </span>
                <span className="px-3 py-1 rounded-xl bg-[#080D1A] border border-white/[0.12] text-slate-200 flex items-center space-x-1.5 shadow-sm">
                  <Cpu className="w-3.5 h-3.5 text-emerald-400" />
                  <span>LLM: <strong className="text-emerald-300">Gemini / OpenAI</strong></span>
                </span>
              </div>
            </div>

            {/* Glowing CTA Button */}
            <div className="flex-shrink-0">
              <button
                onClick={() => setIsModalOpen(true)}
                className="w-full sm:w-auto inline-flex items-center justify-center space-x-2 px-6 py-3 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-indigo-500 text-white font-bold text-sm shadow-xl shadow-cyan-500/25 hover:shadow-cyan-500/40 hover:-translate-y-0.5 transition-all duration-200 cursor-pointer"
              >
                <Plus className="w-4 h-4" />
                <span>New Research Workspace</span>
              </button>
            </div>
          </div>
        </div>

        {/* Search & Header Controls */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center space-x-3">
            <h2 className="text-lg font-bold text-white tracking-tight">Active Workspaces</h2>
            <span className="px-2.5 py-0.5 rounded-full text-xs font-mono font-bold bg-[#131D35] text-cyan-300 border border-white/[0.12]">
              {filteredWorkspaces.length}
            </span>
          </div>

          {/* Search Filter */}
          <div className="relative w-full sm:w-72">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter by name, domain..."
              className="w-full pl-9 pr-3.5 py-2 rounded-xl bg-[#0D1527] border border-white/[0.12] text-white text-xs placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition"
            />
          </div>
        </div>

        {/* Workspaces Grid */}
        {loading ? (
          <div className="py-24 flex flex-col items-center justify-center text-slate-300 space-y-3">
            <Loader2 className="w-8 h-8 animate-spin text-cyan-400" />
            <p className="text-xs uppercase tracking-wider font-bold font-mono text-cyan-300">Loading Research Workspaces...</p>
          </div>
        ) : filteredWorkspaces.length === 0 ? (
          <div className="py-20 p-8 rounded-3xl bg-[#0D1527]/90 border border-dashed border-white/[0.14] text-center flex flex-col items-center justify-center shadow-xl">
            <div className="w-16 h-16 rounded-2xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 mb-4 shadow-sm shadow-cyan-500/10">
              <svg className="w-8 h-8" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5">
                <path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1-2.5-2.5Z" />
                <path d="M6 6h10" />
                <path d="M6 10h10" />
                <path d="M6 14h6" />
              </svg>
            </div>
            <h3 className="text-lg font-bold text-white mb-1">
              {searchQuery ? 'No Matching Workspaces' : 'No Research Workspaces Yet'}
            </h3>
            <p className="text-xs text-slate-300 max-w-md mb-6 leading-relaxed">
              {searchQuery
                ? 'Try adjusting your search filter keywords to locate your projects.'
                : 'Create your first research workspace with a topic or domain to immediately discover relevant scholarly papers.'}
            </p>
            <button
              onClick={() => setIsModalOpen(true)}
              className="inline-flex items-center space-x-2 px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-blue-500 text-white font-bold text-xs shadow-lg shadow-cyan-500/25 transition-all cursor-pointer"
            >
              <FolderPlus className="w-4 h-4" />
              <span>Create First Workspace</span>
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
            {filteredWorkspaces.map((ws) => {
              const colors = getDomainColor(ws.domain);
              const createdAt = ws.created_at
                ? new Date(ws.created_at).toLocaleDateString(undefined, {
                    year: 'numeric',
                    month: 'short',
                    day: 'numeric',
                  })
                : 'Recently created';

              return (
                <div
                  key={ws.id}
                  onClick={() => onSelectWorkspace(ws)}
                  className={`p-6 rounded-2xl bg-[#131D35] border border-white/[0.12] flex flex-col justify-between group cursor-pointer relative overflow-hidden transition-all duration-300 hover:-translate-y-1.5 ${colors.glow} shadow-xl hover:shadow-cyan-500/15 hover:border-cyan-400/40 hover:bg-[#182645]`}
                >
                  {/* Top Domain Gradient Accent Bar */}
                  <div className={`absolute top-0 left-0 right-0 h-1 bg-gradient-to-r ${colors.bar}`} />

                  <div>
                    {/* Header: Domain Badge & Action Buttons */}
                    <div className="flex items-center justify-between gap-2 mb-4">
                      {ws.domain ? (
                        <span className={`px-2.5 py-0.5 rounded-full text-[11px] font-mono font-bold border ${colors.badge}`}>
                          {ws.domain}
                        </span>
                      ) : (
                        <span className="px-2.5 py-0.5 rounded-full text-[11px] font-mono font-medium bg-[#080D1A] text-slate-300 border border-white/[0.10]">
                          General Research
                        </span>
                      )}

                      <div className="flex items-center space-x-1" onClick={(e) => e.stopPropagation()}>
                        <button
                          onClick={(e) => handleDelete(ws.id, e)}
                          className="p-1.5 rounded-lg text-slate-400 hover:text-rose-400 hover:bg-rose-500/15 transition"
                          title="Delete Workspace"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>

                    {/* Workspace Title & Description */}
                    <h3 className="text-lg font-bold text-white group-hover:text-cyan-200 transition-colors line-clamp-1 mb-2">
                      {ws.name}
                    </h3>
                    <p className="text-xs text-slate-300 leading-relaxed line-clamp-2 min-h-[2rem]">
                      {ws.description || 'No specialized description provided. Click to open studio and explore literature.'}
                    </p>
                  </div>

                  {/* Card Footer: Metadata and Action arrow */}
                  <div className="mt-6 pt-4 border-t border-white/[0.08] flex items-center justify-between text-xs text-slate-400">
                    <span className="flex items-center space-x-1.5 text-[11px] font-mono">
                      <Calendar className="w-3.5 h-3.5 text-cyan-400" />
                      <span>{createdAt}</span>
                    </span>

                    <span className="inline-flex items-center space-x-1 text-cyan-400 group-hover:translate-x-1 transition-transform font-bold text-xs">
                      <span>Launch Studio</span>
                      <ArrowRight className="w-3.5 h-3.5" />
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}

      </main>

      {/* New Workspace Modal */}
      {isModalOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-in fade-in duration-200">
          <div className="w-full max-w-lg p-6 sm:p-8 rounded-3xl bg-[#0D1527] border border-white/[0.16] shadow-2xl relative glow-border">
            
            {/* Modal Header */}
            <div className="flex items-center justify-between mb-6 pb-4 border-b border-white/[0.12]">
              <div className="flex items-center space-x-3">
                <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 shadow-sm shadow-cyan-500/10">
                  <FolderPlus className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-white">Create Research Workspace</h3>
                  <p className="text-xs text-slate-300">Initializes an isolated vector knowledge base & auto-discovers papers.</p>
                </div>
              </div>
              <button
                onClick={() => setIsModalOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.08] transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {error && (
              <div className="mb-4 p-3 bg-rose-500/15 border border-rose-500/30 rounded-xl flex items-center space-x-2 text-xs text-rose-300">
                <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0" />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Project / Research Topic Name <span className="text-cyan-400">*</span>
                </label>
                <input
                  type="text"
                  required
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  placeholder="e.g., Federated Learning in Healthcare IoT"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-sm placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition"
                />
                <p className="text-[11px] text-slate-400 mt-1 font-mono">ResearchMate AI will immediately search OpenAlex for top literature matching this topic.</p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Research Domain / Keywords
                </label>
                <input
                  type="text"
                  value={domain}
                  onChange={(e) => setDomain(e.target.value)}
                  placeholder="e.g., Privacy-Preserving Machine Learning, Edge AI"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-sm placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition"
                />
                <p className="text-[11px] text-slate-400 mt-1 font-mono">Helps refine auto-discovery recommendations and research gap synthesis.</p>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Problem Statement / Focus <span className="text-slate-400 font-normal">(optional)</span>
                </label>
                <textarea
                  rows="3"
                  value={description}
                  onChange={(e) => setDescription(e.target.value)}
                  placeholder="e.g., Investigating communication-efficient differential privacy under non-IID patient sensor streams."
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-sm placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition resize-none"
                />
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-white/[0.12]">
                <button
                  type="button"
                  onClick={() => setIsModalOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-300 hover:text-white hover:bg-white/[0.08] transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={creating}
                  className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-blue-500 text-white font-bold text-xs shadow-lg shadow-cyan-500/25 transition-all flex items-center space-x-2 disabled:opacity-50 cursor-pointer"
                >
                  {creating ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Creating & Discovering...</span>
                    </>
                  ) : (
                    <>
                      <Sparkles className="w-3.5 h-3.5 text-amber-300" />
                      <span>Create & Discover Literature →</span>
                    </>
                  )}
                </button>
              </div>
            </form>

          </div>
        </div>
      )}

    </div>
  );
}
