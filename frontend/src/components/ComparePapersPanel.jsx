import React, { useState } from 'react';
import { comparePapers } from '../api/client';
import {
  GitCompare,
  Loader2,
  Sparkles,
  FileText,
  AlertTriangle,
  Flame,
  CheckCircle2,
  Layers,
  ArrowRight,
  Info,
} from 'lucide-react';

export default function ComparePapersPanel({ workspaceId, papers }) {
  const [selectedIds, setSelectedIds] = useState(() => {
    // Default select first 2 papers if available
    return new Set(papers.slice(0, 2).map((p) => p.id));
  });
  const [comparing, setComparing] = useState(false);
  const [error, setError] = useState(null);
  const [comparisonResult, setComparisonResult] = useState(null);

  const togglePaper = (id) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else {
        next.add(id);
      }
      return next;
    });
  };

  const selectAll = () => {
    setSelectedIds(new Set(papers.map((p) => p.id)));
  };

  const clearAll = () => {
    setSelectedIds(new Set());
  };

  const handleRunComparison = async () => {
    if (selectedIds.size < 2) return;
    setComparing(true);
    setError(null);
    try {
      const res = await comparePapers(workspaceId, Array.from(selectedIds));
      setComparisonResult(res);
    } catch (err) {
      const is429 = err.response?.status === 429 || (err.message && err.message.includes('429'));
      setError(
        is429
          ? 'Rate limit reached on comparative synthesis. Please wait a few seconds and try again.'
          : (err.response?.data?.detail || err.message || 'Failed to generate comparative synthesis.')
      );
    } finally {
      setComparing(false);
    }
  };

  if (papers.length < 2) {
    return (
      <div className="flex-1 p-12 flex flex-col items-center justify-center text-center text-slate-400">
        <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center text-slate-500 mb-4">
          <GitCompare className="w-8 h-8" />
        </div>
        <h3 className="text-base font-bold text-white mb-1">Comparative Studio Needs 2+ Papers</h3>
        <p className="text-xs text-slate-400 max-w-sm mb-4 leading-relaxed">
          Upload at least 2 research papers or import them via Scholarly Discovery to compare methodologies, benchmarks, and conflicting findings.
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-6">
      {/* Top Controls Card */}
      <div className="p-6 rounded-2xl bg-[#0D1528]/95 border border-white/[0.12] shadow-xl backdrop-blur-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="text-xl font-bold text-white flex items-center space-x-2">
              <GitCompare className="w-5 h-5 text-indigo-400" />
              <span>Multi-Paper Comparative Analysis Studio</span>
            </h2>
            <p className="text-xs text-slate-300 mt-1">
              Select 2 or more papers to generate side-by-side matrices, common themes, and conflicting findings.
            </p>
          </div>

          <div className="flex items-center space-x-2.5">
            <button
              onClick={selectAll}
              className="text-xs px-3 py-1.5 rounded-xl bg-[#0F172A] hover:bg-[#16223F] border border-white/[0.12] text-slate-200 hover:text-white transition font-mono font-semibold"
            >
              Select All
            </button>
            <button
              onClick={clearAll}
              className="text-xs px-3 py-1.5 rounded-xl bg-[#0F172A] hover:bg-[#16223F] border border-white/[0.12] text-slate-200 hover:text-white transition font-mono font-semibold"
            >
              Clear
            </button>
            <button
              onClick={handleRunComparison}
              disabled={comparing || selectedIds.size < 2}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-indigo-600 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-indigo-600/25 disabled:opacity-50 cursor-pointer"
            >
              {comparing ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Synthesizing ({selectedIds.size} Papers)...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4 text-amber-300" />
                  <span>Run Comparative Synthesis ({selectedIds.size})</span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Paper Selection Pills */}
        <div className="flex flex-wrap gap-2 pt-3.5 border-t border-white/[0.12]">
          {papers.map((p) => {
            const isChecked = selectedIds.has(p.id);
            return (
              <button
                key={p.id}
                onClick={() => togglePaper(p.id)}
                className={`text-xs px-3 py-2 rounded-xl border transition flex items-center space-x-2 ${
                  isChecked
                    ? 'bg-indigo-500/20 text-indigo-200 border-indigo-400/50 font-bold shadow-sm shadow-indigo-500/15'
                    : 'bg-[#0F172A] text-slate-300 border-white/[0.10] hover:border-indigo-400/40 hover:bg-[#16223F]'
                }`}
              >
                <div
                  className={`w-3.5 h-3.5 rounded flex items-center justify-center border text-[10px] ${
                    isChecked
                      ? 'bg-indigo-400 border-indigo-400 text-slate-950 font-extrabold'
                      : 'border-slate-500 bg-transparent'
                  }`}
                >
                  {isChecked && '✓'}
                </div>
                <span className="line-clamp-1 max-w-[200px]">{p.title}</span>
              </button>
            );
          })}
        </div>

        {error && (
          <p className="mt-4 p-3 bg-rose-500/15 border border-rose-500/30 text-rose-300 text-xs rounded-xl font-medium">
            {error}
          </p>
        )}
      </div>

      {/* Comparison Results */}
      {comparisonResult ? (
        <div className="space-y-6">
          {/* Executive Synthesis */}
          <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-xl">
            <h3 className="text-xs font-bold uppercase tracking-wider text-indigo-400 mb-2.5 flex items-center space-x-2 font-mono">
              <Sparkles className="w-4 h-4 text-amber-300" />
              <span>Executive Synthesis Summary</span>
            </h3>
            <p className="text-xs sm:text-sm text-slate-200 leading-relaxed font-normal">
              {comparisonResult.synthesis_summary}
            </p>
          </div>

          {/* Side-by-Side Comparison Matrix */}
          <div className="rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-xl overflow-hidden">
            <div className="p-4 bg-[#0D1528] border-b border-white/[0.12] flex items-center justify-between">
              <h3 className="text-xs font-bold uppercase tracking-wider text-white flex items-center space-x-2 font-mono">
                <Layers className="w-4 h-4 text-indigo-400" />
                <span>Side-by-Side Comparative Matrix</span>
              </h3>
              <span className="text-xs text-indigo-300 font-mono font-semibold">
                {comparisonResult.papers_compared?.length || 0} Papers Compared
              </span>
            </div>

            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs text-slate-300">
                <thead className="bg-[#070B16] text-slate-200 uppercase tracking-wider font-bold border-b border-white/[0.12] font-mono">
                  <tr>
                    <th className="p-4 w-48">Paper & Year</th>
                    <th className="p-4 w-56">Core Objective</th>
                    <th className="p-4 w-56">Methodology</th>
                    <th className="p-4 w-44">Datasets</th>
                    <th className="p-4 w-60">Key Results</th>
                    <th className="p-4 w-56">Limitations</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-white/[0.08]">
                  {comparisonResult.papers_compared?.map((paper, i) => (
                    <tr key={i} className="hover:bg-white/[0.04] transition">
                      <td className="p-4 align-top font-bold text-white">
                        <div className="leading-snug">{paper.title}</div>
                        <div className="text-[11px] text-indigo-400 mt-1 font-mono font-semibold">
                          {paper.year ? `Year: ${paper.year}` : 'N/A'}
                        </div>
                      </td>
                      <td className="p-4 align-top leading-relaxed text-slate-300">
                        {paper.objective || '—'}
                      </td>
                      <td className="p-4 align-top leading-relaxed text-slate-300">
                        {paper.methodology || '—'}
                      </td>
                      <td className="p-4 align-top">
                        {Array.isArray(paper.datasets) && paper.datasets.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {paper.datasets.map((ds, idx) => (
                              <span
                                key={idx}
                                className="px-2 py-0.5 rounded-md bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 text-[10px] font-mono font-semibold"
                              >
                                {ds}
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="text-slate-400 italic">None reported</span>
                        )}
                      </td>
                      <td className="p-4 align-top">
                        {Array.isArray(paper.key_results) && paper.key_results.length > 0 ? (
                          <ul className="space-y-1">
                            {paper.key_results.map((kr, idx) => (
                              <li key={idx} className="flex items-start space-x-1.5 text-slate-200">
                                <span className="text-emerald-400 font-bold">✓</span>
                                <span className="leading-relaxed">{kr}</span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <span className="text-slate-400 italic">None reported</span>
                        )}
                      </td>
                      <td className="p-4 align-top">
                        {Array.isArray(paper.limitations) && paper.limitations.length > 0 ? (
                          <ul className="space-y-1">
                            {paper.limitations.map((lim, idx) => (
                              <li key={idx} className="flex items-start space-x-1.5 text-amber-300">
                                <span className="text-amber-400 font-bold">⚠</span>
                                <span className="leading-relaxed">{lim}</span>
                              </li>
                            ))}
                          </ul>
                        ) : (
                          <span className="text-slate-400 italic">None listed</span>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* Insight Cards (Themes, Differences, Conflicts) */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {/* Common Themes */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-emerald-500/30 shadow-lg">
              <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-400 mb-3 flex items-center space-x-2 font-mono">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Common Themes</span>
              </h4>
              {comparisonResult.common_themes?.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-200">
                  {comparisonResult.common_themes.map((theme, i) => (
                    <li key={i} className="flex items-start space-x-2">
                      <span className="text-emerald-400 font-bold">•</span>
                      <span className="leading-relaxed">{theme}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400 italic">No shared themes identified.</p>
              )}
            </div>

            {/* Methodological Differences */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-indigo-500/30 shadow-lg">
              <h4 className="text-xs font-bold uppercase tracking-wider text-indigo-400 mb-3 flex items-center space-x-2 font-mono">
                <GitCompare className="w-4 h-4 text-indigo-400" />
                <span>Methodological Differences</span>
              </h4>
              {comparisonResult.methodological_differences?.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-200">
                  {comparisonResult.methodological_differences.map((diff, i) => (
                    <li key={i} className="flex items-start space-x-2">
                      <span className="text-indigo-400 font-bold">⇄</span>
                      <span className="leading-relaxed">{diff}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400 italic">Methods are broadly congruent.</p>
              )}
            </div>

            {/* Conflicting Findings */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-amber-500/30 shadow-lg">
              <h4 className="text-xs font-bold uppercase tracking-wider text-amber-400 mb-3 flex items-center space-x-2 font-mono">
                <Flame className="w-4 h-4 text-amber-400" />
                <span>Conflicting Findings</span>
              </h4>
              {comparisonResult.conflicting_findings?.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-200">
                  {comparisonResult.conflicting_findings.map((conflict, i) => (
                    <li key={i} className="flex items-start space-x-2">
                      <span className="text-amber-400 font-bold">⚡</span>
                      <span className="leading-relaxed">{conflict}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400 italic">No direct contradictions noted.</p>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="p-12 rounded-2xl bg-[#0D1528]/95 border border-dashed border-white/[0.14] text-center shadow-md">
          <div className="w-12 h-12 rounded-2xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 mx-auto mb-3 shadow-sm shadow-indigo-500/10">
            <GitCompare className="w-6 h-6" />
          </div>
          <h4 className="text-sm font-bold text-white mb-1">Ready for Comparative Synthesis</h4>
          <p className="text-xs text-slate-300 max-w-sm mx-auto mb-4 leading-relaxed">
            Select at least 2 papers from above and click "Run Comparative Synthesis" to generate side-by-side matrices and synthesis insights.
          </p>
        </div>
      )}
    </div>
  );
}
