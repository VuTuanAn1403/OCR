import type { Doc, Props } from "../api";
export type Locator = {
  id: string;
  page: number;
  raw: string;
  bbox?: number[] | null;
  sources?: unknown;
  unit?: unknown;
  cells?: unknown[];
};
type Evidence = {
  id: string;
  page: number;
  value: number;
  review: boolean;
  row: Locator;
};
type Hint = { score: number | null; reason: string; evidence: Evidence[] };
export type Report = Doc & {
  coverage_token?: string;
  review_regions?: { id: string; page: number; message: string }[];
  run_revision: number;
  expert_sources: Record<string, Locator[]>;
  sha: string;
  has_pdf: boolean;
  receipt: string;
  n_rows: number;
  warning_count: number;
  history: unknown[];
  warnings: number;
  weights: {
    a: Record<string, number>;
    e: Record<string, number>;
    w: Record<string, number>;
    source: string;
  };
  scores: Record<string, Hint>;
  decisions: Record<
    string,
    {
      score: number | null;
      reason: string;
      reviewer: string;
      event: string;
      row_version: number;
      transcription: string | null;
    }
  >;
};
export type View = Props & {
  report: Report;
  select: (id: string) => void;
  review: (code?: string, tab?: string, evidence?: string) => void;
};
