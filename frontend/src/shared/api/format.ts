export const fmt = (x?: number | null) =>
  x == null
    ? "—"
    : x.toLocaleString("vi-VN", {
        maximumFractionDigits: 2,
        minimumFractionDigits: 2,
      });
export const when = (x: string) =>
  new Date(x).toLocaleString("vi-VN", {
    dateStyle: "short",
    timeStyle: "short",
  });
export const label = (s: string) =>
  s === "PROVISIONAL"
    ? "Điểm tạm"
    : s === "FROZEN_PILOT"
      ? "Thử nghiệm"
      : "Nghiên cứu";
