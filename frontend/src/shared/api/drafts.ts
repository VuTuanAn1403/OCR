import { useEffect, useSyncExternalStore } from "react";
import type { components } from "./phase2";
import { useApi, phase2 } from "./index";

type Types = components["schemas"];
export type Content = Types["Content"];
type Draft = Types["Draft"];
type Intent = Types["Intent"];
type Receipt = Types["Receipt"];
type Api = <T>(path: string, body?: unknown, method?: "PUT") => Promise<T>;
type Entry = {
  saved?: Draft;
  local?: Content;
  base: number;
  timer?: number;
  writing?: Promise<void>;
  retry?: Types["Save"];
  conflict?: boolean;
  remote?: Draft;
  message: string;
};
function ref({ code, draft_id, draft_version, base_row_version }: Draft) {
  return { code, draft_id, draft_version, base_row_version };
}
const uuid = () => crypto.randomUUID();

// Unsaved edits survive a cross-tab sign-out only in this tab's memory.
const interrupted = new Map<string, Map<string, Entry>>();
class Queue {
  root: string;
  entries = new Map<string, Entry>();
  receipts: Receipt[] = [];
  positions = new Map<string, { page: number; focus: string }>();
  ready = false;
  error = "";
  busy = false;
  version = 0;
  listeners = new Set<() => void>();
  constructor(
    private api: Api,
    id: string,
    private owner: string,
  ) {
    this.root = "/assessments/" + id;
  }
  get key() {
    return JSON.stringify([this.owner, this.root]);
  }
  suspend() {
    const edits = new Map<string, Entry>();
    for (const [code, e] of this.entries) {
      clearTimeout(e.timer);
      if (e.local)
        edits.set(code, { ...e, timer: undefined, writing: undefined });
    }
    if (edits.size) interrupted.set(this.key, edits);
  }
  subscribe = (f: () => void) => {
    this.listeners.add(f);
    return () => {
      this.listeners.delete(f);
    };
  };
  notify = () => {
    this.version++;
    this.listeners.forEach((f) => f());
  };
  getVersion = () => this.version;
  get dirty() {
    return (
      this.busy ||
      Array.from(this.entries.values()).some((e) => e.local || e.writing)
    );
  }
  async open() {
    if (this.ready || this.busy || !phase2) return;
    this.busy = true;
    try {
      const [drafts, items] = await Promise.all([
        this.api<Draft[]>(this.root + "/drafts"),
        this.api<Receipt[]>(this.root + "/review-requests"),
      ]);
      for (const saved of drafts)
        this.entries.set(saved.code, {
          saved,
          base: saved.base_row_version,
          message: "Bản nháp chưa xác nhận",
        });
      for (const [code, e] of interrupted.get(this.key) ?? []) {
        const live = this.entries.get(code)?.saved;
        if (live?.operation_id && live.operation_id === e.retry?.operation_id) {
          e.saved = live;
          if (e.retry?.content === e.local) e.local = undefined;
          e.retry = undefined;
        }
        if (!e.local) continue;
        e.conflict =
          !!e.conflict ||
          live?.draft_id !== e.saved?.draft_id ||
          live?.draft_version !== e.saved?.draft_version;
        e.message = "Khôi phục thay đổi chưa lưu · Hãy kiểm tra lại";
        this.entries.set(code, e);
      }
      interrupted.delete(this.key);
      this.receipts = items;
      this.ready = true;
      this.error = "";
    } catch (e) {
      this.error = (e as Error).message;
    } finally {
      this.busy = false;
      this.notify();
    }
  }
  content(code: string) {
    const e = this.entries.get(code);
    return e?.local ?? e?.saved?.content;
  }
  edit(code: string, base: number, data: Content, auto = true) {
    if (!this.ready || this.busy) return;
    const e: Entry = this.entries.get(code) ?? { base, message: "" };
    this.entries.set(code, e);
    clearTimeout(e.timer);
    e.local = data;
    if (e.base !== base) e.conflict = true;
    if (!e.conflict) {
      e.message = "Có thay đổi chưa lưu";
      if (auto)
        e.timer = window.setTimeout(
          () => void this.flush(code).catch(() => {}),
          2000,
        );
    }
    this.notify();
  }
  async flush(code: string): Promise<void> {
    const e = this.entries.get(code);
    if (!e) return;
    clearTimeout(e.timer);
    if (e.conflict) throw Error("Xung đột · Hãy đối chiếu trước khi tiếp tục");
    if (e.writing) {
      await e.writing;
      return this.flush(code);
    }
    if (!e.local) return;
    const send = async () => {
      while (e.local) {
        const body: Types["Save"] = e.retry ?? {
          draft_id: e.saved?.draft_id ?? uuid(),
          draft_version: e.saved?.draft_version ?? 0,
          base_row_version: e.base,
          operation_id: uuid(),
          content: e.local,
        };
        e.retry = body;
        e.message = "Đang lưu…";
        this.notify();
        try {
          const saved = await this.api<Draft>(
            this.root + "/drafts/" + code,
            body,
            "PUT",
          );
          // PUT receipts describe the original commit, even if another tab
          // has since replaced, discarded or confirmed that draft.
          const live = await this.api<Draft[]>(
            this.root + "/drafts?code=" + encodeURIComponent(code),
          );
          if (
            live.length !== 1 ||
            live[0].draft_id !== saved.draft_id ||
            live[0].draft_version !== saved.draft_version ||
            live[0].operation_id !== body.operation_id
          ) {
            throw Object.assign(
              Error(
                "Nháp đã đổi hoặc đã đóng ở phiên khác. Hãy đối chiếu lại.",
              ),
              { status: 409 },
            );
          }
          e.saved = saved;
          e.retry = undefined;
          if (e.local === body.content) e.local = undefined;
          this.receipts = this.receipts.filter(
            (r) =>
              r.status !== "pending" || !r.refs.some((x) => x.code === code),
          );
          e.message =
            "Đã lưu nháp lúc " +
            new Date(saved.saved_at).toLocaleTimeString("vi-VN");
        } catch (err) {
          const status = (err as { status?: number }).status;
          if ((err as { code?: string }).code === "CLIENT_UPGRADE_REQUIRED") {
            e.message = "Cần nâng cấp · Giữ nội dung chưa lưu";
            throw err;
          }
          if (
            status === 409 &&
            (err as { code?: string }).code !== "STORE_BUSY"
          ) {
            e.conflict = true;
            e.message = "Xung đột · Giữ nguyên nội dung đang nhập";
          } else e.message = "Lỗi lưu · " + (err as Error).message;
          if (status && status < 500) e.retry = undefined;
          throw err;
        }
      }
    };
    e.writing = send().finally(() => {
      e.writing = undefined;
      this.notify();
    });
    return e.writing;
  }
  async flushAll() {
    await Promise.all(
      [...this.entries]
        .filter(([, e]) => e.local || e.writing)
        .map(([k]) => this.flush(k)),
    );
  }
  async refreshReceipts() {
    if (this.busy) throw Error("Hãy chờ thao tác hiện tại hoàn tất.");
    const version = this.version;
    const items = await this.api<Receipt[]>(this.root + "/review-requests");
    if (this.version !== version || this.busy)
      throw Error("Nháp vừa thay đổi. Hãy tra lại biên nhận.");
    this.receipts = items;
    this.notify();
  }
  async compare(code: string) {
    const e = this.entries.get(code)!;
    const remote = await this.api<Draft[]>(
      this.root + "/drafts?code=" + encodeURIComponent(code),
    );
    e.remote = remote[0];
    e.conflict = true;
    this.notify();
  }
  keep(code: string, base: number) {
    const e = this.entries.get(code);
    if (!e) return;
    e.conflict =
      !e.saved ||
      !e.remote ||
      e.base !== base ||
      e.saved.draft_id !== e.remote.draft_id ||
      e.saved.draft_version !== e.remote.draft_version;
    if (!e.conflict)
      e.message = e.local ? "Có thay đổi chưa lưu" : "Bản nháp chưa xác nhận";
    this.notify();
  }
  async resolve(code: string, base: number, discard: boolean) {
    const e = this.entries.get(code)!;
    const remote = e.remote;
    if (!remote) {
      if (discard) {
        this.entries.delete(code);
        this.notify();
        return;
      }
      const data = this.content(code)!;
      this.entries.delete(code);
      this.edit(code, base, data, false);
      await this.flush(code);
      return;
    }
    const operation_id = uuid();
    const body = {
      draft_id: remote.draft_id,
      draft_version: remote.draft_version,
      base_row_version: base,
      operation_id,
      action: discard ? "discard" : "merge",
      content: discard ? null : this.content(code),
    };
    let saved: Draft;
    try {
      saved = await this.api<Draft>(
        this.root + "/drafts/" + code + "/resolve",
        body,
      );
    } catch (err) {
      if ((err as { status?: number }).status) throw err;
      saved = await this.api<Draft>(
        this.root + "/review-requests/" + operation_id,
      );
    }
    const live = await this.api<Draft[]>(
      this.root + "/drafts?code=" + encodeURIComponent(code),
    );
    if (discard ? live.length > 0 : live[0]?.operation_id !== operation_id) {
      e.remote = live[0];
      this.notify();
      throw Error("Nháp đã thay đổi trong khi đối chiếu. Hãy kiểm tra lại.");
    }
    if (discard) this.entries.delete(code);
    else this.entries.set(code, { base, saved, message: "Đã hợp nhất nháp" });
    this.receipts = this.receipts.filter(
      (r) => r.status !== "pending" || !r.refs.some((x) => x.code === code),
    );
    this.notify();
  }
  async confirm(codes: string[], kind: Intent["kind"], pending?: Receipt) {
    if (this.busy) throw Error("Đang xử lý");
    this.busy = true;
    this.notify();
    try {
      await Promise.all(codes.map((k) => this.flush(k)));
      const refs = codes.map((k) => {
        const saved = this.entries.get(k)?.saved;
        if (!saved) throw Error("Nháp đã đổi hoặc đã đóng. Hãy tải lại hồ sơ.");
        return ref(saved);
      });
      if (
        pending &&
        !pending.refs.every((r) =>
          refs.some(
            (x) =>
              x.code === r.code &&
              x.draft_id === r.draft_id &&
              x.draft_version === r.draft_version,
          ),
        )
      )
        throw Error("Nháp đã thay đổi, hãy xác nhận lại.");
      const body = { request_id: pending?.request_id ?? uuid(), kind, refs };
      let res: Receipt;
      try {
        res = await this.api<Receipt>(this.root + "/review-requests", body);
      } catch (err) {
        if ((err as { status?: number }).status) throw err;
        const list = await this.api<Receipt[]>(this.root + "/review-requests");
        this.receipts = list;
        const found = list.find((x) => x.request_id === body.request_id);
        if (!found)
          throw Error("Chưa rõ kết quả đăng ký. Hãy tra lại yêu cầu.");
        res = found;
      }
      body.request_id = res.request_id;
      this.receipts = [
        res,
        ...this.receipts.filter((x) => x.request_id !== res.request_id),
      ];
      let result: Receipt;
      try {
        result = await this.api<Receipt>(
          this.root + "/reviews" + (kind === "batch" ? "/batch" : ""),
          body,
        );
      } catch (err) {
        if ((err as { status?: number }).status) throw err;
        result = await this.api<Receipt>(
          this.root + "/review-requests/" + res.request_id,
        );
      }
      if (result.status !== "confirmed")
        throw Error("Chưa rõ kết quả xác nhận. Hãy tra lại yêu cầu.");
      codes.forEach((k) => this.entries.delete(k));
      this.receipts = [
        result,
        ...this.receipts.filter(
          (x) =>
            x.request_id !== res.request_id &&
            !x.refs.some(
              (r) => codes.includes(r.code) && x.status === "pending",
            ),
        ),
      ];
      return result;
    } catch (err) {
      if (
        (err as { status?: number }).status === 409 &&
        !["CLIENT_UPGRADE_REQUIRED", "STORE_BUSY"].includes(
          (err as { code?: string }).code ?? "",
        )
      ) {
        for (const code of codes) {
          const e = this.entries.get(code);
          if (e) e.conflict = true;
        }
        this.receipts = await this.api<Receipt[]>(
          this.root + "/review-requests",
        ).catch(() => this.receipts);
      }
      throw err;
    } finally {
      this.busy = false;
      this.notify();
    }
  }
}

export function queues(api: Api, owner: string) {
  const all = new Map<string, Queue>();
  return {
    suspend() {
      for (const q of all.values()) q.suspend();
    },
    get(id: string) {
      if (!all.has(id)) all.set(id, new Queue(api, id, owner));
      return all.get(id)!;
    },
    dirty: () => Array.from(all.values()).some((q) => q.dirty),
    canDiscard: () =>
      [...all.values()].every(
        (q) =>
          !q.busy &&
          [...q.entries.values()].every((e) => !e.writing && !e.retry),
      ),
    discardLocal() {
      for (const q of all.values()) {
        for (const e of q.entries.values()) clearTimeout(e.timer);
        interrupted.delete(q.key);
      }
      all.clear();
    },
    async leave() {
      for (const q of all.values()) {
        if (q.busy) throw Error("Hãy chờ thao tác hiện tại hoàn tất.");
        await q.flushAll();
      }
    },
  };
}
export function useDrafts(id: string) {
  const q = useApi().drafts.get(id);
  useSyncExternalStore(q.subscribe, q.getVersion);
  useEffect(() => {
    if (!phase2) return;
    void q.open();
    return () => {
      void q.flushAll().catch(() => {});
    };
  }, [q]);
  return q;
}
