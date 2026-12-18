import { createHash } from "node:crypto";
import { mkdir, readFile, writeFile } from "node:fs/promises";
import { fileURLToPath } from "node:url";
import path from "node:path";

const frontend = fileURLToPath(new URL("../", import.meta.url));
const from = path.resolve(
  process.argv[2] ||
    path.join(
      frontend,
      "../../update/AI_Bao_Cao_Chuyen_Doi_Gui_GVHD/AI_Bao_Cao_Chuyen_Doi/frontend",
    ),
);
const dest = path.join(frontend, "src/mp/original");
const digest = (buffer) => createHash("sha256").update(buffer).digest("hex");
const html = await readFile(path.join(from, "index.html"));
const css = await readFile(path.join(from, "styles.css"));
if (
  ![
    "MP TRANSFORMATION",
    "reportSelector",
    "tab-dashboard",
    "indicatorsTableBody",
    "tab-rubric",
  ].every((key) => html.toString().includes(key)) ||
  !css.toString().includes(".app-header")
)
  throw new Error("Chưa tìm thấy giao diện MP Transformation phù hợp");
await mkdir(dest, { recursive: true });
for (const [name, content] of [
  ["index.html", html],
  ["styles.css", css],
]) {
  await writeFile(path.join(dest, name), content);
  console.log(name, digest(content));
}
