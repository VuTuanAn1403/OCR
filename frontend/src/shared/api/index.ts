import type { components as Cpu } from "./cpu";
import { queues } from "./drafts";
import { createContext, useContext } from "react";
import type { components } from "./schema";
export type Review = components["schemas"]["Review"];
const base = import.meta.env.VITE_API_BASE || "/api/v1";
export const cpuDemo = import.meta.env.MODE === "cpu";
export const phase2 = cpuDemo || import.meta.env.MODE === "phase2";
const contract = phase2 ? "dti-2" : "dti-1.5";

// A delayed callback must never send its next request as a different reviewer.
export function createClient(viewer: string) {
  let active = true;
  let upgrade = "";
  const listeners = new Set<() => void>();
  function stopUpgrade(message: string): never {
    upgrade = message;
    listeners.forEach((listener) => listener());
    throw Object.assign(Error(message), {
      status: 409,
      code: "CLIENT_UPGRADE_REQUIRED",
    });
  }
  function checkSession() {
    if (!active) throw Error("Phiên duyệt đã thay đổi.");
    if (upgrade)
      throw Object.assign(Error(upgrade), {
        status: 409,
        code: "CLIENT_UPGRADE_REQUIRED",
      });
  }
  async function request(
    path: string,
    body?: unknown,
    method?: "PUT",
    revision?: number,
  ) {
    checkSession();
    const headers = new Headers({ "X-Client-Contract": contract });
    if (revision !== undefined)
      headers.set("If-Match", JSON.stringify(String(revision)));
    if (viewer) headers.set("X-DTI-Reviewer", encodeURIComponent(viewer));
    const upload = body instanceof FormData;
    if (body !== undefined && !upload)
      headers.set("Content-Type", "application/json");
    const res = await fetch(base + path, {
      method: method ?? (body === undefined ? "GET" : "POST"),
      headers,
      cache: "no-store",
      body: upload ? body : JSON.stringify(body),
    });
    checkSession();
    if (!res.ok) {
      let detail = await res.text();
      let code = "";
      try {
        const payload = JSON.parse(detail);
        code = payload.code ?? "";
        const error = payload.detail;
        detail =
          typeof error === "string" ? error : "Vui lòng kiểm tra dữ liệu nhập";
      } catch {}
      if (code === "CLIENT_UPGRADE_REQUIRED") stopUpgrade(detail);
      throw Object.assign(Error(detail || "Không thể kết nối Backend"), {
        code,
        status: res.status,
      });
    }
    if (res.headers.get("X-Server-Contract") !== contract) {
      stopUpgrade("Backend không cùng phiên bản. Hãy mở lại ứng dụng mới.");
    }
    return res;
  }
  async function api<T = any>(
    path: string,
    body?: unknown,
    method?: "PUT",
  ): Promise<T> {
    const data = await (await request(path, body, method)).json();
    checkSession();
    return data;
  }
  async function exportRun(
    run: string,
    revision: number | undefined,
  ): Promise<{ run: string; id: string; revision: number }> {
    if (revision === undefined)
      throw Error("Cần tải lại lượt có quyền xuất trước khi tiếp tục.");
    const res = phase2
      ? await request("/exports", { run, revision })
      : await request("/exports", { run }, undefined, revision);
    const entry = await res.json();
    checkSession();
    if (entry.run !== run || entry.revision !== revision)
      throw Error("Bản xuất khác phiên bản đang xem. Hãy tải lại.");
    return entry;
  }
  function localDownload(blob: Blob, name: string) {
    checkSession();
    const link = document.createElement("a");
    link.download = name;
    link.href = URL.createObjectURL(blob);
    link.click();
    setTimeout(() => URL.revokeObjectURL(link.href), 2000);
  }
  async function downloadFile(path: string, name: string) {
    localDownload(await (await request(path)).blob(), name);
  }
  const drafts = queues(api, viewer);
  return {
    api,
    getUpgrade: () => upgrade,
    subscribeUpgrade(listener: () => void) {
      listeners.add(listener);
      return () => {
        listeners.delete(listener);
      };
    },
    drafts,
    exportRun,
    request,
    downloadFile,
    localDownload,
    close: () => {
      if (phase2) drafts.suspend();
      active = false;
    },
  };
}

export const ClientContext = createContext<ReturnType<
  typeof createClient
> | null>(null);
export function useApi() {
  const client = useContext(ClientContext);
  if (!client) throw Error("Thiếu phiên duyệt");
  return client;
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
  runtime?: Cpu["schemas"]["Runtime"];
  documents: Doc[];
  runs: { id: string; created: string; errors: string; revision?: number }[];
  indicators: Record<string, Spec>;
  pillars: Record<string, string>;
  weights: any[];
  exports: any[];
  ballots: any[];
  rubric: string;
};
export type ListedDoc =
  | Doc
  | (Pick<Doc, "id" | "company" | "year" | "run"> & {
      source_id?: string;
      restricted?: true;
    });
export type Catalog = Omit<Dashboard, "documents"> & {
  documents: ListedDoc[];
  page?: {
    run?: string;
    total: number;
    number: number;
    previous?: string | null;
    next?: string | null;
  };
};
export function hasSummary(doc: ListedDoc): doc is Doc {
  return "machine" in doc && !!doc.machine && !!doc.reviewed;
}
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
  showScores: () => Promise<void>;
  notice: (s: string) => void;
};
export { fmt, when, label } from "./format";
