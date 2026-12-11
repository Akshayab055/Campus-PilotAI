/** @type {import('tailwindcss').Config} */
export default {
  darkMode: "class",
  content: ["./index.html", "./src/**/*.{js,ts,jsx,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Inter", "Plus Jakarta Sans", "system-ui", "sans-serif"],
      },
      colors: {
        navy: {
          900: "#0B162C",
          800: "#112240",
          700: "#1B3358",
        },
      },
    },
  },
  plugins: [],
};
