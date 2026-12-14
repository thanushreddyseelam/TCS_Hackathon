export default {
  content: ['./index.html', './src/**/*.{js,jsx,ts,tsx}'],
  theme: {
    extend: {
      colors: {
        industrial: {
          bg: '#17212B',
          sidebar: '#111A23',
          card: '#253442',
          secondary: '#2D3D4B',
          border: '#354452',
          text: '#F1F5F9',
          muted: '#A8B4C0',
          accent: '#5B91C9',
          success: '#22A06B',
          warning: '#D99A32',
          critical: '#C65353',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        mono: ['IBM Plex Mono', 'ui-monospace', 'SFMono-Regular', 'monospace'],
      },
    },
  },
  plugins: [],
}
