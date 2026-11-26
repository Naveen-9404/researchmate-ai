import React, { useState } from 'react';
import { askWorkspaceQuestion } from '../api/client';
import {
  Send,
  Loader2,
  BookOpen,
  ChevronDown,
  ChevronUp,
  Cpu,
  Clock,
  HelpCircle,
  FileText,
  Sparkles,
  ShieldCheck,
} from 'lucide-react';

export default function RagChatPanel({ workspaceId, papers }) {
  const [question, setQuestion] = useState('');
  const [selectedPaperId, setSelectedPaperId] = useState('all');
  const [chatHistory, setChatHistory] = useState([]);
  const [asking, setAsking] = useState(false);
  const [expandedCitations, setExpandedCitations] = useState({});

  const toggleCitation = (msgIndex, citIndex) => {
    const key = `${msgIndex}-${citIndex}`;
    setExpandedCitations((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  const handleSend = async (e) => {
    if (e) e.preventDefault();
    if (!question.trim() || asking) return;

    const currentQuery = question.trim();
    const paperIds = selectedPaperId === 'all' ? null : [selectedPaperId];
    setQuestion('');
    setAsking(true);

    const userMessage = {
      role: 'user',
      content: currentQuery,
      timestamp: new Date().toLocaleTimeString(),
    };

    setChatHistory((prev) => [...prev, userMessage]);

    try {
      const res = await askWorkspaceQuestion(workspaceId, currentQuery, 5, paperIds);
      const assistantMessage = {
        role: 'assistant',
        content: res.answer,
        citations: res.citations || [],
        metrics: res.metrics || {},
        timestamp: new Date().toLocaleTimeString(),
      };
      setChatHistory((prev) => [...prev, assistantMessage]);
    } catch (err) {
      const is429 = err.response?.status === 429 || (err.message && err.message.includes('429'));
      const detailMsg = is429
        ? 'Rate limit reached on AI research Q&A. The service is momentarily throttled — please wait a few seconds and retry your query.'
        : (err.response?.data?.detail || err.message || 'Failed to retrieve grounded answer.');
      const errorMessage = {
        role: 'assistant',
        content: `Error: ${detailMsg}`,
        citations: [],
        metrics: {},
        isError: true,
        isRateLimit: is429,
        timestamp: new Date().toLocaleTimeString(),
      };
      setChatHistory((prev) => [...prev, errorMessage]);
    } finally {
      setAsking(false);
    }
  };

  const suggestions = [
    'What empirical variance reductions are reported across the papers?',
    'What are the primary methodological bottlenecks identified?',
    'Summarize the hardware benchmarks and experimental thresholds.',
  ];

  return (
    <div className="flex-1 flex flex-col h-full bg-[#070B16] overflow-hidden">
      {/* Top Filter Bar */}
      <div className="p-4 border-b border-white/[0.12] bg-[#0D1528]/95 flex items-center justify-between gap-4">
        <div className="flex items-center space-x-2">
          <BookOpen className="w-4 h-4 text-indigo-400" />
          <span className="text-xs font-bold uppercase tracking-wider text-slate-200 font-mono">
            Search Scope:
          </span>
          <select
            value={selectedPaperId}
            onChange={(e) => setSelectedPaperId(e.target.value)}
            className="text-xs bg-[#070B16] border border-white/[0.14] rounded-xl px-3 py-1.5 text-white outline-none focus:border-indigo-400 font-mono font-medium"
          >
            <option value="all">Entire Workspace ({papers.length} Papers)</option>
            {papers.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title.length > 50 ? p.title.substring(0, 50) + '...' : p.title}
              </option>
            ))}
          </select>
        </div>

        <div className="text-xs text-slate-300 hidden md:flex items-center space-x-1.5 font-mono">
          <ShieldCheck className="w-3.5 h-3.5 text-emerald-400" />
          <span>pgvector Cosine Distance + Inline [Source N] Verification</span>
        </div>
      </div>

      {/* Chat Messages Container */}
      <div className="flex-1 overflow-y-auto p-6 space-y-6">
        {chatHistory.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center p-8">
            <div className="w-14 h-14 rounded-2xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 mb-4 shadow-lg shadow-indigo-500/15">
              <HelpCircle className="w-7 h-7" />
            </div>
            <h3 className="text-base font-extrabold text-white mb-1">Page-Cited RAG Q&A Studio</h3>
            <p className="text-xs text-slate-300 max-w-md mb-6 leading-relaxed">
              Ask deep questions across your workspace literature. ResearchMate AI retrieves relevant vector chunks, cites pages inline, and strictly prevents speculative hallucinations.
            </p>

            <div className="w-full max-w-md space-y-2">
              <span className="text-xs font-bold uppercase tracking-wider text-slate-300 block mb-1 font-mono">
                Suggested Research Prompts:
              </span>
              {suggestions.map((sug, i) => (
                <button
                  key={i}
                  onClick={() => {
                    setQuestion(sug);
                  }}
                  className="w-full text-left p-3 rounded-xl bg-[#0F172A] hover:bg-[#16223F] border border-white/[0.10] hover:border-indigo-500/40 text-xs text-slate-200 transition flex items-center justify-between group shadow-sm cursor-pointer"
                >
                  <span className="font-medium">"{sug}"</span>
                  <span className="text-indigo-400 opacity-0 group-hover:opacity-100 transition font-bold">→</span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          chatHistory.map((msg, msgIdx) => (
            <div
              key={msgIdx}
              className={`flex flex-col ${msg.role === 'user' ? 'items-end' : 'items-start'}`}
            >
              <div
                className={`max-w-3xl rounded-2xl p-5 shadow-lg ${
                  msg.role === 'user'
                    ? 'bg-gradient-to-r from-indigo-600 via-blue-600 to-indigo-700 text-white rounded-tr-none shadow-indigo-600/25'
                    : msg.isError
                    ? 'bg-rose-950/80 border border-rose-800 text-rose-200 rounded-tl-none'
                    : 'bg-[#0D1528] border border-white/[0.12] text-slate-100 rounded-tl-none backdrop-blur-md shadow-xl'
                }`}
              >
                <div className="flex items-center justify-between text-xs opacity-80 mb-2 font-mono">
                  <span className="font-bold uppercase tracking-wider text-indigo-300">
                    {msg.role === 'user' ? 'Researcher' : 'ResearchMate AI'}
                  </span>
                  <span className="text-slate-400">{msg.timestamp}</span>
                </div>

                <div className="text-xs sm:text-sm leading-relaxed whitespace-pre-wrap font-normal">
                  {msg.content}
                </div>

                {/* Citations Block */}
                {msg.citations && msg.citations.length > 0 && (
                  <div className="mt-5 pt-4 border-t border-white/[0.12]">
                    <h5 className="text-xs font-bold uppercase tracking-wider text-indigo-400 mb-2.5 flex items-center space-x-1.5 font-mono">
                      <FileText className="w-3.5 h-3.5" />
                      <span>Retrieved Source Citations ({msg.citations.length})</span>
                    </h5>
                    <div className="space-y-2">
                      {msg.citations.map((cit, citIdx) => {
                        const isExpanded = expandedCitations[`${msgIdx}-${citIdx}`];
                        return (
                          <div
                            key={citIdx}
                            className="bg-[#0F172A] border border-white/[0.10] rounded-xl p-3 text-xs shadow-sm"
                          >
                            <div
                              onClick={() => toggleCitation(msgIdx, citIdx)}
                              className="flex items-center justify-between cursor-pointer"
                            >
                              <div className="flex items-center space-x-2">
                                <span className="font-bold px-2 py-0.5 rounded-md bg-indigo-500/20 text-indigo-300 border border-indigo-500/35 font-mono">
                                  [Source {cit.source_index}]
                                </span>
                                <span className="font-semibold text-white">
                                  {cit.paper_title}
                                </span>
                                <span className="text-slate-400 font-mono">• Page {cit.page_number}</span>
                              </div>
                              <div className="flex items-center space-x-2">
                                <span className="text-emerald-400 font-mono text-xs font-bold">
                                  {(cit.similarity_score * 100).toFixed(1)}% Match
                                </span>
                                {isExpanded ? (
                                  <ChevronUp className="w-4 h-4 text-slate-400" />
                                ) : (
                                  <ChevronDown className="w-4 h-4 text-slate-400" />
                                )}
                              </div>
                            </div>

                            {isExpanded && (
                              <div className="mt-2.5 pt-2 border-t border-white/[0.08] text-slate-200 bg-[#070B16] p-2.5 rounded-lg italic font-sans border border-white/[0.06]">
                                "{cit.excerpt}"
                              </div>
                            )}
                          </div>
                        );
                      })}
                    </div>
                  </div>
                )}

                {/* Metrics */}
                {msg.metrics && msg.metrics.total_time_ms > 0 && (
                  <div className="mt-3 pt-2 border-t border-white/[0.08] flex items-center space-x-4 text-xs text-indigo-300 font-mono">
                    <span className="flex items-center space-x-1">
                      <Clock className="w-3 h-3 text-violet-400" />
                      <span>Latency: {Math.round(msg.metrics.total_time_ms)}ms</span>
                    </span>
                    <span className="flex items-center space-x-1">
                      <Cpu className="w-3 h-3 text-indigo-400" />
                      <span>Tokens: {msg.metrics.total_tokens}</span>
                    </span>
                  </div>
                )}
              </div>
            </div>
          ))
        )}

        {asking && (
          <div className="flex items-center space-x-2 text-xs text-indigo-200 bg-[#0F172A] p-3 rounded-xl border border-indigo-400/40 w-fit shadow-md">
            <Loader2 className="w-4 h-4 animate-spin text-indigo-400" />
            <span className="font-mono font-medium">Retrieving pgvector chunks and synthesizing grounded answer...</span>
          </div>
        )}
      </div>

      {/* Input Bar */}
      <div className="p-4 border-t border-white/[0.12] bg-[#0D1528]/95 backdrop-blur-md">
        <form onSubmit={handleSend} className="flex items-center space-x-3">
          <input
            type="text"
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="Ask a technical research question across workspace literature..."
            className="flex-1 bg-[#070B16] border border-white/[0.14] rounded-xl px-4 py-3 text-xs sm:text-sm text-white placeholder-slate-400 outline-none focus:border-indigo-400 focus:ring-1 focus:ring-indigo-400 transition"
          />
          <button
            type="submit"
            disabled={asking || !question.trim()}
            className="p-3 rounded-xl bg-gradient-to-r from-indigo-600 via-blue-600 to-violet-600 hover:from-indigo-500 hover:to-violet-500 text-white transition disabled:opacity-40 shadow-lg shadow-indigo-600/25 cursor-pointer"
          >
            <Send className="w-4 h-4" />
          </button>
        </form>
      </div>
    </div>
  );
}
