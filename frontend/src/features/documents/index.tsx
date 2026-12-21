import { useState } from "react";
import { ChevronRight, Search, ArrowUpRight } from "lucide-react";
import { Badge, DocName, Empty, RevealScores } from "../../shared/ui";
import { fmt, hasSummary, type ListedDoc, type Props } from "../../shared/api";
export function DocTable(
  p: Props & {
    compact?: boolean;
    listing?: ListedDoc[];
    select?: (id: string) => void;
  },
) {
  const [q, setQ] = useState(""),
    [year, setYear] = useState(""),
    [status, setStatus] = useState("");
  const listing = p.listing ?? p.docs;
  const docs = listing.filter(
    (d) =>
      (!year || String(d.year) === year) &&
      (!status ||
        (hasSummary(d) &&
          (status === "done"
            ? d.reviewed.valid === 18
            : d.reviewed.valid < 18))) &&
      d.company.toLowerCase().includes(q.toLowerCase()),
  );
  return (
    <section className="panel table">
      <div className="tabletools">
        <h2>
          {p.compact ? "Báo cáo gần đây" : "Danh sách báo cáo"}{" "}
          <small>{docs.length}</small>
        </h2>
        <div className="row wrap">
          <div className="search">
            <Search />
            <input
              placeholder="Tìm mã doanh nghiệp"
              aria-label="Tìm mã doanh nghiệp"
              value={q}
              onChange={(e) => setQ(e.target.value)}
            />
          </div>
          {!p.compact && (
            <>
              <select
                aria-label="Năm"
                value={year}
                onChange={(e) => setYear(e.target.value)}
              >
                <option value="">Tất cả năm</option>
                {[...new Set(listing.map((d) => d.year))].map((y) => (
                  <option key={y}>{y}</option>
                ))}
              </select>
              <select
                aria-label="Trạng thái"
                value={status}
                onChange={(e) => setStatus(e.target.value)}
              >
                <option value="">Mọi trạng thái</option>
                <option value="done">Đã duyệt</option>
                <option value="waiting">Cần duyệt</option>
              </select>
            </>
          )}
          {p.compact && (
            <button className="link" onClick={() => p.go("docs")}>
              Xem tất cả <ArrowUpRight />
            </button>
          )}
        </div>
      </div>
      {!p.compact && <RevealScores showScores={p.showScores} user={p.user} />}
      <div className="scroll">
        <table>
          <thead>
            <tr>
              <th>Doanh nghiệp</th>
              <th>Năm</th>
              <th>Số trang</th>
              <th>Lượt khớp</th>
              <th>DTI máy</th>
              <th>Đã duyệt</th>
              <th>Trạng thái</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {docs.slice(0, p.compact ? 6 : undefined).map((d) => (
              <tr
                className="click"
                key={d.id}
                onClick={() =>
                  p.select ? p.select(d.id) : hasSummary(d) && p.open(d)
                }
              >
                <td>
                  <DocName d={d} />
                </td>
                <td>{d.year}</td>
                {hasSummary(d) ? (
                  <>
                    <td>{d.pages}</td>
                    <td>{d.hits}</td>
                    <td className="numeric">{fmt(d.machine.total)}</td>
                    <td>
                      <div className="row">
                        <progress max="18" value={d.reviewed.valid} />
                        {d.reviewed.valid}/18
                      </div>
                    </td>
                    <td>
                      <Badge doc={d} />
                    </td>
                  </>
                ) : (
                  <td colSpan={5}>Chưa hiển thị điểm cho người xem này</td>
                )}
                <td>
                  <button
                    aria-label={"Mở " + d.company}
                    title={"Mở " + d.company}
                    className="link"
                  >
                    Mở <ChevronRight />
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      {!docs.length && <Empty>Không có báo cáo phù hợp.</Empty>}
    </section>
  );
}
