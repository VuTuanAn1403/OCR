import { useState } from "react";
import { label } from "../../shared/api";
import { mp } from "../../shared/ui/layout";
import { pct } from "../../shared/reports/format";
import type { View } from "../../shared/reports/types";
import { Weights } from "../weights";
export function Rubric(p: View) {
  const d = p.report;
  const [w, setWeight] = useState<any>(d.weights);
  const objective = w.state === "PROVISIONAL" ? "Chia đều" : "Entropy";
  const maxWeight = Math.max(
    ...["a", "e", "w"].flatMap((x) => Object.values<number>(w[x])),
  );
  return (
    <>
      {mp("#tab-rubric", {
        "tab-rubric": { className: "tab-panel active" },
        method: {
          children: (
            <>
              {w.version === "preview" ? "Xem trước chưa chốt" : label(w.state)}{" "}
              · 50% AHP {w.source === "DEMO" ? "mẫu" : "khảo sát"} + 50%{" "}
              {objective.toLowerCase()} · {w.version} · Tổng{" "}
              {pct(Object.values<number>(w.w).reduce((a, b) => a + b, 0))}
              {d.version !== w.version && (
                <span className="mp-info">
                  {" "}
                  Báo cáo {d.company} vẫn dùng {d.version}.{" "}
                </span>
              )}
            </>
          ),
        },
        weightsComparisonChart: {
          children: Object.entries<number>(w.w).map(([k, v]) => (
            <div key={k} className="weight-item-card">
              <strong>
                {k} · {pct(v)}
              </strong>
              {(["a", "e", "w"] as const).map((key, i) => (
                <div className={"mp-weight mp-weight-" + key} key={key}>
                  <span>{["AHP", objective, "Kết hợp"][i]}</span>
                  <span className="mp-rail">
                    <span
                      style={{
                        width: (100 * w[key][k]) / maxWeight + "%",
                      }}
                    />
                  </span>
                  <b>{pct(w[key][k])}</b>
                </div>
              ))}
            </div>
          )),
        },
        rubricTableBody: {
          children: Object.entries(p.data.indicators).map(([code, r]) => (
            <tr key={code}>
              <td>
                <button
                  className="btn-page-link"
                  onClick={() => p.review(code)}
                >
                  {code}
                </button>
              </td>
              <td>
                <strong>{r.name}</strong>
                <p>{r.question}</p>
              </td>
              <td>{[w.a[code], w.e[code], w.w[code]].map(pct).join(" / ")}</td>
              {r.levels.map((l, i) => (
                <td key={i}>{l}</td>
              ))}
            </tr>
          )),
        },
      })}
      <div className="v31">
        <Weights {...p} view={w} setView={setWeight} original={d.weights} />
      </div>
    </>
  );
}
