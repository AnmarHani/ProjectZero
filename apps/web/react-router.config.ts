import type { Config } from "@react-router/dev/config";
import { moveScripts } from "../../packages/i18n/src/projectzero/literals/scripts-to-files"; // PROJECTZERO-PATCH(W95)

const config: Config = {
  appDirectory: "app",
  future: {
    // Without this Vite's dep scanner has no entries, so deps behind route chunks
    // are discovered mid-session, forcing a re-optimization + full page reload.
    unstable_optimizeDeps: true,
  },
  // Web runs as a client-side app; build a static client bundle only
  ssr: false,
  // PROJECTZERO-PATCH(W95): the proxy allows no script inside a page
  buildEnd: ({ reactRouterConfig }) => moveScripts(reactRouterConfig.buildDirectory),
};

export default config;
