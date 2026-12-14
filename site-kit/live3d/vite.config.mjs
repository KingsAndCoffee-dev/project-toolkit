// Builds src/live3d.js into one classic script: dist/live3d.js (works with a plain <script src defer>).
export default {
  logLevel: 'warn',
  build: { outDir: 'dist', emptyOutDir: true, minify: true,
    lib: { entry: 'src/live3d.js', name: 'Live3DBundle', formats: ['iife'], fileName: () => 'live3d.js' } },
};
