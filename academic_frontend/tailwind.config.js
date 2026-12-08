/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      colors: {
        primary: {
          50: '#EFF6FF',
          100: '#DBEAFE',
          200: '#BFDBFE',
          300: '#93C5FD',
          400: '#60A5FA',
          500: '#3B82F6',
          600: '#1E3A8A',
          700: '#1E40AF',
          800: '#1E3A8A',
          900: '#0F294A',
        },
        royal: {
          deep: '#0F294A',
          DEFAULT: '#1E3A8A',
          light: '#2563EB',
          tint: '#EFF6FF',
          border: '#1E40AF',
        },
        gold: {
          champagne: '#FBF5E6',
          light: '#E6C775',
          DEFAULT: '#C59B27',
          dark: '#8C6A14',
        },
        pure: '#FFFFFF',
        ivory: '#FAF8F5',
        ivoryWarm: '#F3EFE6',
        ink: '#0F172A',
        muted: '#64748B',
      },
      fontFamily: {
        sans: ['IBM Plex Sans Arabic', 'Cairo', 'system-ui', 'sans-serif'],
        display: ['Cairo', 'IBM Plex Sans Arabic', 'sans-serif'],
      },
      boxShadow: {
        'card-clean': '0 4px 18px -4px rgba(15, 41, 74, 0.07), 0 1px 3px 0 rgba(15, 41, 74, 0.04)',
        'royal-hero': '0 14px 32px -8px rgba(15, 41, 74, 0.36)',
        'gold-glow': '0 8px 20px -5px rgba(197, 155, 39, 0.35)',
        'phone-frame': '0 28px 75px -15px rgba(15, 41, 74, 0.25), 0 0 0 1px rgba(15, 41, 74, 0.1)',
        'sheet-up': '0 -12px 36px -6px rgba(15, 41, 74, 0.18)',
      },
      keyframes: {
        shimmerWave: {
          to: { backgroundPositionX: '-200%' },
        },
        floaty: {
          '0%, 100%': { transform: 'translateY(0)' },
          '50%': { transform: 'translateY(-6px)' },
        },
      },
      animation: {
        shimmer: 'shimmerWave 2.8s linear infinite',
        floaty: 'floaty 4s ease-in-out infinite',
      },
    },
  },
  plugins: [require('@tailwindcss/typography')],
}
