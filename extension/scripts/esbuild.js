#!/usr/bin/env node

import * as esbuild from 'esbuild';

const outDir = process.argv[2];
if (!outDir) {
  console.error("ERROR: Output directory not specified. Usage: node esbuild.js <outdir>");
  process.exit(1);
}

console.log(`[ESBUILD] Starting compilation. Output directory: ${outDir}`);

esbuild.build({
  entryPoints: ['src/extension.ts', 'src/prefs.ts'],
  bundle: true,
  format: 'esm',
  platform: 'neutral',
  outdir: outDir,
  tsconfig: 'tsconfig.json',
  logLevel: 'info',

  // --- THE FINAL FIX ---
  // Mark all 'resource:///' and 'gi:///' imports as external.
  // This tells esbuild not to bundle them, leaving the import
  // statements for the GJS runtime to handle.
  external: ['resource:///*', 'gi:///*'],
  // --- END FIX ---

}).catch((err) => {
    console.error("[ESBUILD] Compilation failed:", err);
    process.exit(1);
});
