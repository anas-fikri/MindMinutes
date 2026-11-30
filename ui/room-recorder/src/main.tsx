import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
// Font di-self-host (SIL OFL) — tidak ada permintaan ke CDN pihak ketiga.
import "@fontsource/plus-jakarta-sans/400.css";
import "@fontsource/plus-jakarta-sans/500.css";
import "@fontsource/plus-jakarta-sans/600.css";
import "@fontsource/plus-jakarta-sans/700.css";
import "./styles/generated/tokens.css";
import "./styles/generated/ds-components.css";
import "./styles/app.css";
import "./i18n";
import App from "./App";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
