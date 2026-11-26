import React, { useState, useEffect } from 'react';
import { listEvaluationRuns, runEvaluationBenchmark } from '../api/client';
import {
  BarChart3,
  Play,
  Loader2,
  CheckCircle2,
  Clock,
  DollarSign,
  TrendingUp,
  Cpu,
  Layers,
  FileCheck,
  ChevronDown,
  ChevronUp,
  HelpCircle,
  Plus,
  Trash2,
  History,
  ShieldCheck,
  Zap,
} from 'lucide-react';

export default function EvaluationDashboardPanel({ workspaceId, papers }) {
  const [historicalRuns, setHistoricalRuns] = useState([]);
  const [selectedRun, setSelectedRun] = useState(null);
  const [loadingRuns, setLoadingRuns] = useState(true);

  // Form State
  const [runName, setRunName] = useState('Domain Literature Benchmark');
  const [manualBaselineMinutes, setManualBaselineMinutes] = useState(25);
  const [testCases, setTestCases] = useState([
    {
      question: 'What is the reported fault-tolerant threshold and error mitigation efficiency?',
      reference_answer: 'The empirical variance reduction is 40% with sub-microsecond syndrome cycle thresholds.',
      expected_sources: [],
      top_k: 3,
    },
  ]);
  const [evaluating, setEvaluating] = useState(false);
  const [error, setError] = useState(null);

  // Per-question accordion state
  const [expandedCases, setExpandedCases] = useState({});

  const toggleCase = (idx) => {
    setExpandedCases((prev) => ({ ...prev, [idx]: !prev[idx] }));
  };

  const fetchRuns = async () => {
    try {
      setLoadingRuns(true);
      const runs = await listEvaluationRuns(workspaceId);
      setHistoricalRuns(runs);
      if (runs.length > 0 && !selectedRun) {
        setSelectedRun(runs[0]);
      }
    } catch (err) {
      console.error('Failed to load evaluation runs:', err);
    } finally {
      setLoadingRuns(false);
    }
  };

  useEffect(() => {
    fetchRuns();
  }, [workspaceId]);

  const handleAddTestCase = () => {
    setTestCases((prev) => [
      ...prev,
      {
        question: '',
        reference_answer: '',
        expected_sources: [],
        top_k: 3,
      },
    ]);
  };

  const handleRemoveTestCase = (index) => {
    setTestCases((prev) => prev.filter((_, i) => i !== index));
  };

  const handleUpdateTestCase = (index, field, value) => {
    setTestCases((prev) =>
      prev.map((tc, i) => (i === index ? { ...tc, [field]: value } : tc))
    );
  };

  const handleLoadSampleFromWorkspace = () => {
    if (papers.length === 0) return;
    const samplePaper = papers[0];
    setTestCases([
      {
        question: `What are the core methodologies and results reported in "${samplePaper.title}"?`,
        reference_answer: samplePaper.structured_summary?.executive_summary || 'Reports key findings and empirical methodology.',
        expected_sources: [
          {
            paper_id: samplePaper.id,
            page_number: 1,
          },
        ],
        top_k: 3,
      },
    ]);
  };

  const handleRunEvaluation = async (e) => {
    if (e) e.preventDefault();
    setEvaluating(true);
    setError(null);

    const payload = {
      run_name: runName,
      manual_baseline_minutes_per_paper: Number(manualBaselineMinutes),
      test_cases: testCases.map((tc) => ({
        ...tc,
        expected_sources: tc.expected_sources.map((es) => ({
          paper_id: es.paper_id,
          page_number: es.page_number ? Number(es.page_number) : null,
        })),
      })),
    };

    try {
      const createdRun = await runEvaluationBenchmark(workspaceId, payload);
      await fetchRuns();
      setSelectedRun(createdRun);
    } catch (err) {
      setError(err.response?.data?.detail || 'Evaluation benchmark execution failed.');
    } finally {
      setEvaluating(false);
    }
  };

  const agg = selectedRun?.aggregate_metrics;
  const baseComp = agg?.baseline_comparison;

  return (
    <div className="flex-1 overflow-y-auto p-6 lg:p-8 space-y-8">
      {/* Header and Historical Selector */}
      <div className="p-6 rounded-2xl bg-[#0D1528]/95 border border-white/[0.12] shadow-xl backdrop-blur-xl flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h2 className="text-xl font-bold text-white flex items-center space-x-2">
            <BarChart3 className="w-5 h-5 text-indigo-400" />
            <span>Quantitative Performance Evaluation & Benchmarking</span>
          </h2>
          <p className="text-xs text-slate-300 mt-1">
            Evaluate precision, recall, citation accuracy, faithfulness, and comparative cost/time efficiency.
          </p>
        </div>

        {/* Historical Runs Dropdown */}
        {historicalRuns.length > 0 && (
          <div className="flex items-center space-x-2">
            <History className="w-4 h-4 text-indigo-400" />
            <select
              value={selectedRun?.id || ''}
              onChange={(e) => {
                const found = historicalRuns.find((r) => r.id === e.target.value);
                if (found) setSelectedRun(found);
              }}
              className="bg-[#070B16] border border-white/[0.14] rounded-xl px-3 py-2 text-xs text-white outline-none focus:border-indigo-400 font-mono font-semibold"
            >
              {historicalRuns.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.run_name} ({new Date(r.created_at).toLocaleDateString()})
                </option>
              ))}
            </select>
          </div>
        )}
      </div>

      {/* Benchmark Builder Form */}
      <div className="p-6 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-xl space-y-4">
        <div className="flex items-center justify-between pb-3 border-b border-white/[0.12]">
          <h3 className="text-sm font-bold text-white flex items-center space-x-2">
            <Play className="w-4 h-4 text-emerald-400" />
            <span>Configure Benchmark Evaluation</span>
          </h3>

          {papers.length > 0 && (
            <button
              onClick={handleLoadSampleFromWorkspace}
              className="text-xs px-3 py-1.5 rounded-xl bg-[#070B16] hover:bg-[#16223F] border border-white/[0.12] text-indigo-300 transition font-mono font-semibold"
            >
              Load Sample Test Case from Workspace
            </button>
          )}
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-bold uppercase text-slate-300 mb-1 font-mono">
              Benchmark Run Name
            </label>
            <input
              type="text"
              value={runName}
              onChange={(e) => setRunName(e.target.value)}
              className="w-full bg-[#070B16] border border-white/[0.12] rounded-xl px-3.5 py-2 text-xs text-white outline-none focus:border-indigo-400 transition"
            />
          </div>

          <div>
            <label className="block text-xs font-bold uppercase text-slate-300 mb-1 font-mono">
              Manual Baseline (Minutes per Paper)
            </label>
            <input
              type="number"
              value={manualBaselineMinutes}
              onChange={(e) => setManualBaselineMinutes(e.target.value)}
              className="w-full bg-[#070B16] border border-white/[0.12] rounded-xl px-3.5 py-2 text-xs text-white outline-none focus:border-indigo-400 transition font-mono"
            />
          </div>
        </div>

        {/* Test Cases Editor */}
        <div className="space-y-3 pt-2">
          <div className="flex items-center justify-between text-xs text-slate-300">
            <span className="font-bold uppercase tracking-wider font-mono">
              Test Cases ({testCases.length})
            </span>
            <button
              onClick={handleAddTestCase}
              className="text-indigo-400 hover:text-indigo-300 flex items-center space-x-1 font-mono font-bold"
            >
              <Plus className="w-3.5 h-3.5" />
              <span>Add Test Question</span>
            </button>
          </div>

          {testCases.map((tc, idx) => (
            <div
              key={idx}
              className="bg-[#070B16] border border-white/[0.10] p-4 rounded-xl space-y-3 text-xs"
            >
              <div className="flex items-center justify-between">
                <span className="font-bold text-indigo-300 font-mono">Test Case #{idx + 1}</span>
                {testCases.length > 1 && (
                  <button
                    onClick={() => handleRemoveTestCase(idx)}
                    className="text-slate-400 hover:text-rose-400 transition"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                )}
              </div>

              <div>
                <label className="block text-[11px] text-slate-300 uppercase font-bold mb-1 font-mono">
                  Research Question
                </label>
                <input
                  type="text"
                  required
                  placeholder="e.g. What error threshold was verified under noise extrapolation?"
                  value={tc.question}
                  onChange={(e) => handleUpdateTestCase(idx, 'question', e.target.value)}
                  className="w-full bg-[#0F172A] border border-white/[0.10] rounded-xl px-3 py-2 text-xs text-white outline-none focus:border-indigo-400"
                />
              </div>

              <div>
                <label className="block text-[11px] text-slate-300 uppercase font-bold mb-1 font-mono">
                  Ground-Truth Reference Answer
                </label>
                <textarea
                  rows={2}
                  required
                  placeholder="Expected answer content against which accuracy and faithfulness will be scored."
                  value={tc.reference_answer}
                  onChange={(e) => handleUpdateTestCase(idx, 'reference_answer', e.target.value)}
                  className="w-full bg-[#0F172A] border border-white/[0.10] rounded-xl px-3 py-2 text-xs text-white outline-none focus:border-indigo-400 resize-none"
                />
              </div>

              {/* Ground-truth source link */}
              {papers.length > 0 && (
                <div className="flex items-center space-x-3 pt-1">
                  <span className="text-[11px] text-slate-400 font-mono font-medium">Target Ground-Truth:</span>
                  <select
                    value={tc.expected_sources[0]?.paper_id || ''}
                    onChange={(e) => {
                      const pid = e.target.value;
                      handleUpdateTestCase(idx, 'expected_sources', pid ? [{ paper_id: pid, page_number: 1 }] : []);
                    }}
                    className="bg-[#0F172A] border border-white/[0.10] rounded-lg px-2.5 py-1 text-[11px] text-white font-mono"
                  >
                    <option value="">(Optional) No Ground Truth Source</option>
                    {papers.map((p) => (
                      <option key={p.id} value={p.id}>
                        {p.title.length > 40 ? p.title.substring(0, 40) + '...' : p.title}
                      </option>
                    ))}
                  </select>
                </div>
              )}
            </div>
          ))}
        </div>

        <div className="pt-2 flex items-center justify-between">
          {error && <span className="text-xs text-rose-400 font-medium">{error}</span>}
          <div className="flex-1" />
          <button
            onClick={handleRunEvaluation}
            disabled={evaluating || testCases.some((t) => !t.question.trim())}
            className="px-5 py-2.5 rounded-xl bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 hover:from-indigo-500 hover:to-indigo-600 text-white font-bold text-xs transition flex items-center space-x-2 shadow-lg shadow-indigo-600/25 disabled:opacity-50 cursor-pointer"
          >
            {evaluating ? (
              <>
                <Loader2 className="w-4 h-4 animate-spin" />
                <span>Running Quantitative Benchmark...</span>
              </>
            ) : (
              <>
                <Play className="w-4 h-4" />
                <span>Execute Benchmark Evaluation</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Metrics Dashboard for Selected Run */}
      {selectedRun && agg && (
        <div className="space-y-6">
          <div className="flex items-center justify-between">
            <h3 className="text-base font-bold text-white flex items-center space-x-2">
              <CheckCircle2 className="w-5 h-5 text-emerald-400" />
              <span>Benchmark Results: {selectedRun.run_name}</span>
            </h3>
            <span className="text-xs text-slate-400 font-mono">
              Evaluated on {selectedRun.dataset_size} Test Case(s)
            </span>
          </div>

          {/* KPI Summary Cards */}
          <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Retrieval Precision
              </span>
              <div className="text-2xl font-black text-indigo-400 font-mono">
                {(agg.retrieval_precision * 100).toFixed(1)}%
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">IR Relevance Match</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Retrieval Recall
              </span>
              <div className="text-2xl font-black text-violet-400 font-mono">
                {(agg.retrieval_recall * 100).toFixed(1)}%
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">Expected Source Coverage</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Citation Accuracy
              </span>
              <div className="text-2xl font-black text-emerald-400 font-mono">
                {(agg.citation_accuracy * 100).toFixed(1)}%
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">Strict [Source N] Verification</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Time-Saving Efficiency
              </span>
              <div className="text-2xl font-black text-amber-400 flex items-center space-x-1 font-mono">
                <span>{agg.time_saving_efficiency_pct}%</span>
                <TrendingUp className="w-5 h-5 text-amber-400" />
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">vs. Manual Reading Baseline</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Faithfulness Score
              </span>
              <div className="text-2xl font-black text-teal-400 font-mono">
                {(agg.faithfulness * 100).toFixed(1)}%
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">Zero Hallucination Grounding</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Answer Accuracy
              </span>
              <div className="text-2xl font-black text-purple-400 font-mono">
                {(agg.answer_accuracy * 100).toFixed(1)}%
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">LLM Judge vs. Ground-Truth</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Average Latency
              </span>
              <div className="text-2xl font-black text-white flex items-center space-x-1 font-mono">
                <span>{Math.round(agg.avg_response_time_ms)}</span>
                <span className="text-xs text-slate-400 font-normal">ms</span>
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">End-to-End Response Speed</span>
            </div>

            <div className="p-4 rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md">
              <span className="text-xs font-semibold uppercase tracking-wider text-slate-400 block mb-1 font-mono">
                Estimated Token Cost
              </span>
              <div className="text-2xl font-black text-indigo-300 font-mono">
                ${agg.estimated_cost_usd}
              </div>
              <span className="text-[11px] text-slate-400 mt-1 block">Total API Expense</span>
            </div>
          </div>

          {/* Baseline Comparison Table */}
          {baseComp && (
            <div className="rounded-2xl bg-[#0F172A] border border-white/[0.12] shadow-md overflow-hidden">
              <div className="p-4 bg-[#0D1528] border-b border-white/[0.12] flex items-center justify-between">
                <h4 className="text-xs font-bold uppercase tracking-wider text-slate-200 flex items-center space-x-2 font-mono">
                  <TrendingUp className="w-4 h-4 text-emerald-400" />
                  <span>Comparative Benchmarking vs. Industry Baselines</span>
                </h4>
              </div>

              <div className="overflow-x-auto">
                <table className="w-full text-left text-xs text-slate-300">
                  <thead className="bg-[#070B16] text-slate-400 uppercase tracking-wider font-semibold border-b border-white/[0.12] font-mono">
                    <tr>
                      <th className="p-3.5">Methodology / Architecture</th>
                      <th className="p-3.5">Retrieval Precision</th>
                      <th className="p-3.5">Citation Accuracy</th>
                      <th className="p-3.5">Faithfulness</th>
                      <th className="p-3.5">Multi-Paper Synthesis</th>
                      <th className="p-3.5">Avg Time per Query</th>
                      <th className="p-3.5">Cost per Query</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-white/[0.08] font-mono">
                    <tr className="bg-indigo-500/10 font-semibold text-white">
                      <td className="p-3.5 flex items-center space-x-2 text-indigo-300">
                        <span className="w-2 h-2 rounded-full bg-indigo-400 animate-pulse" />
                        <span>ResearchMate AI (This System)</span>
                      </td>
                      <td className="p-3.5 text-indigo-400">
                        {(baseComp.researchmate_ai.retrieval_precision * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-emerald-400">
                        {(baseComp.researchmate_ai.citation_accuracy * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-teal-400">
                        {(baseComp.researchmate_ai.faithfulness * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-emerald-400">Supported</td>
                      <td className="p-3.5">{baseComp.researchmate_ai.avg_response_time_seconds}s</td>
                      <td className="p-3.5 text-indigo-300">
                        ${baseComp.researchmate_ai.estimated_cost_per_query_usd}
                      </td>
                    </tr>

                    <tr className="hover:bg-white/[0.02] transition">
                      <td className="p-3.5 font-medium text-slate-300">Traditional Manual Analysis</td>
                      <td className="p-3.5">
                        {(baseComp.traditional_manual_analysis.retrieval_precision * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5">
                        {(baseComp.traditional_manual_analysis.citation_accuracy * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5">
                        {(baseComp.traditional_manual_analysis.faithfulness * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-slate-300">Supported</td>
                      <td className="p-3.5">
                        {baseComp.traditional_manual_analysis.avg_response_time_seconds}s (~25 min)
                      </td>
                      <td className="p-3.5 text-slate-400">
                        ${baseComp.traditional_manual_analysis.estimated_cost_per_query_usd.toFixed(2)}
                      </td>
                    </tr>

                    <tr className="hover:bg-white/[0.02] transition">
                      <td className="p-3.5 font-medium text-slate-300">Standard Single-PDF Chatbot</td>
                      <td className="p-3.5">
                        {(baseComp.standard_single_pdf_chatbot.retrieval_precision * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-amber-400">
                        {(baseComp.standard_single_pdf_chatbot.citation_accuracy * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-amber-400">
                        {(baseComp.standard_single_pdf_chatbot.faithfulness * 100).toFixed(1)}%
                      </td>
                      <td className="p-3.5 text-rose-400">Unsupported</td>
                      <td className="p-3.5">
                        {baseComp.standard_single_pdf_chatbot.avg_response_time_seconds}s
                      </td>
                      <td className="p-3.5 text-slate-400">
                        ${baseComp.standard_single_pdf_chatbot.estimated_cost_per_query_usd}
                      </td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Per-Question Detailed Breakdown */}
          {selectedRun.detailed_results?.length > 0 && (
            <div className="space-y-3">
              <h4 className="text-xs font-bold uppercase tracking-wider text-slate-300 font-mono">
                Detailed Test Case Evaluations ({selectedRun.detailed_results.length})
              </h4>

              {selectedRun.detailed_results.map((item, idx) => {
                const isExpanded = expandedCases[idx];
                return (
                  <div
                    key={idx}
                    className="rounded-xl bg-[#0F172A] border border-white/[0.10] shadow-md overflow-hidden"
                  >
                    <div
                      onClick={() => toggleCase(idx)}
                      className="p-4 flex items-center justify-between cursor-pointer hover:bg-white/[0.03] transition text-xs"
                    >
                      <div className="flex items-center space-x-3">
                        <span className="font-bold px-2 py-0.5 rounded bg-indigo-500/15 text-indigo-300 border border-indigo-500/30 font-mono">
                          #{idx + 1}
                        </span>
                        <span className="font-semibold text-white">{item.question}</span>
                      </div>

                      <div className="flex items-center space-x-4">
                        <span className="text-emerald-400 font-mono">
                          Acc: {(item.judge_metrics?.answer_accuracy * 100).toFixed(0)}%
                        </span>
                        <span className="text-teal-400 font-mono">
                          Faith: {(item.judge_metrics?.faithfulness * 100).toFixed(0)}%
                        </span>
                        {isExpanded ? <ChevronUp className="w-4 h-4 text-slate-400" /> : <ChevronDown className="w-4 h-4 text-slate-400" />}
                      </div>
                    </div>

                    {isExpanded && (
                      <div className="p-4 border-t border-white/[0.08] bg-[#070B16] space-y-3 text-xs">
                        <div>
                          <span className="text-slate-400 font-semibold block mb-1 font-mono">Generated Answer:</span>
                          <p className="text-slate-200 bg-[#0D1528] p-3 rounded-xl border border-white/[0.06] leading-relaxed">
                            {item.generated_answer}
                          </p>
                        </div>

                        <div>
                          <span className="text-slate-400 font-semibold block mb-1 font-mono">Reference Answer:</span>
                          <p className="text-slate-300 bg-[#0D1528]/80 p-2.5 rounded-xl border border-white/[0.06]">
                            {item.reference_answer}
                          </p>
                        </div>

                        {item.judge_metrics?.rationale && (
                          <div>
                            <span className="text-purple-300 font-semibold block mb-1 font-mono">LLM Judge Rationale:</span>
                            <p className="text-slate-300 italic bg-purple-950/20 p-2.5 rounded-xl border border-purple-800/30">
                              "{item.judge_metrics.rationale}"
                            </p>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
