import type { components } from "./schema";
export type Review = components["schemas"]["Review"];
export const base = import.meta.env.VITE_API_BASE || "/api/v1";
export async function request(path: string, body?: unknown) {
  const res = await fetch(
    base + path,
    body === undefined
      ? {}
      : {
          method: "POST",
          headers:
            body instanceof FormData
              ? {}
              : { "Content-Type": "application/json" },
          body: body instanceof FormData ? body : JSON.stringify(body),
        },
  );
  if (!res.ok) {
    let detail = await res.text();
    try {
      const error = JSON.parse(detail).detail;
      detail =
        typeof error === "string" ? error : "Vui lòng kiểm tra dữ liệu nhập";
    } catch {}
    throw Error(detail || "Không thể kết nối Backend");
  }
  return res;
}
export async function api<T = any>(path: string, body?: unknown): Promise<T> {
  return (await request(path, body)).json();
}
export type Total = {
  total: number | null;
  valid: number;
  pillars: Record<string, number | null>;
};
export type Doc = {
  rubric: string;
  ocr_status: string;
  id: string;
  company: string;
  company_name?: string | null;
  industry_source?: string | null;
  source_id: string;
  year: number;
  run: string;
  industry: string;
  machine: Total;
  reviewed: Total;
  count: number;
  pages: number;
  hits: number;
  positive: number;
  version: string;
  state: string;
  created: string;
};
export type Spec = { name: string; question: string; levels: string[] };
export type Dashboard = {
  documents: Doc[];
  runs: { id: string; created: string; errors: string }[];
  indicators: Record<string, Spec>;
  pillars: Record<string, string>;
  weights: any[];
  exports: any[];
  ballots: any[];
  rubric: string;
};
export type Props = {
  identify: () => void;
  selectRun: (id: string) => void;
  data: Dashboard;
  docs: Doc[];
  user: string;
  run: string;
  open: (d: Doc, tab?: string) => void;
  go: (tab: string) => void;
  refresh: () => Promise<void>;
  notice: (s: string) => void;
};
export { fmt, when, label } from "./format";
export function localDownload(blob: Blob, name: string) {
  const link = document.createElement("a");
  link.download = name;
  link.href = URL.createObjectURL(blob);
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 2000);
}
