import { Segments } from "./Segments";
import Assessment from "../assessment";
import type { View } from "../../shared/reports/types";
export function Inspector(p: View) {
  return (
    <section className="tab-panel active" id="tab-ner">
      <Segments key={p.report.id} {...p} />
      <div className="v31">
        <Assessment
          {...p}
          key={p.report.id}
          id={p.report.id}
          tab="keywords"
          close={() => p.go("dashboard")}
        />
      </div>
    </section>
  );
}
