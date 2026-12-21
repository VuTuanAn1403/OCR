import { useState, useEffect, useRef } from "react";
import { useApi } from "../api";

export function ProtectedImage({ path, alt }: { path: string; alt: string }) {
  const { request } = useApi();
  const marker = useRef<HTMLSpanElement>(null);
  const [image, setImage] = useState<{
    path: string;
    url?: string;
    error?: string;
  }>();
  useEffect(() => {
    let live = true;
    let url = "";
    // Evidence in a collapsed disclosure should not start a render job.
    const details = marker.current?.closest("details");
    function load() {
      if (details && !details.open) return;
      details?.removeEventListener("toggle", load);
      request(path)
        .then((response) => response.blob())
        .then((blob) => {
          if (!live) return;
          url = URL.createObjectURL(blob);
          setImage({ path, url });
        })
        .catch((e) => live && setImage({ path, error: e.message }));
    }
    details?.addEventListener("toggle", load);
    load();
    return () => {
      details?.removeEventListener("toggle", load);
      live = false;
      if (url) URL.revokeObjectURL(url);
    };
  }, [path, request]);
  if (image?.path !== path) return <span ref={marker} />;
  return image.error ? (
    <span role="alert">{image.error}</span>
  ) : (
    <img alt={alt} draggable={false} src={image.url} />
  );
}
