import { useState, useEffect } from "react";
import { useApi, fmt, type Props, type Doc } from "../../shared/api";
import { Empty } from "../../shared/ui";
export function Compare(p: Props & { initialVersion?: string }) {
  const { api } = useApi();
  const [version, set] = useState<string>(
    p.initialVersion || p.data.weights.at(-1)?.version || "provisional",
  );
  type Item = Pick<Doc, "id" | "company" | "year" | "run" | "reviewed"> & {
    source_version: string;
  };
  const [docs, D] = useState<Item[]>([]),
    [error, E] = useState("");
  useEffect(() => {
    let live = true;
    D([]);
    E("");
    api<Item[]>("/comparisons?version=" + encodeURIComponent(version))
      .then((res) => {
        if (live) D(res);
      })
      .catch((err) => {
        if (live) E(err.message);
      });
    return () => {
      live = false;
    };
  }, [version, p.data]);
  return (
    <div className="panel padded stack">
      <h2>So sánh điểm đã duyệt</h2>
      <label>
        Cùng phiên bản trọng số
        <select value={version} onChange={(e) => set(e.target.value)}>
          {p.data.weights.map((w) => (
            <option key={w.version} value={w.version}>
              {w.version === "provisional" ? "Tạm tính" : w.version}
            </option>
          ))}
        </select>
      </label>
      <p>
        Tính lại các báo cáo cùng thang đã duyệt đủ 18 điểm theo bộ trọng số đã
        chọn. Lượt gốc và các bản xuất được giữ nguyên.
      </p>
      {error && <p className="error">{error}</p>}
      {!docs.length ? (
        <Empty>
          Chưa có báo cáo được duyệt đủ 18 điểm với bộ trọng số này.
        </Empty>
      ) : (
        <div className="scroll">
          <table>
            <thead>
              <tr>
                <th>Mã</th>
                <th>Năm</th>
                <th>Lượt</th>
                <th>Trọng số gốc</th>
                {Object.keys(p.data.pillars).map((k) => (
                  <th key={k}>{k}</th>
                ))}
                <th>DTI</th>
              </tr>
            </thead>
            <tbody>
              {docs
                .sort(
                  (a, b) =>
                    a.company.localeCompare(b.company) || a.year - b.year,
                )
                .map((d) => (
                  <tr key={d.id}>
                    <td>{d.company}</td>
                    <td>{d.year}</td>
                    <td>{d.run}</td>
                    <td>{d.source_version}</td>
                    {Object.keys(p.data.pillars).map((k) => (
                      <td key={k}>{fmt(d.reviewed.pillars[k])}</td>
                    ))}
                    <td>{fmt(d.reviewed.total)}</td>
                  </tr>
                ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}
