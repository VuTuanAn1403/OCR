import { useState } from "react";
import { useApi, fmt, type Props } from "../../shared/api";

type Result = {
  machine: { total: number | null };
  rows: number;
  year: number;
  scores: Record<
    string,
    {
      score: number | null;
      reason: string;
      evidence: { quote: string; page: number; line: number }[];
    }
  >;
};

export function TextPreview(p: Props) {
  const { api, localDownload } = useApi();
  const [text, write] = useState(""),
    [year, change] = useState(""),
    [sector, setSector] = useState("UNKNOWN"),
    [busy, wait] = useState(false),
    [error, fail] = useState(""),
    [result, set] = useState<Result>();
  async function read(file: File) {
    set(undefined);
    fail("");
    write("");
    try {
      if (!/\.(txt|md)$/i.test(file.name) || file.size > 2400000)
        throw Error("Chọn tệp TXT hoặc Markdown UTF-8, tối đa 600.000 ký tự");
      const value = await file.text();
      if (value.length > 600000 || value.includes("\u0000"))
        throw Error("Kiểm tra mã hóa UTF-8 hoặc độ dài tệp.");
      write(value);
    } catch (e) {
      fail((e as Error).message);
    }
  }
  async function run() {
    wait(true);
    fail("");
    set(undefined);
    try {
      set(
        await api<Result>("/documents/preview-text", {
          text,
          year: +year,
          industry: sector,
        }),
      );
    } catch (e) {
      fail((e as Error).message);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="stack">
      <p className="callout">
        Xem thử trên CPU bằng trọng số tạm. Nội dung chưa xác minh qua PDF và
        biên nhận OCR, không được lưu vào tập duyệt hay tập trọng số.
      </p>
      <fieldset disabled={busy} className="stack">
        <label>
          Tệp TXT hoặc Markdown
          <input
            type="file"
            accept=".txt,.md"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) read(f);
            }}
          />
        </label>
        <label>
          Văn bản báo cáo
          <textarea
            value={text}
            maxLength={600000}
            rows={5}
            placeholder="Dán nội dung, có thể dùng --- Trang 1 --- để phân trang"
            onChange={(e) => {
              write(e.target.value);
              set(undefined);
            }}
          />
        </label>
        <div className="row wrap">
          <label>
            Năm văn bản
            <input
              type="number"
              value={year}
              min={1900}
              max={2099}
              onChange={(e) => {
                change(e.target.value);
                set(undefined);
              }}
            />
          </label>
          <label>
            Ngành
            <select
              value={sector}
              onChange={(e) => {
                setSector(e.target.value);
                set(undefined);
              }}
            >
              <option value="UNKNOWN">Chưa phân ngành</option>
              <option value="NH">Ngân hàng</option>
              <option value="CN">Công nghệ</option>
              <option value="SX">Sản xuất</option>
            </select>
          </label>
        </div>
        <button
          className="primary"
          disabled={!text.trim() || +year < 1900 || +year > 2099}
          onClick={run}
        >
          {busy ? "Đang phân tích…" : "Xem thử 18 chỉ báo"}
        </button>
      </fieldset>
      {error && (
        <p role="alert" className="error">
          {error}
        </p>
      )}
      {result && (
        <div className="stack">
          <b>
            Điểm tạm từ văn bản · {fmt(result.machine.total)}/100 ·{" "}
            {result.rows} đoạn
          </b>
          <button
            onClick={() =>
              localDownload(
                new Blob([JSON.stringify(result, null, 2)], {
                  type: "application/json",
                }),
                "xem-thu-" + result.year + ".json",
              )
            }
          >
            Tải JSON xem thử
          </button>
          <div id="previewScores">
            {Object.entries(result.scores).map(([k, h]) => (
              <details key={k}>
                <summary>
                  {k} · {h.score ?? "—"}/3 · {p.data.indicators[k].name}
                </summary>
                <p>{h.reason}</p>
                {h.evidence.map((r, i) => (
                  <p key={i}>
                    Trang {r.page} · Dòng {r.line} · {r.quote}
                  </p>
                ))}
              </details>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
