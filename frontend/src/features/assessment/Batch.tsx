import { phase2 } from "../../shared/api";
import { useDrafts } from "../../shared/api/drafts";
import { useState, useEffect } from "react";
import { useApi, type Review } from "../../shared/api";
import { Modal } from "../../shared/ui";
import type { View } from "../../shared/reports/types";

type Draft = {
  picked: boolean;
  score: string;
  source: string;
  checked: boolean;
  regions?: string[];
  reason: string;
};

export function Batch(p: View & { codes: string[]; close: () => void }) {
  const { api } = useApi();
  const [snapshot] = useState(p.report);
  const queue = useDrafts(snapshot.id);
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
  function locked(k: string) {
    const e = queue.entries.get(k),
      c = queue.content(k);
    return !!(
      e?.conflict ||
      e?.base ||
      c?.transcription ||
      (c?.evidence?.length ?? 0) > 1 ||
      c?.evidence?.some(
        (id) => !snapshot.scores[k].evidence.some((item) => item.id === id),
      )
    );
  }
  useEffect(() => {
    if (!phase2 || !queue.ready) return;
    set((prev) =>
      Object.fromEntries(
        Object.entries(prev).map(([k, value]) => {
          const c = queue.content(k);
          return [
            k,
            c
              ? {
                  picked: false,
                  score: String(c.score ?? ""),
                  reason: c.reason,
                  regions: c.checked_regions ?? [],
                  checked:
                    c.coverage_checked &&
                    c.coverage_token === snapshot.coverage_token,
                  source: c.evidence?.[0] ?? "",
                }
              : value,
          ];
        }),
      ),
    );
  }, [queue.ready]);
  function saveDraft(k: string, x: Draft) {
    queue.edit(k, 0, {
      score: x.score === "" ? null : Number(x.score),
      reason: x.reason,
      checked_regions: x.regions ?? [],
      coverage_checked: x.checked,
      coverage_token: x.checked ? snapshot.coverage_token : null,
      evidence: x.source ? [x.source] : [],
      transcription: null,
    });
  }
  function change(k: string, values: Partial<Draft>) {
    if (phase2 && values.picked === undefined)
      saveDraft(k, { ...draft[k], ...values });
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
      const result = phase2
        ? await (async () => {
            for (const k of chosen) {
              if (locked(k)) throw Error("Hãy mở duyệt đơn để đối chiếu " + k);
              if (!queue.entries.has(k)) saveDraft(k, draft[k]);
            }
            const receipt = await queue.confirm(chosen, "batch");
            return { saved: receipt.events?.length };
          })()
        : await api("/assessments/" + snapshot.id + "/reviews/batch", {
            reviews,
          });
      p.notice(
        "Đã lưu " + result.saved + " quyết định cho " + snapshot.company,
      );
      p.close();
      await p
        .refresh()
        .catch(() =>
          p.notice("Đã xác nhận nhóm. Hãy tải lại để xem quyết định mới."),
        );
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
                  if (phase2 && (!queue.ready || locked(k)))
                    return (
                      <tr key={k}>
                        <td colSpan={5}>
                          {k} ·{" "}
                          {queue.ready
                            ? "Mở duyệt đơn để giữ đủ nguồn và đối chiếu nháp"
                            : queue.error || "Đang đọc nháp…"}
                          {queue.ready && (
                            <button
                              onClick={() => {
                                p.close();
                                p.review(k);
                              }}
                            >
                              Duyệt đơn {k}
                            </button>
                          )}
                        </td>
                      </tr>
                    );
                  const h = snapshot.scores[k];
                  const source = h.evidence.find((e) => e.id === x.source);
                  return (
                    <tr key={k} inert={busy}>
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
                        {phase2 && (
                          <p role="status">{queue.entries.get(k)?.message}</p>
                        )}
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
                        {phase2 &&
                          x.score === "0" &&
                          !!snapshot.review_regions?.length && (
                            <button
                              onClick={() => {
                                p.close();
                                p.review(k);
                              }}
                            >
                              Mở trang cần kiểm tra · {k}
                            </button>
                          )}
                        {phase2 &&
                          x.score === "0" &&
                          snapshot.review_regions?.map(
                            (r: {
                              id: string;
                              page: number;
                              message: string;
                            }) => (
                              <label className="check" key={r.id}>
                                <input
                                  type="checkbox"
                                  checked={x.regions?.includes(r.id) ?? false}
                                  onChange={(e) =>
                                    change(k, {
                                      checked: false,
                                      regions: e.target.checked
                                        ? [...(x.regions ?? []), r.id]
                                        : x.regions?.filter(
                                            (id) => id !== r.id,
                                          ),
                                    })
                                  }
                                />
                                Đã kiểm trang {r.page} · {r.message}
                              </label>
                            ),
                          )}
                        {x.score === "0" && snapshot.warnings > 0 && (
                          <label className="check">
                            <input
                              type="checkbox"
                              aria-label={"Kiểm tra cảnh báo " + k}
                              disabled={
                                phase2 &&
                                snapshot.review_regions?.some(
                                  (r: { id: string }) =>
                                    !x.regions?.includes(r.id),
                                )
                              }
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
              {error}{" "}
              {phase2 ? "Mở duyệt đơn để tra kết quả." : "Chưa ghi dòng nào."}{" "}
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
            {phase2 && (
              <button
                disabled={busy || !queue.ready || !chosen.length}
                onClick={async () => {
                  start(true);
                  try {
                    for (const k of chosen)
                      if (!locked(k) && !queue.entries.has(k))
                        saveDraft(k, draft[k]);
                    await queue.flushAll();
                  } catch (e) {
                    fail((e as Error).message);
                  } finally {
                    start(false);
                  }
                }}
              >
                Lưu nháp
              </button>
            )}
            <button
              className="primary"
              disabled={busy || !chosen.length}
              onClick={save}
            >
              {busy
                ? "Đang lưu…"
                : (phase2 ? "Xác nhận " : "Lưu ") +
                  chosen.length +
                  " quyết định"}
            </button>
          </div>
        </Modal>
      </div>
    </div>
  );
}
