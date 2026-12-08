import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// The page always runs on port 5173, because that is the address
// api.py allows in its CORS settings (SPEC.md section 12).
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
});
