import type { Config } from "tailwindcss";

// The Margin prototype's palette (docs/product/brief.md).
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#1a201d",
        paper: "#f4f5f0",
        page: "#fcfcfa",
        line: "#dce1da",
        pencil: { DEFAULT: "#2a56c6", wash: "#e6ecfa" },
        // AI-written text and the author's own said words (Margin prototype).
        ai: { DEFAULT: "#8b3d9e", wash: "#f6eaf9" },
        said: { DEFAULT: "#1f6b4a", wash: "#e2f1e9" },
        muted: "#5f665f",
        faint: "#848a84",
      },
      fontFamily: {
        serif: [
          '"Iowan Old Style"',
          '"Palatino Linotype"',
          "Palatino",
          '"Book Antiqua"',
          "P052",
          "Georgia",
          "serif",
        ],
        sans: ["system-ui", "-apple-system", '"Segoe UI"', "sans-serif"],
      },
    },
  },
  plugins: [],
} satisfies Config;
