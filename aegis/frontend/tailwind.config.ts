import type { Config } from "tailwindcss";

// AI Based Malware Detection design tokens.
// Named per the design brief: dark cyberpunk, glassmorphism, blue/purple neon.
// Every color used anywhere in the app should trace back to one of these.
const config: Config = {
  darkMode: ["class"],
  content: ["./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        void: "#080B14", // base app background
        abyss: "#0F1526", // glass panel / card base
        "abyss-2": "#141C33", // slightly elevated panel
        signal: {
          DEFAULT: "#3E7BFA", // primary neon blue
          dim: "#2C5BD1",
          bright: "#6FA0FF",
        },
        ultraviolet: {
          DEFAULT: "#9B5CFF", // secondary neon purple
          dim: "#7A3FE0",
          bright: "#B98CFF",
        },
        spectre: "#33E6C9", // general "positive" UI accent (cyan) -- success states, copy confirmations
        emerald: {
          DEFAULT: "#22E58C", // safe / benign verdict accent
          dim: "#17B36C",
          bright: "#6BF5B4",
        },
        alarm: {
          DEFAULT: "#FF4468", // critical
          dim: "#D9314F",
        },
        caution: "#FFB13C", // medium risk amber
        mist: "#E7ECFB", // primary text on dark
        haze: "#8B93AD", // secondary/muted text
        line: "rgba(139,178,255,0.14)", // hairline glass borders
      },
      fontFamily: {
        display: ["var(--font-display)", "sans-serif"],
        body: ["var(--font-body)", "sans-serif"],
        mono: ["var(--font-mono)", "monospace"],
      },
      backgroundImage: {
        "core-radial":
          "radial-gradient(60% 50% at 50% 0%, rgba(62,123,250,0.16) 0%, rgba(8,11,20,0) 70%)",
        "core-grid":
          "linear-gradient(rgba(139,178,255,0.05) 1px, transparent 1px), linear-gradient(90deg, rgba(139,178,255,0.05) 1px, transparent 1px)",
      },
      boxShadow: {
        glow: "0 0 24px 0 rgba(62,123,250,0.35)",
        "glow-purple": "0 0 24px 0 rgba(155,92,255,0.35)",
        "glow-alarm": "0 0 24px 0 rgba(255,68,104,0.35)",
        glass: "0 8px 32px 0 rgba(0,0,0,0.45)",
      },
      keyframes: {
        "sweep-rotate": { to: { transform: "rotate(360deg)" } },
        "pulse-glow": {
          "0%,100%": { opacity: "0.55" },
          "50%": { opacity: "1" },
        },
        "rise-fade": {
          from: { opacity: "0", transform: "translateY(8px)" },
          to: { opacity: "1", transform: "translateY(0)" },
        },
        shimmer: {
          "0%": { backgroundPosition: "-200% 0" },
          "100%": { backgroundPosition: "200% 0" },
        },
      },
      animation: {
        "sweep-rotate": "sweep-rotate 3s linear infinite",
        "pulse-glow": "pulse-glow 2.4s ease-in-out infinite",
        "rise-fade": "rise-fade 0.5s ease-out both",
        shimmer: "shimmer 2.5s linear infinite",
      },
      borderRadius: {
        xl: "1rem",
        "2xl": "1.25rem",
      },
    },
  },
  plugins: [require("tailwindcss-animate")],
};

export default config;
