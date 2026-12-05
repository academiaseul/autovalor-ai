import type { Config } from "tailwindcss";

const v = (n: string) => `rgb(var(--${n}) / <alpha-value>)`;
export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        bg: v("bg"), panel: v("panel"), steel: v("steel"), ink: v("ink"), mute: v("mute"), line: v("line"),
        acc: v("acc"), good: v("good"), bad: v("bad"), warn: v("warn"), q: v("q"),
      },
      fontFamily: { display: ["var(--font-display)", "Inter", "sans-serif"], sans: ["var(--font-text)", "system-ui", "sans-serif"] },
      maxWidth: { page: "1360px" },
    },
  },
} satisfies Config;
