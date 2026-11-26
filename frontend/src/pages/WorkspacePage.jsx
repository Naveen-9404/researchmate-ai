import React, { useState, useEffect, useRef } from 'react';
import {
  listPapers,
  uploadPaper,
  deletePaper,
  discoverPapers,
  importDiscoveredPaper,
} from '../api/client';
import Navbar from '../components/Navbar';
import PaperSummaryPanel from '../components/PaperSummaryPanel';
import RagChatPanel from '../components/RagChatPanel';
import ComparePapersPanel from '../components/ComparePapersPanel';
import ScholarlyDiscoveryPanel from '../components/ScholarlyDiscoveryPanel';
import ResearchGapsPanel from '../components/ResearchGapsPanel';
import EvaluationDashboardPanel from '../components/EvaluationDashboardPanel';
import {
  Upload,
  FileText,
  MessageSquare,
  GitCompare,
  Globe,
  Compass,
  BarChart3,
  Trash2,
  Loader2,
  Calendar,
  X,
  Search,
  ChevronLeft,
  ChevronRight,
  ChevronUp,
  ChevronDown,
  Plus,
  Sparkles,
  Layers,
  Database,
  CheckCircle2,
  AlertCircle,
  FileUp,
  Zap,
  Check,
  Award,
  RefreshCw,
  ExternalLink,
} from 'lucide-react';

