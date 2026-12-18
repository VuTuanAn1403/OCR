import { lazy, Suspense, useState } from "react";
import { Files, FileText, SearchCheck, ClipboardCheck } from "lucide-react";
import { DocTable } from "../documents";
import { Empty } from "../../shared/ui";
import { fmt, label, type Props } from "../../shared/api";
const Chart = lazy(() => import("../../shared/charts"));
export default function Dashboard(p: Props) {
  const docs = p.docs,
    [selected, select] = useState("");
  if (!docs.length)
    return (
      <Empty>
        Thêm PDF hoặc chọn một thư mục kết quả OCR trong “Phân tích mới” để bắt
        đầu.
      </Empty>
    );
  const ranked = [...docs].sort(
    (a, b) => (b.machine.total ?? -1) - (a.machine.total ?? -1),
  );
  const d = ranked.find((d) => d.id === selected) || ranked[0];
  const chart = ranked.slice(0, 12);
  const keys = Object.keys(p.data.pillars);
  const cards = [
    {
      title: "Báo cáo",
      value: docs.length,
      icon: Files,
      sub: new Set(docs.map((r) => r.company)).size + " doanh nghiệp",
    },
    {
      title: "Trang đã nhận dạng",
      value: docs.reduce((n, x) => n + x.pages, 0),
      icon: FileText,
      sub:
        docs.filter((x) => x.ocr_status === "NEEDS_REVIEW").length +
        " báo cáo cần kiểm tra OCR",
    },
    {
      title: "Lượt khớp từ khóa",
      value: docs.reduce((n, x) => n + x.hits, 0),
      icon: SearchCheck,
      sub: "Bộ đếm 86 từ khóa",
    },
    {
      title: "Báo cáo đã duyệt",
      value: docs.filter((r) => r.reviewed.valid === 18).length,
      icon: ClipboardCheck,
      sub:
        docs.reduce((n, x) => n + 18 - x.reviewed.valid, 0) +
        " chỉ báo cần duyệt",
    },
  ];
  return (
    <>
      <div className="stats">
        {cards.map(({ title, value, sub, icon: Icon }, i) => (
          <div key={title} className="panel stat">
            <span className={"box t" + i}>
              <Icon />
            </span>
            <div>
              <p>{title}</p>
              <b>{value.toLocaleString("vi-VN")}</b>
              <small>{sub}</small>
            </div>
          </div>
        ))}
      </div>
      <div className="charts">
        <section className="panel">
          <div className="heading">
            <h2>Điểm DTI theo doanh nghiệp</h2>
            <span className="badge amber">{label(d.state)}</span>
          </div>
          <p className="caption">
            {ranked.length > 12 ? "12 điểm máy cao nhất" : "Điểm máy đề xuất"} ·
            Thang 100 điểm
          </p>
          <Suspense>
            <Chart
              onSelect={(i) => select(chart[i].id)}
              option={{
                tooltip: {
                  trigger: "axis",
                  renderMode: "richText",
                  valueFormatter: (x: number) => fmt(x),
                },
                grid: { left: 34, right: 8, top: 29, bottom: 28 },
                xAxis: {
                  type: "category",
                  data: chart.map((v) => v.company),
                  axisLine: { show: false },
                  axisTick: { show: false },
                  axisLabel: { fontSize: 11, color: "#536474", margin: 12 },
                },
                yAxis: {
                  type: "value",
                  min: 0,
                  minInterval: 1,
                  splitNumber: 4,
                  axisLabel: { fontSize: 10 },
                  splitLine: {
                    lineStyle: { color: "#e3eaec", type: "dashed" },
                  },
                },
                series: [
                  {
                    type: "bar",
                    barMaxWidth: 33,
                    barWidth: "56%",
                    label: {
                      show: true,
                      position: "top",
                      color: "#344b58",
                      fontWeight: 500,
                      fontSize: 11,
                      formatter: (a: any) => fmt(a.value),
                    },
                    data: chart.map((x) => ({
                      value: x.machine.total,
                      itemStyle: {
                        borderRadius: [5, 5, 0, 0],
                        color: x.id === d.id ? "#087766" : "#66c1ac",
                      },
                    })),
                  },
                ],
              }}
            />
          </Suspense>
        </section>
        <section className="panel">
          <div className="heading">
            <h2>Hồ sơ 6 trụ cột</h2>
            <select
              aria-label="Doanh nghiệp trên biểu đồ"
              value={d.id}
              onChange={(e) => select(e.target.value)}
            >
              {ranked.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.company} · {v.year}
                </option>
              ))}
            </select>
          </div>
          <p className="caption">Điểm máy đề xuất · Thang 100 điểm</p>
          {d.machine.total == null ? (
            <Empty>Chưa đủ điểm để vẽ biểu đồ.</Empty>
          ) : (
            <Suspense>
              <Chart
                option={{
                  radar: {
                    center: ["50%", "51%"],
                    radius: "72%",
                    splitNumber: 4,
                    indicator: [
                      "Khách hàng",
                      "Chiến lược",
                      "Công nghệ",
                      "Vận hành",
                      "Nhân lực",
                      "Dữ liệu",
                    ].map((name, i) => ({
                      name: name + "\n" + fmt(d.machine.pillars[keys[i]]),
                      max: 100,
                    })),
                    axisNameGap: 5,
                    axisName: {
                      color: "#506371",
                      fontSize: 11,
                      lineHeight: 15,
                    },
                    axisLine: { lineStyle: { color: "#d3dfdf" } },
                    splitLine: { lineStyle: { color: "#d7e4e4" } },
                    splitArea: { areaStyle: { color: ["#fafdfc", "#eff7f5"] } },
                  },
                  series: [
                    {
                      type: "radar",
                      symbolSize: 5,
                      data: [
                        {
                          value: keys.map((k) => d.machine.pillars[k]),
                          areaStyle: { color: "#54c5ac", opacity: 0.5 },
                          lineStyle: { color: "#008575", width: 2 },
                          itemStyle: { color: "#008575" },
                        },
                      ],
                    },
                  ],
                }}
              />
            </Suspense>
          )}
        </section>
      </div>
      <DocTable {...p} compact />
    </>
  );
}
