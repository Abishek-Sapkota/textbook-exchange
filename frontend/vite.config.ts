import react from "@vitejs/plugin-react";
import { defineConfig } from "vitest/config";

// changeOrigin stays false so Django sees the browser's own Host. It then matches the Origin
// header, which is what both the CSRF check and Channels' origin validator look at.
const backend = { target: "http://127.0.0.1:8000", changeOrigin: false };

export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    strictPort: true,
    proxy: { "/api": backend, "/media": backend, "/ws": { ...backend, ws: true } },
  },
  test: { environment: "jsdom", setupFiles: "./src/test/setup.ts" },
});
