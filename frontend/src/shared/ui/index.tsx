import type { ReactNode } from "react";
import { useEffect } from "react";
import { X, FileSearch } from "lucide-react";
import type { Doc } from "../api";
export function Modal({
  title,
  children,
  close,
}: {
  title: string;
  children: ReactNode;
  close: () => void;
}) {
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if (e.key === "Escape") close();
    }
    document.addEventListener("keydown", key);
    return () => document.removeEventListener("keydown", key);
  }, [close]);
  return (
    <div
      className="shade"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className="panel modal"
      >
        <div className="flex items-center justify-between">
          <h2>{title}</h2>
          <button className="icon" aria-label="Đóng" onClick={close}>
            <X />
          </button>
        </div>
        {children}
      </section>
    </div>
  );
}
export function Empty({ children }: { children: ReactNode }) {
  return (
    <div className="empty">
      <FileSearch size={30} />
      {children}
    </div>
  );
}
export function Badge({ doc: d }: { doc: Doc }) {
  return (
    <span
      className={
        "badge " +
        (d.reviewed.valid === 18 ? "good" : d.count ? "blue" : "amber")
      }
    >
      {d.reviewed.valid === 18
        ? "Đã duyệt"
        : d.count
          ? "Đang duyệt"
          : "Chờ duyệt"}
    </span>
  );
}
export function DocName({ d }: { d: Doc }) {
  return (
    <span className="docName">
      <span className={"tile t" + (d.company.charCodeAt(0) % 5)}>
        {d.company.slice(0, 1)}
      </span>
      <strong>{d.company}</strong>
    </span>
  );
}
export function JsonFile({
  title,
  load,
}: {
  title: string;
  load: (v: any) => Promise<void>;
}) {
  return (
    <label className="button">
      {title}
      <input
        hidden
        type="file"
        accept=".json,.jsonl"
        onChange={async (e) => {
          const f = e.target.files?.[0];
          e.target.value = "";
          if (f) {
            try {
              const t = await f.text();
              await load(
                f.name.endsWith(".jsonl")
                  ? t
                      .trim()
                      .split(/\r?\n/)
                      .filter(Boolean)
                      .map((s) => JSON.parse(s))
                  : JSON.parse(t),
              );
            } catch (err) {
              alert((err as Error).message);
            }
          }
        }}
      />
    </label>
  );
}
