export function Keywords({
  doc,
  move,
}: {
  doc: any;
  move: (n: number) => void;
}) {
  return (
    <div className="panel assessment keywords">
      <h2>Bộ đếm {doc.keywords.length} từ khóa</h2>
      <p className="caption">
        {doc.hits} lượt khớp chính xác · {doc.approved.length} biến thể đã
        duyệt. Tần suất không phải điểm DTI.
      </p>
      {[...doc.keywords]
        .sort((a, b) => b.count - a.count)
        .map((k: any) => (
          <details key={k.name}>
            <summary>
              {k.name} <b>{k.count}</b>
            </summary>
            {k.citations.map((c: any, i: number) => (
              <button
                className="textrow"
                key={i}
                onClick={() => move(c.page_number || 1)}
              >
                Trang {c.page_number} · {c.citation_before}{" "}
                <b>{c.citation_keyword}</b> {c.citation_after}
              </button>
            ))}
          </details>
        ))}
    </div>
  );
}
