import { useState } from "react";
import { useApi, fmt } from "../../shared/api";
import { Blind } from "../blind";
import { Compare } from "../comparison";
import type { View } from "../../shared/reports/types";
import {
  Entities,
  Flag,
  endpoint,
  useChecks,
  useData,
} from "../../shared/reports/diagnostics";
type N = number | null;
type Metrics = {
  n: number;
  missing: number;
  exact: number;
  kappa: N;
  mae: N;
  f1: N;
  precision: N;
  recall: N;
  matrix: number[][];
};
type Counts = {
  active: number;
  checked: number;
  matched: number;
  pdf_error: string | null;
};
type RunQuotes = Omit<Counts, "pdf_error"> & {
  ratio: N;
  reports: Record<string, Counts>;
};
type Validation = {
  run: string;
  version: string;
  gold: number;
  complete: number;
  ranked: number;
  alpha: N;
  correlations: Record<string, N>;
  rho: N;
  cr: N;
  source: string;
  metrics: Metrics;
  hits: number;
  positives: number;
  top5: N;
  groups: (Metrics & { year: number; industry: string; reports: number })[];
  reports: {
    id: string;
    company: string;
    year: number;
    industry: string;
    machine: N;
    reviewed: N;
    reviewed_count: number;
    independent: N;
    has_labels: boolean;
    excluded: string | null;
    pairs: number;
    exact: number;
  }[];
};
const precise = (x: N) =>
  x == null
    ? "—"
    : x.toLocaleString("vi-VN", {
        minimumFractionDigits: 4,
        maximumFractionDigits: 4,
      });
const percent = (x: N) => (x == null ? "—" : fmt(100 * x) + "%");
const tri = (x: boolean | null) =>
  x === null ? "Chưa đo" : x ? "Khớp" : "Khác";

