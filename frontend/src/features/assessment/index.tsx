import { useState, useEffect } from "react";
import { ArrowLeft, BookOpen, Check, ChevronRight, Search } from "lucide-react";
import { Keywords } from "../keywords";
import { ReviewHistory } from "../reviews";
import { Mark } from "../../shared/page-viewer/Mark";
import Viewer from "../../shared/page-viewer";
import {
  api,
  base,
  fmt,
  label,
  type Props,
  type Review,
} from "../../shared/api";
import { Empty } from "../../shared/ui";
export default function Assessment(
  p: Props & {
    id: string;
    tab: string;
    initialCode?: string;
    initialEvidence?: string;
    close?: () => void;
  },
) {
  const [doc, D] = useState<any>(),
    [code, C] = useState(""),
    [page, P] = useState(1),
    [focus, F] = useState(""),
    [refs, R] = useState<string[]>([]),
    [score, S] = useState<number | null>(null),
    [reason, T] = useState(""),
    [manual, M] = useState(""),
    [manualPage, MP] = useState(1),
    [region, setRegion] = useState<number[] | null>(null),
    [verified, V] = useState(false),
    [q, Q] = useState(""),
    [results, A] = useState<any[]>([]),
    [saving, B] = useState(false),
    [error, E] = useState(""),
    [tab, H] = useState(p.tab);
  async function load() {
    const x = await api(
      "/assessments/" + p.id + "?reviewer=" + encodeURIComponent(p.user),
    );
    D(x);
    return x;
  }
  useEffect(() => {
    load()
      .then(
        (x) =>
          !code &&
          choose(
            x,
            (p.initialCode && x.scores[p.initialCode] ? p.initialCode : null) ||
              Object.keys(x.scores).find((k) => x.scores[k].score > 0) ||
              "CX1",
            p.initialEvidence,
          ),
      )
      .catch((e) => {
        D(undefined);
        C("");
        E(e.message);
      });
  }, [p.id, p.user]);
  function choose(x: any, k: string, selected?: string) {
    const hint = x.scores[k],
      old = x.decisions[k],
      e =
        hint.evidence.find(
          (item: { id: string }) => encodeURIComponent(item.id) === selected,
        ) ?? hint.evidence[0];
    C(k);
    P(e?.page || 1);
    F(e?.id || "");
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
  if (!doc || !code) return <Empty>{error || "Đang mở hồ sơ…"}</Empty>;
  const keys = Object.keys(p.data.indicators),
    rule = p.data.indicators[code],
    hint = doc.scores[code],
    prev = doc.decisions[code],
    past = doc.previous.find((x: any) => x.event.code === code);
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
      await api("/assessments/" + p.id + "/reviews", data);
      const x = await load();
      await p.refresh();
      p.notice("Đã lưu quyết định " + code);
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
            const x = await load();
            choose(x, code);
            await p.refresh();
            p.notice("Đã nhập " + r.imported + " · Bỏ qua " + r.skipped);
          }}
        />
      ) : (
        <div className="reviewGrid">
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
                      <img
                        alt="Ảnh cắt dẫn chứng"
                        loading="lazy"
                        src={
                          base +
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
              {score === 0 && doc.warnings > 0 && (
                <label className="check">
                  <input
                    type="checkbox"
                    checked={verified}
                    onChange={(e) => V(e.target.checked)}
                  />
                  Đã đối chiếu các trang có cảnh báo trước khi xác nhận 0.
                </label>
              )}
              {error && (
                <p className="error">
                  {error}{" "}
                  <button onClick={() => load().then((x) => choose(x, code))}>
                    Tải lại
                  </button>
                </p>
              )}
              <button className="primary" onClick={save} disabled={saving}>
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
