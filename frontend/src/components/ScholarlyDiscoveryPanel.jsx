import React, { useState, useEffect } from 'react';
import { discoverPapers, importDiscoveredPaper } from '../api/client';
import {
  Globe,
  Search,
  Download,
  Loader2,
  ExternalLink,
  BookOpen,
  Award,
  Check,
  ChevronDown,
  ChevronUp,
  User,
  Calendar,
  Sparkles,
  RefreshCw,
  Zap,
} from 'lucide-react';

export default function ScholarlyDiscoveryPanel({ workspaceId, onPapersUpdated }) {
  const [query, setQuery] = useState('');
  const [limit, setLimit] = useState(8);
  const [searching, setSearching] = useState(false);
  const [queryUsed, setQueryUsed] = useState(null);
  const [results, setResults] = useState([]);
  const [error, setError] = useState(null);

  const [importingId, setImportingId] = useState(null);
  const [batchImporting, setBatchImporting] = useState(false);
  const [importedIds, setImportedIds] = useState(new Set());
  const [expandedAbstracts, setExpandedAbstracts] = useState({});
  const [importanceFilter, setImportanceFilter] = useState('all'); // 'all' | 'core'

  // Reset discovery state immediately when switching workspaces to prevent stale results
  useEffect(() => {
    setResults([]);
    setQueryUsed(null);
    setQuery('');
    setError(null);
    setImportedIds(new Set());
    setExpandedAbstracts({});
    setImportanceFilter('all');
  }, [workspaceId]);

  const toggleAbstract = (id) => {
    setExpandedAbstracts((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleSearch = async (e) => {
    if (e) e.preventDefault();
    setSearching(true);
    setError(null);
    setResults([]); // Clear stale results immediately so user never sees cached/stale papers
    setQueryUsed(null);
    setImportanceFilter('all');
    try {
      const res = await discoverPapers(workspaceId, query.trim() || null, limit);
      setQueryUsed(res.query_used);
      setResults(res.results || []);
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to query literature discovery API.');
      setResults([]);
    } finally {
      setSearching(false);
    }
  };

  const handleImport = async (paper) => {
    setImportingId(paper.external_id);
    try {
      await importDiscoveredPaper(workspaceId, {
        external_id: paper.external_id,
        title: paper.title,
        authors: paper.authors,
        year: paper.year,
        venue: paper.venue,
        cited_by_count: paper.cited_by_count,
        abstract: paper.abstract,
        url: paper.url,
        fit_category: paper.fit_category,
        relevance_reason: paper.relevance_reason || paper.reason,
      });
      setImportedIds((prev) => new Set(prev).add(paper.external_id));
      if (onPapersUpdated) {
        onPapersUpdated();
      }
    } catch (err) {
      alert(`Import failed: ${err.response?.data?.detail || err.message}`);
    } finally {
      setImportingId(null);
    }
  };

  const handleImportTopThree = async () => {
    if (!results || results.length === 0 || batchImporting) return;
    const toImport = results.filter((p) => !importedIds.has(p.external_id)).slice(0, 3);
    if (toImport.length === 0) return;

    setBatchImporting(true);
    try {
      for (const p of toImport) {
        setImportingId(p.external_id);
        await importDiscoveredPaper(workspaceId, {
          external_id: p.external_id,
          title: p.title,
          authors: p.authors,
          year: p.year,
          venue: p.venue,
          cited_by_count: p.cited_by_count,
          abstract: p.abstract,
          url: p.url,
          fit_category: p.fit_category,
          relevance_reason: p.relevance_reason || p.reason,
        });
        setImportedIds((prev) => new Set(prev).add(p.external_id));
      }
      if (onPapersUpdated) {
        onPapersUpdated();
      }
    } catch (err) {
      console.error('Batch import failed:', err);
    } finally {
      setBatchImporting(false);
      setImportingId(null);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-6">
      {/* Search Header Card */}
      <div className="p-6 rounded-2xl bg-[#0D1528]/95 border border-white/[0.12] shadow-xl backdrop-blur-xl">
        <div className="flex items-center space-x-2.5 mb-2">
          <Globe className="w-5 h-5 text-indigo-400" />
          <h2 className="text-xl font-bold text-white">Scholarly Paper Discovery (OpenAlex)</h2>
        </div>
        <p className="text-xs text-slate-300 mb-5 leading-relaxed">
          Search over 250M+ scholarly works from OpenAlex. Leave search query blank to automatically discover related literature grounded in your workspace domain and existing papers.
        </p>

        <form onSubmit={handleSearch} className="space-y-4">
          <div className="flex flex-col md:flex-row gap-3">
            <div className="relative flex-1">
              <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-3.5" />
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                placeholder="Leave blank to auto-discover from workspace domain & papers, or enter keywords..."
                className="w-full bg-[#070B16] border border-white/[0.12] rounded-xl pl-10 pr-4 py-2.5 text-xs text-white placeholder-slate-400 outline-none focus:border-indigo-400 transition"
              />
            </div>

            <div className="flex items-center space-x-2">
              <select
                value={limit}
                onChange={(e) => setLimit(Number(e.target.value))}
                className="bg-[#070B16] border border-white/[0.12] rounded-xl px-3 py-2.5 text-xs text-white outline-none focus:border-indigo-400 font-mono font-semibold"
              >
                <option value={5}>Top 5</option>
                <option value={8}>Top 8</option>
                <option value={12}>Top 12</option>
              </select>

              <button
                type="submit"
                disabled={searching}
                className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-indigo-600 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-indigo-600/25 whitespace-nowrap disabled:opacity-50 cursor-pointer"
              >
                {searching ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin" />
                    <span>Searching Literature...</span>
                  </>
                ) : (
                  <>
                    <Globe className="w-4 h-4" />
                    <span>Discover Literature</span>
                  </>
                )}
              </button>

              <button
                type="button"
                onClick={(e) => handleSearch(e)}
                disabled={searching}
                className="p-2.5 rounded-xl bg-[#0F172A] hover:bg-[#16223F] text-slate-200 hover:text-white border border-white/[0.12] transition disabled:opacity-50"
                title="Clear cached list & fetch fresh literature"
              >
                <RefreshCw className={`w-4 h-4 ${searching ? 'animate-spin text-indigo-400' : ''}`} />
              </button>
            </div>
          </div>
        </form>

        {queryUsed && (
          <div className="mt-4 pt-3 border-t border-white/[0.12] flex items-center space-x-2 text-xs">
            <span className="text-slate-300">Search Query Executed:</span>
            <span className="px-2.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 font-mono text-[11px] font-semibold">
              "{queryUsed}"
            </span>
          </div>
        )}

        {error && (
          <p className="mt-4 p-3 bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs rounded-xl font-medium">
            {error}
          </p>
        )}
      </div>

      {/* Discovered Results Grid */}
      {results.length > 0 ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400 px-1 font-mono">
            <div className="flex flex-wrap items-center gap-2.5">
              <span className="text-slate-200 font-semibold">Found {results.length} Ranked Recommendations</span>
              <span className="text-slate-600">•</span>
              <span className="text-amber-300 font-bold flex items-center space-x-1.5 whitespace-nowrap">
                <Sparkles className="w-3.5 h-3.5 text-amber-400 shrink-0" />
                <span>Top 3 Highlighted</span>
              </span>

              {/* Filter Toggle: All vs Core References */}
              <div className="flex items-center space-x-1 p-1 rounded-xl bg-[#070B16] border border-white/[0.12] shrink-0">
                <button
                  type="button"
                  onClick={() => setImportanceFilter('all')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap transition ${
                    importanceFilter === 'all'
                      ? 'bg-indigo-500/25 text-indigo-300 border border-indigo-400/50 shadow-sm'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  All ({results.length})
                </button>
                <button
                  type="button"
                  onClick={() => setImportanceFilter('core')}
                  className={`px-3 py-1.5 rounded-lg text-xs font-bold whitespace-nowrap transition flex items-center space-x-1.5 ${
                    importanceFilter === 'core'
                      ? 'bg-emerald-500/25 text-emerald-300 border border-emerald-400/50 shadow-sm'
                      : 'text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Award className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                  <span>Core ({results.filter((p) => p.importance_tier === 'high' || p.importance_label === 'Core Reference' || (p.llm_score != null ? p.llm_score >= 8 : (p.relevance_score || 0) >= 0.8)).length})</span>
                </button>
              </div>
            </div>

            <button
              onClick={handleImportTopThree}
              disabled={batchImporting || results.slice(0, 3).every((p) => importedIds.has(p.external_id))}
              title="Import the Top 3 recommended papers directly into workspace corpus"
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
          </div>

          <div className="grid grid-cols-1 gap-4">
            {(importanceFilter === 'core'
              ? results.filter((p) => p.importance_tier === 'high' || p.importance_label === 'Core Reference' || (p.llm_score != null ? p.llm_score >= 8 : (p.relevance_score || 0) >= 0.8))
              : results
            ).map((paper, idx) => {
              const isImported = importedIds.has(paper.external_id);
              const isImporting = importingId === paper.external_id;
              const isExpanded = expandedAbstracts[paper.external_id];
              const isTopThree = idx < 3;

              return (
                <div
                  key={idx}
                  className={`p-5 rounded-2xl transition ${
                    isTopThree
                      ? 'bg-[#0F172A] border-2 border-amber-500/40 shadow-lg shadow-amber-500/10 hover:border-amber-400 hover:bg-[#16223F]'
                      : 'bg-[#0F172A] border border-white/[0.12] hover:border-indigo-400/40 hover:bg-[#16223F] shadow-md'
                  }`}
                >
                  <div className="flex flex-col md:flex-row md:items-start justify-between gap-4 mb-2">
                    <div className="flex-1 space-y-2.5">
                      {/* Row 1: Primary Rank, Importance, and Match Score Badges */}
                      <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                        {/* Rank Badge */}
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
                        {paper.importance_label ? (
                          <span
                            className={`px-2.5 py-1 rounded-lg text-xs font-mono font-bold flex items-center space-x-1.5 border whitespace-nowrap ${
                              paper.importance_tier === 'high' || paper.importance_label === 'Core Reference'
                                ? 'bg-emerald-500/20 text-emerald-300 border-emerald-500/45 shadow-sm'
                                : paper.importance_tier === 'medium' || paper.importance_label === 'Supporting Match'
                                ? 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40 shadow-sm'
                                : 'bg-slate-700/40 text-slate-300 border-slate-600/40'
                            }`}
                          >
                            {paper.importance_tier === 'high' || paper.importance_label === 'Core Reference' ? (
                              <Award className="w-3 h-3 text-emerald-400 shrink-0" />
                            ) : (
                              <Sparkles className="w-3 h-3 text-indigo-400 shrink-0" />
                            )}
                            <span>
                              {paper.importance_label}
                              {paper.llm_score != null ? ` · ${paper.llm_score}/10` : paper.relevance_score != null ? ` · ${Math.round(paper.relevance_score * 10)}/10` : ''}
                            </span>
                          </span>
                        ) : (
                          paper.llm_score != null && (
                            <span className="px-2.5 py-1 rounded-lg bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 text-xs font-mono font-bold whitespace-nowrap">
                              Score: {paper.llm_score}/10
                            </span>
                          )
                        )}

                        {/* Relevance Match Score */}
                        {paper.relevance_score != null ? (
                          <span className={`px-2.5 py-1 rounded-lg font-bold flex items-center space-x-1.5 border whitespace-nowrap ${
                            paper.relevance_score >= 0.8
                              ? 'bg-indigo-500/20 text-indigo-300 border-indigo-500/40 shadow-sm'
                              : paper.relevance_score >= 0.6
                              ? 'bg-blue-500/20 text-blue-300 border-blue-500/40'
                              : 'bg-slate-700/40 text-slate-300 border-slate-600/40'
                          }`}>
                            <Sparkles className="w-3 h-3 text-indigo-400 shrink-0" />
                            <span>{Math.round(paper.relevance_score * 100)}% Match</span>
                          </span>
                        ) : (
                          <span className="px-2.5 py-1 rounded-lg bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 text-xs font-semibold whitespace-nowrap">
                            Recommended
                          </span>
                        )}

                        {/* Fit Category Badge */}
                        {paper.fit_category && (
                          <span className="px-2.5 py-1 rounded-lg bg-cyan-500/20 text-cyan-200 border border-cyan-500/40 font-bold flex items-center space-x-1.5 shadow-sm whitespace-nowrap">
                            <BookOpen className="w-3 h-3 text-cyan-300 shrink-0" />
                            <span>{paper.fit_category}</span>
                          </span>
                        )}
                      </div>

                      {/* Row 2: Fit Indicators, Venue, Year & Citations */}
                      <div className="flex flex-wrap items-center gap-2 text-xs font-mono">
                        {/* Fit Helper Badges */}
                        {paper.relevance_score >= 0.8 && (
                          <span className="px-2.5 py-0.5 rounded-md bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 font-semibold whitespace-nowrap">
                            Strong Fit
                          </span>
                        )}
                        {paper.year && Number(paper.year) >= 2024 && (
                          <span className="px-2.5 py-0.5 rounded-md bg-indigo-500/20 text-indigo-300 border border-indigo-500/35 font-semibold whitespace-nowrap">
                            Recent Work
                          </span>
                        )}
                        {(paper.cited_by_count || 0) >= 30 && (
                          <span className="px-2.5 py-0.5 rounded-md bg-amber-500/20 text-amber-300 border border-amber-500/35 font-semibold whitespace-nowrap">
                            High Citations
                          </span>
                        )}

                        {paper.venue && (
                          <span className="px-2.5 py-0.5 rounded-md bg-white/[0.06] text-slate-200 border border-white/[0.10] line-clamp-1 max-w-[180px]" title={paper.venue}>
                            {paper.venue}
                          </span>
                        )}
                        {paper.year && (
                          <span className="text-slate-300 flex items-center space-x-1 whitespace-nowrap">
                            <Calendar className="w-3 h-3 text-indigo-400 shrink-0" />
                            <span>{paper.year}</span>
                          </span>
                        )}
                        <span className="px-2.5 py-0.5 rounded-md bg-emerald-500/20 text-emerald-300 border border-emerald-500/35 font-semibold flex items-center space-x-1.5 whitespace-nowrap">
                          <Award className="w-3 h-3 text-emerald-400 shrink-0" />
                          <span>{paper.cited_by_count} Citations</span>
                        </span>
                      </div>

                      <h3 className="text-base font-bold text-white hover:text-indigo-200 transition leading-snug pt-0.5">
                        {paper.title}
                      </h3>

                      <div className="flex items-center space-x-1.5 text-xs text-slate-300">
                        <User className="w-3.5 h-3.5 text-indigo-400 shrink-0" />
                        <span className="line-clamp-1">
                          {paper.authors?.length > 0 ? paper.authors.join(', ') : 'Unknown Authors'}
                        </span>
                      </div>

                      {/* Why Recommended Line */}
                      {(paper.relevance_reason || paper.reason) && (
                        <div className="flex items-start space-x-2 px-3 py-2 rounded-xl bg-[#070B16] border border-indigo-500/30 text-xs text-indigo-200 leading-relaxed mt-2 shadow-inner">
                          <Sparkles className="w-3.5 h-3.5 text-indigo-400 flex-shrink-0 mt-0.5" />
                          <p>
                            <strong className="text-indigo-300 font-bold font-mono text-[11px] uppercase tracking-wide mr-1.5">
                              Why recommended:
                            </strong>
                            {paper.relevance_reason || paper.reason}
                          </p>
                        </div>
                      )}
                    </div>

                    {/* Action buttons */}
                    <div className="flex items-center space-x-2 flex-shrink-0">
                      {paper.url && (
                        <a
                          href={paper.url}
                          target="_blank"
                          rel="noreferrer"
                          className="p-2.5 rounded-xl bg-[#070B16] hover:bg-[#16223F] text-slate-300 hover:text-indigo-300 border border-white/[0.12] transition"
                          title="Open OpenAlex work URL"
                        >
                          <ExternalLink className="w-4 h-4" />
                        </a>
                      )}

                      <button
                        onClick={() => handleImport(paper)}
                        disabled={isImported || isImporting}
                        className={`px-3.5 py-2 rounded-xl text-xs font-bold flex items-center space-x-1.5 transition ${
                          isImported
                            ? 'bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 shadow-sm'
                            : 'bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-blue-500 text-white shadow-sm shadow-indigo-600/25'
                        } disabled:opacity-50 whitespace-nowrap cursor-pointer`}
                      >
                        {isImporting ? (
                          <>
                            <Loader2 className="w-3.5 h-3.5 animate-spin text-white shrink-0" />
                            <span>Importing...</span>
                          </>
                        ) : isImported ? (
                          <>
                            <Check className="w-3.5 h-3.5 text-emerald-400 shrink-0" />
                            <span>Imported</span>
                          </>
                        ) : (
                          <>
                            <Download className="w-3.5 h-3.5 text-white shrink-0" />
                            <span>Add to Workspace</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>

                  {/* Abstract Section */}
                  {paper.abstract ? (
                    <div className="mt-3 text-xs text-slate-200 leading-relaxed bg-[#070B16]/80 p-3 rounded-xl border border-white/[0.08]">
                      <p className={isExpanded ? '' : 'line-clamp-2'}>{paper.abstract}</p>
                      {paper.abstract.length > 150 && (
                        <button
                          onClick={() => toggleAbstract(paper.external_id)}
                          className="mt-1 text-indigo-300 hover:underline flex items-center space-x-1 font-mono text-[11px] font-semibold"
                        >
                          <span>{isExpanded ? 'Collapse Abstract' : 'Expand Abstract'}</span>
                          {isExpanded ? (
                            <ChevronUp className="w-3 h-3" />
                          ) : (
                            <ChevronDown className="w-3 h-3" />
                          )}
                        </button>
                      )}
                    </div>
                  ) : (
                    <p className="mt-2 text-xs text-slate-400 italic">No abstract index available from OpenAlex.</p>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      ) : (
        <div className="p-12 rounded-2xl bg-[#0D1528]/95 border border-dashed border-white/[0.14] text-center shadow-md">
          <div className="w-12 h-12 rounded-2xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 mx-auto mb-3 shadow-sm shadow-indigo-500/10">
            <Globe className="w-6 h-6" />
          </div>
          <h4 className="text-sm font-bold text-white mb-1">Discover Global Scholarly Works</h4>
          <p className="text-xs text-slate-300 max-w-sm mx-auto mb-4 leading-relaxed">
            Click "Discover Literature" to query OpenAlex based on your workspace context, or type specific keywords to find relevant papers.
          </p>
        </div>
      )}
    </div>
  );
}
