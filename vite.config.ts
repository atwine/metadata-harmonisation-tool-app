// @lovable.dev/vite-tanstack-config already includes the following — do NOT add them manually
// or the app will break with duplicate plugins:
//   - tanstackStart, viteReact, tailwindcss, tsConfigPaths, cloudflare (build-only),
//     componentTagger (dev-only), VITE_* env injection, @ path alias, React/TanStack dedupe,
//     error logger plugins, and sandbox detection (port/host/strictPort).
// You can pass additional config via defineConfig({ vite: { ... } }) if needed.
import { defineConfig } from "@lovable.dev/vite-tanstack-config";

// Redirect TanStack Start's bundled server entry to src/server.ts (our SSR error wrapper).
// @cloudflare/vite-plugin builds from this — wrangler.jsonc main alone is insufficient.
export default defineConfig({
  tanstackStart: {
    server: { entry: "server" },
  },
  vite: {
    // `npm run dev` answers on this computer only. The shared config's default ("::")
    // answers on every network the computer is on. Dockerfile.frontend sets
    // MHT_FRONTEND_HOST=0.0.0.0, which it needs inside the container; compose then
    // publishes that port on 127.0.0.1 only.
    // strictPort: if 8080 is taken, stop with an error instead of moving to 8081.
    // The backend accepts saves only from the app's own ports (backend/main.py).
    server: { host: process.env.MHT_FRONTEND_HOST || "127.0.0.1", strictPort: true },
  },
});
