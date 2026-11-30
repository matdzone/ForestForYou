import process from "node:process";
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In production the web server forwards /api to the backend and strips the prefix.
const API_TARGET = process.env.API_PROXY_TARGET || "http://localhost:8000";

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      "/api": {
        target: API_TARGET,
        changeOrigin: true,
        rewrite: (path) => path.replace(/^\/api/, ""),
      },
    },
  },
});
