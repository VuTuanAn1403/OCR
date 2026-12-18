import { useRef, type PointerEvent } from "react";
import { base } from "../api";

type MarkProps = {
  id: string;
  page: number;
  value: number[] | null;
  change: (value: number[] | null) => void;
};
export function Mark({ id, page, value, change }: MarkProps) {
  const start = useRef<number[] | null>(null);
  function position(event: PointerEvent<HTMLDivElement>) {
    const b = event.currentTarget.getBoundingClientRect();
    const clamp = (n: number) => Math.max(0, Math.min(1, n));
    return [
      clamp((event.clientX - b.left) / b.width),
      clamp((event.clientY - b.top) / b.height),
    ];
  }
  return (
    <div>
      <p>Kéo để đánh dấu vùng trên ảnh trang {page}.</p>
      <div
        className="mp-mark"
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          start.current = position(e);
          change(null);
        }}
        onPointerMove={(e) => {
          if (!start.current) return;
          const [x, y] = start.current,
            [a, b] = position(e);
          change(
            x === a || y === b
              ? null
              : [
                  Math.min(x, a),
                  Math.min(y, b),
                  Math.max(x, a),
                  Math.max(y, b),
                ],
          );
        }}
        onPointerUp={() => {
          start.current = null;
        }}
        onPointerCancel={() => {
          start.current = null;
        }}
      >
        <img
          alt={"Đánh dấu trang " + page}
          draggable={false}
          loading="lazy"
          src={base + "/documents/" + id + "/pages/" + page + "/image"}
        />
        {value && (
          <span
            style={{
              left: value[0] * 100 + "%",
              top: value[1] * 100 + "%",
              width: (value[2] - value[0]) * 100 + "%",
              height: (value[3] - value[1]) * 100 + "%",
            }}
          />
        )}
      </div>
      {value && (
        <button type="button" onClick={() => change(null)}>
          Bỏ vùng đánh dấu
        </button>
      )}
    </div>
  );
}
