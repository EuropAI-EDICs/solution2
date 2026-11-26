import { defineConfig } from "vite";
import vue from "@vitejs/plugin-vue";

export default defineConfig({
  plugins: [
    vue({
      template: {
        compilerOptions: {
          isCustomElement: (tag) => tag.startsWith("nldd-"),
        },
      },
    }),
  ],
  base: "./",
  server: { port: 5177 },
});
