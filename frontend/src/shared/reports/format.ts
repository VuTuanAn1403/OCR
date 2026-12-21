import { fmt } from "../api";
export const pct = (w: number) => fmt(w * 100) + "%";
