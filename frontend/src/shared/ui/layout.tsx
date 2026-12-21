import { createElement, type ReactNode } from "react";
import source from "../../mp/original/index.html?raw";

// The MP document supplies the layout. Only static, presentational markup is
// converted into React nodes. The sample scripts and their network clients never run.
const base = new DOMParser().parseFromString(source, "text/html");
const find = (selector: string) => {
  const element = base.querySelector<HTMLElement>(selector);
  if (!element) throw new Error("Giao diện MP thiếu " + selector);
  return element;
};
function copy(selector: string, text: string) {
  find(selector).textContent = text;
}
function slot(selector: string, id: string) {
  find(selector).id = id;
}
slot(".header-actions", "headerActions");
slot(".export-group .btn-row", "exportActions");
slot(".tabs-inner", "tabs");
slot(".charts-grid .card:nth-child(2) .card-subtitle", "comparisonSubtitle");
slot("#tab-rubric .card-subtitle", "method");
copy("#tab-rubric th:nth-child(3)", "Trọng số AHP / khách quan / kết hợp");
copy("#systemStatusText", "OCR V8 · Quy tắc CPU");
copy('.control-group label[for="aiModeSelector"]', "Lượt phân tích DTI");
copy(
  '.control-group label[for="reportSelector"]',
  "Doanh nghiệp & Báo cáo Thường niên",
);
copy(".export-group label", "Xuất dữ liệu 18 Nhãn");
copy(
  ".charts-grid .card:nth-child(1) .card-subtitle",
  "Điểm máy và điểm chuyên gia đã duyệt trên thang 100",
);
copy(
  ".charts-grid .card:nth-child(2) h3",
  "So sánh Điểm DTI_AR giữa các Doanh nghiệp",
);
copy(
  ".table-card .card-subtitle",
  "Chọn Trang để đối chiếu ảnh PDF, kiểm tra dẫn chứng, sửa điểm hoặc xác nhận. Điểm chưa duyệt được để trống.",
);
copy("#indicatorsTable th:nth-child(3)", "Điểm máy (0–3)");
copy(
  "#indicatorsTable th:nth-child(5)",
  "Câu dẫn chứng nguyên văn và căn cứ đề xuất",
);
copy("#indicatorsTable th:nth-child(7)", "Trạng thái kiểm chứng");
copy(
  "#tab-rubric .card:last-child .card-subtitle",
  "Thang DTI_AR 3.1 theo thông tin công bố trong báo cáo thường niên",
);
copy(
  "#tab-rubric .card:first-child h3",
  "So sánh Trọng số AHP, Trọng số khách quan và Trọng số kết hợp",
);
function card(
  color: string,
  title: string,
  formula: string,
  unit: string,
  badge: string,
  subtitle: string,
) {
  const parent = ".kpi-" + color + " ";
  for (const [selector, value] of [
    [".kpi-title", title],
    [".kpi-formula", formula],
    [".kpi-unit", unit],
    [".kpi-footer .badge", badge],
    [".kpi-subtext", subtitle],
  ])
    copy(parent + selector, value);
}
card(
  "emerald",
  "Tỷ lệ chỉ báo có dẫn chứng",
  "Chỉ báo có điểm máy dương và có nguồn / 18",
  "%",
  "Có nguồn",
  "Cần đối chiếu ảnh PDF",
);
card(
  "purple",
  "Lượt khớp từ khóa trên báo cáo",
  "Tổng lượt khớp chính xác trên 86 từ khóa",
  "lượt",
  "OCR V8",
  "Dùng để tìm dẫn chứng",
);
card(
  "amber",
  "Số Nhãn Đã Được Chuyên Gia Duyệt",
  "Chỉ báo đã có điểm duyệt hợp lệ",
  "/ 18 nhãn",
  "Chờ duyệt",
  "06 Trụ cột – 18 Chỉ báo DTI",
);
const allowed = new Set(
  "header div span h1 h2 h3 h4 p strong section label button select option nav main table thead tbody tr th td sub sup br b small code".split(
    " ",
  ),
);
type Bindings = Record<string, Record<string, unknown>>;
export function mp(selector: string, bindings: Bindings = {}): ReactNode {
  function render(node: Node, key: number): ReactNode {
    if (node.nodeType === Node.TEXT_NODE)
      return node.textContent?.trim() ? node.textContent : null;
    if (!(node instanceof HTMLElement) || !allowed.has(node.localName))
      return null;
    const { id, localName: name } = node;
    const params: Record<string, unknown> = { key };
    if (id) params.id = id;
    if (node.className) params.className = node.className;
    if (node.style.width) params.style = { width: node.style.width };
    if (node.hasAttribute("for")) params.htmlFor = node.getAttribute("for");
    if (node.hasAttribute("value")) params.value = node.getAttribute("value");
    const props = { ...params, ...(id && bindings[id]) };
    if (!("children" in props) && name !== "br")
      props.children = Array.from(node.childNodes, render);
    return createElement(name, props);
  }
  return render(find(selector), 0);
}
