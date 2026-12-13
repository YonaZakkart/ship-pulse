import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./App";
import { ready } from "./i18n";
import "./styles.css";

const container = document.getElementById("root");
if (!container) throw new Error("Missing application root");
void ready.then(() =>
  createRoot(container).render(
    <StrictMode>
      <App />
    </StrictMode>,
  ),
);
