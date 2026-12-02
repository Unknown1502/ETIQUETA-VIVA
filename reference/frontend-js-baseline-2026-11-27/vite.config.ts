import { defineConfig } from 'vite';
import preact from '@preact/preset-vite';
import { VitePWA } from 'vite-plugin-pwa';

export default defineConfig({
  base: './',
  plugins: [
    preact(),
    VitePWA({
      strategies: 'injectManifest',
      srcDir: 'src',
      filename: 'service-worker.ts',
      injectRegister: false,
      manifest: false,
      injectManifest: { globPatterns: ['**/*.{html,js,css,json,svg,webmanifest}'] },
    }),
  ],
  build: { outDir: 'dist', emptyOutDir: true, sourcemap: true, target: 'es2022' },
  test: {
    environment: 'jsdom',
    include: ['tests-ts/**/*.test.ts', 'tests-ts/**/*.test.tsx'],
    setupFiles: ['tests-ts/setup.ts'],
    restoreMocks: true,
  },
});
