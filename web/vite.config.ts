import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

// Locally the bot's API runs on DAKARBOT_DASHBOARD_PORT=8000; proxying keeps it same-origin.
export default defineConfig({
  plugins: [react()],
  server: { proxy: { "/api": "http://localhost:8000" } },
});
