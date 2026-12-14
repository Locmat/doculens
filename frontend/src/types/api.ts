export type SearchMode = "hybrid" | "semantic" | "lexical";

export interface EtlRunSummary {
  id: number;
  started_at: string;
  docs_processed: number;
  docs_inserted: number;
  docs_updated: number;
  docs_skipped_unchanged: number;
  chunks_indexed: number;
  duration_ms: number;
  status: string;
}

export interface StatsResponse {
  total_documents: number;
  total_chunks: number;
  embedding_dim: number;
  categories: string[];
  total_queries: number;
  avg_latency_ms: number;
  last_etl_run: EtlRunSummary | null;
}

export interface DocumentSummary {
  id: number;
  slug: string;
  title: string;
  category: string;
  law_reference: string;
  effective_date: string;
  source_url: string;
  chunk_count: number;
  content_hash: string;
  updated_at: string;
}

export interface SearchHit {
  chunk_id: number;
  document_slug: string;
  document_title: string;
  category: string;
  law_reference: string;
  effective_date: string;
  source_url: string;
  section_title: string;
  content: string;
  excerpt: string;
  matched_terms: string[];
  rrf_score: number;
  semantic_score: number;
  lexical_score: number;
}

export interface SearchResponse {
  query: string;
  mode: SearchMode;
  category: string | null;
  total_hits: number;
  latency_ms: number;
  hits: SearchHit[];
}
