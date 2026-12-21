import { useState } from "react";
import { fmt, label } from "../../shared/api";
import { mp } from "../../shared/ui/layout";
import { pct } from "../../shared/reports/format";
import type { View } from "../../shared/reports/types";
import { Batch } from "../assessment/Batch";
import {
  Entities,
  Flag,
  flags,
  useChecks,
} from "../../shared/reports/diagnostics";
function bar(
  name: React.ReactNode,
  value: number | null,
  extra: React.ReactNode,
  select?: () => void,
  active = true,
) {
  const content = (
    <>
      <div className="pillar-bar-top">
        <span>{name}</span>
        <span>{extra}</span>
      </div>
      <div className="pillar-track">
        <div
          className={"pillar-fill" + (active ? "" : " pillar-fill-secondary")}
          style={{ width: (value ?? 0) + "%" }}
        />
      </div>
    </>
  );
  return select ? (
    <button className="pillar-bar-row mp-choice" type="button" onClick={select}>
      {content}
    </button>
  ) : (
    <div className="pillar-bar-row">{content}</div>
  );
}
export function Summary(p: View) {
  const [pillar, setPillar] = useState("ALL"),
    [filter, setFilter] = useState("ALL");
  const d = p.report;
  const codes = Object.keys(p.data.indicators);
  const [batch, openBatch] = useState(false);
  const { value: checks, status } = useChecks(d.id, p.user);
  const visible = codes.filter((code) => {
    if (pillar !== "ALL" && !code.startsWith(pillar)) return false;
    switch (filter) {
      case "done":
        return d.decisions[code]?.score != null;
      case "waiting":
        return d.decisions[code]?.score == null;
      case "positive":
        return (d.scores[code].score ?? 0) > 0;
      case "missing":
        return d.scores[code].score == null;
      case "zero":
        return d.scores[code].score === 0;
      default:
        return filter === "ALL" || checks?.fields[code]?.flag === filter;
    }
  });
  const count = codes.filter(
    (k) => (d.scores[k].score ?? 0) > 0 && d.scores[k].evidence.length > 0,
  ).length;
  const pillars = Object.entries(p.data.pillars).map(([k, title]) => {
    const v = d.machine.pillars[k],
      approved = d.reviewed.pillars[k];
    return (
      <div key={k}>
        {bar(
          <>
            <strong>{k}</strong> · {title}
          </>,
          v,
          <>
            Máy <b>{fmt(v)}</b> / 100 · Duyệt <b>{fmt(approved)}</b>
          </>,
        )}
        {approved != null && (
          <div
            title={"Điểm duyệt " + fmt(approved)}
            className="pillar-track mp-approved"
          >
            <div className="pillar-fill" style={{ width: approved + "%" }} />
          </div>
        )}
      </div>
    );
  });
  const comparison = [...p.docs]
    .sort((a, b) => (b.machine.total ?? -1) - (a.machine.total ?? -1))
    .map((x) => (
      <div key={x.id}>
        {bar(
          <>
            <span
              className={
                "badge " + (x.id === d.id ? "badge-maturity" : "badge-info")
              }
            >
              {x.year}
            </span>{" "}
            <strong>{x.company}</strong>
          </>,
          x.machine.total,
          <>
            DTI <b>{fmt(x.machine.total)}</b> · {x.reviewed.valid}/18 đã duyệt{" "}
            {x.reviewed.total != null && " · " + fmt(x.reviewed.total)}
          </>,
          () => p.select(x.id),
          x.id === d.id,
        )}
      </div>
    ));
  const rows = visible.map((code) => {
    const spec = p.data.indicators[code],
      hint = d.scores[code],
      ev = hint.evidence[0],
      decision = d.decisions[code],
      check = checks?.fields[code];
    return (
      <tr key={code}>
        <td>
          <span className="code-pill">{code}</span>
        </td>
        <td>
          <strong>{spec.name}</strong>
          <br />
          <span className="pillar-mini-tag">
            {p.data.pillars[code.slice(0, 2)]}
          </span>
        </td>
        <td>
          <span className={"score-badge score-" + (hint.score ?? "unknown")}>
            {hint.score ?? "—"}
          </span>
        </td>
        <td>{pct(d.weights.w[code])}</td>
        <td>
          {ev ? (
            <div className="quote-text-box">{ev.row.raw}</div>
          ) : (
            <span className="quote-empty">Chưa tìm thấy đoạn phù hợp</span>
          )}
          {check && <Entities parts={check.entities} />}
          <div className="rationale-text">{hint.reason}</div>
        </td>
        <td>
          {ev ? (
            <button
              className="btn-page-link"
              aria-label={"Trang " + ev.page + " · " + code}
              onClick={() => p.review(code)}
            >
              Trang {ev.page}
            </button>
          ) : (
            "—"
          )}
          {hint.evidence.length > 1 && (
            <div className="rationale-text">
              +{hint.evidence.length - 1} đoạn
            </div>
          )}
        </td>
        <td>
          <span
            className={
              "badge " +
              (decision?.score != null ? "badge-success" : "badge-warning")
            }
          >
            {decision?.score != null
              ? "Đã duyệt"
              : decision
                ? "Thiếu dữ liệu"
                : "Chờ duyệt"}
          </span>
          {check && (
            <div className="mp-field">
              <Flag field={check} />
            </div>
          )}
          {ev?.review && <p className="rationale-text">Cần kiểm tra OCR</p>}
        </td>
        <td>
          <button
            className="btn btn-sm btn-outline"
            aria-label={"Duyệt " + code}
            onClick={() => p.review(code)}
          >
            {decision?.score != null
              ? "Sửa điểm " + decision.score + "/3"
              : "Xem và duyệt"}
          </button>
          {decision && (
            <p className="rationale-text">
              {decision.reviewer} · {decision.reason}
            </p>
          )}
        </td>
      </tr>
    );
  });
  return (
    <>
      {mp("#tab-dashboard", {
        metaTicker: { children: d.company },
        metaCompanyName: {
          children: d.company_name || "Báo cáo thường niên " + d.company,
        },
        metaYear: { children: "Năm " + d.year },
        metaIndustry: {
          children:
            d.industry === "UNKNOWN" ? (
              "Chưa phân ngành"
            ) : (
              <span title={d.industry_source || ""}>{d.industry}</span>
            ),
        },
        metaStats: {
          children: (
            <>
              <span>
                Số trang PDF <strong>{d.pages}</strong>
              </span>
              <span>
                Tổng phân đoạn{" "}
                <strong>{d.n_rows.toLocaleString("vi-VN")}</strong>
              </span>
              <span>
                {d.ocr_status === "NEEDS_REVIEW"
                  ? "OCR cần kiểm tra"
                  : d.ocr_status}
              </span>
            </>
          ),
        },
        kpiDtiScore: { children: fmt(d.machine.total) },
        kpiMaturityLevel: { children: label(d.state) },
        kpiFinalScoreSub: {
          children: "Điểm sau xác nhận · " + fmt(d.reviewed.total),
        },
        kpiReliabilityRate: { children: fmt((count * 100) / 18) },
        kpiReliabilityGrade: { children: count + "/18 chỉ báo" },
        kpiFaithfulnessRate: { children: d.hits },
        kpiVerifiedCount: { children: d.reviewed.valid },
        kpiReviewNeededBadge: {
          children: 18 - d.reviewed.valid + " nhãn cần rà soát",
        },
        pillarChartContainer: { children: pillars },
        industryComparisonContainer: { children: comparison },
        comparisonSubtitle: {
          children:
            p.docs.length +
            " báo cáo đã xem trong lượt · Chọn một dòng để chuyển báo cáo",
        },
        filterPillar: {
          "aria-label": "Lọc trụ cột",
          value: pillar,
          onChange: (e: React.ChangeEvent<HTMLSelectElement>) =>
            setPillar(e.target.value),
        },
        filterStatus: {
          "aria-label": "Lọc trạng thái",
          value: filter,
          onChange: (e: React.ChangeEvent<HTMLSelectElement>) =>
            setFilter(e.target.value),
          children: (
            <>
              <option value="ALL">Tất cả trạng thái</option>
              <option value="waiting">Cần duyệt</option>
              <option value="done">Đã duyệt</option>
              <option value="positive">Điểm máy dương</option>
              <option value="zero">Điểm máy 0</option>
              <option value="missing">Máy chưa đủ dữ liệu</option>
              <optgroup label="Kiểm tra nguồn và luật">
                {Object.entries(flags).map(([value, name]) => (
                  <option key={value} value={value} disabled={!checks}>
                    {name}
                  </option>
                ))}
              </optgroup>
            </>
          ),
        },
        btnSaveAllReviews: {
          children: "Duyệt nhiều chỉ báo",
          disabled: !visible.some((k) => !d.decisions[k]),
          onClick: () =>
            p.user === "Chuyên gia" ? p.identify() : openBatch(true),
        },
        indicatorsTableBody: {
          children: rows.length ? (
            rows
          ) : (
            <tr>
              <td colSpan={8}>Không có chỉ báo phù hợp với bộ lọc.</td>
            </tr>
          ),
        },
      })}
      {status}
      {batch && <Batch {...p} codes={visible} close={() => openBatch(false)} />}
    </>
  );
}
