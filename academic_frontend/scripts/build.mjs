/**
 * Production build entrypoint.
 *
 * Prefers the standard Vite pipeline. Some Windows machines run Smart App
 * Control / WDAC policies that block the unsigned esbuild binary; in that
 * case esbuild cannot be spawned at all. The fallback still uses Vite +
 * Rollup (both pure JS) and only replaces esbuild's TypeScript transpilation
 * with the TypeScript compiler API, so the app can always be built.
 */
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
process.chdir(root);

async function canRunEsbuild() {
  try {
    const esbuild = await import('esbuild');
    esbuild.transformSync('const answer = 42', { loader: 'js' });
    return true;
  } catch {
    return false;
  }
}

function typescriptTransform(ts) {
  return {
    name: 'local-typescript-transform',
    enforce: 'pre',
    transform(code, id) {
      if (!/\.(ts|tsx)$/.test(id) || id.includes('node_modules')) return null;

      const result = ts.transpileModule(code, {
        fileName: id,
        compilerOptions: {
          target: ts.ScriptTarget.ES2020,
          module: ts.ModuleKind.ESNext,
          jsx: ts.JsxEmit.ReactJSX,
          esModuleInterop: true,
          isolatedModules: true,
          sourceMap: false,
        },
      });

      return { code: result.outputText };
    },
  };
}

function stripNodeEnv() {
  return {
    name: 'strip-node-env',
    enforce: 'pre',
    transform(code, id) {
      if (!id.includes('node_modules') || !code.includes('process.env.NODE_ENV')) return null;
      return code.replace(/process\.env\.NODE_ENV/g, '"production"');
    },
  };
}

async function standardBuild() {
  const { build } = await import('vite');
  await build({
    root,
    configFile: path.join(root, 'vite.config.ts'),
    logLevel: 'info',
  });
}

async function fallbackBuild() {
  const [{ build }, ts] = await Promise.all([import('vite'), import('typescript')]);

  console.log('[build] esbuild is unavailable on this machine; using the JS-only fallback build.');
  console.log('[build] Output is functional but not minified.');

  await build({
    root,
    configFile: false,
    esbuild: false,
    logLevel: 'info',
    resolve: {
      alias: { '@': path.join(root, 'src') },
    },
    plugins: [typescriptTransform(ts), stripNodeEnv()],
    build: {
      outDir: 'dist',
      emptyOutDir: true,
      minify: false,
      sourcemap: false,
    },
  });
}

if (await canRunEsbuild()) {
  await standardBuild();
} else {
  await fallbackBuild();
}
