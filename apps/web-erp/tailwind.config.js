/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,jsx,ts,tsx}',
  ],
  darkMode: 'class',
  theme: {
    extend: {
      fontFamily: {
        sans: ['Inter', 'Cairo', 'Tajawal', 'sans-serif'],
        mono: ['Inter', 'Cairo', 'monospace'],
        numeric: ['Inter', 'Cairo', 'sans-serif'],
      },
      colors: {
        brand: {
          50: '#FCE8F2',
          100: '#F8D1E5',
          200: '#F2A4CB',
          500: '#D00070',
          600: '#B0005A',
          700: '#8E0049',
          800: '#700039',
          900: '#52002A',
        },
        purple: {
          50: '#F2E7F3',
          100: '#E5CEE7',
          500: '#A946A0',
          600: '#8F2A87',
          700: '#73216C',
        },
        teal: {
          50: '#E2F5F7',
          100: '#C5ECF0',
          500: '#19B7C3',
          600: '#009FAE',
          700: '#007F8C',
          800: '#00616B',
        },
        orange: {
          50: '#FFF1DC',
          100: '#FFE4B9',
          500: '#FFA126',
          600: '#F28A00',
          700: '#C97300',
        },
        neutral: {
          canvas: '#FAFAFB',
          surface: '#FFFFFF',
          border: '#E8E5EA',
          title: '#25232A',
          muted: '#6F6B75',
          error: '#D64545',
        },
      },
    },
  },
  plugins: [],
};
