import React, { useState, useRef } from 'react';
import { useAuth } from '../AuthContext';
import Navbar from '../components/Navbar';
import {
  BookOpen,
  Brain,
  Sparkles,
  ShieldCheck,
  ArrowRight,
  Loader2,
  AlertCircle,
  FileText,
  Search,
  CheckCircle2,
  Cpu,
  Database,
  BarChart3,
  Layers,
  ChevronRight,
  Compass,
} from 'lucide-react';

export default function AuthPage() {
  const { login, register, error, setError } = useAuth();
  const [isRegister, setIsRegister] = useState(false);
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [fullName, setFullName] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);

  const authCardRef = useRef(null);
  const emailInputRef = useRef(null);

  const scrollToAuth = () => {
    if (authCardRef.current) {
      authCardRef.current.scrollIntoView({ behavior: 'smooth' });
      if (emailInputRef.current) {
        setTimeout(() => emailInputRef.current.focus(), 400);
      }
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setIsSubmitting(true);
    try {
      if (isRegister) {
        await register(email, password, fullName);
      } else {
        await login(email, password);
      }
    } catch {
      // Error handled in AuthContext
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-[#080D1A] text-slate-100 flex flex-col font-sans ambient-glow ambient-grid relative selection:bg-cyan-500/25 selection:text-cyan-200">
      {/* Top Sticky Navbar */}
      <Navbar onAuthCtaClick={scrollToAuth} />

      {/* Hero Section */}
      <section id="overview" className="relative pt-12 pb-20 lg:pt-16 lg:pb-28 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-12 lg:gap-8 items-center">
          
          {/* Left Column: Hero Copy & Pipeline Vector Diagram */}
          <div className="lg:col-span-7 space-y-6 text-left">
            
            {/* Pill Announcement */}
            <div className="inline-flex items-center space-x-2 px-3 py-1.5 rounded-full text-xs font-mono bg-cyan-500/15 border border-cyan-500/35 text-cyan-300 shadow-sm shadow-cyan-500/15">
              <span className="w-2 h-2 rounded-full bg-cyan-400 animate-ping"></span>
              <span>Autonomous Literature Intelligence & RAG v2.0</span>
            </div>

            {/* Main Headline */}
            <h1 className="text-4xl sm:text-5xl lg:text-6xl font-extrabold tracking-tight text-white leading-[1.12]">
              Turn Dense Research Papers into{' '}
              <span className="bg-gradient-to-r from-cyan-400 via-sky-300 to-indigo-400 bg-clip-text text-transparent">
                Breakthroughs.
              </span>
            </h1>

            {/* Subtitle */}
            <p className="text-slate-300 text-base sm:text-lg leading-relaxed max-w-2xl font-normal">
              Empower your scientific exploration with <strong className="text-white font-medium">Hybrid OCR</strong>,{' '}
              <strong className="text-cyan-300 font-medium">pgvector</strong> embeddings, grounded multi-paper RAG with page-level citations, and automated cross-corpus research gap synthesis.
            </p>

            {/* SVG Pipeline Diagram */}
            <div className="p-4 sm:p-5 rounded-2xl bg-[#0D1527]/90 border border-white/[0.12] shadow-2xl backdrop-blur-xl">
              <div className="flex items-center justify-between mb-3 text-xs text-slate-300 font-mono">
                <span className="flex items-center space-x-1.5 text-cyan-400 font-semibold">
                  <span className="w-1.5 h-1.5 rounded-full bg-cyan-400"></span>
                  <span>End-to-End Scientific Synthesis Pipeline</span>
                </span>
                <span className="text-[10px] bg-[#080D1A] px-2 py-0.5 rounded-md text-cyan-300 border border-white/[0.08]">1536-dim Vector Space</span>
              </div>

              {/* Responsive SVG Graphic */}
              <div className="w-full overflow-x-auto py-2">
                <svg className="w-full min-w-[520px] h-28" viewBox="0 0 600 110" fill="none">
                  <defs>
                    <linearGradient id="flow-grad" x1="0%" y1="0%" x2="100%" y2="0%">
                      <stop offset="0%" stopColor="#00D2FF" />
                      <stop offset="35%" stopColor="#6366F1" />
                      <stop offset="70%" stopColor="#8B5CF6" />
                      <stop offset="100%" stopColor="#10B981" />
                    </linearGradient>
                  </defs>

                  {/* Flow Path */}
                  <path d="M 60 55 L 540 55" stroke="url(#flow-grad)" strokeWidth="2" strokeDasharray="4 4" className="animate-shimmer" />

                  {/* Node 1: PDF Ingestion */}
                  <g transform="translate(60, 55)">
                    <circle cx="0" cy="0" r="24" fill="#080D1A" stroke="#00D2FF" strokeWidth="2" />
                    <text x="0" y="-30" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontFamily="'Plus Jakarta Sans', sans-serif" fontWeight="700">PDF + OCR</text>
                    <text x="0" y="4" textAnchor="middle" fill="#00D2FF" fontSize="11" fontFamily="'JetBrains Mono', monospace">fitz</text>
                  </g>

                  {/* Arrow 1 */}
                  <polygon points="170,55 160,50 160,60" fill="#6366F1" />

                  {/* Node 2: pgvector Index */}
                  <g transform="translate(220, 55)">
                    <circle cx="0" cy="0" r="24" fill="#080D1A" stroke="#6366F1" strokeWidth="2" />
                    <text x="0" y="-30" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontFamily="'Plus Jakarta Sans', sans-serif" fontWeight="700">pgvector</text>
                    <text x="0" y="4" textAnchor="middle" fill="#818CF8" fontSize="11" fontFamily="'JetBrains Mono', monospace">1536d</text>
                  </g>

                  {/* Arrow 2 */}
                  <polygon points="330,55 320,50 320,60" fill="#8B5CF6" />

                  {/* Node 3: Multi-Paper RAG */}
                  <g transform="translate(380, 55)">
                    <circle cx="0" cy="0" r="24" fill="#080D1A" stroke="#8B5CF6" strokeWidth="2" />
                    <text x="0" y="-30" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontFamily="'Plus Jakarta Sans', sans-serif" fontWeight="700">RAG Engine</text>
                    <text x="0" y="4" textAnchor="middle" fill="#C084FC" fontSize="11" fontFamily="'JetBrains Mono', monospace">LLM</text>
                  </g>

                  {/* Arrow 3 */}
                  <polygon points="490,55 480,50 480,60" fill="#10B981" />

                  {/* Node 4: Citations & Gaps */}
                  <g transform="translate(540, 55)">
                    <circle cx="0" cy="0" r="24" fill="#080D1A" stroke="#10B981" strokeWidth="2" />
                    <text x="0" y="-30" textAnchor="middle" fill="#FFFFFF" fontSize="10" fontFamily="'Plus Jakarta Sans', sans-serif" fontWeight="700">Verified Citations</text>
                    <text x="0" y="4" textAnchor="middle" fill="#34D399" fontSize="11" fontFamily="'JetBrains Mono', monospace">[S1]</text>
                  </g>
                </svg>
              </div>

              {/* Telemetry pill footer */}
              <div className="grid grid-cols-3 gap-2 pt-3 border-t border-white/[0.08] text-center">
                <div>
                  <p className="text-xs font-bold text-white font-mono">250M+</p>
                  <p className="text-[10px] text-slate-300">OpenAlex Works</p>
                </div>
                <div>
                  <p className="text-xs font-bold text-cyan-400 font-mono">100%</p>
                  <p className="text-[10px] text-slate-300">Page Provenance</p>
                </div>
                <div>
                  <p className="text-xs font-bold text-emerald-400 font-mono">0ms</p>
                  <p className="text-[10px] text-slate-300">Cloud Lock-in</p>
                </div>
              </div>
            </div>

            {/* Quick feature highlights */}
            <div className="flex flex-wrap items-center gap-4 text-xs text-slate-300 pt-1">
              <span className="flex items-center space-x-1.5">
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                <span>Local filesystem storage</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <CheckCircle2 className="w-4 h-4 text-cyan-400" />
                <span>PostgreSQL pgvector</span>
              </span>
              <span className="flex items-center space-x-1.5">
                <CheckCircle2 className="w-4 h-4 text-indigo-400" />
                <span>Gemini & OpenAI API compatible</span>
              </span>
            </div>

          </div>

          {/* Right Column: Embedded Glassmorphism Auth Card */}
          <div className="lg:col-span-5 flex justify-center lg:justify-end">
            <div
              ref={authCardRef}
              id="auth-card"
              className="w-full max-w-md p-6 sm:p-8 rounded-2xl bg-[#0D1527] border border-white/[0.14] shadow-2xl backdrop-blur-2xl relative glow-border transition-all"
            >
              {/* Card Header & Tab Switcher */}
              <div className="text-center mb-6">
                <div className="inline-flex p-1 rounded-xl bg-[#080D1A] border border-white/[0.12] mb-4">
                  <button
                    type="button"
                    onClick={() => {
                      setIsRegister(false);
                      setError(null);
                    }}
                    className={`px-4 py-1.5 rounded-lg text-xs font-bold transition-all ${
                      !isRegister
                        ? 'bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 text-white shadow-md'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Sign In
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setIsRegister(true);
                      setError(null);
                    }}
                    className={`px-4 py-1.5 rounded-lg text-xs font-bold transition-all ${
                      isRegister
                        ? 'bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 text-white shadow-md'
                        : 'text-slate-400 hover:text-white'
                    }`}
                  >
                    Create Account
                  </button>
                </div>

                <h3 className="text-xl font-bold text-white tracking-tight">
                  {isRegister ? 'Begin Your Research Journey' : 'Access Research Workspace'}
                </h3>
                <p className="text-xs text-slate-300 mt-1">
                  {isRegister
                    ? 'Create a local researcher profile to organize papers and syntheses.'
                    : 'Sign in to access your indexed literature and RAG studios.'}
                </p>
              </div>

              {/* Error message */}
              {error && (
                <div className="mb-4 p-3 bg-rose-500/15 border border-rose-500/30 rounded-xl flex items-start space-x-2 text-xs text-rose-300 animate-in fade-in">
                  <AlertCircle className="w-4 h-4 text-rose-400 flex-shrink-0 mt-0.5" />
                  <span>{error}</span>
                </div>
              )}

              {/* Auth Form */}
              <form onSubmit={handleSubmit} className="space-y-4">
                {isRegister && (
                  <div>
                    <label className="block text-xs font-semibold text-slate-300 mb-1">
                      Full Name
                    </label>
                    <input
                      type="text"
                      required
                      value={fullName}
                      onChange={(e) => setFullName(e.target.value)}
                      placeholder="Dr. Marie Curie"
                      className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-sm placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition"
                    />
                  </div>
                )}

                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Email Address
                  </label>
                  <input
                    ref={emailInputRef}
                    type="email"
                    required
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    placeholder="researcher@university.edu"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-sm placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition"
                  />
                </div>

                <div>
                  <label className="block text-xs font-semibold text-slate-300 mb-1">
                    Password
                  </label>
                  <input
                    type="password"
                    required
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="••••••••••••"
                    className="w-full px-3.5 py-2.5 rounded-xl bg-[#080D1A] border border-white/[0.12] text-white text-sm placeholder-slate-400 focus:outline-none focus:border-cyan-400 focus:ring-1 focus:ring-cyan-400 transition font-mono"
                  />
                </div>

                <button
                  type="submit"
                  disabled={isSubmitting}
                  className="w-full mt-2 py-2.5 px-4 rounded-xl bg-gradient-to-r from-cyan-500 via-blue-600 to-indigo-600 hover:from-cyan-400 hover:to-indigo-500 text-white font-bold text-sm shadow-lg shadow-cyan-500/25 hover:shadow-cyan-500/40 transition-all duration-200 flex items-center justify-center space-x-2 disabled:opacity-50 cursor-pointer"
                >
                  {isSubmitting ? (
                    <>
                      <Loader2 className="w-4 h-4 animate-spin" />
                      <span>{isRegister ? 'Creating Account...' : 'Authenticating...'}</span>
                    </>
                  ) : (
                    <>
                      <span>{isRegister ? 'Launch Research Studio' : 'Enter Workspace'}</span>
                      <ArrowRight className="w-4 h-4" />
                    </>
                  )}
                </button>
              </form>

              {/* Sub-card footer hint */}
              <div className="mt-5 pt-4 border-t border-white/[0.08] text-center">
                <p className="text-[11px] text-slate-300">
                  {isRegister ? (
                    <>
                      Already have an account?{' '}
                      <button
                        type="button"
                        onClick={() => {
                          setIsRegister(false);
                          setError(null);
                        }}
                        className="text-cyan-400 hover:underline font-bold"
                      >
                        Sign in here
                      </button>
                    </>
                  ) : (
                    <>
                      New to ResearchMate AI?{' '}
                      <button
                        type="button"
                        onClick={() => {
                          setIsRegister(true);
                          setError(null);
                        }}
                        className="text-cyan-400 hover:underline font-bold"
                      >
                        Create an account
                      </button>
                    </>
                  )}
                </p>
              </div>

            </div>
          </div>

        </div>
      </section>

      {/* Below-the-Fold Bento Grid Feature Showcase */}
      <section id="features" className="py-20 bg-[#0D1527]/70 border-t border-white/[0.10] relative">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          
          <div className="text-center max-w-3xl mx-auto mb-16">
            <span className="text-xs font-mono uppercase tracking-widest text-cyan-400 font-bold">
              Engineered for Scientific Rigor
            </span>
            <h2 className="text-3xl sm:text-4xl font-extrabold text-white mt-2 tracking-tight">
              An End-to-End AI Copilot for Modern Researchers
            </h2>
            <p className="text-slate-300 text-sm sm:text-base mt-3">
              Built on local vector indexing, high-accuracy multi-modal text extraction, and strict provenance verification to eliminate hallucination in scholarly writing.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
            
            {/* Bento Card 1: Hybrid PDF & OCR */}
            <div className="p-6 rounded-2xl bg-[#131D35] border border-white/[0.12] flex flex-col justify-between group hover:border-cyan-400/50 hover:bg-[#182645] transition-all shadow-xl">
              <div>
                <div className="w-12 h-12 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400 mb-5 group-hover:scale-110 transition-transform shadow-sm shadow-cyan-500/10">
                  <FileText className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-white mb-2">Hybrid PDF & OCR</h3>
                <p className="text-xs text-slate-300 leading-relaxed">
                  PyMuPDF fast digital parsing with automatic Tesseract OCR fallback for scanned figures, equation plates, and older archived manuscripts.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-white/[0.08] flex items-center justify-between text-[11px] font-mono text-cyan-300 font-semibold">
                <span>500-token chunks</span>
                <span>PyMuPDF + OCR</span>
              </div>
            </div>

            {/* Bento Card 2: Grounded Citations */}
            <div className="p-6 rounded-2xl bg-[#131D35] border border-white/[0.12] flex flex-col justify-between group hover:border-indigo-400/50 hover:bg-[#182645] transition-all shadow-xl">
              <div>
                <div className="w-12 h-12 rounded-xl bg-indigo-500/15 border border-indigo-500/30 flex items-center justify-center text-indigo-400 mb-5 group-hover:scale-110 transition-transform shadow-sm shadow-indigo-500/10">
                  <Brain className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-white mb-2">Grounded Citations</h3>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Every answer embeds verified <code className="text-indigo-300 font-mono font-bold">[Source N]</code> tags linking back to exact page numbers, snippet text, and cosine similarity scores.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-white/[0.08] flex items-center justify-between text-[11px] font-mono text-indigo-300 font-semibold">
                <span>Zero Hallucination</span>
                <span>Page-Aware</span>
              </div>
            </div>

            {/* Bento Card 3: OpenAlex Discovery */}
            <div className="p-6 rounded-2xl bg-[#131D35] border border-white/[0.12] flex flex-col justify-between group hover:border-purple-400/50 hover:bg-[#182645] transition-all shadow-xl">
              <div>
                <div className="w-12 h-12 rounded-xl bg-purple-500/15 border border-purple-500/30 flex items-center justify-center text-purple-400 mb-5 group-hover:scale-110 transition-transform shadow-sm shadow-purple-500/10">
                  <Search className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-white mb-2">OpenAlex Discovery</h3>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Search across 250M+ peer-reviewed works worldwide. Reconstruct full abstracts from inverted indices and ingest papers into your workspace with 1 click.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-white/[0.08] flex items-center justify-between text-[11px] font-mono text-purple-300 font-semibold">
                <span>OpenAlex Catalog</span>
                <span>1-Click Import</span>
              </div>
            </div>

            {/* Bento Card 4: Quantitative Benchmarks */}
            <div className="p-6 rounded-2xl bg-[#131D35] border border-white/[0.12] flex flex-col justify-between group hover:border-emerald-400/50 hover:bg-[#182645] transition-all shadow-xl">
              <div>
                <div className="w-12 h-12 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400 mb-5 group-hover:scale-110 transition-transform shadow-sm shadow-emerald-500/10">
                  <BarChart3 className="w-6 h-6" />
                </div>
                <h3 className="text-lg font-bold text-white mb-2">Scientific Benchmarks</h3>
                <p className="text-xs text-slate-300 leading-relaxed">
                  Evaluate retrieval precision, recall, F1, citation validity, latency telemetry, and compute cost comparisons against baseline review methodologies.
                </p>
              </div>
              <div className="mt-6 pt-4 border-t border-white/[0.08] flex items-center justify-between text-[11px] font-mono text-emerald-300 font-semibold">
                <span>IR Precision / F1</span>
                <span>Audit Logs</span>
              </div>
            </div>

          </div>

        </div>
      </section>

      {/* Architecture Highlights Section */}
      <section id="architecture" className="py-20 max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 w-full">
        <div className="p-8 sm:p-10 rounded-3xl bg-[#0D1527]/90 border border-white/[0.12] backdrop-blur-2xl shadow-2xl">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            
            <div className="lg:col-span-5 space-y-4">
              <span className="text-xs font-mono text-cyan-400 uppercase tracking-wider font-bold">
                Architecture & Privacy
              </span>
              <h3 className="text-2xl sm:text-3xl font-extrabold text-white tracking-tight">
                Self-Contained Local Storage with High-Speed Vector Math
              </h3>
              <p className="text-xs sm:text-sm text-slate-300 leading-relaxed">
                Your research PDFs never touch third-party cloud object stores. Documents reside directly on your local filesystem under <code className="text-cyan-300 font-mono">backend/uploads/</code>, while chunk vectors are indexed directly inside local <strong className="text-white">PostgreSQL with pgvector</strong>.
              </p>
              <div className="pt-2 space-y-2 text-xs text-slate-200">
                <div className="flex items-center space-x-2">
                  <Database className="w-4 h-4 text-cyan-400" />
                  <span>PostgreSQL 16 + pgvector cosine similarity index</span>
                </div>
                <div className="flex items-center space-x-2">
                  <Cpu className="w-4 h-4 text-indigo-400" />
                  <span>Gemini 2.5 Flash / OpenAI GPT-4o-mini async synthesis</span>
                </div>
                <div className="flex items-center space-x-2">
                  <ShieldCheck className="w-4 h-4 text-emerald-400" />
                  <span>Strict multi-workspace isolation via foreign keys</span>
                </div>
              </div>
            </div>

            <div className="lg:col-span-7 bg-[#080D1A] p-5 rounded-2xl border border-white/[0.12] font-mono text-xs text-slate-200 overflow-x-auto shadow-xl">
              <div className="flex items-center justify-between pb-3 border-b border-white/[0.12] text-slate-400 text-[11px]">
                <div className="flex items-center space-x-2">
                  <span className="w-2.5 h-2.5 rounded-full bg-rose-500"></span>
                  <span className="w-2.5 h-2.5 rounded-full bg-amber-500"></span>
                  <span className="w-2.5 h-2.5 rounded-full bg-emerald-500"></span>
                  <span className="ml-2 text-slate-300 font-semibold">system_architecture.py</span>
                </div>
                <span className="text-cyan-400 font-bold">FastAPI + pgvector</span>
              </div>
              <pre className="mt-3 text-[11px] leading-relaxed text-slate-200">
{`# 1. Page-Aware Document Indexing
chunks = split_pdf_pages(pdf_bytes, target_chunk_size=500)
vectors = await generate_embeddings([c.text for c in chunks])  # 1536-dim

# 2. pgvector Cosine Distance Search
result = await db.execute(
    select(PaperChunk)
    .where(PaperChunk.paper_id.in_(selected_paper_ids))
    .order_by(PaperChunk.embedding.cosine_distance(query_vector))
    .limit(top_k)
)

# 3. Grounded Synthesis with Verified Citations
prompt = build_citation_grounded_prompt(user_question, context_chunks)
completion = await llm_client.generate_chat_completion(prompt)
verify_provenance_citations(completion.answer, context_chunks)`}
              </pre>
            </div>

          </div>
        </div>
      </section>

      {/* Footer */}
      <footer className="mt-auto border-t border-white/[0.12] bg-[#0A1020] py-8 text-center text-xs text-slate-300">
        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between space-y-4 sm:space-y-0">
          <div className="flex items-center space-x-2">
            <span className="font-bold text-white">ResearchMate AI</span>
            <span>— Autonomous Scientific Literature & Discovery</span>
          </div>
          <div className="flex items-center space-x-4 text-cyan-300 font-mono">
            <span>FastAPI 3.12</span>
            <span>•</span>
            <span>PostgreSQL pgvector</span>
            <span>•</span>
            <span>React + Vite</span>
          </div>
        </div>
      </footer>

    </div>
  );
}
