#!/usr/bin/env node
/**
 * Lance les tests des documents imprimables (tests/printDocuments.test.tsx).
 *
 * Usage (depuis apps/frontend) :  pnpm run test:print   ou   npm run test:print
 *
 * Aucune dépendance supplémentaire : on réutilise l'esbuild installé avec Vite
 * pour compiler le fichier de test, puis on l'exécute avec Node.
 * Aucun appel réseau, aucune API, aucune base de données.
 */
import { createRequire } from 'node:module';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import fs from 'node:fs';
import os from 'node:os';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const require = createRequire(path.join(root, 'package.json'));

const loadEsbuild = () => {
  const candidates = [];
  if (process.env.ESBUILD_MODULE_PATH) candidates.push(process.env.ESBUILD_MODULE_PATH);
  try {
    // esbuild est une dépendance de Vite (installée avec le projet).
    candidates.push(createRequire(require.resolve('vite')).resolve('esbuild'));
  } catch {
    /* ignore */
  }
  candidates.push('esbuild');
  for (const c of candidates) {
    try {
      return require(c);
    } catch {
      /* essai suivant */
    }
  }
  throw new Error("esbuild introuvable : exécutez d'abord `pnpm install` dans apps/frontend.");
};

const esbuild = loadEsbuild();
const outDir = fs.mkdtempSync(path.join(os.tmpdir(), 'pesage-print-tests-'));
const outfile = path.join(outDir, 'printDocuments.test.cjs');

try {
  await esbuild.build({
    entryPoints: [path.join(root, 'tests', 'printDocuments.test.tsx')],
    bundle: true,
    platform: 'node',
    format: 'cjs',
    target: 'node18',
    jsx: 'automatic',
    outfile,
    absWorkingDir: root,
    nodePaths: [path.join(root, 'node_modules')],
    alias: { '@': path.join(root, 'src') },
    loader: { '.png': 'empty', '.svg': 'empty', '.css': 'empty' },
    define: { 'process.env.NODE_ENV': '"test"' },
    logLevel: 'error',
  });

  const mod = require(outfile);
  const results = mod.runTests();
  let failed = 0;
  for (const r of results) {
    if (r.ok) {
      console.log(`  ✓ ${r.name}`);
    } else {
      failed += 1;
      console.log(`  ✗ ${r.name}\n      → ${r.error}`);
    }
  }
  console.log(`\n${results.length - failed}/${results.length} tests réussis.`);
  process.exitCode = failed === 0 ? 0 : 1;
} finally {
  fs.rmSync(outDir, { recursive: true, force: true });
}
