import { useEffect, useState } from "react";
import { useApi } from "../../shared/api";

export const flags = {
  VERIFIED: "Khớp PDF và luật",
  CHECK: "Cần đối chiếu",
  QUOTE_RISK: "Xem lại trích dẫn",
  SCORE_MISMATCH: "Khác luật trên chữ gốc",
  MISSING: "Thiếu dữ liệu",
  NO_EVIDENCE: "Chưa đủ dẫn chứng",
};
export const kinds = {
  TECH_SYS: "Công nghệ",
  METRIC_NUM: "Số liệu",
  ORG_ROLE: "Tổ chức và chức vụ",
  PLAN_KW: "Kế hoạch",
};
export type Kind = keyof typeof kinds;
export type Part = [Kind | null, string];
export type Check = {
  flag: keyof typeof flags;
  page: number | null;
  quote: boolean | null;
  rule: boolean | null;
  linked: boolean;
  warning: boolean;
  unit_risk?: boolean;
  text_raw?: string;
  bbox?: number[] | null;
  rank: number | null;
  entities: Part[];
  pdf_text: string | null;
  similarity: number | null;
  differences: { before: string; ocr: string; pdf: string; after: string }[];
};
export type Verification = {
  fields: Record<string, Check>;
  pdf_error: string | null;
  active: number;
  checked: number;
  matched: number;
};

export function useData<T>(url: string, revision = 0, delay = 0) {
  const { api } = useApi();
  const [data, set] = useState<{ url: string; value?: T; error?: string }>();
  const [attempt, retry] = useState(0);
  useEffect(() => {
    let live = true;
    const timer = setTimeout(() => {
      api<T>(url)
        .then((value) => live && set({ url, value }))
        .catch((e) => live && set({ url, error: e.message }));
    }, delay);
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [url, revision, attempt, delay]);
  const current = data?.url === url ? data : undefined;
  return {
    value: current?.value,
    status: current?.error ? (
      <p role="alert">
        {current.error}{" "}
        <button className="btn-page-link" onClick={() => retry((i) => i + 1)}>
          Thử lại
        </button>
      </p>
    ) : !current ? (
      <p className="card-subtitle" role="status">
        Đang đọc dữ liệu…
      </p>
    ) : null,
  };
}
export function endpoint(id: string, user: string, name: string) {
  return (
    "/assessments/" +
    encodeURIComponent(id) +
    "/" +
    name +
    "?reviewer=" +
    encodeURIComponent(user)
  );
}
export function useChecks(id: string, user: string) {
  return useData<Verification>(endpoint(id, user, "verification"));
}
export function Entities({ parts }: { parts: Part[] }) {
  const seen = new Set<string>();
  return (
    <div className="ner-tags-wrap">
      {parts.map(([kind, text], i) => {
        if (!kind || seen.has(text)) return null;
        seen.add(text);
        return (
          <span className={"ner-chip ner-" + kind} key={i} title={kinds[kind]}>
            {text}
          </span>
        );
      })}
    </div>
  );
}
export function Flag({ field }: { field: Check }) {
  const color =
    field.flag === "VERIFIED"
      ? "success"
      : field.flag === "NO_EVIDENCE"
        ? "info"
        : field.flag === "QUOTE_RISK" || field.flag === "SCORE_MISMATCH"
          ? "danger"
          : "warning";
  return (
    <span className={"badge badge-" + color}>
      {field.unit_risk ? "Cần kiểm tra đơn vị ST2" : flags[field.flag]}
    </span>
  );
}
