import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Standard Vite + React setup. Dev server runs on port 5173 (the port the
// backend's CORS config already allows).
export default defineConfig({
  plugins: [react()],
  server: { port: 5173 },
});
