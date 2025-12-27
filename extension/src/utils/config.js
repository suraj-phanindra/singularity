/**
 * Configuration utilities for Singularity extension.
 * Handles environment-specific settings.
 */

// Default backend URL - will be overridden in production
const DEFAULT_BACKEND_URL = 'http://localhost:8000';

// Production backend URL (set this when deploying)
// You'll update this after deploying to Railway/Render
const PRODUCTION_BACKEND_URL = 'https://singularity-backend.up.railway.app';

/**
 * Get the backend URL based on environment.
 * Checks for stored override first, then uses production URL.
 */
export async function getBackendUrl() {
  // Check for stored override (useful for development)
  const result = await chrome.storage.local.get(['backend_url_override']);
  if (result.backend_url_override) {
    return result.backend_url_override;
  }

  // Use production URL by default (for Chrome Web Store release)
  // Change this to DEFAULT_BACKEND_URL for local development
  return PRODUCTION_BACKEND_URL;
}

/**
 * Set a custom backend URL (for development/testing).
 */
export async function setBackendUrl(url) {
  await chrome.storage.local.set({ backend_url_override: url });
}

/**
 * Clear backend URL override (use default).
 */
export async function clearBackendUrl() {
  await chrome.storage.local.remove(['backend_url_override']);
}

/**
 * Check if we're in development mode.
 */
export function isDevelopment() {
  // Chrome extensions don't have process.env, so we check the manifest
  // In dev, you'd load unpacked. In production, it's from the store.
  return !('update_url' in chrome.runtime.getManifest());
}
