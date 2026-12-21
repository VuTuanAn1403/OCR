import { useState } from "react";
import { Modal } from "../../shared/ui";
import Viewer from "../../shared/page-viewer";
import type { View } from "../../shared/reports/types";
import {
  Entities,
  endpoint,
  kinds,
  useData,
  type Part,
} from "../../shared/reports/diagnostics";

type Segment = {
  id: string;
  page: number;
  kind: string;
  group: keyof typeof groups;
  review: boolean;
  codes: string[];
  parts: Part[];
};
type Results = {
  total: number;
  size: number;
  items: Segment[];
  counts: Record<string, number>;
};
const groups = {
  all: "Tất cả phân đoạn",
  candidate: "Có trong gợi ý DTI",
  noise: "Nghi nhiễu",
  other: "Đoạn khác",
  warning: "Có cảnh báo OCR",
};
const limit = 20;
export function Segments(p: View) {
  const d = p.report;
  const [filters, set] = useState({
    group: "all",
    entity: "",
    code: "",
    q: "",
    page: "",
  });
  const [offset, skip] = useState(0);
  const [target, show] = useState<{ id: string; page: number }>();
  function change(name: keyof typeof filters, value: string) {
    set((prev) => ({ ...prev, [name]: value }));
    skip(0);
  }
  const params = new URLSearchParams({
    ...filters,
    limit: String(limit),
    offset: String(offset),
  });
  if (!filters.page) params.delete("page");
  const { value: data, status } = useData<Results>(
    endpoint(d.id, p.user, "segments") + "&" + params,
    0,
    200,
  );
  return (
    <section className="card mp-segments">
      <div className="card-header">
        <h3>
          Kiểm tra phân đoạn và thực thể · {d.company} ({d.year})
        </h3>
        <p className="card-subtitle">
          Nhận diện bằng từ điển và quy tắc CPU. Mỗi đoạn có thể xuất hiện trong
          nhiều chỉ báo. Bộ lọc nghi nhiễu giúp kiểm tra các đoạn tài chính, sai
          chủ thể hoặc bị loại theo quy tắc.
        </p>
      </div>
      <div className="card-body">
        <div className="mp-totals">
          <div>
            <strong id="nerTotalChunks">
              {d.n_rows.toLocaleString("vi-VN")}
            </strong>{" "}
            Phân đoạn OCR
          </div>
          <div>
            <strong id="nerRelevantChunks">
              {data ? data.counts.candidate || 0 : "…"}
            </strong>{" "}
            Trong gợi ý DTI
          </div>
          <div>
            <strong id="nerNoiseRemovedBadge">
              {data ? data.counts.noise || 0 : "…"}
            </strong>{" "}
            Nghi nhiễu
          </div>
          <div>
            <strong>
              {data ? (data.counts.warning || 0).toLocaleString("vi-VN") : "…"}
            </strong>{" "}
            Cảnh báo OCR
          </div>
        </div>
        <div className="mp-filters">
          <input
            id="nerSearchInput"
            className="form-input"
            type="search"
            maxLength={300}
            placeholder="Tìm ERP, hóa đơn, dữ liệu…"
            aria-label="Tìm phân đoạn"
            value={filters.q}
            onChange={(e) => change("q", e.target.value)}
          />
          <select
            id="nerRelevanceFilter"
            className="form-select"
            aria-label="Lọc phân đoạn"
            value={filters.group}
            onChange={(e) => change("group", e.target.value)}
          >
            {Object.entries(groups).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <select
            className="form-select"
            aria-label="Lọc thực thể"
            value={filters.entity}
            onChange={(e) => change("entity", e.target.value)}
          >
            <option value="">Tất cả thực thể</option>
            {Object.entries(kinds).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <select
            className="form-select"
            aria-label="Lọc dẫn chứng theo mã"
            value={filters.code}
            onChange={(e) => change("code", e.target.value)}
          >
            <option value="">Tất cả chỉ báo</option>
            {Object.keys(d.scores).map((k) => (
              <option key={k}>{k}</option>
            ))}
          </select>
          <input
            type="number"
            placeholder="Trang"
            aria-label="Lọc số trang"
            className="form-input"
            min={1}
            max={d.pages}
            value={filters.page}
            onChange={(e) => change("page", e.target.value)}
          />
          <button
            className="btn btn-sm btn-outline"
            onClick={() => {
              set({ group: "all", entity: "", code: "", q: "", page: "" });
              skip(0);
            }}
          >
            Xóa bộ lọc
          </button>
        </div>
        <div className="mp-filters">
          <div className="ner-tags-wrap">
            {Object.entries(kinds).map(([k, v]) => (
              <span className={"ner-chip ner-" + k} key={k}>
                {v}
              </span>
            ))}
          </div>
          <span role="status" id="segmentCount">
            {data &&
              (data.total
                ? offset +
                  1 +
                  "–" +
                  Math.min(offset + limit, data.total) +
                  " / " +
                  data.total +
                  " đoạn"
                : "Không có phân đoạn phù hợp")}
          </span>
          <button
            className="btn btn-sm btn-outline"
            disabled={!data || offset === 0}
            onClick={() => skip(offset - limit)}
          >
            20 đoạn trước
          </button>
          <button
            className="btn btn-sm btn-outline"
            disabled={!data || offset + limit >= data.total}
            onClick={() => skip(offset + limit)}
          >
            20 đoạn sau
          </button>
        </div>
        {status}
      </div>
      {data && data.total > 0 && (
        <div className="mp-scroll mp-rows" key={offset}>
          <table className="data-table">
            <thead>
              <tr>
                <th>Trang PDF</th>
                <th>Phân loại</th>
                <th>Nguyên văn OCR và thực thể</th>
                <th>Chỉ báo</th>
              </tr>
            </thead>
            <tbody id="nerChunksTableBody">
              {data.items.map((r) => (
                <tr key={r.id}>
                  <td>
                    <button
                      className="btn-page-link"
                      onClick={() => show({ id: r.id, page: r.page })}
                    >
                      Trang {r.page}
                    </button>
                    <small className="mp-id">{r.id}</small>
                  </td>
                  <td>
                    {groups[r.group]}
                    {r.review && <small className="mp-id">Kiểm tra OCR</small>}
                  </td>
                  <td className="mp-excerpt">
                    <div>
                      {r.parts.map(([k, t], i) =>
                        k ? (
                          <mark title={kinds[k]} key={i} className={"ner-" + k}>
                            {t}
                          </mark>
                        ) : (
                          t
                        ),
                      )}
                    </div>
                    <Entities parts={r.parts} />
                  </td>
                  <td>
                    {r.codes.length
                      ? r.codes.map((k) => (
                          <button
                            className="btn-page-link"
                            key={k}
                            onClick={() => p.review(k, "review", r.id)}
                          >
                            {k}
                          </button>
                        ))
                      : "—"}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {target && (
        <div className="v31">
          <div className="mp-page">
            <Modal
              title={
                "Đối chiếu phân đoạn · " + d.company + " · Trang " + target.page
              }
              close={() => show(undefined)}
            >
              <Viewer
                doc={d}
                page={target.page}
                focus={target.id}
                move={(page) => show({ page, id: "" })}
                select={(id) => show({ ...target, id })}
              />
            </Modal>
          </div>
        </div>
      )}
    </section>
  );
}
