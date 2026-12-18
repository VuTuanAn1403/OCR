import { when } from "../../shared/api";
import { Empty, JsonFile } from "../../shared/ui";
export function ReviewHistory({
  doc,
  importDecisions,
}: {
  doc: any;
  importDecisions: (events: unknown[]) => Promise<void>;
}) {
  return (
    <section className="panel padded stack">
      <div className="heading">
        <h2>Nhật ký quyết định</h2>
        <JsonFile title="Nhập quyết định JSONL" load={importDecisions} />
      </div>
      <small>PDF SHA-256 · {doc.sha}</small>
      <small>Biên nhận OCR · {doc.receipt}</small>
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
