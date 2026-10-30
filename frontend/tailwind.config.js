export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Source Serif 4", "Georgia", "serif"],
        display: ["Fraunces", "Georgia", "serif"],
        mono: ["IBM Plex Mono", "ui-monospace", "monospace"],
      },
      colors: {
        ink: "#1c1410",
        paper: "#f6efe4",
        berry: "#8f2d3a",
        moss: "#3d5a45",
      },
    },
  },
  plugins: [],
};
