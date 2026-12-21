import { useSyncExternalStore } from "react";
import { useState, useLayoutEffect, useEffect } from "react";
import { createClient, ClientContext } from "../shared/api";
import { Workspace } from "./Workspace";
export default function App() {
  const [user, setUser] = useState(() => {
    const name = localStorage.getItem("dti-user")?.trim();
    return name && name.toLocaleLowerCase("vi") !== "chuyên gia" ? name : "";
  });
  function identify(name: string) {
    if (name) localStorage.setItem("dti-user", name);
    else localStorage.removeItem("dti-user");
    setUser(name);
  }
  useEffect(() => {
    // A change in another tab invalidates the current session without
    // automatically displaying any reports to the newly selected user.
    function changed(event: StorageEvent) {
      if (!event.key || event.key === "dti-user") setUser("");
    }
    window.addEventListener("storage", changed);
    return () => window.removeEventListener("storage", changed);
  }, []);
  return <Session key={user} user={user} identify={identify} />;
}

export type SessionProps = { user: string; identify: (name: string) => void };

function Session(props: SessionProps) {
  const [client] = useState(() => createClient(props.user));
  useLayoutEffect(() => () => client.close(), [client]);
  useEffect(() => {
    // A failed save can belong to a report that is no longer mounted.
    const warn = (event: BeforeUnloadEvent) => {
      if (!client.drafts.dirty()) return;
      event.preventDefault();
      event.returnValue = true;
    };
    window.addEventListener("beforeunload", warn);
    return () => window.removeEventListener("beforeunload", warn);
  }, [client]);
  const upgrade = useSyncExternalStore(
    client.subscribeUpgrade,
    client.getUpgrade,
  );
  return (
    <ClientContext.Provider value={client}>
      {upgrade && (
        <div className="v31" role="alert">
          <div className="callout">
            {upgrade} Ứng dụng đã dừng gửi yêu cầu. Hãy sao chép nội dung chưa
            lưu trước khi tải lại.
            <button onClick={() => window.location.reload()}>
              Tải lại ứng dụng
            </button>
          </div>
        </div>
      )}
      <Workspace {...props} />
    </ClientContext.Provider>
  );
}
