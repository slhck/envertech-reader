/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        bg: "#0b0d10",
        panel: "#15181d",
        border: "#262a30",
        accent: "#f0b429",
        muted: "#8b929b",
      },
    },
  },
  plugins: [],
};
