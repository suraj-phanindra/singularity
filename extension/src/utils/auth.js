/**
 * Authentication utilities for Singularity extension.
 * Handles token storage, refresh, and API communication.
 */

const AUTH_STORAGE_KEY = 'singularity_auth';

/**
 * Get stored authentication data.
 */
export async function getAuthData() {
  const result = await chrome.storage.local.get([AUTH_STORAGE_KEY]);
  return result[AUTH_STORAGE_KEY] || null;
}

/**
 * Store authentication data.
 */
export async function setAuthData(authData) {
  await chrome.storage.local.set({ [AUTH_STORAGE_KEY]: authData });
}

/**
 * Clear authentication data (logout).
 */
export async function clearAuthData() {
  await chrome.storage.local.remove([AUTH_STORAGE_KEY]);
}

/**
 * Check if user is authenticated.
 */
export async function isAuthenticated() {
  const auth = await getAuthData();
  return auth !== null && auth.accessToken !== null;
}

/**
 * Get current access token, refreshing if needed.
 */
export async function getAccessToken() {
  const auth = await getAuthData();

  if (!auth || !auth.accessToken) {
    return null;
  }

  // Check if token is expired (JWT exp claim)
  try {
    const payload = JSON.parse(atob(auth.accessToken.split('.')[1]));
    const expiry = payload.exp * 1000; // Convert to milliseconds

    // If token expires in less than 5 minutes, try to refresh
    if (Date.now() > expiry - 5 * 60 * 1000) {
      console.log('[Singularity] Token expiring soon, attempting refresh...');
      const newAuth = await refreshToken(auth.refreshToken);
      if (newAuth) {
        return newAuth.accessToken;
      }
      // If refresh fails, return expired token (API will reject it)
      return auth.accessToken;
    }
  } catch (e) {
    console.error('[Singularity] Error parsing token:', e);
  }

  return auth.accessToken;
}

/**
 * Refresh the access token using refresh token.
 */
export async function refreshToken(refreshToken) {
  const { getBackendUrl } = await import('./config.js');
  const backendUrl = await getBackendUrl();

  try {
    const response = await fetch(`${backendUrl}/auth/refresh?refresh_token=${refreshToken}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
      }
    });

    if (!response.ok) {
      console.error('[Singularity] Token refresh failed');
      // Clear auth data on refresh failure
      await clearAuthData();
      return null;
    }

    const data = await response.json();

    if (data.success && data.access_token) {
      const newAuthData = {
        accessToken: data.access_token,
        refreshToken: data.refresh_token,
        userId: data.user_id,
        email: data.email
      };
      await setAuthData(newAuthData);
      return newAuthData;
    }

    return null;
  } catch (error) {
    console.error('[Singularity] Token refresh error:', error);
    return null;
  }
}

/**
 * Make an authenticated API request.
 */
export async function authFetch(url, options = {}) {
  const token = await getAccessToken();

  if (!token) {
    throw new Error('Not authenticated');
  }

  const headers = {
    ...options.headers,
    'Authorization': `Bearer ${token}`,
    'Content-Type': 'application/json',
  };

  return fetch(url, { ...options, headers });
}
