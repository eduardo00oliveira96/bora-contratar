/** Mesma configuração que antes ficava inline no base.html (CDN). */
module.exports = {
  darkMode: 'media',
  content: ['./templates/**/*.html', './static/js/**/*.js', './routes/**/*.py', './models/**/*.py', './services/**/*.py', './src/**/*.py'],
  theme: {
    extend: {
      fontFamily: { sans: ['Inter', 'sans-serif'] },
      colors: {
        brand: {
          50: '#fff7ed', 100: '#ffedd5', 300: '#fdba74', 400: '#fb923c', 500: '#f97316',
          600: '#c2410c', // texto branco sobre ele passa de 5:1 (AA)
          700: '#9a3412', 800: '#7c2d12', 900: '#7c2d12',
        },
      },
    },
  },
};
