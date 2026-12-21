import type { components } from "../../shared/api/phase2";
import { useState, useEffect, useRef } from "react";
import { UploadCloud, FileText, ScanText, RefreshCw } from "lucide-react";
import { cpuDemo, phase2, useApi, when, type Props } from "../../shared/api";
import { TextPreview } from "./preview";
import { Modal, Empty } from "../../shared/ui";

export function NewJob(p: Props & { close: () => void }) {
  const { api } = useApi();
  const [type, T] = useState("analysis"),
    [sources, S] = useState<any[]>([]),
    [selected, sel] = useState(""),
    [both, B] = useState(true),
    [version, V] = useState(p.data.weights.at(-1)?.version || "provisional"),
    [company, C] = useState(""),
    [year, Y] = useState(""),
    [name, setName] = useState(""),
    [industry, sector] = useState("UNKNOWN"),
    [origin, setOrigin] = useState(""),
    [busy, setBusy] = useState(false),
    [error, E] = useState("");
  async function load() {
    S(await api("/sources"));
  }
  useEffect(() => {
    load().catch((e) => E(e.message));
  }, []);
  const pdf = type === "pdf";
  const lab = p.data.runtime?.workspace === "lab";
  const cpuOnly = cpuDemo && !p.data.runtime?.gpu;
  const list = sources.filter((x) => x.kind === type);
  const choice = selected || list[0]?.id;
  async function upload(file: File) {
    setBusy(true);
    E("");
    try {
      const form = new FormData();
      form.set("file", file);
      const res = await api("/documents/upload", form);
      await load();
      sel(res.id);
      if (cpuOnly)
        p.notice("Đã đăng ký PDF. Chọn Dùng kết quả OCR để phân tích lô.");
    } catch (e) {
      E((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function submit() {
    setBusy(true);
    E("");
    try {
      const job = await api<{ id: string }>("/jobs", {
        mode: pdf ? (both ? "pipeline" : "ocr") : "analyze",
        source: choice,
        version,
        ...(!pdf || both
          ? {
              company: company.trim() || null,
              year: year ? +year : null,
              company_name: name.trim() || null,
              industry,
              industry_source:
                industry !== "UNKNOWN" ? origin.trim() || null : null,
            }
          : {}),
      });
      p.close();
      p.go(phase2 ? "jobs/" + job.id : "jobs");
    } catch (e) {
      E((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title="Phân tích mới" close={p.close}>
      {lab && (
        <p className="callout">
          Kho thử V8 · Đặt lô đã công bố trong ocr/runs và PDF tương ứng trong
          inputs.{" "}
          {cpuOnly
            ? "Chế độ CPU cho phép đăng ký PDF và phân tích nguồn cũ. Nhận dạng mới cần GPU và model đã kiểm tra."
            : "Đã kiểm tra GPU và model."}
        </p>
      )}
      {cpuDemo && !lab && (
        <p className="callout">
          Kho tổng hợp đang chạy trên CPU. Có thể phân tích nguồn mẫu và duyệt
          điểm. Nhận dạng PDF mới cần GPU và model OCR.
        </p>
      )}
      <div className="switch mp-source-mode">
        <button
          className={type === "analysis" ? "active" : ""}
          onClick={() => {
            T("analysis");
            sel("");
          }}
        >
          <FileText />
          Dùng kết quả OCR
        </button>
        <button
          disabled={cpuDemo && !lab}
          className={pdf ? "active" : ""}
          onClick={() => {
            T("pdf");
            sel("");
          }}
        >
          <ScanText />
          {cpuOnly && lab ? "Đăng ký PDF" : "Nhận dạng PDF mới"}
        </button>
        <button
          className={type === "text" ? "active" : ""}
          onClick={() => {
            T("text");
            sel("");
            E("");
          }}
        >
          Văn bản
        </button>
      </div>
      {type === "text" ? (
        <TextPreview {...p} />
      ) : (
        <>
          {pdf && (
            <label className="drop">
              <UploadCloud />
              Tải PDF lên máy cục bộ
              <input
                hidden
                type="file"
                accept="application/pdf"
                onChange={(e) => {
                  const f = e.target.files?.[0];
                  if (f) upload(f);
                }}
              />
            </label>
          )}
          <label>
            {pdf ? "Chọn PDF đã có" : "Thư mục kết quả đã đăng ký"}
            <select value={choice || ""} onChange={(e) => sel(e.target.value)}>
              {list.map((x) => (
                <option key={x.id} value={x.id}>
                  {x.name}
                </option>
              ))}
            </select>
          </label>
          {pdf && (
            <label className="check">
              <input
                type="checkbox"
                checked={both}
                onChange={(e) => B(e.target.checked)}
              />
              Phân tích DTI sau khi OCR hoàn tất
            </label>
          )}
          {(!pdf || both) && (
            <div className="row">
              <label>
                Mã doanh nghiệp
                <input
                  placeholder="Tự nhận từ tên tệp"
                  value={company}
                  onChange={(e) => C(e.target.value.toUpperCase())}
                />
              </label>
              <label>
                Năm báo cáo
                <input
                  type="number"
                  placeholder="Ví dụ 2024"
                  value={year}
                  onChange={(e) => Y(e.target.value)}
                />
              </label>
            </div>
          )}
          {(!pdf || both) && (
            <details>
              <summary>Tên và ngành doanh nghiệp (tùy chọn)</summary>
              <label>
                Tên doanh nghiệp
                <input
                  value={name}
                  maxLength={200}
                  onChange={(e) => setName(e.target.value)}
                />
              </label>
              <label>
                Ngành doanh nghiệp
                <select
                  value={industry}
                  onChange={(e) => sector(e.target.value)}
                >
                  <option value="UNKNOWN">Chưa phân ngành</option>
                  <option value="NH">Ngân hàng – Tài chính</option>
                  <option value="CN">Công nghệ – Viễn thông</option>
                  <option value="SX">Sản xuất – Bán lẻ</option>
                </select>
              </label>
              {industry !== "UNKNOWN" && (
                <label>
                  Nguồn phân ngành
                  <input
                    maxLength={300}
                    value={origin}
                    onChange={(e) => setOrigin(e.target.value)}
                    placeholder="Tên tài liệu, số trang hoặc danh mục"
                  />
                </label>
              )}
            </details>
          )}
          {pdf && cpuOnly ? (
            <small>
              Đăng ký PDF để đối chiếu trang theo mã băm. Chọn Dùng kết quả OCR
              để phân tích lô.
            </small>
          ) : pdf ? (
            <small>
              OCR dùng GPU và tạo một lượt mới. Nhập cả mã và năm nếu tên không
              theo mẫu MA_Baocaothuongnien_2024.pdf.
            </small>
          ) : (
            <p className="callout">
              Chạy trên CPU, giữ nguyên dữ liệu OCR. Chỉ nhập mã và năm khi phân
              tích một báo cáo riêng.
            </p>
          )}
          {(!pdf || both) && (
            <label>
              Trọng số
              <select value={version} onChange={(e) => V(e.target.value)}>
                {p.data.weights.map((w) => (
                  <option key={w.version} value={w.version}>
                    {w.version === "provisional"
                      ? "Tạm tính · AHP mẫu và phân phối đều"
                      : w.version}
                  </option>
                ))}
              </select>
            </label>
          )}
          {error && <p className="error">{error}</p>}
          <button
            disabled={
              busy ||
              (cpuOnly && pdf) ||
              !choice ||
              ((!pdf || both) && industry !== "UNKNOWN" && !origin.trim())
            }
            className="primary"
            onClick={submit}
          >
            {busy
              ? "Đang xử lý…"
              : pdf
                ? cpuOnly
                  ? "Chưa bật GPU"
                  : "Bắt đầu OCR"
                : "Bắt đầu phân tích"}
          </button>
        </>
      )}
    </Modal>
  );
}

type JobView = components["schemas"]["JobView"] & {
  created: string;
  result: {
    run?: string;
    ids?: string[];
    ocr?: string;
    errors?: { source: string; error: string }[];
  } | null;
};
const running = (job: JobView) =>
  job.state === "QUEUED" || job.state === "RUNNING";

export function Jobs(p: Props & { jobId?: string }) {
  const { api } = useApi();
  const [items, set] = useState<JobView[]>([]);
  const [failure, fail] = useState("");
  const latest = useRef(p);
  latest.current = p;
  useEffect(() => {
    let live = true;
    let timer: number | undefined;
    let previous: Map<string, string> | undefined;
    async function load() {
      try {
        const list = await api<JobView[]>("/jobs");
        if (!live) return;
        if (phase2 && p.jobId && /^[a-zA-Z0-9_-]{1,80}$/.test(p.jobId)) {
          const index = list.findIndex((j) => j.id === p.jobId);
          if (index >= 0) list.unshift(...list.splice(index, 1));
          else {
            try {
              list.unshift(await api<JobView>("/jobs/" + p.jobId));
            } catch (error) {
              if (!live) return;
              if ((error as { status?: number }).status !== 404) throw error;
              latest.current.notice(
                "Không tìm thấy tác vụ đã chọn trong phiên này.",
              );
              latest.current.go("jobs");
            }
          }
        }
        if (!live) return;
        fail("");
        set(list);
        // A fast retry may already be terminal when first seen. A different
        // job can still be running, so track transitions per ID.
        const finished = list.some(
          (j) =>
            !running(j) &&
            (previous
              ? previous.get(j.id) !== j.state
              : phase2 || j.id === p.jobId),
        );
        if (finished) await latest.current.refresh();
        previous = new Map(list.map((j) => [j.id, j.state]));
      } catch (e) {
        if (live) fail((e as Error).message);
      } finally {
        if (live) timer = window.setTimeout(load, 2200);
      }
    }
    void load();
    return () => {
      live = false;
      clearTimeout(timer);
    };
  }, [api, p.jobId]);
  const names: Record<string, string> = {
    QUEUED: "Đang chờ",
    RUNNING: "Đang chạy",
    PARTIAL: "Một phần",
    SUCCEEDED: "Hoàn tất",
    CANCELLED: "Đã hủy",
    FAILED: "Lỗi",
  };
  return (
    <div className="stack">
      {failure && (
        <p className="error" role="alert">
          {failure}
        </p>
      )}
      {!items.length && !failure && (
        <Empty>Chưa có tác vụ trên web. Chọn “Phân tích mới” để bắt đầu.</Empty>
      )}
      {items.map((j) => (
        <section className="panel padded" key={j.id}>
          <div className="heading">
            <h3>{j.source}</h3>
            <span
              className={
                "badge " + (j.state === "SUCCEEDED" ? "good" : "amber")
              }
            >
              {names[j.state]}
            </span>
          </div>
          <p className="caption">
            {when(j.created)} ·{" "}
            {j.mode === "pipeline"
              ? "OCR và DTI"
              : j.mode === "ocr"
                ? "Chỉ OCR"
                : "Phân tích DTI"}
          </p>
          <p>{j.detail}</p>
          {phase2 && ["RUNNING", "QUEUED"].includes(j.state) && (
            <p className="caption">
              {
                (
                  {
                    queued: "Đang xếp hàng",
                    checking: "Kiểm tra đầu vào",
                    ocr: "Nhận dạng PDF",
                    dti: "Phân tích DTI",
                  } as Record<string, string>
                )[j.stage]
              }{" "}
              · {j.items?.length ?? 0} nguồn
            </p>
          )}
          {!phase2 &&
            j.result?.errors?.map((e, i) => (
              <p key={i} className="error">
                {e.source} · {e.error}
              </p>
            ))}
          {!!j.result?.ids?.length && !!j.result.run && j.mode !== "ocr" && (
            <button
              onClick={async () => {
                await p.refresh();
                p.selectRun(j.result!.run!);
              }}
            >
              Mở báo cáo
            </button>
          )}
          {["RUNNING", "QUEUED"].includes(j.state) ? (
            <button
              onClick={() =>
                api("/jobs/" + j.id + "/cancel", {})
                  .then(() =>
                    p.notice("Đã nhận yêu cầu hủy. Hãy chờ trạng thái cuối."),
                  )
                  .catch((e) => p.notice(e.message))
              }
            >
              Hủy tác vụ
            </button>
          ) : phase2 ? (
            j.items.map((item) => (
              <div key={item.source}>
                {item.source} ·{" "}
                {item.report_id
                  ? "Đã có hồ sơ"
                  : item.published
                    ? "Đã công bố OCR"
                    : "Chưa xác minh OCR"}
                {item.error && <p className="error">{item.error}</p>}
                {item.report_id && item.run && item.state === "SUCCEEDED" && (
                  <button
                    onClick={async () => {
                      const route = location.hash;
                      if (!cpuDemo) await p.refresh();
                      if (route === location.hash)
                        p.go("dashboard/" + item.report_id);
                    }}
                  >
                    Mở hồ sơ {item.source}
                  </button>
                )}
                {item.retry === "ocr" && cpuDemo && !p.data.runtime?.gpu ? (
                  <span> · Cần bật GPU để nhận dạng lại</span>
                ) : (
                  item.retry && (
                    <button
                      onClick={async (event) => {
                        const button = event.currentTarget;
                        button.disabled = true;
                        try {
                          const next = await api<{ id: string }>(
                            "/jobs/" +
                              j.id +
                              "/retry?source=" +
                              encodeURIComponent(item.source),
                            {},
                          );
                          p.go("jobs/" + next.id);
                          p.notice("Đã nhận yêu cầu cho " + item.source);
                        } catch (e) {
                          p.notice((e as Error).message);
                        } finally {
                          button.disabled = false;
                        }
                      }}
                    >
                      <RefreshCw />
                      {item.retry === "analyze"
                        ? "Phân tích trên CPU"
                        : "Chạy lại OCR cho PDF này"}
                    </button>
                  )
                )}
              </div>
            ))
          ) : j.state !== "SUCCEEDED" ? (
            <button
              onClick={() =>
                api<{ id: string }>("/jobs/" + j.id + "/retry", {})
                  .then((next) => p.go("jobs/" + next.id))
                  .catch((e) => p.notice(e.message))
              }
            >
              <RefreshCw />
              Chạy lại
            </button>
          ) : j.mode === "ocr" ? (
            <p className="callout">
              Đã lưu kết quả {j.result?.ocr}. Chọn lượt này trong “Phân tích
              mới” để chấm trên CPU.
            </p>
          ) : null}
        </section>
      ))}
    </div>
  );
}
