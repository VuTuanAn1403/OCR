import { useState } from "react";
import { useApi, fmt, label, type Props } from "../../shared/api";
import { JsonFile, RevealScores } from "../../shared/ui";
export function Weights(
  p: Props & { view: any; setView: (view: any) => void; original: any },
) {
  const { api, downloadFile } = useApi();
  const { view, setView: W } = p;
  const [busy, wait] = useState(false);
  function reset() {
    if (view.version === "preview") W(p.original);
    E("");
  }
  const [selected, S] = useState<string[]>([]),
    [version, V] = useState(""),
    [survey, B] = useState(false),
    [error, E] = useState("");
  const eligible = p.data.documents.filter(
    (d) => d.rubric === p.data.rubric && d.reviewed.valid === 18,
  );
  async function run(freeze = false) {
    if (freeze && p.user === "Chuyên gia") {
      p.identify();
      return;
    }
    E("");
    wait(true);
    try {
      const ans = await api("/weights/" + (freeze ? "freeze" : "preview"), {
        ids: selected,
        survey,
        ...(freeze
          ? { version, reviewer: p.user, preview_id: view.preview_id }
          : {}),
      });
      W(ans);
      if (freeze) {
        p.notice("Đã chốt trọng số thử nghiệm " + version);
        V("");
        await p.refresh();
      }
    } catch (e) {
      E((e as Error).message);
      if (freeze) W(p.original);
    } finally {
      wait(false);
    }
  }
  return (
    <div className="stack">
      <fieldset className="panel padded stack" disabled={busy}>
        <h2>Tập tham chiếu đã duyệt</h2>
        <p>
          Chỉ dùng báo cáo có đủ 18 điểm chuyên gia. Thêm báo cáo không thay đổi
          phiên bản đã chốt.
        </p>
        <RevealScores showScores={p.showScores} user={p.user} />
        {eligible.length ? (
          <div className="row wrap">
            {eligible.map((d) => (
              <label className="check" key={d.id}>
                <input
                  type="checkbox"
                  checked={selected.includes(d.id)}
                  onChange={() => {
                    reset();
                    S((ids) =>
                      ids.includes(d.id)
                        ? ids.filter((x) => x !== d.id)
                        : [...ids, d.id],
                    );
                  }}
                />
                {d.company} · {d.year} · {d.run}
              </label>
            ))}
          </div>
        ) : (
          <p className="callout">
            Cần ít nhất hai doanh nghiệp cùng năm đã duyệt đủ và có điểm khác
            nhau để chốt thử nghiệm.
          </p>
        )}
        <div className="row wrap">
          <button
            className="button"
            onClick={() =>
              downloadFile("/weights/template", "phieu.json").catch((e) =>
                E(e.message),
              )
            }
          >
            Mẫu phiếu AHP
          </button>
          <JsonFile
            title="Nhập phiếu khảo sát"
            load={async (data) => {
              await api("/weights/ahp-ballots", data);
              reset();
              await p.refresh();
              p.notice("Đã nhập phiếu AHP");
            }}
          />
          <label className="check">
            <input
              type="checkbox"
              checked={survey}
              onChange={(e) => {
                reset();
                B(e.target.checked);
              }}
            />
            Dùng khảo sát ({p.data.ballots.length})
          </label>
        </div>
        <div className="row wrap">
          <button onClick={() => run()} disabled={selected.length < 2}>
            Xem trước
          </button>
          <input
            style={{ maxWidth: 210 }}
            placeholder="Mã phiên bản mới"
            aria-label="Mã phiên bản mới"
            value={version}
            onChange={(e) => V(e.target.value)}
          />
          <button
            className="primary"
            disabled={
              !version.trim() ||
              selected.length < 2 ||
              view.version !== "preview" ||
              !view.preview_id
            }
            onClick={() => run(true)}
          >
            Chốt thử nghiệm
          </button>
        </div>
        <small>
          Chọn báo cáo và xem trước để kiểm tra trọng số trước khi chốt.
        </small>
        {error && (
          <p role="alert" className="error">
            {error}
          </p>
        )}
      </fieldset>
      <section className="panel table">
        <div className="tabletools">
          <h2>
            {view.version === "preview"
              ? "Xem trước chưa chốt"
              : label(view.state)}{" "}
            · {view.version} · AHP {view.source === "DEMO" ? "mẫu" : "khảo sát"}
          </h2>
          <select
            aria-label="Phiên bản trọng số hiển thị"
            disabled={busy}
            value={view.version}
            onChange={(e) =>
              W(p.data.weights.find((w) => w.version === e.target.value))
            }
          >
            {view.version === "preview" && (
              <option value="preview">Xem trước</option>
            )}
            {p.data.weights.map((w) => (
              <option value={w.version} key={w.version}>
                {w.version}
              </option>
            ))}
          </select>
        </div>
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Chỉ báo</th>
                <th>AHP (50%)</th>
                <th>
                  {view.state === "PROVISIONAL" ? "Chia đều" : "Entropy"} (50%)
                </th>
                <th>Kết hợp</th>
              </tr>
            </thead>
            <tbody>
              {Object.keys(view.w).map((k) => (
                <tr key={k}>
                  <td>
                    {k} · {p.data.indicators[k].name}
                  </td>
                  {["a", "e", "w"].map((s) => (
                    <td key={s}>{fmt(100 * view[s][k])}%</td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <section className="panel padded">
        <h3>Tính nhất quán và đồng thuận</h3>
        {view.refs && (
          <p>
            {view.refs.length} báo cáo tham chiếu · Tỷ lệ điểm 0{" "}
            {fmt(100 * view.zero_share)}% ·{" "}
            {view.version === "preview"
              ? "Chưa chốt"
              : "Người chốt " + view.reviewer}
          </p>
        )}
        {Object.entries(view.consensus).map(([k, x]: [string, any]) => (
          <p key={k}>
            {k} · CR {x.cr.toFixed(5)} · Kendall W {fmt(x.W)} ·{" "}
            {x.opposed.length} cặp bất đồng lớn
          </p>
        ))}
        {Object.entries(view.years).map(([y, x]: [string, any]) => (
          <p key={y}>
            {y} · {x.n} doanh nghiệp ·{" "}
            {x.excluded ? "Loại vì " + x.excluded : "Đã dùng"}
          </p>
        ))}
        {view.sensitivity && (
          <details>
            <summary>So sánh độ nhạy</summary>
            <div className="scroll">
              <table>
                <thead>
                  <tr>
                    <th>Biến thể</th>
                    <th>Δ lớn nhất</th>
                    <th>Đổi hạng</th>
                    <th>Spearman</th>
                  </tr>
                </thead>
                <tbody>
                  {view.sensitivity.map((x: any) => (
                    <tr key={x.name}>
                      <td>{x.name}</td>
                      <td>{x.error || fmt(x.max)}</td>
                      <td>{x.changed}</td>
                      <td>{fmt(x.rho)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </details>
        )}
      </section>
    </div>
  );
}
