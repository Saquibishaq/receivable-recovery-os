import type { Config } from "tailwindcss";

const config: Config = {
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        canvas: "#F6F7F9",
        surface: "#FFFFFF",
        "surface-subtle": "#F9FAFB",
        ink: "#0F172A",
        "ink-secondary": "#475569",
        muted: "#64748B",
        border: "#E5E7EB",
        "border-strong": "#CBD5E1",
        obsidian: "#0B1622",
        "obsidian-soft": "#122436",
        primary: {
          DEFAULT: "#0F5F56",
          hover: "#0B4A43",
          light: "#14B8A6",
          subtle: "#ECFDF9",
          ring: "rgba(15, 95, 86, 0.16)",
        },
        warning: {
          DEFAULT: "#B45309",
          subtle: "#FFFBEB",
        },
        danger: {
          DEFAULT: "#B91C1C",
          subtle: "#FEF2F2",
        },
        success: {
          DEFAULT: "#047857",
          subtle: "#ECFDF5",
        },
      },
      fontFamily: {
        sans: ["var(--font-inter)", "system-ui", "-apple-system", "sans-serif"],
        display: ["var(--font-jakarta)", "var(--font-inter)", "system-ui", "sans-serif"],
        mono: ["var(--font-mono)", "ui-monospace", "SFMono-Regular", "monospace"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.04), 0 0 0 1px rgba(15, 23, 42, 0.055)",
        "card-hover":
          "0 6px 20px -6px rgba(15, 23, 42, 0.09), 0 0 0 1px rgba(15, 23, 42, 0.09)",
        elevated:
          "0 12px 32px -12px rgba(15, 23, 42, 0.14), 0 2px 6px rgba(15, 23, 42, 0.04), 0 0 0 1px rgba(15, 23, 42, 0.06)",
        button:
          "0 1px 2px rgba(15, 23, 42, 0.12), inset 0 1px 0 rgba(255, 255, 255, 0.16)",
        input: "0 1px 2px rgba(15, 23, 42, 0.03)",
      },
      borderRadius: {
        sm: "6px",
        DEFAULT: "8px",
        md: "10px",
        lg: "14px",
        xl: "18px",
      },
    },
  },
  plugins: [],
};

export default config;
