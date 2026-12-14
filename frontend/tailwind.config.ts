import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#f7f5f0",
        surface: "#ffffff",
        "surface-muted": "#efece4",
        ink: "#1c1917",
        "ink-muted": "#57534e",
        border: "#ddd6ca",
        brand: "#0f766e",
        "brand-dark": "#115e59",
      },
    },
  },
  plugins: [],
};

export default config;
