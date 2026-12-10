import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// Port 5173 is one of the two origins the backend allows (CORS, P4-9).
// strictPort: fail instead of silently moving to another port.
export default defineConfig({
  plugins: [react()],
  server: { port: 5173, strictPort: true },
});
