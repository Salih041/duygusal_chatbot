import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Geliştirmede /api ve /ws istekleri FastAPI arka ucuna (8000) yönlendirilir.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
