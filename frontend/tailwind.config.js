/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        jjm: {
          50: '#f0f9ff',
          100: '#e0f2fe',
          200: '#bae6fd',
          300: '#7dd3fc',
          400: '#38bdf8',
          500: '#0ea5e9',
          600: '#0284c7', // Primary Jal blue
          700: '#0369a1',
          800: '#075985',
          900: '#0c4a6e',
        },
        water: {
          light: '#ccfbf1',
          DEFAULT: '#0d9488',
          dark: '#0f766e',
        },
        tiranga: {
          saffron: '#f97316',
          white: '#ffffff',
          green: '#16a34a',
          navy: '#000080'
        }
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'Roboto', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
