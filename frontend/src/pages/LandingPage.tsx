import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import { motion } from 'framer-motion';
import {
  ArrowRight,
  BookOpen,
  Compass,
  Cpu,
  Database,
  FileSearch,
  GitCompare,
  Layers,
  MessageSquareText,
  Network,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useAuth } from '../context/AuthContext';
import { Badge, Button, Card } from '../components/ui/DesignSystem';

const PREVIEW_TABS = [
  {
    id: 'extraction',
    label: '01 · Extraction',
    eyebrow: 'STRUCTURED PAPER INTELLIGENCE',
    title: 'Multi-Agent Scientific Retrieval (2025)',
    bullets: [
      { label: 'Methodology', value: 'SciBERT bi-encoder + citation graph expansion' },
      { label: 'Benchmarks', value: 'SciFact (91.2% F1), QASPER (78.6% EM)' },
      { label: 'Limitation', value: 'Evaluated on English computer science corpora [p. 8]' },
    ],
  },
  {
    id: 'comparison',
    label: '02 · Synthesis',
    eyebrow: 'CROSS-PAPER MATRIX',
    title: 'Dense Graph vs. Sparse Reranking',
    bullets: [
      { label: 'Consensus', value: 'Two-stage retrieval outperforms single-pass BM25 (+9.4%)' },
      { label: 'Conflict', value: 'Chunk granularity diverges (450 vs. 200 tokens) [p. 4]' },
      { label: 'Metrics', value: 'Comparable F1 & MRR@10 charted without fabrication' },
    ],
  },
  {
    id: 'gaps',
    label: '03 · Gap Discovery',
    eyebrow: 'COLLECTION-SCOPED OPPORTUNITIES',
    title: 'Explicit Limitations vs. AI-Inferred Gaps',
    bullets: [
      { label: 'Explicit Gap', value: 'Cross-lingual biomedical retrieval remains untested [p. 9]' },
      { label: 'Inferred Opportunity', value: 'Pruned graph + cross-encoder latency frontier' },
      { label: 'Next Question', value: 'Does multilingual pretraining preserve page provenance?' },
    ],
  },
  {
    id: 'rag',
    label: '04 · RAG Citations',
    eyebrow: 'EVIDENCE-GROUNDED ASSISTANT',
    title: 'Hybrid ChromaDB Retrieval + Streaming QA',
    bullets: [
      { label: 'Query', value: '"Which setup achieved the highest SciFact recall?"' },
      { label: 'Retrieved Chunks', value: 'Page 6 (Score 0.91) · Page 7 Table 2 (Score 0.88)' },
      { label: 'Guardrail', value: 'Refuses unsupported claims when corpus lacks evidence' },
    ],
  },
];

const CORE_CAPABILITIES = [
  {
    icon: FileSearch,
    title: 'Intelligent Document Understanding',
    description:
      'PyMuPDF, PDFPlumber, and Tesseract OCR extract text, headings, tables, and scanned pages while preserving exact page provenance.',
    span: 'lg:col-span-2',
  },
  {
    icon: Sparkles,
    title: 'Structured Research Extraction',
    description:
      'Extracts objectives, algorithms, datasets, metrics, strengths, limitations, and verbatim page citations into validated Pydantic schemas.',
    span: 'lg:col-span-1',
  },
  {
    icon: GitCompare,
    title: 'Multi-Paper Comparison',
    description:
      'Synthesizes methodologies, experimental setups, conflicting results, and comparable numeric charts across selected papers.',
    span: 'lg:col-span-1',
  },
  {
    icon: Compass,
    title: 'Research Gap Discovery',
    description:
      'Separates author-reported limitations from AI-inferred collection opportunities with supporting quotes and research questions.',
    span: 'lg:col-span-2',
  },
  {
    icon: BookOpen,
    title: 'Literature Review Studio',
    description:
      'Generates cohesive 11-section thematic or chronological reviews with verified citations, live editing, and DOCX/PDF export.',
    span: 'lg:col-span-1',
  },
  {
    icon: MessageSquareText,
    title: 'Contextual RAG Assistant',
    description:
      'Streaming multi-paper QA grounded in ChromaDB semantic retrieval with hybrid reranking and page-level references.',
    span: 'lg:col-span-1',
  },
  {
    icon: Network,
    title: 'Interactive Knowledge Graph',
    description:
      'Maps papers, authors, algorithms, datasets, findings, and limitations into an inspectable, evidence-linked graph.',
    span: 'lg:col-span-1',
  },
];

