/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        canvas: {
          DEFAULT: "#ffffff",
          subtle: "#f6f8fa",
        },
        "canvas-dark": {
          DEFAULT: "#0d1117",
          subtle: "#161b22",
        },
        border: {
          DEFAULT: "#d0d7de",
        },
        "border-dark": {
          DEFAULT: "#30363d",
        },
        link: {
          DEFAULT: "#0969da",
        },
        "link-dark": {
          DEFAULT: "#58a6ff",
        },
        positive: {
          DEFAULT: "#1a7f37",
        },
        "positive-dark": {
          DEFAULT: "#3fb950",
        },
        fg: {
          DEFAULT: "#1f2328",
          muted: "#656d76",
        },
        "fg-dark": {
          DEFAULT: "#e6edf3",
          muted: "#8b949e",
        },
      },
      fontFamily: {
        sans: [
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "Helvetica",
          "Arial",
          "sans-serif",
          "Apple Color Emoji",
          "Segoe UI Emoji",
        ],
      },
    },
  },
  plugins: [],
};
