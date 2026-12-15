export interface User {
  id: string;
  email: string;
  full_name: string;
  role: string;
  created_at: string;
}

export interface Workspace {
  id: string;
  name: string;
  description?: string | null;
  domain?: string | null;
  created_at: string;
  updated_at: string;
  document_count: number;
}

export interface WorkspaceOverview {
  workspace: Workspace;
  total_papers: number;
  processed_papers: number;
  processing_papers: number;
  failed_papers: number;
  analyzed_papers: number;
  comparisons_count: number;
  gaps_count: number;
  reviews_count: number;
  conversations_count: number;
  research_topics: string[];
  recent_papers: Array<{
    id: string;
    filename: string;
    title: string;
    page_count: number;
    processing_status: string;
    processing_progress: number;
    upload_date: string;
    has_analysis: boolean;
  }>;
  recent_activity: Array<{
    type: string;
    title: string;
    status: string;
    timestamp: string;
  }>;
  research_insights: string[];
}

export interface DocumentMetadata {
  title: string;
  authors: string[];
  publication_year?: number | null;
  abstract?: string | null;
  keywords: string[];
  research_domain?: string | null;
  tables_count: number;
  extracted_tables: Array<{
    page_number: number;
    table_index: number;
    rows_count: number;
    markdown: string;
  }>;
  headings: Array<{ page_number: number; heading: string }>;
}

export interface DocumentItem {
  id: string;
  workspace_id: string;
  filename: string;
  file_size_bytes: number;
  page_count: number;
  processing_status: 'queued' | 'processing' | 'completed' | 'failed';
  processing_stage: string;
  processing_progress: number;
  error_message?: string | null;
  ocr_used: number;
  upload_date: string;
  processed_at?: string | null;
  doc_metadata?: DocumentMetadata | null;
  has_analysis: boolean;
  chunk_count: number;
}

export interface DocumentPreview {
  id: string;
  filename: string;
  title: string;
  page_count: number;
  pages: Array<{ page_number: number; text: string }>;
  tables: Array<{ page_number: number; table_index: number; rows_count: number; markdown: string }>;
}

export interface SourceCitation {
  section: string;
  claim: string;
  page_number?: number | null;
  quote: string;
}

export interface ResearchAnalysis {
  id: string;
  document_id: string;
  paper_info: {
    title: string;
    authors: string[];
    publication_year?: number | null;
    abstract: string;
    research_domain: string;
    keywords: string[];
  };
  research_objectives: {
    research_problem: string;
    problem_statement: string;
    research_motivation: string;
    research_objectives: string[];
  };
  methodology: {
    methodology: string;
    algorithms: string[];
    models: string[];
    datasets: string[];
    experimental_setup: string;
    evaluation_metrics: string[];
  };
  research_findings: {
    main_findings: string[];
    experimental_results: string;
    important_observations: string[];
    strengths: string[];
    limitations: string[];
    future_scope: string[];
  };
  source_citations: SourceCitation[];
  model_used: string;
  created_at: string;
  updated_at: string;
}

export interface NumericMetricSeries {
  metric_name: string;
  dataset_or_context: string;
  points: Array<{
    paper_title: string;
    document_id: string;
    value: number;
    unit: string;
    page_number?: number | null;
  }>;
}

export interface PaperComparison {
  id: string;
  workspace_id: string;
  title: string;
  document_ids: string[];
  comparison_data: {
    title: string;
    side_by_side_profiles: Array<{
      document_id: string;
      paper_title: string;
      research_objective: string;
      problem_statement: string;
      methodology: string;
      algorithms_and_models: string[];
      datasets: string[];
      experimental_setup: string;
      evaluation_metrics: string[];
      reported_results: string;
      strengths: string[];
      limitations: string[];
      future_directions: string[];
    }>;
    comparison_table: Array<{
      dimension: string;
      values_by_paper: Record<string, string>;
      synthesis_note: string;
    }>;
    common_methodologies: string[];
    experimental_differences: string[];
    dataset_comparisons: string[];
    results_comparison: string;
    conflicting_findings: Array<{
      topic: string;
      description: string;
      papers_involved: string[];
      evidence: string;
    }>;
    advantages_and_disadvantages: Array<{
      paper?: string;
      advantages?: string[];
      disadvantages?: string[];
    }>;
    numeric_metrics: NumericMetricSeries[];
    overall_comparative_synthesis: string;
  };
  model_used: string;
  created_at: string;
}

export interface ResearchGap {
  id: string;
  workspace_id: string;
  batch_id: string;
  document_ids: string[];
  gap_title: string;
  gap_type: 'explicit_limitation' | 'ai_inferred_opportunity';
  detailed_explanation: string;
  supporting_papers: Array<{ document_id: string; paper_title: string }>;
  evidence: Array<{
    document_id: string;
    paper_title: string;
    page_number?: number | null;
    quote: string;
    evidence_kind: string;
  }>;
  related_limitations: string[];
  why_it_matters: string;
  potential_research_questions: string[];
  possible_research_directions: string[];
  model_used: string;
  created_at: string;
}

export interface LiteratureReview {
  id: string;
  workspace_id: string;
  title: string;
  topic: string;
  scope: string;
  document_ids: string[];
  sections: Record<string, string>;
  citations_used: Array<{
    document_id: string;
    paper_title: string;
    pages_referenced: number[];
    citation_label: string;
  }>;
  unsupported_claims: string[];
  model_used: string;
  created_at: string;
  updated_at: string;
}

export interface Citation {
  id: string;
  document_id: string;
  document_title: string;
  page_number: number;
  chunk_id: string;
  excerpt: string;
  relevance_score: number;
}

export interface ChatMessage {
  id: string;
  conversation_id: string;
  role: 'user' | 'assistant';
  content: string;
  model_used?: string | null;
  created_at: string;
  citations: Citation[];
}

export interface Conversation {
  id: string;
  workspace_id: string;
  title: string;
  selected_document_ids: string[];
  created_at: string;
  updated_at: string;
  messages: ChatMessage[];
}

export interface KnowledgeEntity {
  id: string;
  name: string;
  entity_type: string;
  document_id?: string | null;
  description?: string | null;
  evidence: Array<{
    document_id?: string;
    paper_title?: string;
    page_number?: number | null;
    quote?: string;
  }>;
}

export interface KnowledgeRelationship {
  id: string;
  source_entity_id: string;
  target_entity_id: string;
  relationship_type: string;
  document_id: string;
  evidence_quote?: string | null;
  page_number?: number | null;
}

export interface KnowledgeGraphData {
  workspace_id: string;
  entities: KnowledgeEntity[];
  relationships: KnowledgeRelationship[];
}

export interface LLMStatus {
  provider: string;
  model: string;
  configured: boolean;
  embedding_provider: string;
  embedding_model: string;
  supported_providers: string[];
  temperature: number;
  max_tokens: number;
  chunk_size_tokens: number;
  chunk_overlap_tokens: number;
  rag_top_k: number;
  max_upload_size_mb: number;
}
