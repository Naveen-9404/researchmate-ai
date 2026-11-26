import React, { useState } from 'react';
import { analyzeResearchGaps } from '../api/client';
import {
  Compass,
  Sparkles,
  Loader2,
  AlertTriangle,
  Flame,
  CheckCircle2,
  Lightbulb,
  FileQuestion,
  HelpCircle,
  ShieldCheck,
  ChevronDown,
  ChevronUp,
  Layers,
  ArrowRight,
  Download,
  Scale,
} from 'lucide-react';
import { exportResearchGapsToPdf } from '../utils/pdfExport';

function renderPaperBadges(papersList, badgeColorClass = "bg-indigo-500/15 text-indigo-300 border-indigo-500/30") {
  if (!Array.isArray(papersList) || papersList.length === 0) return null;
  return (
    <div className="flex flex-wrap gap-1.5 mt-1.5">
      {papersList.map((tag, idx) => (
        <span
          key={idx}
          className={`inline-flex items-center px-2 py-0.5 rounded-md font-mono text-[11px] border font-medium ${badgeColorClass}`}
        >
          {tag}
        </span>
      ))}
    </div>
  );
}

export default function ResearchGapsPanel({ workspaceId, papers, workspaceName }) {
  const [selectedIds, setSelectedIds] = useState(new Set());
  const [analyzing, setAnalyzing] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadSuccess, setDownloadSuccess] = useState(false);
  const [gapData, setGapData] = useState(null);
  const [error, setError] = useState(null);

  const handleDownloadPdf = () => {
    if (!gapData) return;
    try {
      setDownloading(true);
      setError(null);
      const filterLabel = selectedIds.size > 0
        ? `${selectedIds.size} of ${papers.length} Papers Selected`
        : `Entire Collection (${papers.length} Papers)`;
      exportResearchGapsToPdf(gapData, {
        workspaceId,
        workspaceName,
        filterLabel,
        analyzedPaperCount: gapData.analyzed_papers?.length || papers.length,
      });
      setDownloadSuccess(true);
      setTimeout(() => setDownloadSuccess(false), 3000);
    } catch (err) {
      console.error('PDF export error:', err);
      setError('Failed to generate PDF: ' + (err.message || 'Unknown error'));
    } finally {
      setDownloading(false);
    }
  };

  const [expandedSections, setExpandedSections] = useState({
    limitations: true,
    conflicts: true,
    underexplored: true,
    tradeoffs: true,
  });

  const toggleSection = (key) => {
    setExpandedSections((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const togglePaper = (id) => {
    setSelectedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  const handleRunAnalysis = async () => {
    setAnalyzing(true);
    setError(null);
    try {
      const paperIds = selectedIds.size > 0 ? Array.from(selectedIds) : null;
      const res = await analyzeResearchGaps(workspaceId, paperIds);
      setGapData(res);
    } catch (err) {
      const status = err.response?.status;
      const rawDetail = err.response?.data?.detail;
      const detailMsg = typeof rawDetail === 'object' && rawDetail !== null
        ? (rawDetail.suggestion || rawDetail.message)
        : rawDetail;
      if (
        status === 429 ||
        (typeof rawDetail === 'string' && (rawDetail.includes('429') || rawDetail.toLowerCase().includes('rate limit'))) ||
        (typeof rawDetail === 'object' && (rawDetail?.source === 'upstream_llm_quota' || rawDetail?.source === 'slowapi_client_rate_limit'))
      ) {
        setError(detailMsg || 'Rate limit reached (429). The AI service is momentarily busy synthesizing papers; please wait a few seconds and click Retry.');
      } else {
        setError(detailMsg || err.message || 'Failed to synthesize research gaps.');
      }
    } finally {
      setAnalyzing(false);
    }
  };

  if (papers.length === 0) {
    return (
      <div className="flex-1 p-12 flex flex-col items-center justify-center text-center text-slate-400">
        <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center text-slate-500 mb-4">
          <Compass className="w-8 h-8" />
        </div>
        <h3 className="text-base font-bold text-white mb-1">No Papers in Workspace</h3>
        <p className="text-xs text-slate-400 max-w-sm mb-4 leading-relaxed">
          Upload or import at least 1 research paper to identify recurring limitations and synthesize novel research gap blueprints.
        </p>
      </div>
    );
  }

  return (
    <div className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-6">
      {/* Control Card */}
      <div className="p-6 rounded-2xl bg-[#0D1528]/95 border border-violet-500/25 shadow-xl shadow-violet-950/20 backdrop-blur-xl">
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 mb-4">
          <div>
            <h2 className="text-xl font-bold text-white flex items-center space-x-2">
              <Compass className="w-5 h-5 text-violet-400" />
              <span>Research Gap & Future Scope Synthesis Engine</span>
            </h2>
            <p className="text-xs text-slate-300 mt-1">
              Synthesize recurring limitations, conflicting findings, and concrete grant-ready research recommendations.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 self-start md:self-auto flex-shrink-0">
            {Boolean(gapData && !analyzing) && (
              <button
                onClick={handleDownloadPdf}
                disabled={downloading}
                className="px-3.5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-emerald-700 hover:from-emerald-500 hover:to-teal-500 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-emerald-600/25 border border-emerald-400/30 cursor-pointer disabled:opacity-50"
                title="Download synthesized research gaps report as a PDF"
              >
                {downloading ? (
                  <>
                    <Loader2 className="w-4 h-4 animate-spin text-emerald-200" />
                    <span>Preparing PDF...</span>
                  </>
                ) : downloadSuccess ? (
                  <>
                    <CheckCircle2 className="w-4 h-4 text-emerald-200" />
                    <span>PDF Downloaded</span>
                  </>
                ) : (
                  <>
                    <Download className="w-4 h-4 text-emerald-200" />
                    <span>Download PDF</span>
                  </>
                )}
              </button>
            )}

            <button
              onClick={handleRunAnalysis}
              disabled={analyzing}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-violet-600 via-indigo-600 to-blue-600 hover:from-violet-500 hover:to-indigo-500 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-violet-600/30 disabled:opacity-50 flex-shrink-0 cursor-pointer"
            >
              {analyzing ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Synthesizing Corpus Gaps...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4 text-amber-300" />
                  <span>
                    {selectedIds.size > 0
                      ? `Synthesize Selected (${selectedIds.size})`
                      : 'Analyze Entire Collection'}
                  </span>
                </>
              )}
            </button>
          </div>
        </div>

        {/* Paper Filter Pills */}
        <div className="pt-3.5 border-t border-white/[0.12]">
          <span className="text-xs text-slate-300 block mb-2 font-mono">
            Optional Filter: Select specific papers or leave unselected to analyze all {papers.length} papers.
          </span>
          <div className="flex flex-wrap gap-2">
            {papers.map((p) => {
              const isChecked = selectedIds.has(p.id);
              return (
                <button
                  key={p.id}
                  onClick={() => togglePaper(p.id)}
                  className={`text-xs px-3 py-1.5 rounded-xl border transition flex items-center space-x-1.5 cursor-pointer ${
                    isChecked
                      ? 'bg-violet-600/25 text-violet-200 border-violet-400/50 font-bold shadow-sm shadow-violet-500/10'
                      : 'bg-[#0F172A] text-slate-300 border-white/[0.10] hover:border-violet-400/30 hover:bg-[#131F3A]'
                  }`}
                >
                  <span className={isChecked ? 'text-violet-400 font-extrabold' : 'text-slate-400'}>
                    {isChecked ? '✓' : '+'}
                  </span>
                  <span className="line-clamp-1 max-w-[200px]">{p.title}</span>
                </button>
              );
            })}
          </div>
        </div>

        {error && (
          <div className="mt-4 p-4 bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs rounded-xl flex items-start justify-between gap-3 shadow-lg">
            <div className="flex items-start space-x-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-400 mt-0.5 shrink-0" />
              <div>
                <span className="font-bold text-rose-300 block mb-0.5">Synthesis Notice</span>
                <p className="text-slate-200 leading-relaxed font-normal">{error}</p>
              </div>
            </div>
            <div className="flex items-center space-x-2 shrink-0">
              <button
                onClick={handleRunAnalysis}
                disabled={analyzing}
                className="px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-200 text-xs font-semibold border border-rose-500/40 transition cursor-pointer disabled:opacity-50"
              >
                Retry
              </button>
              <button
                onClick={() => setError(null)}
                className="text-slate-400 hover:text-slate-200 text-xs px-1.5 py-1 cursor-pointer"
              >
                ✕
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Synthesis Display */}
      {gapData ? (
        <div className="space-y-6">
          {/* Validation Disclaimer Banner */}
          {gapData.validation_disclaimer && (
            <div className="p-4 rounded-2xl bg-amber-500/15 border border-amber-500/30 flex items-start space-x-3 text-xs text-amber-200 shadow-sm shadow-amber-500/10">
              <ShieldCheck className="w-5 h-5 text-amber-400 flex-shrink-0 mt-0.5" />
              <div>
                <span className="font-bold uppercase tracking-wider block mb-0.5 text-amber-300 font-mono">
                  Academic Validation Notice
                </span>
                <p className="leading-relaxed opacity-95">{gapData.validation_disclaimer}</p>
              </div>
            </div>
          )}

          {/* Section: Future Scope & Opportunity Blueprints */}
          <div className="space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center space-x-2">
                <Sparkles className="w-5 h-5 text-amber-400" />
                <h3 className="text-base font-bold text-white flex flex-wrap items-center gap-2">
                  <span>Future Scope & Research Opportunity Blueprints ({gapData.future_scope_recommendations?.length || 0})</span>
                  {gapData.metrics?.fallback_mode && (
                    <span className="px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 text-[10px] font-mono font-medium">
                      Corpus Synthesis
                    </span>
                  )}
                  {gapData.metrics?.cached && (
                    <span className="px-2 py-0.5 rounded-full bg-emerald-500/15 text-emerald-300 border border-emerald-500/30 text-[10px] font-mono font-medium">
                      Cached
                    </span>
                  )}
                </h3>
              </div>

              <button
                onClick={handleDownloadPdf}
                disabled={downloading}
                className="text-xs text-emerald-300 hover:text-white flex items-center space-x-1.5 px-3 py-1.5 rounded-lg bg-emerald-500/15 hover:bg-emerald-500/25 border border-emerald-500/30 transition cursor-pointer disabled:opacity-50"
                title="Download PDF report"
              >
                <Download className="w-3.5 h-3.5 text-emerald-400" />
                <span>Export PDF</span>
              </button>
            </div>

            <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
              {gapData.future_scope_recommendations?.map((rec, i) => (
                <div
                  key={i}
                  className="p-6 rounded-2xl bg-[#0F172A] border border-amber-500/35 shadow-lg shadow-amber-950/20 flex flex-col justify-between space-y-4 hover:border-amber-400 hover:bg-[#131F3A] transition"
                >
                  <div className="space-y-2.5">
                    <div className="flex items-center space-x-2">
                      <span className="px-2.5 py-0.5 rounded-full bg-amber-500/20 text-amber-300 border border-amber-500/35 text-[10px] font-bold uppercase font-mono shadow-sm">
                        Blueprint #{i + 1}
                      </span>
                      <span className="text-xs font-semibold text-slate-200">
                        {rec.research_direction}
                      </span>
                    </div>

                    <h4 className="text-sm font-bold text-white leading-snug">
                      "{rec.research_question}"
                    </h4>

                    <div className="text-xs text-slate-300 pt-1">
                      <span className="text-slate-400 font-medium block mb-1 font-mono text-[11px]">
                        Suggested Methodology:
                      </span>
                      <p className="bg-[#070B16] p-3 rounded-xl border border-white/[0.08] leading-relaxed text-slate-200">
                        {rec.suggested_methodology}
                      </p>
                    </div>
                  </div>

                  <div className="space-y-2.5 pt-3 border-t border-white/[0.08]">
                    {Array.isArray(rec.evaluation_parameters) && rec.evaluation_parameters.length > 0 && (
                      <div>
                        <span className="text-[10px] text-slate-400 font-semibold uppercase block mb-1 font-mono">
                          Evaluation Parameters:
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {rec.evaluation_parameters.map((param, pIdx) => (
                            <span
                              key={pIdx}
                              className="text-[11px] px-2.5 py-0.5 rounded-lg bg-[#070B16] text-slate-200 border border-white/[0.08] font-mono"
                            >
                              {param}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}

                    {Array.isArray(rec.supporting_papers) && rec.supporting_papers.length > 0 && (
                      <div className="text-[11px] text-slate-400">
                        <span className="font-semibold text-amber-300 font-mono">Evidence Basis: </span>
                        {renderPaperBadges(rec.supporting_papers, "bg-amber-500/15 text-amber-300 border-amber-500/30")}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Section: Identified Research Gaps */}
          <div className="space-y-4">
            <div className="flex items-center space-x-2">
              <FileQuestion className="w-5 h-5 text-indigo-400" />
              <h3 className="text-base font-bold text-white">
                Identified Research Gaps ({gapData.research_gaps?.length || 0})
              </h3>
            </div>

            <div className="grid grid-cols-1 gap-4">
              {gapData.research_gaps?.map((gap, i) => (
                <div
                  key={i}
                  className="p-5 rounded-2xl bg-[#0F172A] border border-indigo-500/35 shadow-lg shadow-indigo-950/20 hover:border-indigo-400 hover:bg-[#131F3A] transition"
                >
                  <div className="flex items-start justify-between gap-3 mb-2">
                    <div className="flex items-center space-x-2">
                      <span className="font-mono text-xs font-bold px-2.5 py-0.5 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/35">
                        {gap.gap_id || `GAP-${i + 1}`}
                      </span>
                      <h4 className="text-sm font-bold text-white">{gap.title}</h4>
                    </div>
                  </div>

                  <p className="text-xs text-slate-300 leading-relaxed mb-3">
                    {gap.description}
                  </p>

                  <div className="bg-[#070B16] p-3 rounded-xl border border-white/[0.08] text-xs space-y-1">
                    <div className="text-slate-300">
                      <span className="font-semibold text-indigo-300 font-mono">Empirical Evidence Basis: </span>
                      <span>{gap.evidence_basis}</span>
                    </div>
                    {gap.supporting_papers?.length > 0 && (
                      <div className="text-slate-400">
                        <span className="font-semibold text-slate-300 font-mono">Supporting Papers: </span>
                        {renderPaperBadges(gap.supporting_papers, "bg-indigo-500/15 text-indigo-300 border-indigo-500/30")}
                      </div>
                    )}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* Section: Architectural Design Trade-Offs & Dilemmas */}
          {Array.isArray(gapData.design_tradeoffs) && gapData.design_tradeoffs.length > 0 && (
            <div className="space-y-4">
              <div
                onClick={() => toggleSection('tradeoffs')}
                className="flex items-center justify-between cursor-pointer"
              >
                <div className="flex items-center space-x-2">
                  <Scale className="w-5 h-5 text-sky-400" />
                  <h3 className="text-base font-bold text-white flex flex-wrap items-center gap-2">
                    <span>Architectural Design Trade-Offs & Dilemmas ({gapData.design_tradeoffs.length})</span>
                    <span className="text-[10px] px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/30 font-mono font-medium">
                      Engineering Trade-Offs
                    </span>
                  </h3>
                </div>
                {expandedSections.tradeoffs ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
              </div>

              {expandedSections.tradeoffs && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
                  {gapData.design_tradeoffs.map((td, i) => (
                    <div
                      key={i}
                      className="p-5 rounded-2xl bg-[#0F172A] border border-sky-500/35 shadow-lg shadow-sky-950/20 hover:border-sky-400 hover:bg-[#131F3A] transition space-y-3"
                    >
                      <div className="flex items-center space-x-2">
                        <span className="font-mono text-[10px] font-bold px-2.5 py-0.5 rounded-full bg-sky-500/20 text-sky-300 border border-sky-500/35 uppercase">
                          Trade-Off #{i + 1}
                        </span>
                        <h4 className="text-sm font-bold text-white">{td.dimension}</h4>
                      </div>

                      <p className="text-xs text-slate-200 leading-relaxed bg-[#070B16] p-3 rounded-xl border border-white/[0.08]">
                        {td.tradeoff_analysis}
                      </p>

                      {td.practical_implications && (
                        <div className="text-xs text-slate-300">
                          <span className="font-semibold text-sky-300 font-mono text-[11px] block mb-0.5">
                            Practical Implication:
                          </span>
                          <p className="text-slate-300 leading-relaxed font-normal">
                            {td.practical_implications}
                          </p>
                        </div>
                      )}

                      {Array.isArray(td.supporting_papers) && td.supporting_papers.length > 0 && (
                        <div className="text-[11px] text-slate-400 pt-2 border-t border-white/[0.08]">
                          <span className="font-semibold text-sky-300 font-mono">Evidence Basis: </span>
                          {renderPaperBadges(td.supporting_papers, "bg-sky-500/15 text-sky-300 border-sky-500/30")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Collapsible Sections: Limitations, Conflicts, Underexplored */}
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {/* Recurring Limitations */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-amber-500/30 shadow-lg shadow-amber-950/20">
              <div
                onClick={() => toggleSection('limitations')}
                className="flex items-center justify-between cursor-pointer mb-3"
              >
                <h4 className="text-xs font-bold uppercase tracking-wider text-amber-400 flex items-center space-x-1.5 font-mono">
                  <AlertTriangle className="w-4 h-4" />
                  <span>Recurring Limitations</span>
                </h4>
                {expandedSections.limitations ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
              </div>
              {expandedSections.limitations && (
                <div className="space-y-3 text-xs">
                  {gapData.recurring_limitations?.map((lim, i) => (
                    <div key={i} className="bg-[#070B16] p-3 rounded-xl border border-white/[0.08]">
                      <div className="font-bold text-white mb-1">{lim.theme}</div>
                      <p className="text-slate-300 mb-1.5 leading-relaxed">{lim.description}</p>
                      {lim.supporting_papers?.length > 0 && (
                        <div className="mt-1">
                          {renderPaperBadges(lim.supporting_papers, "bg-amber-500/15 text-amber-300 border-amber-500/30")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Conflicting Findings */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-rose-500/30 shadow-lg shadow-rose-950/20">
              <div
                onClick={() => toggleSection('conflicts')}
                className="flex items-center justify-between cursor-pointer mb-3"
              >
                <h4 className="text-xs font-bold uppercase tracking-wider text-rose-400 flex items-center space-x-1.5 font-mono">
                  <Flame className="w-4 h-4" />
                  <span>Conflicting Findings</span>
                </h4>
                {expandedSections.conflicts ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
              </div>
              {expandedSections.conflicts && (
                <div className="space-y-3 text-xs">
                  {gapData.conflicting_findings?.map((cf, i) => (
                    <div key={i} className="bg-[#070B16] p-3 rounded-xl border border-white/[0.08]">
                      <div className="font-bold text-white mb-1">{cf.topic}</div>
                      <p className="text-slate-300 mb-1.5 leading-relaxed">{cf.conflict_description}</p>
                      {cf.supporting_papers?.length > 0 && (
                        <div className="mt-1">
                          {renderPaperBadges(cf.supporting_papers, "bg-rose-500/15 text-rose-300 border-rose-500/30")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Underexplored Areas */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-emerald-500/30 shadow-lg shadow-emerald-950/20">
              <div
                onClick={() => toggleSection('underexplored')}
                className="flex items-center justify-between cursor-pointer mb-3"
              >
                <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-400 flex items-center space-x-1.5 font-mono">
                  <Lightbulb className="w-4 h-4" />
                  <span>Underexplored Areas</span>
                </h4>
                {expandedSections.underexplored ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
              </div>
              {expandedSections.underexplored && (
                <div className="space-y-3 text-xs">
                  {gapData.underexplored_areas?.map((ua, i) => (
                    <div key={i} className="bg-[#080D1A] p-3 rounded-xl border border-white/[0.08]">
                      <div className="font-bold text-white mb-1">{ua.area}</div>
                      <p className="text-slate-300 mb-1.5 leading-relaxed">{ua.rationale}</p>
                      {ua.supporting_papers?.length > 0 && (
                        <div className="mt-1">
                          {renderPaperBadges(ua.supporting_papers, "bg-emerald-500/15 text-emerald-300 border-emerald-500/30")}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : (
        <div className="p-12 rounded-2xl bg-[#0D1527]/90 border border-dashed border-white/[0.14] text-center shadow-md">
          <div className="w-12 h-12 rounded-2xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 mx-auto mb-3 shadow-sm shadow-cyan-500/10">
            <Compass className="w-6 h-6" />
          </div>
          <h4 className="text-sm font-bold text-white mb-1">Synthesize Research Gaps from Corpus</h4>
          <p className="text-xs text-slate-300 max-w-sm mx-auto mb-4 leading-relaxed">
            Analyze all workspace papers to detect recurring bottlenecks, conflicting literature findings, and formulate novel research directions.
          </p>
        </div>
      )}
    </div>
  );
}
