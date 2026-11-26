import React, { useState } from 'react';
import { extractPaperSummary } from '../api/client';
import {
  FileText,
  Sparkles,
  Loader2,
  CheckCircle2,
  AlertTriangle,
  Compass,
  Database,
  Layers,
  Calendar,
  User,
  ArrowRight,
  Bookmark,
  Download,
} from 'lucide-react';
import { exportStructuredSummaryToPdf } from '../utils/pdfExport';

export default function PaperSummaryPanel({ workspaceId, paper, onSummaryUpdated }) {
  const [extracting, setExtracting] = useState(false);
  const [downloading, setDownloading] = useState(false);
  const [downloadSuccess, setDownloadSuccess] = useState(false);
  const [error, setError] = useState(null);

  const handleDownloadPdf = () => {
    if (!summary || !summary.executive_summary) return;
    try {
      setDownloading(true);
      setError(null);
      exportStructuredSummaryToPdf(paper, summary);
      setDownloadSuccess(true);
      setTimeout(() => setDownloadSuccess(false), 3000);
    } catch (err) {
      console.error('PDF export error:', err);
      setError('Failed to generate PDF: ' + (err.message || 'Unknown error'));
    } finally {
      setDownloading(false);
    }
  };

  if (!paper) {
    return (
      <div className="flex-1 p-12 flex flex-col items-center justify-center text-center text-slate-400">
        <div className="w-16 h-16 rounded-2xl bg-white/[0.03] border border-white/[0.08] flex items-center justify-center text-slate-500 mb-4">
          <FileText className="w-8 h-8" />
        </div>
        <h3 className="text-base font-bold text-white mb-1">No Paper Selected</h3>
        <p className="text-xs text-slate-400 max-w-sm">
          Select an academic paper from the sidebar or ingest a new PDF to inspect metadata and extract structured research insights.
        </p>
      </div>
    );
  }

  // Normalize summary shape whether it is under paper.structured_summary or returned top-level
  const summary = paper.structured_summary || (paper.executive_summary ? paper : null);

  const handleExtract = async () => {
    setExtracting(true);
    setError(null);
    try {
      const res = await extractPaperSummary(workspaceId, paper.id);
      const normalizedSummary = res.structured_summary || (res.executive_summary ? res : null);
      const mergedPaper = {
        ...paper,
        ...res,
        id: res.paper_id || res.id || paper.id,
        structured_summary: normalizedSummary,
      };
      if (onSummaryUpdated) {
        onSummaryUpdated(mergedPaper);
      }
    } catch (err) {
      const status = err.response?.status;
      const rawDetail = err.response?.data?.detail;
      let displayMessage = 'Failed to extract structured summary.';

      if (
        status === 429 ||
        (typeof rawDetail === 'string' && (rawDetail.includes('429') || rawDetail.toLowerCase().includes('rate limit')))
      ) {
        displayMessage =
          'AI extraction rate limit reached (429). The model is experiencing high demand; please wait a moment and click Retry.';
      } else if (typeof rawDetail === 'string' && rawDetail.trim()) {
        if (
          rawDetail.includes('404') &&
          (rawDetail.toLowerCase().includes('model') || rawDetail.toLowerCase().includes('not found'))
        ) {
          displayMessage =
            'Upstream AI model is currently inaccessible or deprecated. Please verify LLM configuration in settings.';
        } else if (status === 404) {
          displayMessage = 'The requested paper or workspace was not found (404).';
        } else if (status === 502 || status === 503) {
          displayMessage = `AI service temporarily unavailable (${status}): ${rawDetail}`;
        } else {
          displayMessage = rawDetail;
        }
      } else if (err.message) {
        displayMessage = err.message;
      }
      setError(displayMessage);
    } finally {
      setExtracting(false);
    }
  };

  return (
    <div className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-6">
      {/* Paper Header Card */}
      <div className="p-6 rounded-2xl bg-[#0D1528]/95 border border-indigo-500/25 shadow-xl shadow-indigo-950/20 backdrop-blur-xl relative overflow-hidden">
        <div className="flex flex-col md:flex-row md:items-start justify-between gap-5">
          <div className="space-y-2.5 flex-1">
            <div className="flex items-center space-x-2">
              <span className="text-[11px] font-mono font-bold uppercase tracking-wider px-3 py-1 rounded-full bg-indigo-500/20 text-indigo-300 border border-indigo-500/40 shadow-sm">
                {paper.source === 'discovery' ? 'Discovered (OpenAlex)' : 'Uploaded PDF'}
              </span>
              <span className="text-xs text-slate-300 font-mono">
                {paper.page_count} {paper.page_count === 1 ? 'Page' : 'Pages'}
              </span>
              {paper.chunk_count > 0 && (
                <span className="text-xs text-indigo-300 font-mono font-medium">
                  • {paper.chunk_count} Vector Chunks
                </span>
              )}
            </div>

            <h1 className="text-xl lg:text-2xl font-extrabold text-white leading-snug tracking-tight">
              {paper.title}
            </h1>

            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300 pt-1">
              <div className="flex items-center space-x-1.5">
                <User className="w-3.5 h-3.5 text-indigo-400" />
                <span className="font-medium text-slate-200">
                  {Array.isArray(paper.authors) && paper.authors.length > 0
                    ? paper.authors.join(', ')
                    : 'Unknown Authors'}
                </span>
              </div>
              {paper.year && (
                <div className="flex items-center space-x-1.5 font-mono">
                  <Calendar className="w-3.5 h-3.5 text-indigo-400" />
                  <span className="text-indigo-300">Year: {paper.year}</span>
                </div>
              )}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 self-start flex-shrink-0">
            {Boolean(summary?.executive_summary && !extracting) && (
              <button
                onClick={handleDownloadPdf}
                disabled={downloading}
                className="px-3.5 py-2.5 rounded-xl bg-gradient-to-r from-emerald-600 via-teal-600 to-emerald-700 hover:from-emerald-500 hover:to-teal-500 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-emerald-600/25 border border-emerald-400/30 cursor-pointer disabled:opacity-50"
                title="Download structured research insights as a PDF report"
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
              onClick={handleExtract}
              disabled={extracting}
              className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-blue-500 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-indigo-600/30 disabled:opacity-50 flex-shrink-0 cursor-pointer"
            >
              {extracting ? (
                <>
                  <Loader2 className="w-4 h-4 animate-spin" />
                  <span>Extracting Insights...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-4 h-4 text-amber-300" />
                  <span>{summary?.executive_summary ? 'Re-Extract Insights' : 'Extract Structured Insights'}</span>
                </>
              )}
            </button>
          </div>
        </div>

        {error && (
          <div className="mt-4 p-4 bg-rose-500/15 border border-rose-500/30 text-rose-200 text-xs rounded-xl flex items-start justify-between gap-3 shadow-lg">
            <div className="flex items-start space-x-2.5">
              <AlertTriangle className="w-4 h-4 text-rose-400 mt-0.5 shrink-0" />
              <div>
                <span className="font-bold text-rose-300 block mb-0.5">Extraction Notice</span>
                <p className="text-slate-200 leading-relaxed font-normal">{error}</p>
              </div>
            </div>
            <div className="flex items-center space-x-2 shrink-0">
              <button
                onClick={handleExtract}
                disabled={extracting}
                className="px-2.5 py-1 rounded-lg bg-rose-500/20 hover:bg-rose-500/30 text-rose-200 text-xs font-semibold border border-rose-500/40 transition cursor-pointer disabled:opacity-50"
              >
                Retry
              </button>
              <button
                onClick={() => setError(null)}
                className="text-slate-400 hover:text-slate-200 text-xs px-1.5 py-1 cursor-pointer"
                aria-label="Dismiss error"
              >
                ✕
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Structured Insights Content */}
      {!summary || !summary.executive_summary ? (
        <div className="p-8 rounded-2xl bg-[#0D1528]/80 border border-dashed border-indigo-500/30 text-center shadow-lg">
          <div className="w-12 h-12 rounded-2xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 mx-auto mb-3 shadow-sm shadow-indigo-500/10">
            <Sparkles className="w-6 h-6 text-amber-300" />
          </div>
          <h4 className="text-sm font-bold text-white mb-1">Structured Summary Not Yet Extracted</h4>
          <p className="text-xs text-slate-300 max-w-sm mx-auto mb-4 leading-relaxed">
            Click "Extract Structured Insights" to synthesize executive summaries, research objectives, datasets, empirical results, and identified limitations.
          </p>
          <button
            onClick={handleExtract}
            disabled={extracting}
            className="px-4 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-blue-500 text-xs text-white font-bold transition shadow-md shadow-indigo-600/25 cursor-pointer disabled:opacity-50"
          >
            Run AI Extraction Now
          </button>
        </div>
      ) : (
        <div className="space-y-5">
          {/* Executive Summary */}
          <div className="p-5 rounded-2xl bg-[#0F172A] border border-indigo-500/30 shadow-xl shadow-indigo-950/20">
            <div className="flex items-center justify-between mb-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-indigo-300 flex items-center space-x-2 font-mono">
                <FileText className="w-4 h-4 text-indigo-400" />
                <span>Executive Summary</span>
              </h3>
              <button
                onClick={handleDownloadPdf}
                disabled={downloading}
                className="text-xs text-indigo-300 hover:text-white flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-indigo-500/10 hover:bg-indigo-500/25 border border-indigo-500/30 transition cursor-pointer disabled:opacity-50"
                title="Download structured insights as a PDF"
              >
                <Download className="w-3.5 h-3.5 text-indigo-400" />
                <span>Download PDF</span>
              </button>
            </div>
            <p className="text-xs sm:text-sm text-slate-100 leading-relaxed font-normal">
              {summary.executive_summary}
            </p>
          </div>

          {/* Alignment to Target Project Card */}
          {summary.project_alignment && (
            <div className="p-6 rounded-2xl bg-gradient-to-br from-[#121028] via-[#0F172A] to-[#121A38] border border-violet-500/40 shadow-xl shadow-violet-950/25 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h3 className="text-xs font-bold uppercase tracking-wider text-violet-300 flex items-center space-x-2 font-mono">
                  <Sparkles className="w-4 h-4 text-violet-400" />
                  <span>Alignment to Target Project</span>
                </h3>
                <span className="text-[10px] px-2.5 py-0.5 rounded-full bg-violet-500/20 text-violet-300 border border-violet-500/35 font-mono font-semibold">
                  Project-Anchored Relevance
                </span>
              </div>

              {/* Relevance Description */}
              {summary.project_alignment.relevance_to_project && (
                <p className="text-xs sm:text-sm text-slate-100 leading-relaxed font-medium">
                  {summary.project_alignment.relevance_to_project}
                </p>
              )}

              {/* Applicable Techniques */}
              {Array.isArray(summary.project_alignment.applicable_techniques) &&
                summary.project_alignment.applicable_techniques.length > 0 && (
                  <div className="pt-3 border-t border-white/[0.08]">
                    <span className="text-[11px] font-mono font-semibold text-slate-300 block mb-1.5 uppercase tracking-wide">
                      Directly Applicable Mechanisms & Techniques:
                    </span>
                    <div className="flex flex-wrap gap-2">
                      {summary.project_alignment.applicable_techniques.map((tech, i) => (
                        <span
                          key={i}
                          className="text-xs px-2.5 py-1 rounded-lg bg-violet-500/15 text-violet-200 border border-violet-500/30 font-medium"
                        >
                          ✦ {tech}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

              {/* Grid: Architectural Strengths & Implementation Cautions */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3 pt-3 border-t border-white/[0.08] text-xs">
                {summary.project_alignment.architectural_strengths && (
                  <div className="bg-[#070B16] p-3.5 rounded-xl border border-emerald-500/25 space-y-1">
                    <span className="font-mono font-bold text-emerald-300 block">
                      ✓ Key Architectural Strengths to Adopt:
                    </span>
                    <p className="text-slate-200 leading-relaxed font-normal">
                      {summary.project_alignment.architectural_strengths}
                    </p>
                  </div>
                )}
                {summary.project_alignment.project_limitations_or_cautions && (
                  <div className="bg-[#070B16] p-3.5 rounded-xl border border-amber-500/25 space-y-1">
                    <span className="font-mono font-bold text-amber-300 block">
                      ⚠ Implementation Constraints & Caveats:
                    </span>
                    <p className="text-slate-200 leading-relaxed font-normal">
                      {summary.project_alignment.project_limitations_or_cautions}
                    </p>
                  </div>
                )}
              </div>
            </div>
          )}

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Objectives */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-violet-500/35 shadow-lg shadow-violet-950/20">
              <h3 className="text-xs font-bold uppercase tracking-wider text-violet-300 mb-2.5 flex items-center space-x-2 font-mono">
                <Layers className="w-4 h-4 text-violet-400" />
                <span>Research Objectives</span>
              </h3>
              {Array.isArray(summary.objectives) && summary.objectives.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-200">
                  {summary.objectives.map((obj, i) => (
                    <li key={i} className="flex items-start space-x-2">
                      <span className="text-violet-400 font-bold">•</span>
                      <span>{obj}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400 italic">None specified</p>
              )}
            </div>

            {/* Methodology */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-blue-500/35 shadow-lg shadow-blue-950/20">
              <h3 className="text-xs font-bold uppercase tracking-wider text-blue-300 mb-2.5 flex items-center space-x-2 font-mono">
                <Compass className="w-4 h-4 text-blue-400" />
                <span>Methodology & Approach</span>
              </h3>
              <p className="text-xs text-slate-200 leading-relaxed">
                {summary.methodology || 'No explicit methodology extracted.'}
              </p>
            </div>
          </div>

          {/* Datasets */}
          {Array.isArray(summary.datasets) && summary.datasets.length > 0 && (
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-sky-500/35 shadow-lg shadow-sky-950/20">
              <h3 className="text-xs font-bold uppercase tracking-wider text-sky-300 mb-2.5 flex items-center space-x-2 font-mono">
                <Database className="w-4 h-4 text-sky-400" />
                <span>Datasets & Benchmarks</span>
              </h3>
              <div className="flex flex-wrap gap-2">
                {summary.datasets.map((ds, i) => (
                  <span
                    key={i}
                    className="text-xs px-2.5 py-1 rounded-lg bg-sky-500/15 text-sky-200 border border-sky-500/30 font-mono font-semibold"
                  >
                    {ds}
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Results */}
          <div className="p-5 rounded-2xl bg-[#0F172A] border border-emerald-500/35 shadow-lg shadow-emerald-950/20">
            <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-300 mb-2.5 flex items-center space-x-2 font-mono">
              <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              <span>Key Empirical Results</span>
            </h3>
            {Array.isArray(summary.results) && summary.results.length > 0 ? (
              <ul className="space-y-2 text-xs text-slate-200">
                {summary.results.map((res, i) => (
                  <li key={i} className="flex items-start space-x-2">
                    <CheckCircle2 className="w-3.5 h-3.5 text-emerald-400 mt-0.5 flex-shrink-0" />
                    <span className="leading-relaxed">{res}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <p className="text-xs text-slate-400 italic">None reported</p>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-5">
            {/* Limitations */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-amber-500/35 shadow-lg shadow-amber-950/20">
              <h3 className="text-xs font-bold uppercase tracking-wider text-amber-300 mb-2.5 flex items-center space-x-2 font-mono">
                <AlertTriangle className="w-4 h-4 text-amber-400" />
                <span>Identified Limitations</span>
              </h3>
              {Array.isArray(summary.limitations) && summary.limitations.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-200">
                  {summary.limitations.map((lim, i) => (
                    <li key={i} className="flex items-start space-x-2">
                      <span className="text-amber-400 font-bold">⚠</span>
                      <span>{lim}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400 italic">None specified</p>
              )}
            </div>

            {/* Mentioned Future Work */}
            <div className="p-5 rounded-2xl bg-[#0F172A] border border-purple-500/35 shadow-lg shadow-purple-950/20">
              <h3 className="text-xs font-bold uppercase tracking-wider text-purple-300 mb-2.5 flex items-center space-x-2 font-mono">
                <Sparkles className="w-4 h-4 text-purple-400" />
                <span>Mentioned Future Scope</span>
              </h3>
              {Array.isArray(summary.future_work_mentioned) && summary.future_work_mentioned.length > 0 ? (
                <ul className="space-y-2 text-xs text-slate-200">
                  {summary.future_work_mentioned.map((fw, i) => (
                    <li key={i} className="flex items-start space-x-2">
                      <span className="text-purple-400 font-bold">✦</span>
                      <span>{fw}</span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-slate-400 italic">None noted</p>
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
