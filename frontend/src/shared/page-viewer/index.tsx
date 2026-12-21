import { useEffect, useState, useRef } from "react";
import { ChevronLeft, ChevronRight, ZoomIn, ZoomOut } from "lucide-react";
import { useApi } from "../api";
export default function Viewer({
  doc,
  page,
  move,
  focus,
  select,
}: {
  doc: any;
  page: number;
  move: (n: number) => void;
  focus: string;
  select: (id: string) => void;
}) {
  const { api, request } = useApi();
  const [src, S] = useState(""),
    [rows, R] = useState<any[]>([]),
    [geometry, G] = useState<any>(),
    [error, E] = useState(""),
    [text, T] = useState(!doc.has_pdf),
    target = useRef<HTMLButtonElement>(null),
    [scale, Z] = useState(1);
  useEffect(() => {
    let live = true,
      url = "";
    const path = "/documents/" + doc.id + "/pages/" + page;
    E("");
    S("");
    R([]);
    G(null);
    api(path + "/text")
      .then((x) => {
        if (live) {
          R(x.rows);
          G(x.geometry);
        }
      })
      .catch((e) => live && E(e.message));
    if (doc.has_pdf)
      request(path + "/image")
        .then(async (response) => {
          const blob = await response.blob();
          if (!live) return;
          if (response.headers.get("X-Aligned") !== "1")
            E("Kích thước không khớp, tắt đánh dấu vùng.");
          url = URL.createObjectURL(blob);
          S(url);
        })
        .catch((e) => live && E(e.message));
    return () => {
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [doc.id, page, doc.has_pdf]);
  useEffect(() => {
    if (text && focus) target.current?.scrollIntoView({ block: "center" });
  }, [text, focus, rows]);
  const box = rows.find((x) => x.id === focus)?.bbox;
  return (
    <div className="viewer panel">
      <div className="heading">
        <div className="row">
          <button
            className="icon"
            aria-label="Trang trước"
            disabled={page <= 1}
            onClick={() => move(page - 1)}
          >
            <ChevronLeft />
          </button>
          <input
            key={page}
            type="number"
            aria-label="Trang PDF"
            min={1}
            max={doc.pages}
            defaultValue={page}
            onBlur={(e) => move(+e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter") e.currentTarget.blur();
            }}
          />
          /{doc.pages}
          <button
            className="icon"
            aria-label="Trang sau"
            disabled={page >= doc.pages}
            onClick={() => move(page + 1)}
          >
            <ChevronRight />
          </button>
        </div>
        <div className="row tight">
          <button
            className="icon"
            aria-label="Thu nhỏ"
            onClick={() => Z(Math.max(1, scale - 0.25))}
          >
            <ZoomOut />
          </button>
          <button
            className="icon"
            aria-label="Phóng to"
            onClick={() => Z(Math.min(3, scale + 0.25))}
          >
            <ZoomIn />
          </button>
          <button disabled={!doc.has_pdf} onClick={() => T(!text)}>
            {text ? "Ảnh PDF" : "Chữ OCR"}
          </button>
        </div>
      </div>
      {!doc.has_pdf && (
        <p className="caution">
          Chưa có PDF đã xác minh. Đang hiển thị chữ OCR.
        </p>
      )}
      {error && <p className="error">{error}</p>}
      <div className="paper">
        {text ? (
          <div className="white">
            {rows.map((r) => (
              <button
                key={r.id}
                ref={r.id === focus ? target : undefined}
                className={"textrow " + (r.id === focus ? "picked" : "")}
                onClick={() => select(r.id)}
              >
                {r.raw}
              </button>
            ))}
          </div>
        ) : src ? (
          <div className="canvas" style={{ width: scale * 100 + "%" }}>
            <img src={src} alt={"Trang gốc " + page} />
            {box && geometry && !error && (
              <svg
                viewBox={"0 0 " + geometry.width + " " + geometry.height}
                preserveAspectRatio="none"
              >
                <rect
                  x={box[0]}
                  y={box[1]}
                  width={box[2] - box[0]}
                  height={box[3] - box[1]}
                  stroke="#ea6400"
                  vectorEffect="non-scaling-stroke"
                  fill="#ffc02f"
                  strokeWidth={2}
                  fillOpacity={0.34}
                />
              </svg>
            )}
          </div>
        ) : (
          !error && <p>Đang dựng trang…</p>
        )}
      </div>
      {doc.coverage[page] && (
        <div className="caution">
          Trang có cảnh báo độ phủ · {doc.coverage[page].length} mục cần kiểm
          tra
        </div>
      )}
    </div>
  );
}
