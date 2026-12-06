import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// Dev: the Vite server forwards the API and sign-in addresses to the wiki server.
// Prod: the wiki server serves the built files from the same address.
const server = process.env.RESIDENT_EXPERT_API ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: {
    port: 5173,
    proxy: {
      "/api": { target: server, changeOrigin: false },
      "/login": { target: server, changeOrigin: false },
      "/auth": { target: server, changeOrigin: false },
    },
  },
});
