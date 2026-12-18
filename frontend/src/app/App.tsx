import { useEffect, useState } from "react";
import {
  api,
  request,
  localDownload,
  type Dashboard as Data,
  type Props,
} from "../shared/api";
import { Modal } from "../shared/ui";
import Assessment from "../features/assessment";
import { NewJob, Jobs } from "../features/jobs";
import { Exports } from "../features/exports";
import { DocTable } from "../features/documents";
import { mp } from "../mp/template";
import {
  Summary,
  Inspector,
  Reliability,
  Rubric,
  type Report,
} from "../mp/inspector";
import { tabs } from "../pages";

type Choice = React.ChangeEvent<HTMLSelectElement>;
export default function App() {
  const [data, D] = useState<Data>(),
    [run, R] = useState(""),
    [selected, choose] = useState(localStorage.getItem("mp-document") || ""),
    [report, detail] = useState<Report & { viewer: string }>(),
    [error, E] = useState(""),
    [readError, readFail] = useState(""),
    [msg, M] = useState(""),
    [hash, H] = useState(location.hash.slice(1) || "dashboard"),
    [profile, P] = useState(false),
    [user, U] = useState(localStorage.getItem("dti-user") || "Chuyên gia"),
    [newJob, N] = useState(false),
    [pending, busy] = useState(false);
  const [section, docId, code, origin, evidence] = hash.split("/");
  const inReview = section === "review" || section === "history";
  const active =
    tabs.find((x) => x[0] === (inReview ? origin : section))?.[0] ||
    "dashboard";
  const previous = data?.documents.find((x) => x.id === (docId || selected));
  const current =
    previous?.run || run || data?.documents[0]?.run || data?.runs[0]?.id || "";
  const docs = (data?.documents || []).filter((d) => d.run === current);
  const chosen =
    previous || [...docs].sort((a, b) => b.positive - a.positive)[0];
  const id = chosen?.id;
  async function refresh() {
    try {
      D(await api("/dashboard"));
      E("");
    } catch (e) {
      E((e as Error).message);
    }
  }
  useEffect(() => {
    refresh();
    const update = () => H(location.hash.slice(1) || "dashboard");
    window.addEventListener("hashchange", update);
    return () => window.removeEventListener("hashchange", update);
  }, []);
  useEffect(() => {
    let live = true;
    readFail("");
    if (id) {
      localStorage.setItem("mp-document", id);
      api<Report>(
        "/assessments/" + id + "?reviewer=" + encodeURIComponent(user),
      )
        .then((d) => {
          if (live) detail({ ...d, viewer: user });
        })
        .catch((e) => {
          if (live) {
            detail(undefined);
            readFail(e.message);
          }
        });
    }
    return () => {
      live = false;
    };
  }, [id, data, user]);
  useEffect(() => {
    if (!msg) return;
    const timeout = setTimeout(() => M(""), 4200);
    return () => clearTimeout(timeout);
  }, [msg]);
  const go = (path: string) => {
    location.hash = path;
  };
  function select(id: string) {
    choose(id);
    if (inReview || section === "docs") go("dashboard");
  }
  function selectRun(value: string) {
    choose("");
    R(value);
    localStorage.removeItem("mp-document");
    go("dashboard");
  }
  if (!data)
    return (
      <div className="mp-wait">
        {error || "Đang mở AI BÁO CÁO CHUYỂN ĐỔI…"}
        {error && (
          <button className="btn btn-outline" onClick={refresh}>
            Thử lại
          </button>
        )}
      </div>
    );
  const close = () => go(active);
  const review = (indicator = "", tab = "review", source = "") => {
    if (id) {
      choose(id);
      go([tab, id, indicator, active, encodeURIComponent(source)].join("/"));
    }
  };
  const props: Props = {
    docs,
    data,
    run: current,
    user,
    identify: () => P(true),
    go,
    refresh,
    notice: M,
    selectRun,
    open: (d) => select(d.id),
  };
  const d = report?.id === id && report?.viewer === user ? report : undefined;
  const view = d ? { ...props, report: d, review, select } : null;
  async function task(action: () => Promise<void>) {
    if (pending) return;
    busy(true);
    try {
      await action();
    } catch (e) {
      M((e as Error).message);
    } finally {
      busy(false);
    }
  }
  function download(format: "CSV" | "JSON" | "Excel" | "PDF") {
    if (!d) return;
    task(async () => {
      const name = d.company + "_" + d.year;
      if (format === "PDF") {
        const res = await request("/documents/" + d.id + "/pdf");
        localDownload(await res.blob(), name + ".pdf");
      } else if (format === "Excel") {
        const entry = await api("/exports", { run: d.run });
        localDownload(
          await (
            await request("/exports/" + entry.id + "?name=dti_report.xlsx")
          ).blob(),
          "dti_report.xlsx",
        );
        await refresh();
      } else if (format === "JSON") {
        localDownload(
          new Blob([JSON.stringify(d, null, 2)], { type: "application/json" }),
          name + ".json",
        );
      } else {
        const rows = [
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
            "Phiên bản",
            "Lượt",
          ],
          ...Object.entries(d.scores).map(([k, v]) => [
            d.company,
            d.year,
            k,
            props.data.indicators[k].name,
            v.score,
            d.decisions[k]?.score,
            d.weights.w[k],
            v.evidence[0]?.page,
            v.evidence[0]?.row.raw,
            d.decisions[k]?.reason,
            d.version,
            d.run,
          ]),
        ];
        const csv = rows
          .map((r) =>
            r
              .map((x) => {
                const t = String(x ?? "");
                return (
                  '"' +
                  (/^\s*[=+@-]/.test(t) ? "'" : "") +
                  t.replaceAll('"', '""') +
                  '"'
                );
              })
              .join(","),
          )
          .join("\r\n");
        localDownload(
          new Blob(["\ufeff", csv], { type: "text/csv;charset=utf-8" }),
          name + ".csv",
        );
      }
    });
  }
  const onRun = (e: Choice) => selectRun(e.target.value);
  const actions = (
    <>
      {mp("#systemStatusPill")}
      <button
        type="button"
        className="btn btn-primary"
        id="btnOpenUploadModal"
        onClick={() => N(true)}
      >
        + Tải lên Báo cáo mới (PDF / OCR)
      </button>
    </>
  );
  const isTool = ["jobs", "docs", "exports"].includes(section);
  const body = view ? (
    active === "reliability" ? (
      <Reliability key={id} {...view} />
    ) : active === "ner" ? (
      <Inspector {...view} />
    ) : active === "rubric" ? (
      <Rubric key={id} {...view} />
    ) : (
      <Summary key={id} {...view} />
    )
  ) : null;
  return (
    <>
      {mp("header.app-header", { headerActions: { children: actions } })}
      {mp(".control-bar", {
        reportSelector: {
          value: id || "",
          onChange: (e: Choice) => select(e.target.value),
          children: docs.length ? (
            docs.map((x) => (
              <option key={x.id} value={x.id}>
                {x.company} · Báo cáo thường niên {x.year}
              </option>
            ))
          ) : (
            <option value="">Chưa có báo cáo</option>
          ),
        },
        btnReanalyzeCurrent: {
          disabled: !d || pending,
          title: "Chạy lại DTI bằng CPU trên chính kết quả OCR này",
          onClick: () =>
            task(async () => {
              await api("/assessments/" + id + "/reanalyze", {});
              go("jobs");
            }),
        },
        btnDownloadSamplePdf: {
          disabled: !d?.has_pdf || pending,
          title: d?.has_pdf
            ? "Tải PDF gốc đã xác minh"
            : "Cần đăng ký lại PDF gốc",
          onClick: () => download("PDF"),
        },
        aiModeSelector: {
          value: current,
          onChange: onRun,
          children: data.runs.length ? (
            data.runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.id}
              </option>
            ))
          ) : (
            <option value="">Chưa có lượt</option>
          ),
        },
        exportActions: {
          children: (
            <>
              {(["JSON", "CSV", "Excel"] as const).map((t) => (
                <button
                  key={t}
                  className="btn btn-secondary"
                  disabled={!d || pending}
                  onClick={() => download(t)}
                  title={
                    t === "Excel" ? "Xuất cả lượt" : "Xuất báo cáo đã chọn"
                  }
                >
                  {t === "JSON"
                    ? "JSON 18 Nhãn"
                    : t === "CSV"
                      ? "CSV Báo cáo"
                      : "Excel"}
                </button>
              ))}
            </>
          ),
        },
      })}
      {mp("nav.tabs-nav", {
        tabs: {
          children: tabs.map(([key, title]) => (
            <button
              key={key}
              data-tab={"tab-" + key}
              aria-pressed={active === key}
              className={"tab-btn" + (active === key ? " active" : "")}
              onClick={() => go(key)}
            >
              {title}
            </button>
          )),
        },
      })}
      <main className="main-container">
        <div className="mp-tools">
          <button onClick={() => go("docs")}>Danh sách ({docs.length})</button>
          <button onClick={() => go("jobs")}>Tác vụ OCR & DTI</button>
          <button onClick={() => go("exports")}>Bản xuất và lịch sử</button>
          {d && (
            <button onClick={() => review("", "history")}>Lịch sử duyệt</button>
          )}
          <button
            className="mp-user"
            aria-label="Chọn người duyệt"
            onClick={() => P(true)}
          >
            Người duyệt · {user} ▾
          </button>
        </div>
        {error && <div role="alert">{error}</div>}
        {body || (
          <div className="card card-body mp-wait">
            {readError ||
              (id
                ? "Đang đọc báo cáo…"
                : "Chưa có báo cáo hợp lệ trong lượt này. Hãy chọn kết quả OCR hoặc tải PDF.")}
            {!id && (
              <button className="btn btn-primary" onClick={() => N(true)}>
                Phân tích mới
              </button>
            )}
          </div>
        )}
      </main>
      <div className="v31">
        {isTool && (
          <div className="tool">
            <Modal
              title={
                section === "jobs"
                  ? "Tác vụ OCR & DTI"
                  : section === "docs"
                    ? "Báo cáo thường niên"
                    : "Xuất báo cáo"
              }
              close={() => go("dashboard")}
            >
              {section === "jobs" ? (
                <Jobs {...props} />
              ) : section === "docs" ? (
                <DocTable {...props} />
              ) : (
                <Exports {...props} />
              )}
            </Modal>
          </div>
        )}
        {inReview && d && (
          <div className="reviewing">
            <Modal
              title="Đối chiếu trang PDF gốc và duyệt chỉ báo"
              close={close}
            >
              <Assessment
                key={hash}
                {...props}
                id={d.id}
                tab={section}
                initialCode={code}
                initialEvidence={evidence}
                close={close}
              />
            </Modal>
          </div>
        )}
        {profile && (
          <Modal title="Người duyệt trên máy" close={() => P(false)}>
            <form
              className="stack"
              onSubmit={(e) => {
                e.preventDefault();
                const name = String(
                  new FormData(e.currentTarget).get("user"),
                ).trim();
                if (name && name !== "Chuyên gia") {
                  U(name);
                  localStorage.setItem("dti-user", name);
                  P(false);
                }
              }}
            >
              <label>
                Tên hoặc mã chuyên gia
                <input
                  name="user"
                  required
                  maxLength={100}
                  placeholder="Ví dụ CG01"
                  defaultValue={user === "Chuyên gia" ? "" : user}
                />
              </label>
              <p className="caption">
                Mã này được ghi vào lịch sử duyệt trên máy. Mỗi chuyên gia cần
                dùng mã riêng.
              </p>
              <button className="primary">Lưu tên</button>
            </form>
          </Modal>
        )}

        {newJob && <NewJob {...props} close={() => N(false)} />}
        {msg && (
          <div className="mp-notice" role="status">
            {msg}
          </div>
        )}
      </div>
    </>
  );
}
