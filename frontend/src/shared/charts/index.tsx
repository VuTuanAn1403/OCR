import { useEffect, useRef } from "react";
import * as echarts from "echarts/core";
import { BarChart, RadarChart } from "echarts/charts";
import {
  GridComponent,
  RadarComponent,
  TooltipComponent,
} from "echarts/components";
import { SVGRenderer } from "echarts/renderers";
echarts.use([
  BarChart,
  RadarChart,
  GridComponent,
  RadarComponent,
  TooltipComponent,
  SVGRenderer,
]);
export default function Chart({
  option,
  onSelect,
}: {
  option: any;
  onSelect?: (i: number) => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current!;
    const chart = echarts.init(el, undefined, { renderer: "svg" });
    chart.setOption({
      textStyle: { fontFamily: "Be Vietnam Pro, sans-serif", color: "#728193" },
      ...option,
    });
    chart.on("click", (ev) => onSelect?.(ev.dataIndex));
    const observer = new ResizeObserver(() => chart.resize());
    observer.observe(el);
    return () => {
      observer.disconnect();
      chart.dispose();
    };
  }, [option, onSelect]);
  return <div ref={ref} className="chart" />;
}