export default function WorkspacePage({ workspace, onBackToDashboard }) {
  const [papers, setPapers] = useState([]);
  const [selectedPaper, setSelectedPaper] = useState(null);
  const [activeTab, setActiveTab] = useState('summary'); // 'summary' | 'rag' | 'compare' | 'discovery' | 'gaps' | 'eval'
  const [loadingPapers, setLoadingPapers] = useState(true);
  const [sidebarOpen, setSidebarOpen] = useState(true);
  const [paperSearch, setPaperSearch] = useState('');

  // Auto-Discovery Suggestions State
  const [suggestions, setSuggestions] = useState([]);
  const [loadingSuggestions, setLoadingSuggestions] = useState(false);
  const [suggestionsDismissed, setSuggestionsDismissed] = useState(false);
  const [suggestionsCollapsed, setSuggestionsCollapsed] = useState(false);
  const [suggestionsFilter, setSuggestionsFilter] = useState('all'); // 'all' | 'core'
  const [importingIds, setImportingIds] = useState(new Set());
  const [importedIds, setImportedIds] = useState(new Set());
  const [batchImporting, setBatchImporting] = useState(false);
  const [autoDiscoverQuery, setAutoDiscoverQuery] = useState('');
  const autoDiscoverRunRef = useRef(false);

  // Upload Modal State
  const [isUploadOpen, setIsUploadOpen] = useState(false);
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadAuthors, setUploadAuthors] = useState('');
  const [uploadYear, setUploadYear] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState(null);

  const fetchWorkspacePapers = async () => {
    try {
      setLoadingPapers(true);
      const data = await listPapers(workspace.id);
      setPapers(data);
      if (data.length > 0) {
        setSelectedPaper((prev) => {
          if (!prev) return data[0];
          const found = data.find((p) => p.id === prev.id);
          if (found) {
            return {
              ...prev,
              ...found,
              structured_summary: found.structured_summary || prev.structured_summary,
            };
          }
          return data[0];
        });
      } else {
        setSelectedPaper(null);
      }
      return data;
    } catch (err) {
      console.error('Failed to load papers:', err);
      return [];
    } finally {
      setLoadingPapers(false);
    }
  };

  const runAutoDiscovery = async () => {
    const topicQuery = `${workspace.name}${workspace.domain ? ` — ${workspace.domain}` : ''}`.trim();
    setLoadingSuggestions(true);
    setSuggestions([]); // Immediately clear stale suggestions so user never sees previous papers
    setSuggestionsFilter('all');
    setAutoDiscoverQuery(topicQuery);
    try {
      const res = await discoverPapers(workspace.id, topicQuery || null, 8);
      setSuggestions(res.results || []);
    } catch (err) {
      console.error('Auto discovery error:', err);
      setSuggestions([]);
    } finally {
      setLoadingSuggestions(false);
    }
  };

  useEffect(() => {
    // Immediately clear previous workspace suggestions and stale state when switching workspaces
    setSuggestions([]);
    setSuggestionsDismissed(false);
    setSuggestionsCollapsed(false);
    setSuggestionsFilter('all');
    setImportedIds(new Set());
    setImportingIds(new Set());
    setAutoDiscoverQuery('');

    const init = async () => {
      const currentPapers = await fetchWorkspacePapers();
      if (workspace.autoDiscover || currentPapers.length === 0) {
        runAutoDiscovery();
      }
    };
    init();
  }, [workspace.id]);

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!uploadFile) return;

    setUploading(true);
    setUploadError(null);

    const formData = new FormData();
    formData.append('file', uploadFile);
    if (uploadTitle) formData.append('title', uploadTitle);
    if (uploadAuthors) formData.append('authors', uploadAuthors);
    if (uploadYear) formData.append('year', uploadYear);

    try {
      const created = await uploadPaper(workspace.id, formData);
      setUploadFile(null);
      setUploadTitle('');
      setUploadAuthors('');
      setUploadYear('');
      setIsUploadOpen(false);
      await fetchWorkspacePapers();
      setSelectedPaper(created);
    } catch (err) {
      setUploadError(err.response?.data?.detail || 'Failed to process PDF upload.');
    } finally {
      setUploading(false);
    }
  };

  const handleDeletePaper = async (paperId, e) => {
    e.stopPropagation();
    if (!window.confirm('Delete this paper and its embedded vector chunks?')) return;
    try {
      await deletePaper(workspace.id, paperId);
      if (selectedPaper?.id === paperId) {
        setSelectedPaper(null);
      }
      await fetchWorkspacePapers();
    } catch {
      alert('Failed to delete paper');
    }
  };

  // Single paper 1-click import from recommendations
  const handleImportSingle = async (p) => {
    if (importedIds.has(p.external_id) || importingIds.has(p.external_id)) return;
    setImportingIds((prev) => new Set(prev).add(p.external_id));
    try {
      const imported = await importDiscoveredPaper(workspace.id, {
        external_id: p.external_id,
        title: p.title,
        authors: p.authors,
        year: p.year,
        venue: p.venue,
        cited_by_count: p.cited_by_count,
        abstract: p.abstract,
        url: p.url,
      });
      setImportedIds((prev) => new Set(prev).add(p.external_id));
      const updated = await fetchWorkspacePapers();
      if (imported && imported.id) {
        setSelectedPaper(imported);
      }
    } catch (err) {
      alert(`Import failed: ${err.response?.data?.detail || err.message}`);
    } finally {
      setImportingIds((prev) => {
        const next = new Set(prev);
        next.delete(p.external_id);
        return next;
      });
    }
  };

  // Batch import top 3 papers from recommendations
  const handleImportTopThree = async () => {
    if (!suggestions || suggestions.length === 0 || batchImporting) return;
    const toImport = suggestions
      .filter(
        (p) =>
          !importedIds.has(p.external_id) &&
          !papers.some(
            (existing) => existing.title?.toLowerCase() === p.title?.toLowerCase()
          )
      )
      .slice(0, 3);

    if (toImport.length === 0) return;

    setBatchImporting(true);
    try {
      for (const p of toImport) {
        setImportingIds((prev) => new Set(prev).add(p.external_id));
        await importDiscoveredPaper(workspace.id, {
          external_id: p.external_id,
          title: p.title,
          authors: p.authors,
          year: p.year,
          venue: p.venue,
          cited_by_count: p.cited_by_count,
          abstract: p.abstract,
          url: p.url,
        });
        setImportedIds((prev) => new Set(prev).add(p.external_id));
      }
      const updated = await fetchWorkspacePapers();
      if (updated.length > 0) {
        setSelectedPaper(updated[0]);
      }
    } catch (err) {
      console.error('Batch import failed:', err);
    } finally {
      setBatchImporting(false);
      setImportingIds(new Set());
    }
  };

  const isPaperAlreadyInCorpus = (p) => {
    return (
      importedIds.has(p.external_id) ||
      papers.some(
        (existing) =>
          existing.title?.toLowerCase().trim() === p.title?.toLowerCase().trim()
      )
    );
  };

  const filteredPapers = papers.filter((p) => {
    if (!paperSearch.trim()) return true;
    const q = paperSearch.toLowerCase();
    return (
      p.title.toLowerCase().includes(q) ||
      (p.authors && p.authors.toLowerCase().includes(q))
    );
  });

  const tabs = [
    { id: 'summary', label: 'Paper Insights', icon: FileText, badge: papers.length },
    { id: 'rag', label: 'Grounded RAG Chat', icon: MessageSquare },
    { id: 'compare', label: 'Compare Papers', icon: GitCompare, badge: papers.length >= 2 ? 'Active' : null },
    { id: 'discovery', label: 'OpenAlex Discovery', icon: Globe },
    { id: 'gaps', label: 'Research Gaps', icon: Compass },
    { id: 'eval', label: 'Quantitative Benchmarks', icon: BarChart3 },
  ];

  return (
    <div className="min-h-screen bg-[#080D1A] text-slate-100 flex flex-col font-sans ambient-glow">
      {/* Persistent Global Top Navbar with Breadcrumb */}
      <Navbar workspace={workspace} onBackToDashboard={onBackToDashboard} />

      {/* Studio Sub-Header & Tab Pill Bar */}
      <div className="border-b border-white/[0.12] bg-[#0D1528]/95 backdrop-blur-2xl sticky top-16 z-30 shadow-md shadow-black/20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex items-center justify-between py-2.5 overflow-x-auto no-scrollbar gap-4">
            
            {/* Tab Navigation Pills */}
            <div className="flex items-center space-x-1.5 p-1 rounded-xl bg-[#070B16] border border-white/[0.12] flex-shrink-0 shadow-inner">
              {tabs.map((tab) => {
                const Icon = tab.icon;
                const isActive = activeTab === tab.id;
                return (
                  <button
                    key={tab.id}
                    onClick={() => setActiveTab(tab.id)}
                    className={`flex items-center space-x-2 px-3.5 py-1.5 rounded-lg text-xs font-semibold transition-all duration-200 whitespace-nowrap cursor-pointer ${
                      isActive
                        ? 'bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 text-white font-bold shadow-md shadow-indigo-600/35 border border-indigo-400/40'
                        : 'text-slate-300 hover:text-white hover:bg-white/[0.08]'
                    }`}
                  >
                    <Icon className={`w-3.5 h-3.5 ${isActive ? 'text-white' : 'text-slate-400'}`} />
                    <span>{tab.label}</span>
                    {tab.badge !== undefined && tab.badge !== null && (
                      <span className={`px-1.5 py-0.2 rounded-full text-[10px] font-mono font-bold ${
                        isActive ? 'bg-white/20 text-white' : 'bg-slate-800 text-slate-300'
                      }`}>
                        {tab.badge}
                      </span>
                    )}
                  </button>
                );
              })}
            </div>

            {/* Quick action: Ingest PDF */}
            <div className="flex items-center space-x-2 flex-shrink-0">
              <button
                onClick={() => setIsUploadOpen(true)}
                className="inline-flex items-center space-x-1.5 px-3.5 py-1.5 rounded-xl text-xs font-bold bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-blue-500 text-white shadow-md shadow-indigo-600/30 transition-all cursor-pointer"
              >
                <Plus className="w-3.5 h-3.5" />
                <span>Upload PDF</span>
              </button>
            </div>

          </div>
        </div>
      </div>

      {/* Main Studio Work Area */}
      <div className="flex-1 max-w-7xl mx-auto w-full px-4 sm:px-6 lg:px-8 py-6 flex gap-6 overflow-hidden">
        
        {/* Collapsible Left Papers Sidebar */}
        <aside
          className={`${
            sidebarOpen ? 'w-80' : 'w-12'
          } flex-shrink-0 transition-all duration-300 flex flex-col rounded-2xl overflow-hidden bg-[#0D1527]/90 border border-white/[0.12] shadow-xl backdrop-blur-xl`}
        >
          {/* Sidebar Header */}
          <div className="p-3.5 border-b border-white/[0.12] flex items-center justify-between bg-[#0A1020]">
            {sidebarOpen ? (
              <div className="flex items-center space-x-2">
                <FileText className="w-4 h-4 text-cyan-400" />
                <span className="text-xs font-bold text-white uppercase tracking-wider font-mono">
                  Corpus ({papers.length})
                </span>
              </div>
            ) : (
              <FileText className="w-4 h-4 text-cyan-400 mx-auto" />
            )}

            <button
              onClick={() => setSidebarOpen(!sidebarOpen)}
              className="p-1 rounded-md text-slate-400 hover:text-white hover:bg-white/[0.08] transition"
              title={sidebarOpen ? 'Collapse sidebar' : 'Expand sidebar'}
            >
              {sidebarOpen ? <ChevronLeft className="w-4 h-4" /> : <ChevronRight className="w-4 h-4" />}
            </button>
          </div>

          {sidebarOpen && (
            <>
              {/* Paper Search Input */}
              <div className="p-3 border-b border-white/[0.08]">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 text-slate-400 absolute left-2.5 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={paperSearch}
                    onChange={(e) => setPaperSearch(e.target.value)}
                    placeholder="Search corpus..."
                    className="w-full pl-8 pr-2.5 py-1.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-xs placeholder-slate-400 focus:outline-none focus:border-cyan-400 transition"
                  />
                </div>
              </div>

              {/* Papers List */}
              <div className="flex-1 overflow-y-auto p-2 space-y-1.5">
                {loadingPapers ? (
                  <div className="py-12 flex flex-col items-center justify-center text-slate-400 space-y-2">
                    <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
                    <span className="text-[11px] font-mono">Loading corpus...</span>
                  </div>
                ) : filteredPapers.length === 0 ? (
                  <div className="py-10 px-4 text-center text-slate-400">
                    <p className="text-xs font-semibold text-slate-300">No papers in corpus</p>
                    <p className="text-[11px] mt-1 text-slate-400">
                      Use the recommendations on the right or upload a PDF.
                    </p>
                  </div>
                ) : (
                  filteredPapers.map((paper) => {
                    const isSelected = selectedPaper?.id === paper.id;
                    return (
                      <div
                        key={paper.id}
                        onClick={() => setSelectedPaper(paper)}
                        className={`p-2.5 rounded-xl text-left cursor-pointer transition-all group flex items-start justify-between space-x-2 border ${
                          isSelected
                            ? 'bg-indigo-600/20 border-indigo-400/60 text-white shadow-sm shadow-indigo-600/25'
                            : 'bg-[#0F172A]/80 border-white/[0.08] hover:bg-[#131F3A] hover:border-indigo-400/40 text-slate-200'
                        }`}
                      >
                        <div className="flex-1 min-w-0">
                          <p className={`text-xs font-medium leading-snug line-clamp-2 ${
                            isSelected ? 'text-indigo-200 font-bold' : 'text-slate-200 group-hover:text-white'
                          }`}>
                            {paper.title}
                          </p>
                          <div className="flex items-center space-x-2 mt-1 text-[10px] text-slate-400 font-mono">
                            {paper.year && <span className="text-indigo-300/80">{paper.year}</span>}
                            {paper.chunk_count > 0 && (
                              <span className="text-violet-400/90">• {paper.chunk_count} chunks</span>
                            )}
                          </div>
                        </div>

                        <button
                          onClick={(e) => handleDeletePaper(paper.id, e)}
                          className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-rose-500/20 text-slate-400 hover:text-rose-400 transition"
                          title="Delete paper"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    );
                  })
                )}
              </div>

              {/* Upload CTA in sidebar */}
              <div className="p-3 border-t border-white/[0.12] bg-[#070B16]">
                <button
                  onClick={() => setIsUploadOpen(true)}
                  className="w-full py-2 px-3 rounded-xl bg-indigo-600/20 hover:bg-indigo-600/30 border border-indigo-500/40 text-indigo-200 hover:text-white text-xs font-semibold transition flex items-center justify-center space-x-2 shadow-sm cursor-pointer"
                >
                  <FileUp className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Ingest New PDF</span>
                </button>
              </div>
            </>
          )}
        </aside>

        {/* Right Studio Canvas */}
        <div className="flex-1 flex flex-col gap-5 overflow-hidden">
          
          {/* Quick-Action Bar when 1+ Papers Ready */}
          {papers.length > 0 && (
            <div className="p-3 bg-[#0D1528]/95 border border-white/[0.12] rounded-2xl flex flex-wrap items-center justify-between gap-3 px-5 shadow-lg backdrop-blur-xl">
              <div className="flex items-center space-x-2.5 text-xs">
                <span className="w-2.5 h-2.5 rounded-full bg-emerald-400 shadow-sm shadow-emerald-400/50 animate-pulse"></span>
                <span className="font-bold text-white">
                  {papers.length} {papers.length === 1 ? 'Paper' : 'Papers'} in Corpus
                </span>
                <span className="text-slate-400 hidden sm:inline text-[11px] font-mono">
                  • Next suggested research steps:
                </span>
              </div>
              <div className="flex items-center space-x-2">
                <button
                  onClick={() => setActiveTab('summary')}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 cursor-pointer ${
                    activeTab === 'summary'
                      ? 'bg-indigo-600/25 text-indigo-200 border border-indigo-400/50 shadow-sm'
                      : 'bg-[#0F172A] text-slate-200 hover:text-white hover:bg-[#131F3A] border border-white/[0.10]'
                  }`}
                >
                  <FileText className="w-3.5 h-3.5 text-indigo-400" />
                  <span>Extract Summaries</span>
                </button>
                <button
                  onClick={() => setActiveTab('rag')}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 cursor-pointer ${
                    activeTab === 'rag'
                      ? 'bg-violet-600/25 text-violet-200 border border-violet-400/50 shadow-sm'
                      : 'bg-[#0F172A] text-slate-200 hover:text-white hover:bg-[#131F3A] border border-white/[0.10]'
                  }`}
                >
                  <MessageSquare className="w-3.5 h-3.5 text-violet-400" />
                  <span>Ask Cited Questions</span>
                </button>
                <button
                  onClick={() => setActiveTab('gaps')}
                  className={`px-3 py-1.5 rounded-xl text-xs font-semibold transition flex items-center space-x-1.5 cursor-pointer ${
                    activeTab === 'gaps'
                      ? 'bg-amber-500/25 text-amber-200 border border-amber-400/50 shadow-sm'
                      : 'bg-[#0F172A] text-slate-200 hover:text-white hover:bg-[#131F3A] border border-white/[0.10]'
                  }`}
                >
                  <Compass className="w-3.5 h-3.5 text-amber-400" />
                  <span>Find Research Gaps</span>
                </button>
              </div>
            </div>
          )}

          {/* Auto-Discovered Suggestions Section */}
          {loadingSuggestions ? (
            <div className="p-6 rounded-2xl bg-[#0D1527]/90 border border-white/[0.12] shadow-xl backdrop-blur-xl space-y-4 animate-in fade-in">
              <div className="flex items-center space-x-3">
                <Loader2 className="w-5 h-5 animate-spin text-cyan-400" />
                <div>
                  <h3 className="text-sm font-bold text-white flex items-center space-x-2">
                    <span>Searching OpenAlex for Literature on:</span>
                    <span className="text-cyan-300 font-mono text-xs px-2.5 py-0.5 rounded-lg bg-cyan-500/15 border border-cyan-500/30">
                      "{autoDiscoverQuery || workspace.name}"
                    </span>
                  </h3>
                  <p className="text-xs text-slate-300 mt-0.5">
                    Querying 250M+ scholarly records and reconstructing inverted-index abstracts...
                  </p>
                </div>
              </div>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-1">
                <div className="h-24 rounded-2xl bg-[#131D35]/50 border border-white/[0.08] animate-pulse"></div>
                <div className="h-24 rounded-2xl bg-[#131D35]/50 border border-white/[0.08] animate-pulse"></div>
              </div>
            </div>
          ) : suggestions.length > 0 && !suggestionsDismissed ? (
            <div className="p-5 sm:p-6 rounded-2xl bg-[#0D1527]/95 border border-cyan-500/40 shadow-2xl backdrop-blur-xl relative overflow-hidden transition-all glow-border">
              {/* Header */}
              <div className="flex flex-wrap items-center justify-between gap-3 pb-3.5 border-b border-white/[0.12]">
                <div className="flex items-center space-x-3.5 min-w-[240px]">
                  <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-amber-500/20 to-orange-500/20 border border-amber-500/40 flex items-center justify-center text-amber-300 shrink-0 shadow-sm shadow-amber-500/10">
                    <Sparkles className="w-4 h-4 text-amber-300" />
                  </div>
                  <div>
                    <div className="flex flex-wrap items-center gap-2">
                      <h3 className="text-sm font-extrabold text-white">
                        Recommended Literature for Your Topic
                      </h3>
                      <span className="text-xs font-mono px-2.5 py-0.5 rounded-full bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 font-bold whitespace-nowrap shadow-sm">
                        {suggestions.length} Papers Discovered
                      </span>
                    </div>
                    <p className="text-xs text-slate-300 mt-0.5">
                      OpenAlex auto-discovery matched to: <strong className="text-white">"{autoDiscoverQuery || workspace.name}"</strong>
                    </p>
                  </div>
                </div>

                {/* Batch, Filter and Action Buttons */}
                <div className="flex flex-wrap items-center gap-2 sm:gap-2.5">
                  {/* Lightweight Importance Filter Toggle */}
                  {suggestions.length > 0 && (
                    <div className="flex items-center space-x-1 p-1 rounded-xl bg-[#080D1A] border border-white/[0.12] shrink-0">
                      <button
                        type="button"
                        onClick={() => setSuggestionsFilter('all')}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap transition ${
                          suggestionsFilter === 'all'
                            ? 'bg-cyan-500/25 text-cyan-300 border border-cyan-400/50 shadow-sm'
                            : 'text-slate-400 hover:text-slate-200'
                        }`}
                      >
                        All ({suggestions.length})
                      </button>
                      <button
                        type="button"
                        onClick={() => setSuggestionsFilter('core')}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap transition flex items-center space-x-1.5 ${
                          suggestionsFilter === 'core'
                            ? 'bg-emerald-500/25 text-emerald-300 border border-emerald-400/50 shadow-sm'
                            : 'text-slate-400 hover:text-slate-200'
                        }`}
                      >
                        <Award className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                        <span>Core ({suggestions.filter((p) => p.importance_tier === 'high' || p.importance_label === 'Core Reference' || (p.llm_score != null ? p.llm_score >= 8 : (p.relevance_score || 0) >= 0.8)).length})</span>
                      </button>
                    </div>
                  )}

                  <button
                    onClick={handleImportTopThree}
                    disabled={batchImporting}
                    title="Automatically import the highest-ranked Top 3 recommended papers directly into your workspace corpus"
                    className="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-gradient-to-r from-amber-500 via-orange-500 to-amber-600 hover:from-amber-400 hover:to-orange-400 text-white font-bold text-xs shadow-md shadow-amber-500/25 transition-all disabled:opacity-50 whitespace-nowrap shrink-0 cursor-pointer"
                  >
                    {batchImporting ? (
                      <>
                        <Loader2 className="w-3.5 h-3.5 animate-spin shrink-0" />
                        <span>Importing Top 3 Picks...</span>
                      </>
                    ) : (
                      <>
                        <Zap className="w-3.5 h-3.5 text-white shrink-0" />
                        <span>Import Top 3 Picks</span>
                      </>
                    )}
                  </button>

                  <button
                    onClick={() => setIsUploadOpen(true)}
                    className="inline-flex items-center space-x-1.5 px-3.5 py-2 rounded-xl bg-[#131D35] hover:bg-[#182645] text-slate-200 hover:text-white border border-white/[0.14] text-xs font-semibold whitespace-nowrap shrink-0 transition"
                  >
                    <Upload className="w-3.5 h-3.5 text-cyan-400 shrink-0" />
                    <span>Upload PDF</span>
                  </button>

                  <div className="flex items-center space-x-1 shrink-0">
                    <button
                      onClick={runAutoDiscovery}
                      disabled={loadingSuggestions}
                      className="p-2 rounded-xl text-slate-300 hover:text-cyan-300 hover:bg-white/[0.08] border border-transparent hover:border-white/[0.12] transition disabled:opacity-50"
                      title="Refresh & fetch fresh recommendations"
                    >
                      <RefreshCw className={`w-4 h-4 ${loadingSuggestions ? 'animate-spin text-cyan-400' : ''}`} />
                    </button>

                    <button
                      onClick={() => setSuggestionsCollapsed(!suggestionsCollapsed)}
                      className="p-2 rounded-xl text-slate-300 hover:text-white hover:bg-white/[0.08] border border-transparent hover:border-white/[0.12] transition"
                      title={suggestionsCollapsed ? 'Expand suggestions' : 'Collapse suggestions'}
                    >
                      {suggestionsCollapsed ? <ChevronDown className="w-4 h-4" /> : <ChevronUp className="w-4 h-4" />}
                    </button>

                    <button
                      onClick={() => setSuggestionsDismissed(true)}
                      className="p-2 rounded-xl text-slate-400 hover:text-slate-200 hover:bg-white/[0.08] border border-transparent hover:border-white/[0.12] transition"
                      title="Dismiss suggestions banner"
                    >
                      <X className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              </div>

              {/* Suggestions Cards Grid */}
              {!suggestionsCollapsed && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5 pt-3.5 max-h-[420px] overflow-y-auto pr-1">
                  {(suggestionsFilter === 'core'
                    ? suggestions.filter((p) => p.importance_tier === 'high' || p.importance_label === 'Core Reference' || (p.llm_score != null ? p.llm_score >= 8 : (p.relevance_score || 0) >= 0.8))
                    : suggestions
                  ).map((p, idx) => {
                    const inCorpus = isPaperAlreadyInCorpus(p);
                    const isImportingThis = importingIds.has(p.external_id);
                    const isTopThree = idx < 3;

                    return (
                      <div
                        key={idx}
                        className={`p-4 sm:p-5 rounded-2xl transition flex flex-col justify-between space-y-3.5 group ${
                          isTopThree
                            ? 'bg-[#131D35] border-2 border-amber-500/40 shadow-lg shadow-amber-500/10 hover:border-amber-400 hover:bg-[#182645]'
                            : 'bg-[#131D35] border border-white/[0.12] hover:border-cyan-400/40 hover:bg-[#182645] shadow-md'
                        }`}
                      >
                        <div className="space-y-2.5">
                          {/* Row 1: Primary Rank, Importance, and Match Score Badges */}
                          <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                            {/* Rank Indicator */}
                            {isTopThree ? (
                              <span className="px-2.5 py-1 rounded-lg bg-gradient-to-r from-amber-500/25 to-orange-500/25 text-amber-300 border border-amber-500/45 font-bold flex items-center space-x-1.5 shadow-sm whitespace-nowrap">
                                <Sparkles className="w-3 h-3 text-amber-300 shrink-0" />
                                <span>#{idx + 1} Top 3 Pick</span>
                              </span>
                            ) : (
                              <span className="px-2.5 py-1 rounded-lg bg-white/[0.08] text-slate-300 border border-white/[0.14] font-bold whitespace-nowrap">
                                #{idx + 1}
                              </span>
                            )}

                            {/* Importance Badge */}
                            {p.importance_label ? (
                              <span
                                className={`px-2.5 py-1 rounded-lg text-xs font-mono font-bold flex items-center space-x-1.5 border whitespace-nowrap ${
                                  p.importance_tier === 'high' || p.importance_label === 'Core Reference'
                                    ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/45 shadow-sm'
                                    : p.importance_tier === 'medium' || p.importance_label === 'Supporting Match'
                                    ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40 shadow-sm'
                                    : 'bg-slate-700/40 text-slate-300 border-slate-600/40'
                                }`}
                              >
                                {p.importance_tier === 'high' || p.importance_label === 'Core Reference' ? (
                                  <Award className="w-3 h-3 text-emerald-400 shrink-0" />
                                ) : (
                                  <Sparkles className="w-3 h-3 text-cyan-400 shrink-0" />
                                )}
                                <span>
                                  {p.importance_label}
                                  {p.llm_score != null ? ` · ${p.llm_score}/10` : p.relevance_score != null ? ` · ${Math.round(p.relevance_score * 10)}/10` : ''}
                                </span>
                              </span>
                            ) : (
                              p.llm_score != null && (
                                <span className="px-2.5 py-1 rounded-lg bg-cyan-500/20 text-cyan-300 border border-cyan-500/40 text-xs font-mono font-bold whitespace-nowrap">
                                  Score: {p.llm_score}/10
                                </span>
                              )
                            )}

                            {/* Relevance Match Score */}
                            {p.relevance_score != null ? (
                              <span className={`px-2.5 py-1 rounded-lg font-bold flex items-center space-x-1.5 border whitespace-nowrap ${
                                p.relevance_score >= 0.8
                                  ? 'bg-cyan-500/20 text-cyan-300 border-cyan-500/40 shadow-sm'
                                  : p.relevance_score >= 0.6
                                  ? 'bg-blue-500/20 text-blue-300 border-blue-500/40'
                                  : 'bg-slate-700/40 text-slate-300 border-slate-600/40'
                              }`}>
                                <Sparkles className="w-3 h-3 text-cyan-400 shrink-0" />
                                <span>{Math.round(p.relevance_score * 100)}% Match</span>
                              </span>
                            ) : (
                              <span className="px-2.5 py-1 rounded-lg bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 text-xs font-semibold whitespace-nowrap">
                                Recommended
                              </span>
                            )}
                          </div>

                          {/* Row 2: Fit Indicators, Venue, Year & Citations */}
                          <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                            {/* Fit Helper Badges */}
                            {p.relevance_score >= 0.8 && (
                              <span className="px-2.5 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-semibold whitespace-nowrap">
                                Strong Fit
                              </span>
                            )}
                            {p.year && Number(p.year) >= 2024 && (
                              <span className="px-2.5 py-0.5 rounded-md bg-indigo-500/20 text-indigo-300 border border-indigo-500/35 font-semibold whitespace-nowrap">
                                Recent Work
                              </span>
                            )}
                            {(p.cited_by_count || 0) >= 30 && (
                              <span className="px-2.5 py-0.5 rounded-md bg-amber-500/20 text-amber-300 border border-amber-500/35 font-semibold whitespace-nowrap">
                                High Citations
                              </span>
                            )}

                            {p.venue && (
                              <span className="px-2.5 py-0.5 rounded-md bg-white/[0.06] text-slate-200 border border-white/[0.10] line-clamp-1 max-w-[150px]" title={p.venue}>
                                {p.venue}
                              </span>
                            )}
                            {p.year && (
                              <span className="text-slate-300 flex items-center space-x-1 whitespace-nowrap">
                                <Calendar className="w-3 h-3 text-cyan-400 shrink-0" />
                                <span>{p.year}</span>
                              </span>
                            )}
                            <span className="px-2.5 py-0.5 rounded-md bg-emerald-500/20 text-emerald-300 border border-emerald-500/35 font-semibold flex items-center space-x-1 ml-auto whitespace-nowrap">
                              <Award className="w-3 h-3 text-emerald-400 shrink-0" />
                              <span>{p.cited_by_count || 0} Cites</span>
                            </span>
                          </div>

                          {/* Paper Title */}
                          <h4 className="text-sm font-bold text-white group-hover:text-cyan-200 transition leading-snug line-clamp-2 pt-0.5">
                            {p.title}
                          </h4>

                          {/* Authors */}
                          <p className="text-xs text-slate-300 line-clamp-1">
                            {p.authors?.length > 0 ? p.authors.join(', ') : 'Unknown Authors'}
                          </p>

                          {/* Concise Why Recommended Line */}
                          {(p.relevance_reason || p.reason) && (
                            <div className="flex items-start space-x-2 px-3 py-2 rounded-xl bg-[#0A1020] border border-cyan-500/30 text-xs text-cyan-200 leading-relaxed mt-1 shadow-inner">
                              <Sparkles className="w-3.5 h-3.5 text-cyan-400 flex-shrink-0 mt-0.5" />
                              <p>
                                <strong className="text-cyan-300 font-bold font-mono text-[11px] uppercase tracking-wide mr-1.5">
                                  Why recommended:
                                </strong>
                                {p.relevance_reason || p.reason}
                              </p>
                            </div>
                          )}

                          {/* Abstract Snippet */}
                          {p.abstract && (
                            <p className="text-xs text-slate-300 line-clamp-2 leading-relaxed bg-[#0A1020]/70 p-2.5 rounded-xl border border-white/[0.08]">
                              {p.abstract}
                            </p>
                          )}
                        </div>

                        {/* Card Action footer */}
                        <div className="pt-2.5 border-t border-white/[0.08] flex items-center justify-between gap-2 mt-1">
                          {p.url ? (
                            <a
                              href={p.url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-xs text-slate-400 hover:text-cyan-300 font-mono flex items-center space-x-1.5 transition whitespace-nowrap"
                            >
                              <span>OpenAlex</span>
                              <ExternalLink className="w-3 h-3" />
                            </a>
                          ) : (
                            <span />
                          )}

                          <button
                            onClick={() => handleImportSingle(p)}
                            disabled={inCorpus || isImportingThis}
                            className={`px-3.5 py-1.5 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition ${
                              inCorpus
                                ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 shadow-sm'
                                : 'bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-blue-500 text-white shadow-sm shadow-cyan-500/25'
                            } disabled:opacity-75 whitespace-nowrap cursor-pointer`}
                          >
                            {isImportingThis ? (
                              <>
                                <Loader2 className="w-3.5 h-3.5 animate-spin text-white shrink-0" />
                                <span>Importing...</span>
                              </>
                            ) : inCorpus ? (
                              <>
                                <Check className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                                <span>In Workspace</span>
                              </>
                            ) : (
                              <>
                                <Plus className="w-3.5 h-3.5 text-white shrink-0" />
                                <span>Add to Workspace</span>
                              </>
                            )}
                          </button>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          ) : suggestions.length > 0 && suggestionsDismissed ? (
            <div className="flex items-center justify-between px-4 py-2.5 rounded-xl bg-[#0D1527] border border-white/[0.12] text-xs">
              <span className="text-slate-300 font-medium">
                {suggestions.length} Scholarly paper suggestions hidden.
              </span>
              <button
                onClick={() => setSuggestionsDismissed(false)}
                className="text-cyan-400 hover:underline font-mono text-[11px] font-semibold"
              >
                Show Suggestions Banner
              </button>
            </div>
          ) : null}

          {/* Active Panel Viewport Container */}
          <div className="flex-1 flex flex-col rounded-2xl overflow-hidden bg-[#0D1528]/95 border border-indigo-500/25 shadow-2xl relative min-h-[500px] backdrop-blur-xl">
            {activeTab === 'summary' && (
              <PaperSummaryPanel
                workspaceId={workspace.id}
                paper={selectedPaper}
                onSummaryUpdated={(updatedPaper) => {
                  const normalizedSummary =
                    updatedPaper?.structured_summary ||
                    (updatedPaper?.executive_summary ? updatedPaper : null);
                  const fullPaper = {
                    ...selectedPaper,
                    ...updatedPaper,
                    id: updatedPaper?.paper_id || updatedPaper?.id || selectedPaper?.id,
                    structured_summary: normalizedSummary,
                  };
                  setSelectedPaper(fullPaper);
                  setPapers((prev) =>
                    prev.map((p) =>
                      p.id === fullPaper.id
                        ? { ...p, ...fullPaper, structured_summary: normalizedSummary }
                        : p
                    )
                  );
                  fetchWorkspacePapers();
                }}
              />
            )}

            {activeTab === 'rag' && (
              <RagChatPanel workspaceId={workspace.id} papers={papers} />
            )}

            {activeTab === 'compare' && (
              <ComparePapersPanel workspaceId={workspace.id} papers={papers} />
            )}

            {activeTab === 'discovery' && (
              <ScholarlyDiscoveryPanel
                workspaceId={workspace.id}
                onPapersUpdated={fetchWorkspacePapers}
              />
            )}

            {activeTab === 'gaps' && (
              <ResearchGapsPanel
                workspaceId={workspace.id}
                papers={papers}
                workspaceName={workspace?.name}
              />
            )}

            {activeTab === 'eval' && (
              <EvaluationDashboardPanel workspaceId={workspace.id} papers={papers} />
            )}
          </div>

        </div>

      </div>

      {/* Modern Ingest PDF Modal */}
      {isUploadOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/80 backdrop-blur-md animate-in fade-in">
          <div className="w-full max-w-lg p-6 sm:p-8 rounded-3xl bg-[#0D1527] border border-white/[0.16] shadow-2xl relative glow-border">
            
            <div className="flex items-center justify-between mb-5 pb-4 border-b border-white/[0.12]">
              <div className="flex items-center space-x-3">
                <div className="w-10 h-10 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 shadow-sm shadow-cyan-500/10">
                  <Upload className="w-5 h-5" />
                </div>
                <div>
                  <h3 className="text-lg font-bold text-white">Ingest Scientific Paper</h3>
                  <p className="text-xs text-slate-300">Hybrid PyMuPDF + Tesseract OCR vector parsing.</p>
                </div>
              </div>
              <button
                onClick={() => setIsUploadOpen(false)}
                className="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-white/[0.08] transition"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            {uploadError && (
              <div className="mb-4 p-3 bg-rose-500/15 border border-rose-500/30 rounded-xl flex items-center space-x-2 text-xs text-rose-300">
                <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0" />
                <span>{uploadError}</span>
              </div>
            )}

            <form onSubmit={handleUploadSubmit} className="space-y-4">
              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  PDF Document <span className="text-cyan-400">*</span>
                </label>
                <div className="border border-dashed border-white/[0.16] hover:border-cyan-400/50 rounded-2xl p-4 text-center cursor-pointer transition bg-[#080D1A]">
                  <input
                    type="file"
                    accept=".pdf"
                    required
                    onChange={(e) => {
                      const file = e.target.files[0];
                      setUploadFile(file);
                      if (file && !uploadTitle) {
                        setUploadTitle(file.name.replace(/\.pdf$/i, ''));
                      }
                    }}
                    className="w-full text-xs text-slate-300 file:mr-3 file:py-1.5 file:px-3 file:rounded-xl file:border-0 file:text-xs file:font-bold file:bg-cyan-500/20 file:text-cyan-300 hover:file:bg-cyan-500/30 cursor-pointer"
                  />
                  <p className="text-[11px] text-slate-400 mt-2 font-mono">Accepts PDF files up to 50MB</p>
                </div>
              </div>

              <div>
                <label className="block text-xs font-semibold text-slate-300 mb-1">
                  Paper Title
                </label>
                <input
                  type="text"
                  value={uploadTitle}
                  onChange={(e) => setUploadTitle(e.target.value)}
                  placeholder="Auto-detected or enter custom title"
                  className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-xs placeholder-slate-400 focus:outline-none focus:border-cyan-400 transition"
                />
              </div>

              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Authors
                  </label>
                  <input
                    type="text"
                    value={uploadAuthors}
                    onChange={(e) => setUploadAuthors(e.target.value)}
                    placeholder="e.g. Curie, Einstein"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-xs placeholder-slate-400 focus:outline-none focus:border-cyan-400 transition"
                  />
                </div>
                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Publication Year
                  </label>
                  <input
                    type="number"
                    value={uploadYear}
                    onChange={(e) => setUploadYear(e.target.value)}
                    placeholder="e.g. 2024"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-xs placeholder-slate-400 focus:outline-none focus:border-cyan-400 transition font-mono"
                  />
                </div>
              </div>

              <div className="flex items-center justify-end space-x-3 pt-4 border-t border-white/[0.12]">
                <button
                  type="button"
                  onClick={() => setIsUploadOpen(false)}
                  className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-300 hover:text-white hover:bg-white/[0.08] transition"
                >
                  Cancel
                </button>
                <button
                  type="submit"
                  disabled={uploading || !uploadFile}
                  className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-blue-500 text-white font-bold text-xs shadow-lg shadow-cyan-500/25 transition-all flex items-center space-x-2 disabled:opacity-50 cursor-pointer"
                >
                  {uploading ? (
                    <>
                      <Loader2 className="w-3.5 h-3.5 animate-spin" />
                      <span>Extracting & Indexing...</span>
                    </>
                  ) : (
                    <>
                      <Upload className="w-3.5 h-3.5" />
                      <span>Parse & Embed Vector Chunks</span>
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
