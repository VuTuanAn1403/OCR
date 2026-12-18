import { useState, useEffect } from "react";
import { UploadCloud, FileText, ScanText, RefreshCw } from "lucide-react";
import { api, when, type Props } from "../../shared/api";
import { TextPreview } from "./preview";
import { Modal, Empty } from "../../shared/ui";

export function NewJob(p: Props & { close: () => void }) {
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
      await api("/jobs", {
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
      p.go("jobs");
    } catch (e) {
      E((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  return (
    <Modal title="Phân tích mới" close={p.close}>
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
          className={pdf ? "active" : ""}
          onClick={() => {
            T("pdf");
            sel("");
          }}
        >
          <ScanText />
          Nhận dạng PDF mới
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
          {pdf ? (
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
              !choice ||
              ((!pdf || both) && industry !== "UNKNOWN" && !origin.trim())
            }
            className="primary"
            onClick={submit}
          >
            {busy ? "Đang xử lý…" : pdf ? "Bắt đầu OCR" : "Bắt đầu phân tích"}
          </button>
        </>
      )}
    </Modal>
  );
}

export function Jobs(p: Props) {
  const [items, set] = useState<any[]>([]);
  useEffect(() => {
    let live = true;
    let active = false;
    async function load() {
      try {
        const list = await api("/jobs");
        if (!live) return;
        set(list);
        const busy = list.some((x: any) =>
          ["QUEUED", "RUNNING"].includes(x.state),
        );
        if (active && !busy) await p.refresh();
        active = busy;
      } catch (e) {
        if (live) p.notice((e as Error).message);
      }
    }
    load();
    const i = setInterval(load, 2200);
    return () => {
      live = false;
      clearInterval(i);
    };
  }, []);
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
      {!items.length && (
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
          {j.result?.errors?.map((e: any, i: number) => (
            <p key={i} className="error">
              {e.source} · {e.error}
            </p>
          ))}
          {!!j.result?.ids?.length && j.mode !== "ocr" && (
            <button
              onClick={async () => {
                await p.refresh();
                p.selectRun(j.result.run);
              }}
            >
              Mở báo cáo
            </button>
          )}
          {["RUNNING", "QUEUED"].includes(j.state) ? (
            <button
              onClick={() =>
                api("/jobs/" + j.id + "/cancel", {}).catch((e) =>
                  p.notice(e.message),
                )
              }
            >
              Hủy tác vụ
            </button>
          ) : j.state !== "SUCCEEDED" ? (
            <button
              onClick={() =>
                api("/jobs/" + j.id + "/retry", {}).catch((e) =>
                  p.notice(e.message),
                )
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
