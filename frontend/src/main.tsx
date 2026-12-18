import { createRoot } from "react-dom/client";
import App from "./app/App";
import "./mp/original/styles.css";
import "./app/styles.css";
import "./mp/adapter.css";
createRoot(document.getElementById("root")!).render(<App />);
