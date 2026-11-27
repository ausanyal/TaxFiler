/** @type {import('tailwindcss').Config} */
export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', 'Inter', '-apple-system', 'BlinkMacSystemFont', 'sans-serif'],
        serif: ['"Instrument Serif"', 'Georgia', 'serif'],
        mono: ['"JetBrains Mono"', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
      colors: {
        paper: {
          DEFAULT: '#FAF9F6',
          warm: '#F4F2EC',
          card: '#FFFFFF',
          border: '#E6E2D8',
        },
        ink: {
          DEFAULT: '#111827',
          muted: '#57534E',
          subtle: '#78716C',
        },
      },
      boxShadow: {
        editorial: '0 1px 2px rgba(17, 24, 39, 0.04), 0 8px 24px -4px rgba(17, 24, 39, 0.06)',
        'editorial-lg': '0 4px 12px rgba(17, 24, 39, 0.05), 0 20px 40px -12px rgba(17, 24, 39, 0.10)',
      },
    },
  },
  plugins: [],
};
