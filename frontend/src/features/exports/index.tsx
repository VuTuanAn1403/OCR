import { useState } from "react";
import { Download } from "lucide-react";
import { useApi, when, type Props } from "../../shared/api";

export function Exports(p: Props) {
  const { exportRun, downloadFile } = useApi();
  const [busy, B] = useState(false);
  async function create() {
    B(true);
    try {
      await exportRun(p.run, p.data.runs.find((r) => r.id === p.run)?.revision);
      await p.refresh();
      p.notice("Đã kiểm tra và lưu bản xuất");
    } catch (e) {
      p.notice((e as Error).message);
    } finally {
      B(false);
    }
  }
  return (
    <div className="stack">
      <section className="panel padded stack">
        <h2>Xuất theo lượt phân tích</h2>
        <p>
          Excel có 6 trang tính. JSON lưu điểm máy, điểm đã duyệt và phiên bản
          trọng số. Các ô chưa duyệt sẽ để trống.
        </p>
        <button
          disabled={busy || !p.docs.length}
          onClick={create}
          className="primary"
        >
          <Download />
          {busy ? "Đang tạo…" : "Tạo bản xuất · " + p.run}
        </button>
      </section>
      {p.data.exports
        .filter((e) => e.run === p.run)
        .map((e) => (
          <section key={e.id} className="panel padded stack">
            <h3>
              {e.run} · Phiên bản {e.revision}{" "}
              <span className={"badge " + (e.stale ? "amber" : "good")}>
                {e.stale ? "Đã có thay đổi" : "Hiện hành"}
              </span>
            </h3>
            <p>{when(e.created)}</p>
            <div className="row wrap">
              {[
                "dti_report.xlsx",
                "dti_summary.json",
                "review_decisions.jsonl",
                "export_manifest.json",
              ].map((n, i) => (
                <button
                  key={n}
                  className="button"
                  onClick={() =>
                    downloadFile("/exports/" + e.id + "?name=" + n, n).catch(
                      (e) => p.notice(e.message),
                    )
                  }
                >
                  <Download />
                  {["Excel", "JSON", "Lịch sử duyệt", "Kiểm tra tệp"][i]}
                </button>
              ))}
            </div>
          </section>
        ))}
    </div>
  );
}
