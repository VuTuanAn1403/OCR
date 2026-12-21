import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  cpuDemo,
  useApi,
  hasSummary,
  type Catalog as Data,
  type Props,
} from "../shared/api";
import { Modal } from "../shared/ui";
import Assessment from "../features/assessment";
import { NewJob, Jobs } from "../features/jobs";
import { Exports } from "../features/exports";
import { DocTable } from "../features/documents";
import { mp } from "../shared/ui/layout";
import { detailCsv } from "../features/exports/detail";
import type { SessionProps } from "./Session";
import { Summary } from "../features/overview";
import { Inspector } from "../features/segments";
import { Reliability } from "../features/reliability";
import { Rubric } from "../features/rubric";
import type { Report } from "../shared/reports/types";
import { tabs } from "../pages";
import { resolveSelection, sameDocument } from "./selection";

const readHash = () => location.hash.slice(1) || "dashboard";
function subscribeHash(update: () => void) {
  window.addEventListener("hashchange", update);
  return () => window.removeEventListener("hashchange", update);
}

type Choice = React.ChangeEvent<HTMLSelectElement>;
export function Workspace({ user, identify: switchTo }: SessionProps) {
  const { drafts } = useApi();
  async function identify(next: string) {
    try {
      await drafts.leave();
      switchTo(next);
    } catch (e) {
      const message = "Chưa đổi người duyệt. " + (e as Error).message;
      if (drafts.dirty() && drafts.canDiscard()) {
        if (
          window.confirm(
            message +
              "\nBỏ phần chưa lưu trên máy để đổi người? Các nháp đã lưu trên máy chủ được giữ nguyên.",
          )
        ) {
          drafts.discardLocal();
          switchTo(next);
        }
      } else window.alert(message);
    }
  }
  const { api, request, localDownload, exportRun } = useApi();
  const [data, D] = useState<Data>(),
    [run, R] = useState(""),
    [selected, choose] = useState(
      () => localStorage.getItem("mp-document") || "",
    ),
    [report, detail] = useState<Report & { viewer: string }>(),
    [error, E] = useState(""),
    [readError, readFail] = useState(""),
    [msg, M] = useState(""),
    hash = useSyncExternalStore(subscribeHash, readHash),
    [profile, P] = useState(false),
    [newJob, N] = useState(false),
    [pending, busy] = useState(false);
  const [section, , code, origin, evidence] = hash.split("/");
  const { inReview, blocked, chosen, current, docs, isTool, hasTarget } =
    resolveSelection(data, hash, selected, run);
  const active =
    tabs.find((x) => x[0] === (inReview ? origin : section))?.[0] ||
    "dashboard";
  const id = chosen?.id;
  const dashboardRequest = useRef(0);
  const pendingRun = useRef("");
  const refresh = () => loadDashboard(false);
  const [turning, turn] = useState(false);
  async function loadDashboard(
    all: boolean,
    target?: { cursor?: string; run?: string; focus?: string },
  ) {
    const requestId = ++dashboardRequest.current;
    try {
      const params = new URLSearchParams();
      if (all) params.set("scope", "all");
      if (cpuDemo && user) {
        if (target) turn(true);
        const requested = target ?? {
          focus: (hasTarget ? hash.split("/")[1] : selected) || undefined,
          run: data?.page?.run,
        };
        if (requested.cursor) params.set("cursor", requested.cursor);
        if (requested.focus) params.set("focus", requested.focus);
        if (requested.run && !requested.focus) params.set("run", requested.run);
        if (section === "exports") params.set("include_exports", "true");
      }
      const base = cpuDemo && user ? "/catalog" : "/dashboard";
      const url = base + (params.size ? "?" + params.toString() : "");
      let dashboard: Data;
      try {
        dashboard = await api<Data>(url);
      } catch (err) {
        if (
          !cpuDemo ||
          !user ||
          target?.cursor ||
          !params.has("focus") ||
          (err as { status?: number }).status !== 404
        )
          throw err;
        dashboard = await api<Data>("/catalog");
      }
      if (requestId !== dashboardRequest.current) return;
      if (cpuDemo && dashboard.page?.run) {
        R(dashboard.page.run);
        if (target && !target.focus) choose("");
      }
      D(dashboard);
      E("");
      if (all)
        M(
          "Đã hiển thị điểm của " +
            dashboard.documents.filter(hasSummary).length +
            " báo cáo đủ quyền.",
        );
    } catch (e) {
      if (requestId === dashboardRequest.current) E((e as Error).message);
    } finally {
      if (requestId === dashboardRequest.current) turn(false);
    }
  }
  useEffect(() => {
    if (
      cpuDemo &&
      pendingRun.current &&
      section === "dashboard" &&
      !hasTarget
    ) {
      const next = pendingRun.current;
      pendingRun.current = "";
      void loadDashboard(false, { run: next });
    } else if (
      cpuDemo &&
      hasTarget &&
      data?.documents.some((doc) => doc.id === hash.split("/")[1])
    ) {
      // The detail effect handles this ID. Replacing the same page would request it twice.
      dashboardRequest.current++;
      turn(false);
    } else refresh();
  }, [
    cpuDemo && user
      ? hasTarget
        ? hash
        : section === "exports"
          ? "exports"
          : ""
      : "",
  ]);
  useEffect(() => {
    let live = true;
    readFail("");
    if (!user || isTool) return;
    if (!chosen) {
      detail(undefined);
      return;
    }
    detail((previous) =>
      previous?.viewer === user && sameDocument(chosen, previous)
        ? previous
        : undefined,
    );
    // The URL can change before the browser dispatches hashchange.
    const stillSelected = () =>
      live &&
      resolveSelection(data, readHash(), selected, run).chosen === chosen;
    if (stillSelected()) {
      api<Report>(
        "/assessments/" +
          encodeURIComponent(chosen.id) +
          "?reviewer=" +
          encodeURIComponent(user),
      )
        .then((d) => {
          if (!stillSelected()) return;
          if (!sameDocument(chosen, d))
            throw Error("Thông tin trả về không khớp với hồ sơ đã chọn.");
          localStorage.setItem("mp-document", chosen.id);
          choose(chosen.id);
          detail({ ...d, viewer: user });
        })
        .catch((e) => {
          if (stillSelected()) {
            detail(undefined);
            readFail(e.message);
          }
        });
    }
    return () => {
      live = false;
    };
  }, [chosen, user, isTool]);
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
    if (hasTarget || blocked || section === "docs") go("dashboard");
  }
  function selectRun(value: string) {
    if (cpuDemo) {
      if (hasTarget || section === "exports") pendingRun.current = value;
      else void loadDashboard(false, { run: value });
      go("dashboard");
      return;
    }
    choose("");
    R(value);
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
  const d =
    chosen && report?.viewer === user && sameDocument(chosen, report)
      ? report
      : undefined;
  const summaries = data.documents
    .map((item) => (d && sameDocument(item, d) ? d : item))
    .filter(hasSummary);
  const props: Props = {
    docs: summaries.filter((item) => item.run === current),
    data: { ...data, documents: summaries },
    run: current,
    user,
    identify: () => P(true),
    go,
    refresh,
    showScores: () => loadDashboard(true),
    notice: M,
    selectRun,
    open: (d) => select(d.id),
  };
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
        const entry = await exportRun(d.run, d.run_revision);
        localDownload(
          await (
            await request("/exports/" + entry.id + "?name=dti_report.xlsx")
          ).blob(),
          "DTI_" + entry.run + "_v" + entry.revision + ".xlsx",
        );
        await refresh();
      } else {
        const fresh = await api<Report>(
          "/assessments/" +
            encodeURIComponent(d.id) +
            "?reviewer=" +
            encodeURIComponent(user),
        );
        if (
          !sameDocument(d, fresh) ||
          fresh.run_revision !== d.run_revision ||
          fresh.version !== d.version
        ) {
          throw Error(
            "Phiên bản báo cáo đã thay đổi. Hãy tải lại trước khi xuất.",
          );
        }
        const json = format === "JSON";
        localDownload(
          new Blob(
            [
              json
                ? JSON.stringify(fresh, null, 2)
                : detailCsv(fresh, props.data.indicators),
            ],
            { type: json ? "application/json" : "text/csv;charset=utf-8" },
          ),
          name + (json ? ".json" : ".csv"),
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
  const body = view ? (
    !inReview && active === "reliability" ? (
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
      {mp("header.app-header", {
        headerActions: { children: user ? actions : null },
      })}
      {user ? (
        <>
          {mp(".control-bar", {
            reportSelector: {
              value: id || "",
              onChange: (e: Choice) => select(e.target.value),
              children: docs.length ? (
                <>
                  {!id && (
                    <option value="" disabled>
                      Chưa chọn hồ sơ
                    </option>
                  )}
                  {docs.map((x) => (
                    <option key={x.id} value={x.id}>
                      {x.company} · Báo cáo thường niên {x.year}
                    </option>
                  ))}
                </>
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
                        (t === "Excel"
                          ? "Xuất cả lượt"
                          : "Xuất báo cáo đã chọn") +
                        (d
                          ? " · phiên bản " +
                            d.run_revision +
                            " · trọng số " +
                            d.version
                          : "")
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
              <button onClick={() => go("docs")}>
                Danh sách ({data.page?.total ?? docs.length})
              </button>
              {cpuDemo && (
                <span className="badge">
                  {data.runtime?.workspace === "lab"
                    ? data.runtime.gpu
                      ? "V8 · GPU sẵn sàng"
                      : "V8 · Chỉ CPU"
                    : "CPU · Dữ liệu tổng hợp"}
                </span>
              )}
              <button onClick={() => go("jobs")}>Tác vụ OCR & DTI</button>
              <button onClick={() => go("exports")}>Bản xuất và lịch sử</button>
              {d && (
                <button onClick={() => review("", "history")}>
                  Lịch sử duyệt
                </button>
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
            {blocked || readError ? (
              <div className="card card-body mp-wait" role="alert">
                <h2 className="text-lg font-bold mb-2">Không thể mở hồ sơ</h2>
                <p>
                  {blocked
                    ? "Không tìm thấy hồ sơ trong danh sách hiện tại. Hãy kiểm tra lại liên kết hoặc chọn hồ sơ từ danh sách."
                    : readError}
                </p>
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={() => {
                    const saved = localStorage.getItem("mp-document");
                    choose(
                      data.documents.find((doc) => doc.id === saved)?.id || "",
                    );
                    go("dashboard");
                  }}
                >
                  Về tổng quan
                </button>
                {readError && (
                  <button
                    type="button"
                    className="btn btn-outline"
                    onClick={refresh}
                  >
                    Thử lại
                  </button>
                )}
              </div>
            ) : (
              body ||
              (!isTool && (
                <div className="card card-body mp-wait">
                  {id
                    ? "Đang đọc báo cáo…"
                    : "Chưa có báo cáo hợp lệ trong lượt này. Hãy chọn kết quả OCR hoặc tải PDF."}
                  {!id && (
                    <button className="btn btn-primary" onClick={() => N(true)}>
                      Phân tích mới
                    </button>
                  )}
                </div>
              ))
            )}
          </main>
        </>
      ) : (
        <main className="main-container">
          <div className="card card-body">
            <h2>Danh sách báo cáo</h2>
            <p>
              Chọn người duyệt để xem điểm, đối chiếu tài liệu và ghi nhận quyết
              định.
            </p>
            <button className="btn btn-primary" onClick={() => P(true)}>
              Chọn người duyệt
            </button>
            <ul>
              {data.documents.map((doc) => (
                <li key={doc.id}>
                  {doc.company} · {doc.year} · {doc.run}
                </li>
              ))}
            </ul>
          </div>
        </main>
      )}
      <div className="v31">
        {user && isTool && (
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
                <Jobs {...props} jobId={hash.split("/")[1]} />
              ) : section === "docs" ? (
                <>
                  {data.page && (
                    <nav aria-label="Trang báo cáo" className="row wrap">
                      <button
                        disabled={turning || !data.page.previous}
                        onClick={() =>
                          void loadDashboard(false, {
                            cursor: data.page!.previous!,
                            run: data.page!.run,
                          })
                        }
                      >
                        Trang trước
                      </button>
                      <span aria-live="polite">
                        {turning
                          ? "Đang tải…"
                          : "Trang " +
                            data.page.number +
                            " · " +
                            data.page.total +
                            " hồ sơ trong lượt"}
                      </span>
                      <button
                        disabled={turning || !data.page.next}
                        onClick={() =>
                          void loadDashboard(false, {
                            cursor: data.page!.next!,
                            run: data.page!.run,
                          })
                        }
                      >
                        Trang sau
                      </button>
                    </nav>
                  )}
                  {error && <p role="alert">{error}</p>}
                  <DocTable
                    key={data.page?.number}
                    {...props}
                    listing={docs}
                    select={select}
                  />
                </>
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
                key={JSON.stringify([hash, user])}
                {...props}
                report={d}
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
                if (name && name.toLocaleLowerCase("vi") !== "chuyên gia") {
                  identify(name);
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
                  defaultValue={user}
                />
              </label>
              <p className="caption">
                Mã này được ghi vào lịch sử duyệt trên máy. Mỗi chuyên gia cần
                dùng mã riêng.
              </p>
              <button className="primary">Lưu tên</button>
              {user && (
                <button type="button" onClick={() => identify("")}>
                  Kết thúc phiên
                </button>
              )}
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
