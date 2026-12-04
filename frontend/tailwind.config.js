/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          "Inter",
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "sans-serif",
        ],
      },
      colors: {
        canvas: "#f6f6f3",
        ink: "#171717",
        line: "#e5e5df",
      },
      boxShadow: {
        card: "0 1px 2px rgba(23, 23, 23, 0.04)",
      },
    },
  },
  plugins: [],
};
