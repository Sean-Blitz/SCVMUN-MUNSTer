/**
 * Register the service worker that keeps the sign-in screen and the Event Program usable
 * when the network drops.
 *
 * The worker is plain JavaScript in public/sw.js so it has a stable URL in every build.
 * Vite copies it to /sw.js and the build in vite.config.js writes the current build's
 * hashed file list into it.
 *
 * Production only: the Vite dev server serves modules from /src with changing URLs, and a
 * worker caching those would hide edits and break hot reload.
 */
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  navigator.serviceWorker.register('/sw.js').catch((error) => {
    // Offline support is an enhancement. If the browser refuses the worker (for example a
    // plain-HTTP deployment), the app must still sign in and load the program online.
    console.warn('Offline support could not be enabled.', error)
  })
}
