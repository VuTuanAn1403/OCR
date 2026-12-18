import { useState } from "react";
import { api, type Review } from "../shared/api";
import { Modal } from "../shared/ui";
import type { View } from "./inspector";

type Draft = {
  picked: boolean;
  score: string;
  source: string;
  checked: boolean;
  reason: string;
};

export function Batch(p: View & { codes: string[]; close: () => void }) {
  const [snapshot] = useState(p.report);
  const [draft, set] = useState<Record<string, Draft>>(() =>
    Object.fromEntries(
      p.codes
        .filter((k) => !snapshot.decisions[k])
        .map((k) => {
          const h = snapshot.scores[k];
          return [
            k,
            {
              picked: false,
              score: String(h.score ?? ""),
              source: h.score ? h.evidence[0]?.id || "" : "",
              checked: false,
              reason: h.score !== null ? h.reason : "",
            },
          ];
        }),
    ),
  );
  const [busy, start] = useState(false);
  const [error, fail] = useState("");
  const chosen = Object.keys(draft).filter((k) => draft[k].picked);
  function change(k: string, values: Partial<Draft>) {
    set((prev) => ({ ...prev, [k]: { ...prev[k], ...values } }));
  }
  async function save() {
    if (!chosen.length || busy) return;
    if (p.user === "Chuyên gia") {
      p.identify();
      return;
    }
    start(true);
    fail("");
    try {
      const reviews: Review[] = chosen.map((code) => {
        const x = draft[code];
        const score = x.score === "" ? null : Number(x.score);
        if (!x.reason.trim()) throw Error(code + " cần lý do.");
        if (score && !x.source)
          throw Error(
            code + " cần dẫn chứng. Mở hồ sơ riêng nếu cần bổ sung nguồn.",
          );
        if (score === 0 && snapshot.warnings && !x.checked)
          throw Error(code + " cần xác nhận đã kiểm tra cảnh báo.");
        return {
          code,
          score,
          reason: x.reason.trim(),
          reviewer: p.user,
          row_version: 0,
          evidence: x.source ? [x.source] : [],
          coverage_checked: x.checked,
        };
      });
      const result = await api(
        "/assessments/" + snapshot.id + "/reviews/batch",
        { reviews },
      );
      await p.refresh();
      p.notice(
        "Đã lưu " + result.saved + " quyết định cho " + snapshot.company,
      );
      p.close();
    } catch (e) {
      fail((e as Error).message);
    } finally {
      start(false);
    }
  }
  return (
    <div className="v31">
      <div className="tool">
        <Modal
          title={
            "Duyệt nhiều chỉ báo · " + snapshot.company + " " + snapshot.year
          }
          close={() => !busy && p.close()}
        >
          <p>
            Chỉ lưu những dòng bạn tích chọn trong bộ lọc hiện tại. Mỗi điểm
            dương cần một dẫn chứng. Mở từng chỉ báo để đối chiếu thêm nguồn
            hoặc sửa quyết định cũ.
          </p>
          <div className="scroll mp-batch">
            <table>
              <thead>
                <tr>
                  <th>Chọn</th>
                  <th>Chỉ báo</th>
                  <th>Máy</th>
                  <th>Điểm duyệt</th>
                  <th>Dẫn chứng và lý do</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(draft).map(([k, x]) => {
                  const h = snapshot.scores[k];
                  const source = h.evidence.find((e) => e.id === x.source);
                  return (
                    <tr key={k}>
                      <td>
                        <input
                          type="checkbox"
                          aria-label={"Chọn " + k}
                          checked={x.picked}
                          onChange={(e) =>
                            change(k, { picked: e.target.checked })
                          }
                        />
                      </td>
                      <td>
                        <b>{k}</b>
                        <p>{p.data.indicators[k].name}</p>
                      </td>
                      <td>{h.score ?? "—"}</td>
                      <td>
                        <select
                          aria-label={"Điểm duyệt " + k}
                          value={x.score}
                          onChange={(e) =>
                            change(k, {
                              score: e.target.value,
                              reason:
                                e.target.value === String(h.score)
                                  ? h.reason
                                  : "",
                              checked: false,
                            })
                          }
                        >
                          {[0, 1, 2, 3].map((i) => (
                            <option key={i}>{i}</option>
                          ))}
                          <option value="">Thiếu dữ liệu</option>
                        </select>
                      </td>
                      <td>
                        {!!h.evidence.length && (
                          <select
                            aria-label={"Nguồn " + k}
                            value={x.source}
                            onChange={(e) =>
                              change(k, { source: e.target.value })
                            }
                          >
                            <option value="">Chưa chọn nguồn</option>
                            {h.evidence.map((ev, i) => (
                              <option key={ev.id} value={ev.id}>
                                Trang {ev.page} · Đoạn {i + 1}
                              </option>
                            ))}
                          </select>
                        )}
                        {source && <p className="mp-raw">{source.row.raw}</p>}
                        {x.score === "0" && snapshot.warnings > 0 && (
                          <label className="check">
                            <input
                              type="checkbox"
                              aria-label={"Kiểm tra cảnh báo " + k}
                              checked={x.checked}
                              onChange={(e) =>
                                change(k, { checked: e.target.checked })
                              }
                            />
                            Đã kiểm tra các trang cảnh báo
                          </label>
                        )}
                        <textarea
                          rows={2}
                          aria-label={"Lý do " + k}
                          maxLength={4000}
                          placeholder="Lý do quyết định"
                          value={x.reason}
                          onChange={(e) =>
                            change(k, { reason: e.target.value })
                          }
                        />
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {error && (
            <p className="error" role="alert">
              {error} Chưa ghi dòng nào.{" "}
              <button
                onClick={async () => {
                  await p.refresh();
                  p.close();
                }}
              >
                Đọc lại hồ sơ
              </button>
            </p>
          )}
          <div className="row wrap">
            <span>Người duyệt · {p.user}</span>
            <button
              className="primary"
              disabled={busy || !chosen.length}
              onClick={save}
            >
              {busy ? "Đang lưu…" : "Lưu " + chosen.length + " quyết định"}
            </button>
          </div>
        </Modal>
      </div>
    </div>
  );
}
