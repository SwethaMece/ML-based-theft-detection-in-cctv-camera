/** @type {import("tailwindcss").Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: "#f7f7f5",
        uber: "#f3f3f0",
        ink: "#111111",
        lime: "#c8ff00",
        accent: "#2563eb",
        danger: "#dc2626",
      },
      boxShadow: { card: "0 18px 48px rgba(0,0,0,.09)" },
      fontFamily: {
        sans: ["'Space Grotesk'", "ui-sans-serif", "system-ui"],
        mono: ["'IBM Plex Mono'", "ui-monospace", "SFMono-Regular"],
      },
    },
  },
  plugins: [],
};
