/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        dg: {
          bg: "#070B12",
          sidebar: "#0B1220",
          surface: "#0C1420",
          card: "#101927",
          elevated: "#131F31",
          border: "#1D2B3D",
          borderLight: "#293C54",
          cyan: "#00D9F5",
          teal: "#00D6A0",
          warning: "#FFB020",
          critical: "#FF4057",
          text: "#E8F0FA",
          muted: "#91A1B7",
          dim: "#62748E",
        },
        navy: {
          950: "#070B12",
          900: "#0B1220",
          850: "#0C1420",
          800: "#101927",
          700: "#1D2B3D",
          600: "#293C54",
        },
      },
      fontFamily: {
        sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"],
        mono: ["JetBrains Mono", "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      boxShadow: {
        cyan: "0 0 0 1px rgba(0, 217, 245, 0.25), 0 8px 28px -12px rgba(0, 217, 245, 0.28)",
        critical: "0 0 0 1px rgba(255, 64, 87, 0.35), 0 8px 24px -10px rgba(255, 64, 87, 0.32)",
        card: "0 4px 20px rgba(0, 0, 0, 0.35)",
      },
    },
  },
  plugins: [],
};