function MetricsTable({
  v,
  select,
  quotes,
  check,
  busy,
}: {
  v: Validation;
  quotes?: RunQuotes;
  check: () => void;
  busy: boolean;
  select: (id: string) => void;
}) {
  const m = v.metrics;
  const rows: [string, string, N, string, string, (v: number) => boolean][] = [
    [
      "1 · Thang đo",
      "Cronbach α",
      v.alpha,
      "≥ 0,70",
      v.complete + " báo cáo đủ nhãn",
      (x) => x >= 0.7,
    ],
    [
      "1 · AHP",
      "CR ma trận 6 trụ",
      v.cr,
      "< 0,10",
      v.source === "DEMO" ? "AHP mẫu" : "Phiếu khảo sát",
      (x) => x < 0.1,
    ],
    [
      "2 · Đồng thuận",
      "Kappa bậc hai",
      m.kappa,
      "≥ 0,70",
      m.n + " cặp hợp lệ",
      (x) => x >= 0.7,
    ],
    [
      "2 · Thứ hạng DTI",
      "Spearman ρ",
      v.rho,
      "≥ 0,80",
      v.ranked + " báo cáo đủ tổng",
      (x) => x >= 0.8,
    ],
    [
      "2 · Sai số",
      "MAE trên thang 0–3",
      m.mae,
      "≤ 0,35",
      m.n + " cặp hợp lệ",
      (x) => x <= 0.35,
    ],
    [
      "3 · Lọc phân đoạn",
      "F1 PhoBERT",
      null,
      "≥ 0,85",
      "Chưa dùng mô hình",
      () => false,
    ],
    [
      "3 · Trích dẫn",
      "Khớp nguyên văn với lớp chữ PDF",
      quotes?.ratio ?? null,
      "≥ 90%",
      quotes
        ? quotes.matched +
          "/" +
          quotes.checked +
          " trích dẫn khớp · " +
          (quotes.active - quotes.checked) +
          " chưa đối chiếu được"
        : "Chưa so cả lượt",
      (x) => x >= 0.9,
    ],
  ];
  return (
    <>
      <div className="card">
        <div className="card-header">
          <div className="mp-row">
            <h3>Bảng 3.5 · Kiểm định độ tin cậy</h3>
            <button
              className="btn btn-sm btn-outline"
              onClick={check}
              disabled={busy}
            >
              {busy ? "Đang đọc các PDF…" : "Đối chiếu PDF cả lượt"}
            </button>
          </div>
          <p className="card-subtitle">
            Lượt {v.run} · {v.gold}/{v.reports.length} báo cáo đã phân xử độc
            lập · {m.missing} cặp thiếu trong số đã phân xử. Ngưỡng tham khảo từ
            giao diện MP.
          </p>
        </div>
        {!v.gold && (
          <p className="mp-info">
            Chưa có nhãn độc lập đã phân xử. Điểm duyệt có gợi ý máy chỉ hiển
            thị ở bảng đối chiếu doanh nghiệp.
          </p>
        )}
        <div className="mp-scroll">
          <table className="data-table" id="validationTable35">
            <thead>
              <tr>
                <th>Tầng</th>
                <th>Chỉ số</th>
                <th>Ngưỡng MP</th>
                <th>Giá trị</th>
                <th>Dữ liệu tính</th>
                <th>Đối chiếu</th>
              </tr>
            </thead>
            <tbody id="validationTable35Body">
              {rows.map(([tier, name, value, threshold, n, ok]) => (
                <tr key={name}>
                  <td>{tier}</td>
                  <td>{name}</td>
                  <td>{threshold}</td>
                  <td>
                    <b>
                      {tier === "3 · Trích dẫn"
                        ? percent(value)
                        : precise(value)}
                    </b>
                  </td>
                  <td>{n}</td>
                  <td>
                    <span
                      className={
                        "badge badge-" +
                        (value == null
                          ? "info"
                          : ok(value)
                            ? "success"
                            : "warning")
                      }
                    >
                      {value == null
                        ? "Chưa đánh giá"
                        : ok(value)
                          ? "Trong ngưỡng"
                          : "Cần rà soát"}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="card-body">
          <p className="card-subtitle">
            Dấu gạch ngang chỉ dữ liệu thiếu hoặc phép tính không xác định, ví
            dụ khi mọi điểm bằng nhau. CR của ma trận mẫu chỉ mô tả bộ trọng số
            tạm.
          </p>
          <div className="mp-totals">
            <div>
              <strong>{m.n ? m.exact + "/" + m.n : "—"}</strong> Khớp mức 0–3
            </div>
            <div>
              <strong>{percent(v.top5)}</strong> Tìm đúng trong 5 gợi ý{" "}
              {v.positives > 0 && " · " + v.hits + "/" + v.positives}
            </div>
            <div>
              <strong>{percent(m.f1)}</strong> F1 nhận biết chỉ báo dương
            </div>
            <div>
              <strong>
                {percent(m.precision)} / {percent(m.recall)}
              </strong>{" "}
              Độ chính xác / độ bao phủ chỉ báo dương
            </div>
          </div>
          <details>
            <summary>Tương quan biến – tổng hiệu chỉnh · 18 chỉ báo</summary>
            <p className="card-subtitle">
              Tương quan mỗi mã với tổng của 17 mã còn lại trên các phiếu độc
              lập đã phân xử đủ điểm.
            </p>
            <div className="corr-grid" id="itemTotalCorrelationGrid">
              {Object.entries(v.correlations).map(([k, r]) => (
                <div className="corr-chip" key={k}>
                  <b>{k}</b>
                  <span>r = {precise(r)}</span>
                </div>
              ))}
            </div>
          </details>
          {m.n > 0 && (
            <details>
              <summary>Ma trận nhầm lẫn và kết quả theo năm, ngành</summary>
              <div className="mp-scroll">
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Chuẩn / Máy</th>
                      {[0, 1, 2, 3].map((i) => (
                        <th key={i}>{i}</th>
                      ))}
                    </tr>
                  </thead>
                  <tbody>
                    {m.matrix.map((r, i) => (
                      <tr key={i}>
                        <th>{i}</th>
                        {r.map((x, j) => (
                          <td key={j}>{x}</td>
                        ))}
                      </tr>
                    ))}
                  </tbody>
                </table>
                <table className="data-table">
                  <thead>
                    <tr>
                      <th>Năm</th>
                      <th>Ngành</th>
                      <th>Báo cáo</th>
                      <th>Cặp đủ</th>
                      <th>Thiếu</th>
                      <th>MAE</th>
                      <th>Kappa</th>
                    </tr>
                  </thead>
                  <tbody>
                    {v.groups.map((g) => (
                      <tr key={g.year + g.industry}>
                        <td>{g.year}</td>
                        <td>{g.industry}</td>
                        <td>{g.reports}</td>
                        <td>{g.n}</td>
                        <td>{g.missing}</td>
                        <td>{precise(g.mae)}</td>
                        <td>{precise(g.kappa)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </details>
          )}
        </div>
      </div>
      <div className="card">
        <div className="card-header">
          <h3>Đối chiếu điểm theo doanh nghiệp</h3>
          <p className="card-subtitle">
            Bộ trọng số {v.version} · Điểm máy, điểm duyệt khi xem gợi ý và điểm
            phân xử được tính riêng. Khớp mức so máy với phân xử.
          </p>
        </div>
        <div className="mp-scroll" id="perReportValidationTable">
          <table className="data-table">
            <thead>
              <tr>
                <th>Doanh nghiệp</th>
                <th>Năm</th>
                <th>Ngành</th>
                <th>DTI máy</th>
                <th>Đã duyệt</th>
                <th>DTI duyệt</th>
                <th>DTI phân xử</th>
                <th>Khớp mức</th>
                <th>Khớp chữ PDF</th>
              </tr>
            </thead>
            <tbody>
              {v.reports.map((r) => (
                <tr key={r.id}>
                  <td>
                    <button
                      className="btn-page-link"
                      onClick={() => select(r.id)}
                    >
                      {r.company}
                    </button>
                  </td>
                  <td>{r.year}</td>
                  <td>{r.industry === "UNKNOWN" ? "—" : r.industry}</td>
                  <td>{fmt(r.machine)}</td>
                  <td>{r.reviewed_count}/18</td>
                  <td>{fmt(r.reviewed)}</td>
                  <td>{fmt(r.independent)}</td>
                  <td>
                    {r.excluded ||
                      (r.has_labels ? r.exact + "/" + r.pairs : "—")}
                  </td>
                  <td>
                    {quotes?.reports[r.id]?.checked
                      ? quotes.reports[r.id].matched +
                        "/" +
                        quotes.reports[r.id].checked
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

export function Reliability(p: View) {
  const { api, localDownload } = useApi();
  const d = p.report;
  const [revision, refresh] = useState(0);
  const checks = useChecks(d.id, p.user);
  const [quotes, setQuotes] = useState<RunQuotes>();
  const [busy, wait] = useState(false);
  async function checkRun() {
    wait(true);
    try {
      setQuotes(
        await api<RunQuotes>(endpoint(d.id, p.user, "run-verification")),
      );
    } catch (e) {
      p.notice((e as Error).message);
    } finally {
      wait(false);
    }
  }
  const { value: v, status } = useData<Validation>(
    endpoint(d.id, p.user, "validation"),
    d.history.length + revision,
  );
  const c = checks.value;
  return (
    <section className="tab-panel active mp-quality" id="tab-reliability">
      <div className="card">
        <div className="card-header mp-row">
          <div>
            <h3>
              Kiểm tra 18 chỉ báo · {d.company} ({d.year})
            </h3>
            <p className="card-subtitle">
              Đối chiếu dẫn chứng đầu tiên của từng điểm máy dương với lớp chữ
              PDF và quy tắc chấm trên chữ OCR gốc.
            </p>
          </div>
          <button
            className="btn btn-sm btn-outline"
            disabled={!v || !c || busy}
            onClick={() =>
              localDownload(
                new Blob(
                  [
                    JSON.stringify(
                      {
                        report: d.id,
                        checks: c,
                        validation: v,
                        run_verification: quotes ?? null,
                      },
                      null,
                      2,
                    ),
                  ],
                  { type: "application/json" },
                ),
                "kiem-dinh-" + d.company + "-" + d.year + ".json",
              )
            }
          >
            Tải kiểm định JSON
          </button>
        </div>
        <div className="card-body">
          {checks.status}
          {c && (
            <>
              <div className="mp-totals">
                <div>
                  <strong>
                    {c.checked ? c.matched + "/" + c.checked : "—"}
                  </strong>{" "}
                  Khớp chữ PDF sau chuẩn hóa
                </div>
                <div>
                  <strong>{c.active - c.checked}</strong> Gợi ý dương chưa đối
                  chiếu được lớp chữ để so
                </div>
                <div>
                  <strong>
                    {d.warnings}/{d.pages}
                  </strong>{" "}
                  Trang có cảnh báo OCR
                </div>
                <div>
                  <strong>{d.reviewed.valid}/18</strong> Đã duyệt đủ điểm
                </div>
              </div>
              {c.pdf_error && <p className="mp-info">{c.pdf_error}</p>}
              <details>
                <summary>
                  Cách đọc kết quả kiểm chứng và công thức R của MP
                </summary>
                <p>
                  So văn bản theo chữ thường, chuẩn Unicode và khoảng trắng. Tỷ
                  lệ giống ký tự trong một vùng giúp tìm khác biệt về dấu, dấu
                  câu và bố cục. Khác chữ cần được kiểm tra trên ảnh PDF. Điểm
                  luật được thử lại trên chữ thô khi cùng phiên bản và có thể
                  chấm từ một đoạn.
                </p>
                <p>
                  Rₖ = 0,35 V_quote + 0,25 V_rule + 0,25 V_nlp + 0,15 V_pdf.
                  R_report dùng 70% trung bình các mã dương và 30% trung bình
                  tất cả mã. Chưa tính hai chỉ số này vì chưa có xác suất mô
                  hình và điểm chất lượng PDF đã hiệu chuẩn. Xếp hạng tìm kiếm
                  và cảnh báo OCR được hiển thị riêng.
                </p>
              </details>
              <div id="fieldReliabilityChart" className="field-rel-grid">
                {Object.entries(d.scores).map(([k, h]) => {
                  const f = c.fields[k];
                  return (
                    <div className="field-rel-item" key={k}>
                      <div className="mp-row">
                        <button
                          className="btn-page-link"
                          onClick={() => p.review(k)}
                        >
                          {k}
                          {f.page ? " · Trang " + f.page : ""}
                        </button>
                        <Flag field={f} />
                      </div>
                      <p className="mp-pair">
                        Máy <b>{h.score ?? "—"}</b> · Duyệt{" "}
                        <b>{d.decisions[k]?.score ?? "—"}</b> ·{" "}
                        {h.evidence.length} đoạn
                      </p>
                      {!!h.score && (
                        <>
                          <p>
                            PDF {tri(f.quote).toLowerCase()} · Luật{" "}
                            {tri(f.rule).toLowerCase()}
                          </p>
                          <p>
                            Điểm tìm kiếm {fmt(f.rank)} ·{" "}
                            {f.warning ? "Kiểm tra OCR" : "Không có cảnh báo"}
                          </p>
                          {f.similarity != null && (
                            <div className="mp-sim">
                              Giống ký tự trong vùng {percent(f.similarity)}
                              <div className="pillar-track">
                                <div
                                  className="pillar-fill"
                                  style={{ width: f.similarity * 100 + "%" }}
                                />
                              </div>
                            </div>
                          )}
                          <details>
                            <summary>Xem hai nguồn chữ</summary>
                            {f.differences.length > 0 && (
                              <div className="mp-diff">
                                <b>Khác biệt sau chuẩn hóa</b>
                                <p>
                                  Tối đa 8 vị trí · Chữ OCR màu đỏ, chữ PDF màu
                                  xanh. ∅ là phần trống.
                                </p>
                                {f.differences.map((diff, i) => (
                                  <div key={i}>
                                    …{diff.before}
                                    <mark className="from">
                                      {diff.ocr || "∅"}
                                    </mark>
                                    <span> → </span>
                                    <mark className="to">
                                      {diff.pdf || "∅"}
                                    </mark>
                                    {diff.after}…
                                  </div>
                                ))}
                              </div>
                            )}
                            <b>OCR</b>
                            <p>{h.evidence[0]?.row.raw}</p>
                            <b>Lớp chữ vùng PDF</b>
                            <p>
                              {f.pdf_text ||
                                "Không có lớp chữ vùng phù hợp. Mở trang để xem ảnh."}
                            </p>
                            <Entities parts={f.entities} />
                          </details>
                        </>
                      )}
                    </div>
                  );
                })}
              </div>
            </>
          )}
        </div>
      </div>
      {status}
      {v && (
        <MetricsTable
          v={v}
          select={p.select}
          quotes={quotes}
          check={checkRun}
          busy={busy}
        />
      )}
      <div className="v31">
        <div className="stack">
          <Blind
            {...p}
            key={d.id}
            docs={[d, ...p.docs.filter((x) => x.id !== d.id)]}
            changed={() => refresh((n) => n + 1)}
          />
          <Compare {...p} initialVersion={d.version} key={d.id} />
        </div>
      </div>
    </section>
  );
}
