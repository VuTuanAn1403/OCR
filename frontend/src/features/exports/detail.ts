import type { Report, Locator } from "../../shared/reports/types";
import type { Spec } from "../../shared/api";

function cell(value: unknown) {
  const text = String(value ?? "");
  const guard =
    typeof value === "string" && /^[\s\u0000-\u001f]*[=+@-]/.test(text);
  return '"' + (guard ? "'" : "") + text.replaceAll('"', '""') + '"';
}

export function detailCsv(d: Report, indicators: Record<string, Spec>) {
  const rows: unknown[][] = [
    [
      "Mã",
      "Năm",
      "Chỉ báo",
      "Tên",
      "Điểm máy",
      "Điểm duyệt",
      "Trọng số",
      "Trang",
      "Trích dẫn",
      "Lý do duyệt",
      "Phiên bản trọng số",
      "Lượt",
      "Phiên bản lượt",
      "Hồ sơ",
      "PDF SHA256",
      "Biên nhận OCR",
      "Loại nguồn",
      "ID đoạn",
      "Khung",
      "Nguồn OCR",
      "Sự kiện",
      "Phiên bản quyết định",
      "Lý do máy",
      "Đơn vị",
    ],
  ];
  for (const [code, hint] of Object.entries(d.scores)) {
    const decision = d.decisions[code];
    const start = rows.length;
    function add(kind: string, q?: Partial<Locator>, box: unknown = q?.bbox) {
      rows.push([
        d.company,
        d.year,
        code,
        indicators[code].name,
        hint.score,
        decision?.score,
        d.weights.w[code],
        q?.page,
        q?.raw,
        decision?.reason,
        d.version,
        d.run,
        d.run_revision,
        d.id,
        d.sha,
        d.receipt,
        kind,
        q?.id,
        box ? JSON.stringify(box) : "",
        q?.sources ? JSON.stringify(q.sources) : "",
        decision?.event,
        decision?.row_version,
        hint.reason,
        q?.unit ? JSON.stringify(q.unit) : "",
      ]);
    }
    for (const item of hint.evidence) add("Máy", { ...item.row, id: item.id });
    for (const item of d.expert_sources[code] ?? []) add("Chuyên gia", item);
    if (decision?.transcription) {
      const manual = JSON.parse(decision.transcription);
      add(
        "Chép tay",
        { raw: manual.text, page: manual.page },
        manual.region ? { normalized: manual.region } : null,
      );
    }
    if (start === rows.length) add("");
  }
  return "\ufeff" + rows.map((row) => row.map(cell).join(",")).join("\r\n");
}
