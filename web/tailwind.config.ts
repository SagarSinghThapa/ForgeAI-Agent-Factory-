import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          950: "#060F1E",
          900: "#0B1D3A", // Deep Navy
          800: "#132A4F",
          700: "#1E3A5F", // Ocean Slate
          600: "#2A4E7A",
        },
        marine: {
          500: "#0284C7", // Marine Blue
          400: "#38BDF8",
          300: "#7DD3FC",
          100: "#E0F2FE", // Ice Blue
          50: "#F0F9FF",
        },
        slate: {
          900: "#0F172A",
          800: "#1E293B",
          700: "#334155",
          600: "#475569",
          500: "#64748B",
          400: "#94A3B8",
          200: "#E2E8F0",
          100: "#F1F5F9",
          50: "#F8FAFC", // Mist Gray
        },
        status: {
          ready: "#10B981",       // Success Emerald
          conditional: "#F59E0B", // Warning Amber
          review: "#EF4444",      // Action Crimson
          info: "#0284C7",        // Marine Accent
        },
      },
    },
  },
  plugins: [],
};

export default config;
