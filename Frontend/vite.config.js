import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import { createHash } from 'node:crypto'
import { readFile, rm, writeFile } from 'node:fs/promises'
import path from 'path'

// The views the service worker keeps usable offline. Their chunks, styles and imported
// assets are precached; the role dashboards are not part of the offline shell.
const OFFLINE_VIEWS = [
  // Sign-in now renders inside this parent-route frame, so the offline chunk graph has to
  // contain it as well as the view itself.
  'src/layouts/PublicAuthLayout.vue',
  'src/views/auth/LoginRegisterView.vue',
  'src/views/program/EventProgramView.vue'
]

/**
 * Write the current build's file list into public/sw.js after Vite has produced dist/.
 *
 * Vite hashes filenames, so the worker cannot name its precache entries in the repository.
 * The build manifest already maps the two public views to their chunks (and those chunks
 * to their imports, CSS and images), so walking it keeps the precache to those screens
 * instead of shipping every dashboard to the worker.
 */
const precacheOfflineShell = () => {
  let outDir = ''

  return {
    name: 'scvmun-precache-offline-shell',
    apply: 'build',
    enforce: 'post',
    configResolved(config) {
      outDir = path.resolve(config.root, config.build.outDir)
    },
    async closeBundle() {
      const manifestPath = path.join(outDir, '.vite/manifest.json')
      const manifest = JSON.parse(await readFile(manifestPath, 'utf8'))

      const files = new Set(['/index.html'])
      const collect = (key, includeDynamic = false) => {
        const chunk = manifest[key]
        if (!chunk) return

        if (chunk.file) files.add(`/${chunk.file}`)
        for (const file of [...(chunk.css || []), ...(chunk.assets || [])]) {
          files.add(`/${file}`)
        }
        for (const imported of chunk.imports || []) collect(imported)
        if (includeDynamic) {
          for (const imported of chunk.dynamicImports || []) collect(imported, true)
        }
      }

      collect('index.html')
      for (const view of OFFLINE_VIEWS) collect(view, true)

      const precacheUrls = [...files].sort()
      const indexHtml = await readFile(path.join(outDir, 'index.html'), 'utf8')
      // Hashing the HTML as well means an index-only change (new hashed asset URLs, a
      // changed document) still gets a new cache and drops the previous build's files.
      const version = createHash('sha256')
        .update(precacheUrls.join('\n'))
        .update(indexHtml)
        .digest('hex')
        .slice(0, 12)

      const workerPath = path.join(outDir, 'sw.js')
      const source = await readFile(workerPath, 'utf8')
      if (
        !source.includes("'__SCVMUN_BUILD_VERSION__'") ||
        !source.includes('const PRECACHE_URLS = []')
      ) {
        throw new Error('sw.js no longer has the placeholders the precache plugin replaces.')
      }

      await writeFile(
        workerPath,
        source
          .replace("'__SCVMUN_BUILD_VERSION__'", JSON.stringify(version))
          .replace(
            'const PRECACHE_URLS = []',
            `const PRECACHE_URLS = ${JSON.stringify(precacheUrls)}`
          )
      )

      // The manifest is only a build artifact, not something the running app needs.
      await rm(manifestPath)
    }
  }
}

export default defineConfig({
  plugins: [vue(), precacheOfflineShell()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src')
    }
  },
  build: {
    // Read by precacheOfflineShell above; the plugin removes it from the output again.
    manifest: true
  }
})
