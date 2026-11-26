import type { Config } from "tailwindcss";

const config: Config = {
  content: [
    "./src/pages/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/components/**/*.{js,ts,jsx,tsx,mdx}",
    "./src/app/**/*.{js,ts,jsx,tsx,mdx}",
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', '-apple-system', 'BlinkMacSystemFont', '"Segoe UI"', 'Roboto', 'sans-serif'],
        display: ['Geist', 'Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'Menlo', 'Monaco', 'Consolas', 'monospace'],
      },
      colors: {
        orchestra: {
          sidebar: "#000000",
          bg: "#131318",
          low: "#1B1B20",
          input: "#191A20",
          card: "#202128",
          elevated: "#252630",
          high: "#2A292F",
          border: "#30313B",
          primary: "#5940FF",
          primaryHover: "#8270FF",
          tint: "#C5C0FF",
          text: "#F5F5F7",
          muted: "#A1A1B5",
        },
        navy: {
          950: "#131318",
          900: "#1B1B20",
          800: "#202128",
          700: "#30313B",
          600: "#474556",
        },
        marine: {
          500: "#5940FF",
          400: "#8270FF",
          300: "#C5C0FF",
          100: "#E4DFFF",
          50: "#F5F5F7",
        },
        slate: {
          900: "#0E0E13",
          800: "#191A20",
          700: "#30313B",
          600: "#474556",
          500: "#717184",
          400: "#A1A1B5",
          200: "#E4E1E9",
          100: "#F5F5F7",
          50: "#F8FAFC",
        },
        status: {
          ready: "#10B981",       // Success Emerald
          conditional: "#F59E0B", // Warning Amber
          review: "#EF4444",      // Action Crimson
          info: "#5940FF",        // Orchestra Primary
        },
      },
    },
  },
  plugins: [],
};

export default config;
