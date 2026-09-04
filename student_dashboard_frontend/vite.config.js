import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import frappeui from 'frappe-ui/vite'
import path from 'node:path'

export default defineConfig({
  plugins: [
    frappeui({
      frappeProxy: true,
      jinjaBootData: true,
      buildConfig: {
        outDir: '../jcnp_management/public/student_dashboard',
        baseUrl: '/assets/jcnp_management/student_dashboard/',
        indexHtmlPath: '../jcnp_management/www/student_dashboard/index.html',
        emptyOutDir: true,
        sourcemap: true,
      },
    }),
    vue(),
  ],
  resolve: {
    alias: { '@': path.resolve(import.meta.dirname, 'src') },
    dedupe: ['vue', 'frappe-ui'],
  },
  build: {
    rollupOptions: {
      output: {
        entryFileNames: 'assets/student-dashboard.js',
        assetFileNames: (assetInfo) => assetInfo.name?.endsWith('.css')
          ? 'assets/student-dashboard.css'
          : 'assets/[name]-[hash][extname]',
      },
    },
  },
  server: { host: '0.0.0.0', allowedHosts: true },
})
