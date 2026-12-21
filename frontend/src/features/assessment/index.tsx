import { phase2 } from "../../shared/api";
import { useDrafts, type Content } from "../../shared/api/drafts";
import { useState, useEffect, useRef, useLayoutEffect } from "react";
import { ArrowLeft, BookOpen, Check, ChevronRight, Search } from "lucide-react";
import { Keywords } from "../keywords";
import { ReviewHistory } from "../reviews";
import { Mark } from "../../shared/page-viewer/Mark";
import { ProtectedImage } from "../../shared/page-viewer/ProtectedImage";
import Viewer from "../../shared/page-viewer";
import { useApi, fmt, label, type Props, type Review } from "../../shared/api";
import { Empty } from "../../shared/ui";
import type { Report } from "../../shared/reports/types";
import { sameDocument } from "../../app/selection";
export default function Assessment(
  p: Props & {
    id: string;
    report: Report;
    tab: string;
    initialCode?: string;
    initialEvidence?: string;
    close?: () => void;
  },
) {
  const { api } = useApi();
  const [doc, D] = useState<any>(p.report),
    [code, C] = useState(""),
    [page, P] = useState(1),
    [focus, F] = useState(""),
    [refs, R] = useState<string[]>([]),
    [score, S] = useState<number | null>(null),
    [reason, T] = useState(""),
    [manual, M] = useState(""),
    [manualPage, MP] = useState(1),
    [region, setRegion] = useState<number[] | null>(null),
    [regions, setRegions] = useState<string[]>([]),
    [verified, V] = useState(false),
    [q, Q] = useState(""),
    [results, A] = useState<any[]>([]),
    [saving, B] = useState(false),
    [error, E] = useState(""),
    [tab, H] = useState(p.tab);
  const queue = useDrafts(p.id);
  const entry = queue.entries.get(code);
  const skip = useRef(true);
  const [comparison, compare] = useState(false);
  function content(): Content {
    return {
      score,
      reason,
      evidence: refs,
      checked_regions: regions,
      coverage_checked: verified,
      coverage_token: verified ? doc.coverage_token : null,
      transcription:
        manual || region ? { text: manual, page: manualPage, region } : null,
    };
  }
  useLayoutEffect(() => {
    if (!phase2 || !code) return;
    if (skip.current) {
      skip.current = false;
      return;
    }
    queue.edit(code, doc.decisions[code]?.row_version ?? 0, content());
  }, [
    code,
    score,
    reason,
    refs,
    manual,
    manualPage,
    region,
    verified,
    regions,
  ]);
  useLayoutEffect(() => {
    if (code && phase2) queue.positions.set(code, { page, focus });
  }, [queue, code, page, focus]);
  async function load() {
    const x = await api(
      "/assessments/" + p.id + "?reviewer=" + encodeURIComponent(p.user),
    );
    if (!sameDocument(p.report, x))
      throw Error("Không thể mở hồ sơ. Thông tin trả về không khớp.");
    D(x);
    return x;
  }
  useEffect(() => {
    // The parent already verified this snapshot. A new document or viewer remounts the form.
    if (phase2 && !queue.ready) return;
    const x = p.report;
    choose(
      x,
      (p.initialCode && Object.hasOwn(x.scores, p.initialCode)
        ? p.initialCode
        : null) ||
        Object.keys(x.scores).find((k) => (x.scores[k].score ?? 0) > 0) ||
        "CX1",
      p.initialEvidence,
    );
  }, [queue.ready]);
  function choose(x: any, k: string, selected?: string) {
    if (phase2 && code && code !== k) void queue.flush(code).catch(() => {});
    skip.current = true;
    compare(false);
    const hint = x.scores[k],
      old = x.decisions[k],
      e =
        hint.evidence.find(
          (item: { id: string }) => encodeURIComponent(item.id) === selected,
        ) ?? hint.evidence[0];
    C(k);
    const draft = queue.content(k);
    const position = !selected && phase2 ? queue.positions.get(k) : undefined;
    const source = draft?.evidence?.[0];
    const savedPage =
      draft?.transcription?.page ??
      hint.evidence.find((item: { id: string }) => item.id === source)?.page;
    P(position?.page ?? (!selected ? savedPage : undefined) ?? e?.page ?? 1);
    F(
      position?.focus ??
        (!selected && savedPage ? (source ?? "") : (e?.id ?? "")),
    );
    R(
      old?.evidence ??
        (e && hint.score > 0 && e.value === hint.score ? [e.id] : []),
    );
    S(old ? old.score : hint.score);
    T(old?.reason || "");
    M(old?.transcription ? JSON.parse(old.transcription).text : "");
    MP(old?.transcription ? JSON.parse(old.transcription).page : e?.page || 1);
    setRegion(
      old?.transcription ? JSON.parse(old.transcription).region || null : null,
    );
    V(false);
    setRegions([]);
    if (phase2 && draft) {
      R(draft.evidence ?? []);
      S(draft.score ?? null);
      T(draft.reason);
      M(draft.transcription?.text ?? "");
      MP(draft.transcription?.page ?? 1);
      setRegion(draft.transcription?.region ?? null);
      setRegions(draft.checked_regions ?? []);
      V(draft.coverage_checked && draft.coverage_token === x.coverage_token);
    }
    A([]);
    Q("");
    E("");
  }
  function move(n: number, id = "") {
    P(Math.max(1, Math.min(doc.pages, Math.trunc(n) || 1)));
    F(id);
  }
  function toggle(id: string) {
    R((xs) => (xs.includes(id) ? xs.filter((r) => r !== id) : [...xs, id]));
  }
  if (phase2 && queue.error)
    return (
      <Empty>
        {queue.error}
        <button onClick={() => queue.open()}>Thử lại</button>
      </Empty>
    );
  if (!doc || !code) return <Empty>{error || "Đang mở hồ sơ…"}</Empty>;
  const keys = Object.keys(p.data.indicators),
    rule = p.data.indicators[code],
    hint = doc.scores[code],
    prev = doc.decisions[code],
    past = doc.previous.find((x: any) => x.event.code === code);
  const base = prev?.row_version ?? 0;
  const conflict = entry && (entry.conflict || base !== entry.base);
  const pending = queue.receipts.filter((x) => x.status === "pending");
  async function attempt(fn: () => Promise<unknown>) {
    E("");
    B(true);
    try {
      await fn();
    } catch (err) {
      E((err as Error).message);
    } finally {
      B(false);
    }
  }
  async function save() {
    if (p.user === "Chuyên gia") {
      p.identify();
      return;
    }
    B(true);
    E("");
    try {
      const data: Review = {
        code,
        score,
        reason: reason.trim() || (score === hint.score ? hint.reason : ""),
        reviewer: p.user,
        row_version: prev?.row_version || 0,
        evidence: refs,
        coverage_checked: verified,
        transcription: manual.trim()
          ? { text: manual, page: manualPage, region }
          : null,
      };
      if (phase2) {
        if (!entry || !reason.trim())
          queue.edit(code, base, { ...content(), reason: data.reason }, false);
        await queue.confirm([code], "single");
      } else await api("/assessments/" + p.id + "/reviews", data);
      p.notice("Đã lưu quyết định " + code);
      const x = await load().catch(() => {
        E(
          "Đã xác nhận " +
            code +
            ". Chưa tải được dữ liệu mới. Hãy tải lại, không gửi lại quyết định.",
        );
        return null;
      });
      if (!x) return;
      await p.refresh();
      const next = [...keys.slice(keys.indexOf(code) + 1), ...keys].find(
        (k) => !x.decisions[k],
      );
      choose(x, next || code);
    } catch (e) {
      E((e as Error).message);
    } finally {
      B(false);
    }
  }
  const search = async () =>
    A(await api("/assessments/" + p.id + "/search?q=" + encodeURIComponent(q)));
  return (
    <>
      {phase2 && (
        <div className="row wrap">
          {queue.receipts[0]?.status === "confirmed" && (
            <span>
              Đã xác nhận · phiên bản {queue.receipts[0].run_revision}
            </span>
          )}
          {pending.map((item) => (
            <button
              key={item.request_id}
              disabled={saving}
              onClick={() =>
                attempt(async () => {
                  if (
                    !window.confirm(
                      "Tiếp tục xác nhận các nháp đã lưu " +
                        item.refs.map((r) => r.code).join(", ") +
                        "?",
                    )
                  )
                    return;
                  await queue.confirm(
                    item.refs.map((r) => r.code),
                    item.kind,
                    item,
                  );
                  const fresh = await load().catch(() => {
                    E(
                      "Đã xác nhận. Chưa tải được hồ sơ mới. Hãy tải lại, không gửi lại quyết định.",
                    );
                    return null;
                  });
                  if (fresh) choose(fresh, code);
                  await p.refresh();
                })
              }
            >
              Tiếp tục xác nhận {item.refs.map((r) => r.code).join(", ")}
            </button>
          ))}
        </div>
      )}
      <div className="overviewbar">
        <button
          className="icon"
          aria-label="Về danh sách"
          onClick={p.close ?? (() => p.go("docs"))}
        >
          <ArrowLeft />
        </button>
        <h2>
          {doc.company} · {doc.year}
        </h2>
        <span className="badge amber">
          {label(doc.state)} · {fmt(doc.machine.total)}
        </span>
        <span className="muted">{doc.reviewed.valid}/18 đã duyệt</span>
        <strong>DTI duyệt {fmt(doc.reviewed.total)}</strong>
        <div className="spacer" />
        {["review", "keywords", "history"].map((k, i) => (
          <button
            key={k}
            className={tab === k ? "active" : ""}
            onClick={() => H(k)}
          >
            {["Chỉ báo", "Từ khóa", "Lịch sử"][i]}
          </button>
        ))}
      </div>
      {tab === "history" ? (
        <ReviewHistory
          doc={doc}
          importDecisions={async (events) => {
            const r = await api("/assessments/" + doc.id + "/import", events);
            const message = "Đã nhập " + r.imported + " · Bỏ qua " + r.skipped;
            try {
              const x = await load();
              choose(x, code);
              if (phase2) await queue.refreshReceipts();
              await p.refresh();
              p.notice(message);
            } catch {
              p.notice(message + ". Hãy tải lại để xem lịch sử mới.");
            }
          }}
        />
      ) : (
        <div className="reviewGrid" inert={phase2 && saving}>
          {tab === "review" && (
            <div className="panel codes">
              <h3>18 chỉ báo</h3>
              {keys.map((k, i) => (
                <div key={k}>
                  {i % 3 === 0 && (
                    <small>{p.data.pillars[k.slice(0, 2)]}</small>
                  )}
                  <button
                    className={code === k ? "active" : ""}
                    onClick={() => choose(doc, k)}
                    title={p.data.indicators[k].name}
                  >
                    <b>{k}</b>
                    <span>
                      {doc.decisions[k] ? (
                        <>
                          <Check />
                          {doc.decisions[k].score ?? "—"}
                        </>
                      ) : (
                        (doc.scores[k].score ?? "—")
                      )}
                    </span>
                  </button>
                </div>
              ))}
            </div>
          )}
          <Viewer
            doc={doc}
            page={page}
            move={move}
            focus={focus}
            select={(id) => {
              F(id);
              if (tab === "review" && !refs.includes(id)) toggle(id);
            }}
          />
          {tab === "keywords" ? (
            <Keywords doc={doc} move={move} />
          ) : (
            <div key={code} className="panel assessment">
              <div className="heading">
                <span className="eyebrow">
                  {code} · {p.data.pillars[code.slice(0, 2)]}
                </span>
                <span className="badge good">
                  Máy đề xuất {hint.score ?? "—"}/3
                </span>
              </div>
              <h2>{rule.name}</h2>
              <p>{rule.question}</p>
              <details>
                <summary>Thang điểm và điều kiện chấm</summary>
                {rule.levels.map((l, i) => (
                  <p key={i}>
                    <b>{i}</b> · {l}
                  </p>
                ))}
              </details>
              {past && (
                <div className="callout">
                  {past.exact
                    ? "Quyết định trước"
                    : "Nguồn hoặc quy trình chấm đã thay đổi, cần duyệt lại"}{" "}
                  · {past.event.score ?? "—"} · {past.event.reason}
                  {past.links.map((link: any, i: number) => (
                    <details key={i}>
                      <summary>Nguồn trước · Trang {link.page}</summary>
                      <p>{link.text}</p>
                      <button onClick={() => move(link.page, link.match || "")}>
                        {link.match
                          ? "Đối chiếu vị trí · " +
                            Math.round(link.iou * 100) +
                            "% trùng khung"
                          : "Mở trang để tìm lại"}
                      </button>
                    </details>
                  ))}
                </div>
              )}
              <h3>Dẫn chứng ({hint.evidence.length})</h3>
              <p className="caption">{hint.reason}</p>
              {hint.evidence.map((e: any) => (
                <div
                  key={e.id}
                  className={"ev " + (focus === e.id ? "picked" : "")}
                >
                  <div className="heading">
                    <button className="link" onClick={() => move(e.page, e.id)}>
                      <BookOpen />
                      Trang {e.page}
                    </button>
                    {e.review && <small>Kiểm tra OCR</small>}
                    <label className="check">
                      <input
                        type="checkbox"
                        checked={refs.includes(e.id)}
                        onChange={() => toggle(e.id)}
                      />
                      Chọn
                    </label>
                  </div>
                  <button className="quote" onClick={() => move(e.page, e.id)}>
                    {e.row.raw}
                  </button>
                  <details>
                    <summary>Ngữ cảnh và ảnh trích</summary>
                    <p>{e.excerpt}</p>
                    <small>
                      {e.row.unit?.text} · {e.id}
                    </small>
                    {doc.has_pdf && e.row.bbox && (
                      <ProtectedImage
                        alt="Ảnh cắt dẫn chứng"
                        path={
                          "/evidence/" +
                          doc.id +
                          "/crop?eid=" +
                          encodeURIComponent(e.id)
                        }
                      />
                    )}
                  </details>
                </div>
              ))}
              <form
                className="row"
                onSubmit={(e) => {
                  e.preventDefault();
                  search().catch((e) => E(e.message));
                }}
              >
                <input
                  value={q}
                  onChange={(e) => Q(e.target.value)}
                  placeholder="Tìm thêm trong báo cáo"
                />
                <button disabled={!q.trim()} aria-label="Tìm dẫn chứng">
                  <Search />
                </button>
              </form>
              {results.map((r) => (
                <div key={r.id} className="ev">
                  <button className="quote" onClick={() => move(r.page, r.id)}>
                    Trang {r.page} · {r.raw}
                  </button>
                  <button onClick={() => toggle(r.id)}>
                    {refs.includes(r.id) ? "Bỏ chọn" : "Chọn làm dẫn chứng"}
                  </button>
                </div>
              ))}
              <details>
                <summary>{refs.length} nguồn đã chọn</summary>
                {refs.map((x) => (
                  <button key={x} className="textrow" onClick={() => toggle(x)}>
                    Bỏ · {x}
                  </button>
                ))}
              </details>
              <h3>Quyết định của {p.user}</h3>
              <div className="switch scores">
                {[0, 1, 2, 3, null].map((k) => (
                  <button
                    key={String(k)}
                    className={score === k ? "active" : ""}
                    onClick={() => S(k)}
                  >
                    {k ?? "Thiếu dữ liệu"}
                  </button>
                ))}
              </div>
              {score !== null && (
                <p className="caption">{rule.levels[score]}</p>
              )}
              <textarea
                placeholder="Lý do duyệt hoặc sửa điểm"
                rows={2}
                value={reason}
                onChange={(e) => T(e.target.value)}
              />
              <details>
                <summary>Chép bổ sung từ trang PDF</summary>
                <button
                  onClick={() => {
                    MP(page);
                    setRegion(null);
                  }}
                >
                  Dùng trang đang xem
                </button>
                {doc.has_pdf && manualPage >= 1 && manualPage <= doc.pages && (
                  <Mark
                    id={doc.id}
                    page={manualPage}
                    value={region}
                    change={setRegion}
                  />
                )}
                <label>
                  Số trang
                  <input
                    type="number"
                    min="1"
                    max={doc.pages}
                    value={manualPage}
                    onChange={(e) => {
                      MP(+e.target.value);
                      setRegion(null);
                    }}
                  />
                </label>
                <textarea
                  value={manual}
                  onChange={(e) => M(e.target.value)}
                  placeholder="Nguyên văn đọc từ ảnh PDF"
                />
              </details>
              {doc.warnings > 0 && (
                <details>
                  <summary>{doc.warnings} trang có cảnh báo độ phủ</summary>
                  <div className="row wrap">
                    {Object.keys(doc.coverage).map((n) => (
                      <button
                        title={doc.coverage[n].join(" · ")}
                        key={n}
                        onClick={() => move(+n)}
                      >
                        {n}
                      </button>
                    ))}
                  </div>
                </details>
              )}
              {phase2 &&
                score === 0 &&
                doc.review_regions?.map(
                  (r: { id: string; page: number; message: string }) => (
                    <div key={r.id}>
                      <button onClick={() => move(r.page)}>
                        Xem trang {r.page}
                      </button>
                      <label className="check">
                        <input
                          type="checkbox"
                          checked={regions.includes(r.id)}
                          onChange={(e) => {
                            V(false);
                            setRegions(
                              e.target.checked
                                ? [...regions, r.id]
                                : regions.filter((id) => id !== r.id),
                            );
                          }}
                        />
                        Đã kiểm tra · {r.message}
                      </label>
                    </div>
                  ),
                )}
              {score === 0 && doc.warnings > 0 && (
                <label className="check">
                  <input
                    type="checkbox"
                    disabled={
                      phase2 &&
                      doc.review_regions?.some(
                        (r: { id: string }) => !regions.includes(r.id),
                      )
                    }
                    checked={verified}
                    onChange={(e) => V(e.target.checked)}
                  />
                  Đã đối chiếu các trang có cảnh báo trước khi xác nhận 0.
                </label>
              )}
              {error && (
                <p className="error">
                  {error}{" "}
                  <button
                    onClick={() =>
                      load()
                        .then((x) => choose(x, code))
                        .catch((e) => E(e.message))
                    }
                  >
                    Tải lại
                  </button>
                </p>
              )}
              {phase2 && (
                <>
                  <p role="status">
                    {conflict
                      ? "Xung đột · Cần đối chiếu"
                      : (entry?.message ?? "Chưa lưu nháp")}
                  </p>
                  <div className="row wrap">
                    <button
                      disabled={saving || !!conflict}
                      onClick={() =>
                        attempt(async () => {
                          if (!entry) queue.edit(code, base, content(), false);
                          await queue.flush(code);
                        })
                      }
                    >
                      Lưu nháp
                    </button>
                    {entry && (
                      <button
                        disabled={saving}
                        onClick={() =>
                          attempt(async () => {
                            compare(false);
                            if (!conflict) await queue.flush(code);
                            await queue.compare(code);
                            await load();
                            compare(true);
                          })
                        }
                      >
                        Đối chiếu hoặc bỏ nháp
                      </button>
                    )}
                  </div>
                  {comparison && entry && (
                    <div>
                      <p>
                        Quyết định v{base} · {prev?.score ?? "—"} ·{" "}
                        {prev?.reason ?? "Chưa có"}
                      </p>
                      <p>
                        Nháp trên máy chủ · {entry.remote?.content.score ?? "—"}{" "}
                        · {entry.remote?.content.reason ?? "Chưa có"}
                      </p>
                      {entry.remote && (
                        <p>
                          Bản nháp v{entry.remote.draft_version} ·{" "}
                          {entry.remote.content.evidence?.length ?? 0} dẫn chứng
                          {entry.remote.content.transcription && (
                            <>
                              {" "}
                              · Trang {
                                entry.remote.content.transcription.page
                              }{" "}
                              · {entry.remote.content.transcription.text}
                            </>
                          )}
                        </p>
                      )}
                      <button
                        onClick={() => {
                          queue.keep(code, base);
                          compare(false);
                        }}
                      >
                        Giữ nháp để xem sau
                      </button>
                      <button
                        onClick={() =>
                          attempt(async () => {
                            compare(false);
                            await queue.resolve(code, base, false);
                            choose(doc, code);
                          })
                        }
                      >
                        Hợp nhất nội dung đang nhập
                      </button>
                      <button
                        onClick={() =>
                          attempt(async () => {
                            if (window.confirm("Bỏ nháp đã đối chiếu?")) {
                              compare(false);
                              await queue.resolve(code, base, true);
                              choose(doc, code);
                            }
                          })
                        }
                      >
                        Bỏ nháp
                      </button>
                    </div>
                  )}
                </>
              )}
              <button
                className="primary"
                onClick={save}
                disabled={saving || !!conflict}
              >
                {saving
                  ? "Đang lưu…"
                  : prev
                    ? "Lưu thay đổi"
                    : "Xác nhận và tiếp tục"}
                <ChevronRight />
              </button>
            </div>
          )}
        </div>
      )}
    </>
  );
}
