import { useState } from "react";
import { useApi, phase2, when } from "../../shared/api";
import { Empty, JsonFile } from "../../shared/ui";
export function ReviewHistory({
  doc,
  importDecisions,
}: {
  doc: any;
  importDecisions: (events: unknown[]) => Promise<void>;
}) {
  const queue = useApi().drafts.get(doc.id);
  const [error, setError] = useState("");
  return (
    <section className="panel padded stack">
      <div className="heading">
        <h2>Nhật ký quyết định</h2>
        <JsonFile title="Nhập quyết định JSONL" load={importDecisions} />
      </div>
      <small>PDF SHA-256 · {doc.sha}</small>
      <small>Biên nhận OCR · {doc.receipt}</small>
      {phase2 && (
        <details>
          <summary>Biên nhận của tôi ({queue.receipts.length})</summary>
          <button
            onClick={async () => {
              setError("");
              try {
                await queue.refreshReceipts();
              } catch (err) {
                setError((err as Error).message);
              }
            }}
          >
            Tra lại biên nhận
          </button>
          {error && <p role="alert">{error}</p>}
          {queue.receipts.map((item) => (
            <div className="blockrow" key={item.request_id}>
              <b>
                {item.refs.map((x) => x.code).join(", ")} ·{" "}
                {item.status === "confirmed"
                  ? "Đã xác nhận · phiên bản " + item.run_revision
                  : item.status === "pending"
                    ? "Chờ xác nhận"
                    : "Đã bị từ chối"}
              </b>
              <small>Mã yêu cầu · {item.request_id}</small>
              {item.events?.map((e) => (
                <small key={e.event}>
                  {e.code} · Lần {e.row_version} · {e.event}
                </small>
              ))}
            </div>
          ))}
        </details>
      )}
      {!doc.history.length && <Empty>Chưa có quyết định nào.</Empty>}
      {[...doc.history].reverse().map((e: any) => (
        <div key={e.event} className="blockrow">
          <b>
            {e.code} · {e.score ?? "Chưa đủ dữ liệu"} · {e.reviewer}
          </b>
          <small>
            {when(e.reviewed_at)} · Lần {e.row_version}
          </small>
          <p>{e.reason}</p>
          {e.origin && <small>Sự kiện gốc · {e.origin}</small>}
          {e.coverage_proof && (
            <details>
              <summary>
                Đã xác nhận kiểm tra độ phủ ·{" "}
                {e.coverage_proof.checked_regions.length} vùng
              </summary>
              <small>Biên nhận nguồn · {e.coverage_proof.receipt}</small>
              {Object.entries(
                e.coverage_proof.regions as Record<string, string[]>,
              ).map(([page, messages]) => (
                <p key={page}>
                  Trang {page} · {messages.join(" · ")}
                </p>
              ))}
            </details>
          )}
          {e.transcription && (
            <p>
              Chép tay · Trang {JSON.parse(e.transcription).page} ·{" "}
              {JSON.parse(e.transcription).text}
              {JSON.parse(e.transcription).region && " · Có vùng đã đánh dấu"}
            </p>
          )}
        </div>
      ))}
    </section>
  );
}