const ARCHITECTURE_LAYERS = [
  { num: 'L1', layer: 'Presentation', stack: 'React 18, TypeScript, Tailwind CSS, Framer Motion, Recharts' },
  { num: 'L2', layer: 'Application', stack: 'FastAPI REST APIs, JWT Auth, Rate Limiting, Workspace Isolation' },
  { num: 'L3', layer: 'Document Processing', stack: 'PyMuPDF, PDFPlumber, Tesseract OCR, Token-Aware Chunking' },
  { num: 'L4', layer: 'AI Intelligence', stack: 'Gemini / OpenAI / Groq / Ollama, Pydantic Validation, Hybrid RAG' },
  { num: 'L5', layer: 'Data Storage', stack: 'ChromaDB Vector Store, SQLite / PostgreSQL ORM, PDF Vault' },
  { num: 'L6', layer: 'Research Outputs', stack: 'Structured Profiles, Gap Reports, Knowledge Graphs, DOCX & PDF' },
];

export const LandingPage: React.FC = () => {
  const { user } = useAuth();
  const [activeTabId, setActiveTabId] = useState(PREVIEW_TABS[0].id);
  const activeTab = PREVIEW_TABS.find((t) => t.id === activeTabId) || PREVIEW_TABS[0];

  return (
    <div className="min-h-screen bg-[#FFFFFF] text-[#28243A]">
      {/* Floating Light-Glass Navbar */}
      <header className="sticky top-0 z-30 border-b border-[#E9E2F3] bg-[#FFFFFF]/88 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-3.5">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-[#7047D7] via-[#8C62E8] to-[#E88ABF] text-white font-bold shadow-[0_4px_12px_rgba(112,71,215,0.28)]">
              P
            </div>
            <div>
              <span className="text-base font-bold tracking-tight text-[#28243A]">PAPERWISE</span>
              <span className="font-mono-tech ml-2.5 hidden sm:inline-block rounded-full bg-[#F4EEFF] border border-[#E9E2F3] px-2.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-[#7047D7]">
                Research Intelligence LLM
              </span>
            </div>
          </div>
          <nav aria-label="Landing Navigation" className="flex items-center gap-2 sm:gap-3">
            <a href="#capabilities" className="hidden md:inline-block text-xs font-semibold text-[#817B91] hover:text-[#7047D7] px-3 py-1.5">
              Capabilities
            </a>
            <a href="#workflow" className="hidden md:inline-block text-xs font-semibold text-[#817B91] hover:text-[#7047D7] px-3 py-1.5">
              Workflow
            </a>
            <a href="#architecture" className="hidden md:inline-block text-xs font-semibold text-[#817B91] hover:text-[#7047D7] px-3 py-1.5">
              Architecture
            </a>
            {user ? (
              <Link to="/app/overview">
                <Button size="sm">
                  Open Workspace <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                </Button>
              </Link>
            ) : (
              <>
                <Link to="/auth">
                  <Button variant="secondary" size="sm">Sign in</Button>
                </Link>
                <Link to="/auth?mode=register">
                  <Button size="sm">
                    Get Started <ArrowRight className="h-3.5 w-3.5" aria-hidden="true" />
                  </Button>
                </Link>
              </>
            )}
          </nav>
        </div>
      </header>

      <main>
        {/* Asymmetric Editorial Hero + Interactive Preview Stage */}
        <section className="relative overflow-hidden border-b border-[#E9E2F3] pw-aurora-light">
          <div className="pw-subtle-grid">
            <div className="mx-auto max-w-7xl px-6 py-16 sm:py-24 grid grid-cols-1 lg:grid-cols-12 gap-12 items-center">
              <motion.div
                initial={{ opacity: 0, y: 14 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.35 }}
                className="lg:col-span-6"
              >
                <div className="inline-flex items-center gap-2 rounded-full border border-[#E9E2F3] bg-[#FFFFFF]/90 px-3.5 py-1 text-xs font-medium text-[#7047D7] shadow-xs mb-6">
                  <span className="h-2 w-2 rounded-full bg-[#E88ABF]" />
                  <span>Transforming Research Papers into Research Intelligence</span>
                </div>

                <h1 className="font-editorial text-4xl sm:text-5xl lg:text-[54px] font-semibold tracking-tight text-[#28243A] leading-[1.07]">
                  Don&apos;t Just Read Research.{' '}
                  <span className="bg-gradient-to-r from-[#7047D7] via-[#8C62E8] to-[#E88ABF] bg-clip-text text-transparent">
                    Understand It. Connect It.
                  </span>{' '}
                  Discover What&apos;s Next.
                </h1>

                <p className="mt-6 max-w-xl text-base text-[#817B91] leading-relaxed">
                  An LLM-first academic intelligence workspace. Ingest multi-page PDFs, extract
                  structured methodologies, compare experimental metrics, uncover collection-scoped
                  research gaps, and synthesize citation-grounded literature reviews.
                </p>

                <div className="mt-8 flex flex-wrap items-center gap-3">
                  <Link to={user ? '/app/overview' : '/auth?mode=register'}>
                    <Button size="lg">
                      Launch Intelligence Studio <ArrowRight className="h-4 w-4" aria-hidden="true" />
                    </Button>
                  </Link>
                  <a href="#workflow">
                    <Button variant="secondary" size="lg">
                      Inspect Architecture
                    </Button>
                  </a>
                </div>

                <div className="mt-8 flex flex-wrap items-center gap-x-6 gap-y-2 text-xs text-[#817B91]">
                  <span className="flex items-center gap-1.5">
                    <Database className="h-3.5 w-3.5 text-[#7047D7]" aria-hidden="true" />
                    ChromaDB + Sentence Transformers
                  </span>
                  <span className="flex items-center gap-1.5">
                    <Cpu className="h-3.5 w-3.5 text-[#8C62E8]" aria-hidden="true" />
                    Gemini · OpenAI · Groq · Ollama
                  </span>
                  <span className="flex items-center gap-1.5">
                    <ShieldCheck className="h-3.5 w-3.5 text-[#E88ABF]" aria-hidden="true" />
                    Page-Level Grounding
                  </span>
                </div>
              </motion.div>

              {/* Interactive Light-Glass Intelligence Stage */}
              <motion.div
                initial={{ opacity: 0, y: 18 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.4, delay: 0.08 }}
                className="lg:col-span-6"
              >
                <div className="pw-glass-light rounded-2xl p-5 sm:p-6">
                  <div className="flex items-center justify-between border-b border-[#E9E2F3] pb-3.5 mb-4">
                    <div className="flex items-center gap-2">
                      <span className="h-2.5 w-2.5 rounded-full bg-[#E88ABF]" />
                      <span className="h-2.5 w-2.5 rounded-full bg-[#8C62E8]" />
                      <span className="h-2.5 w-2.5 rounded-full bg-[#7047D7]" />
                      <span className="font-mono-tech ml-2 text-[11px] font-medium text-[#817B91]">
                        paperwise://intelligence-preview
                      </span>
                    </div>
                    <Badge tone="purple">Live Architecture</Badge>
                  </div>

                  {/* Interactive Tab Switcher */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-1.5 rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] p-1 mb-5" role="tablist">
                    {PREVIEW_TABS.map((tab) => (
                      <button
                        key={tab.id}
                        type="button"
                        role="tab"
                        aria-selected={activeTabId === tab.id}
                        onClick={() => setActiveTabId(tab.id)}
                        className={`rounded-lg px-2.5 py-2 text-[11px] font-semibold transition-all ${
                          activeTabId === tab.id
                            ? 'bg-[#FFFFFF] text-[#7047D7] shadow-xs border border-[#E9E2F3]'
                            : 'text-[#817B91] hover:text-[#28243A]'
                        }`}
                      >
                        {tab.label}
                      </button>
                    ))}
                  </div>

                  {/* Stage Content */}
                  <motion.div
                    key={activeTab.id}
                    initial={{ opacity: 0, y: 6 }}
                    animate={{ opacity: 1, y: 0 }}
                    transition={{ duration: 0.2 }}
                    className="rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] p-5"
                  >
                    <span className="font-mono-tech text-[10px] font-semibold tracking-[0.16em] text-[#7047D7]">
                      {activeTab.eyebrow}
                    </span>
                    <h2 className="font-editorial mt-1 text-xl font-semibold text-[#28243A]">
                      {activeTab.title}
                    </h2>
                    <div className="mt-4 space-y-2.5">
                      {activeTab.bullets.map((b) => (
                        <div
                          key={b.label}
                          className="flex flex-col sm:flex-row sm:items-center justify-between gap-1 rounded-xl bg-[#FAF8FF] border border-[#E9E2F3] px-3.5 py-2.5 text-xs"
                        >
                          <span className="font-semibold text-[#7047D7] shrink-0">{b.label}</span>
                          <span className="text-[#28243A] sm:text-right">{b.value}</span>
                        </div>
                      ))}
                    </div>
                  </motion.div>
                </div>
              </motion.div>
            </div>
          </div>
        </section>

        {/* Asymmetric Capability Bento */}
        <section id="capabilities" className="mx-auto max-w-7xl px-6 py-20">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
            <div className="max-w-2xl">
              <span className="font-mono-tech text-[11px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                Core Intelligence Modules
              </span>
              <h2 className="font-editorial mt-2 text-3xl sm:text-4xl font-semibold tracking-tight text-[#28243A]">
                Built for deep scholarly reasoning, not generic summaries
              </h2>
            </div>
            <p className="max-w-sm text-sm text-[#817B91]">
              Every module enforces Pydantic validation, page citations, and strict workspace isolation.
            </p>
          </div>

          <div className="mt-10 grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
            {CORE_CAPABILITIES.map((cap, idx) => {
              const Icon = cap.icon;
              return (
                <Card
                  key={cap.title}
                  className={`${cap.span} group hover:border-[#8C62E8] transition-all duration-200 flex flex-col justify-between`}
                >
                  <div>
                    <div className="flex items-center justify-between">
                      <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#F4EEFF] to-[#FFF0F7] border border-[#E9E2F3] text-[#7047D7]">
                        <Icon className="h-5 w-5" aria-hidden="true" />
                      </div>
                      <span className="font-mono-tech text-[11px] text-[#817B91]">
                        0{idx + 1}
                      </span>
                    </div>
                    <h3 className="mt-4 text-base font-semibold text-[#28243A] group-hover:text-[#7047D7] transition-colors">
                      {cap.title}
                    </h3>
                    <p className="mt-2 text-sm text-[#817B91] leading-relaxed">{cap.description}</p>
                  </div>
                </Card>
              );
            })}
          </div>
        </section>

        {/* Workflow */}
        <section id="workflow" className="border-y border-[#E9E2F3] bg-[#FAF8FF] py-20">
          <div className="mx-auto max-w-7xl px-6">
            <div className="text-center max-w-2xl mx-auto">
              <Badge tone="pink">Intelligence Pipeline</Badge>
              <h2 className="font-editorial mt-3 text-3xl sm:text-4xl font-semibold tracking-tight text-[#28243A]">
                From raw academic PDFs to verifiable discovery
              </h2>
            </div>
            <div className="mt-12 grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
              {[
                {
                  step: '01',
                  title: 'Ingest & OCR',
                  desc: 'PyMuPDF, PDFPlumber, and Tesseract OCR extract text, headings, tables, and page boundaries.',
                },
                {
                  step: '02',
                  title: 'Chunk & Embed',
                  desc: 'Token-aware overlapping chunks are embedded with Sentence Transformers into isolated ChromaDB collections.',
                },
                {
                  step: '03',
                  title: 'Synthesize & Discover',
                  desc: 'LLMs extract methodologies, compare metrics, build knowledge graphs, and surface collection gaps.',
                },
                {
                  step: '04',
                  title: 'Review & Export',
                  desc: 'Stream RAG answers with page citations, edit 11-section reviews, and export DOCX, PDF, or Markdown.',
                },
              ].map((item) => (
                <Card key={item.step} className="bg-[#FFFFFF] relative overflow-hidden">
                  <span className="font-mono-tech text-xs font-bold tracking-widest text-[#7047D7]">
                    STAGE {item.step}
                  </span>
                  <h3 className="mt-2 text-base font-semibold text-[#28243A]">{item.title}</h3>
                  <p className="mt-2 text-sm text-[#817B91] leading-relaxed">{item.desc}</p>
                </Card>
              ))}
            </div>
          </div>
        </section>

        {/* 6-Layer Architecture */}
        <section id="architecture" className="mx-auto max-w-7xl px-6 py-20">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-10 items-start">
            <div className="lg:col-span-5">
              <span className="font-mono-tech text-[11px] font-semibold uppercase tracking-[0.16em] text-[#7047D7]">
                System Blueprint
              </span>
              <h2 className="font-editorial mt-2 text-3xl sm:text-4xl font-semibold tracking-tight text-[#28243A]">
                Six-layer modular intelligence stack
              </h2>
              <p className="mt-3 text-sm text-[#817B91] leading-relaxed">
                Clean separation across presentation, FastAPI orchestration, document extraction,
                provider-independent LLM reasoning, vector/relational persistence, and research exports.
              </p>
              <div className="mt-6 flex flex-wrap gap-2">
                {[
                  'React + TypeScript',
                  'Tailwind CSS v4',
                  'FastAPI',
                  'Pydantic v2',
                  'SQLAlchemy',
                  'ChromaDB',
                  'Sentence Transformers',
                  'PyMuPDF & PDFPlumber',
                  'Tesseract OCR',
                ].map((tech) => (
                  <span
                    key={tech}
                    className="font-mono-tech rounded-lg border border-[#E9E2F3] bg-[#FAF8FF] px-3 py-1 text-[11px] font-medium text-[#28243A]"
                  >
                    {tech}
                  </span>
                ))}
              </div>
            </div>
            <div className="lg:col-span-7 space-y-3">
              {ARCHITECTURE_LAYERS.map((row) => (
                <div
                  key={row.layer}
                  className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-2 rounded-xl border border-[#E9E2F3] bg-[#FFFFFF] px-5 py-3.5 hover:border-[#8C62E8] transition-colors"
                >
                  <div className="flex items-center gap-3">
                    <span className="font-mono-tech flex h-7 w-7 items-center justify-center rounded-lg bg-[#F4EEFF] text-[11px] font-bold text-[#7047D7]">
                      {row.num}
                    </span>
                    <div className="flex items-center gap-2">
                      <Layers className="h-4 w-4 text-[#8C62E8] shrink-0" aria-hidden="true" />
                      <span className="text-sm font-semibold text-[#28243A]">{row.layer}</span>
                    </div>
                  </div>
                  <span className="text-xs text-[#817B91]">{row.stack}</span>
                </div>
              ))}
            </div>
          </div>
        </section>

        {/* CTA */}
        <section className="border-t border-[#E9E2F3] bg-gradient-to-r from-[#F4EEFF] via-[#FAF8FF] to-[#FFF0F7] py-16">
          <div className="mx-auto max-w-4xl px-6 text-center">
            <h2 className="font-editorial text-3xl sm:text-4xl font-semibold text-[#28243A]">
              Turn your PDF archive into a living research intelligence graph
            </h2>
            <p className="mt-3 text-sm text-[#817B91]">
              Create a workspace, upload academic papers, and explore verified synthesis across your corpus.
            </p>
            <div className="mt-7">
              <Link to={user ? '/app/overview' : '/auth?mode=register'}>
                <Button size="lg">
                  Enter PAPERWISE Studio <ArrowRight className="h-4 w-4" aria-hidden="true" />
                </Button>
              </Link>
            </div>
          </div>
        </section>
      </main>

      <footer className="border-t border-[#E9E2F3] bg-[#FFFFFF] py-8">
        <div className="mx-auto flex max-w-7xl flex-col sm:flex-row items-center justify-between gap-4 px-6 text-xs text-[#817B91]">
          <span className="font-semibold text-[#28243A]">
            PAPERWISE — Transforming Research Papers into Research Intelligence.
          </span>
          <span>Light-Theme Research Intelligence Platform · Provider-Independent LLM Engine</span>
        </div>
      </footer>
    </div>
  );
};
