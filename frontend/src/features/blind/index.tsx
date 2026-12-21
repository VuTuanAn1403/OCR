import { useEffect, useState } from "react";
import { useApi, fmt, type Props } from "../../shared/api";
import { Empty, JsonFile } from "../../shared/ui";
export function Blind(p: Props & { changed?: () => void }) {
  const { api, localDownload, request } = useApi();
  const [id, I] = useState(p.docs[0]?.id),
    [rater, R] = useState(""),
    [busy, B] = useState(false),
    [state, S] = useState<any>(),
    [error, E] = useState("");
  useEffect(() => {
    if (!id) return;
    let live = true;
    S(null);
    E("");
    api("/blind-packages/" + id)
      .then((s) => live && S(s))
      .catch((e) => live && E(e.message));
    return () => {
      live = false;
    };
  }, [id]);
  async function download() {
    B(true);
    E("");
    try {
      const res = await request("/blind-packages/export", { id, rater });
      localDownload(await res.blob(), "phieu-" + rater + ".zip");
    } catch (e) {
      E((e as Error).message);
    } finally {
      B(false);
    }
  }
  if (!id) return <Empty>Cần tài liệu để xuất gói chấm độc lập.</Empty>;
  return (
    <section className="panel padded stack">
      <h2>Chấm độc lập và phân xử</h2>
      <p>
        Chọn hai chuyên gia chưa xem gợi ý của báo cáo. Mỗi người giải nén gói
        riêng, mở index.html, chấm đủ 18 chỉ báo và trả lại submissions.json.
      </p>
      <div className="row wrap">
        <select
          aria-label="Báo cáo chấm độc lập"
          disabled={busy}
          value={id}
          onChange={(e) => {
            I(e.target.value);
            p.open(p.docs.find((x) => x.id === e.target.value)!);
          }}
        >
          {p.docs.map((x) => (
            <option value={x.id} key={x.id}>
              {x.company} · {x.year}
            </option>
          ))}
        </select>
        <input
          style={{ maxWidth: 210 }}
          value={rater}
          onChange={(e) => R(e.target.value)}
          placeholder="Mã chuyên gia"
        />
        <button
          className="primary"
          disabled={busy || !rater.trim()}
          onClick={download}
        >
          {busy ? "Đang dựng ảnh…" : "Tạo gói độc lập"}
        </button>
      </div>
      <small>
        Gói có ảnh toàn bộ trang, có thể mất vài phút cho tài liệu dài. Hệ thống
        chỉ theo dõi mã người chấm khai báo trên máy.
      </small>
      {error && <p className="error">{error}</p>}
      <div className="row wrap">
        <JsonFile
          title="Nhập phiếu đã chấm"
          load={async (form) => {
            await api("/blind-packages/import?report_id=" + id, form);
            S(await api("/blind-packages/" + id));
            E("");
            p.notice("Đã nhập phiếu chấm độc lập");
          }}
        />
        <button
          onClick={() =>
            api("/blind-packages/" + id)
              .then(S)
              .catch((e) => E(e.message))
          }
        >
          Đối soát hai phiếu
        </button>
      </div>
      {state && <p>Đã nộp {state.count}/2 phiếu</p>}
      {state?.forms && (
        <>
          <p>
            Kappa có trọng số · {fmt(state.agreement.kappa)} ·{" "}
            {state.agreement.n} cặp đủ điểm · MAE {fmt(state.agreement.mae)} ·{" "}
            {state.agreement.missing} cặp thiếu
          </p>
          <div className="scroll">
            <table>
              <thead>
                <tr>
                  <th>Chỉ báo</th>
                  <th>Phiếu A</th>
                  <th>Phiếu B</th>
                  {state.adjudicated && <th>Đã phân xử</th>}
                </tr>
              </thead>
              <tbody>
                {Object.keys(p.data.indicators).map((k) => (
                  <tr key={k}>
                    <td>{k}</td>
                    {state.forms.map((x: any, i: number) => (
                      <td key={i}>
                        {x[k].score ?? "—"} · {x[k].reason} ·{" "}
                        {x[k].page ? "Trang " + x[k].page + " · " : ""}
                        {x[k].quote}
                      </td>
                    ))}
                    {state.adjudicated && (
                      <td>
                        {state.adjudicated.values[k].score ?? "—"} ·{" "}
                        {state.adjudicated.values[k].reason}
                      </td>
                    )}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          {state.adjudicated ? (
            <div className="callout">
              <b>Đã phân xử · {state.adjudicated.reviewer}</b>
              <p>
                Máy và kết quả phân xử · MAE{" "}
                {fmt(state.adjudicated.machine.mae)} · Kappa{" "}
                {fmt(state.adjudicated.machine.kappa)} · Khớp trong 5 gợi ý{" "}
                {state.adjudicated.top5_matches}/{state.adjudicated.positives}
              </p>
              <button
                onClick={() =>
                  localDownload(
                    new Blob([JSON.stringify(state.adjudicated, null, 2)], {
                      type: "application/json",
                    }),
                    "ket-qua.json",
                  )
                }
              >
                Tải lại kết quả phân xử
              </button>
            </div>
          ) : (
            <div className="row wrap">
              <button
                onClick={() =>
                  localDownload(
                    new Blob([JSON.stringify(state.forms[0], null, 2)]),
                    "phan-xu.json",
                  )
                }
              >
                Lấy mẫu từ phiếu A
              </button>
              {p.user === "Chuyên gia" ? (
                <button onClick={p.identify}>Chọn người phân xử</button>
              ) : (
                <JsonFile
                  title="Nhập kết quả phân xử"
                  load={async (values) => {
                    const v = await api("/blind-adjudications", {
                      id,
                      values,
                      reviewer: p.user,
                    });
                    S({ ...state, adjudicated: v });
                    p.changed?.();
                    localDownload(
                      new Blob([JSON.stringify(v, null, 2)]),
                      "ket-qua.json",
                    );
                  }}
                />
              )}
            </div>
          )}
        </>
      )}
    </section>
  );
}
