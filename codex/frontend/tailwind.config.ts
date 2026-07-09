import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./app/**/*.{ts,tsx}", "./lib/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        vellum: "#f7f3e8",
        ink: "#1b2630",
        blueprint: "#294c69",
        marker: "#ff6b35",
        glass: "#d9e6ea",
        graphite: "#61717b",
      },
      fontFamily: {
        display: ["var(--font-display)", "Georgia", "serif"],
        sans: ["var(--font-sans)", "Inter", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "monospace"],
      },
      boxShadow: {
        studio: "0 24px 80px rgba(27, 38, 48, 0.16)",
      },
    },
  },
  plugins: [],
};

export default config;
