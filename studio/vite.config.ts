import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';
import { viteSingleFile } from 'vite-plugin-singlefile';

// `--mode demo` makes one file that runs anywhere, with sample flows and no account.
export default defineConfig(({ mode }) => ({
  base: mode === 'demo' ? './' : '/',
  plugins: [react(), ...(mode === 'demo' ? [viteSingleFile()] : [])],
  build: { outDir: mode === 'demo' ? 'dist-demo' : mode === 'desktop' ? 'desktop/ui' : 'dist', emptyOutDir: true, chunkSizeWarningLimit: 900 },
  test: { environment: 'jsdom', env: { VITE_POSTHOG_TOKEN: '' }, // a build machine knows the token, and a test must never count as a person
    include: ['src/**/*.test.ts', 'src/**/*.test.tsx'] },
}));
