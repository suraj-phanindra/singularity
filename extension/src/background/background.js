import {
  initDB,
  storeFact,
  storeConversation,
  getAllFacts,
  getRecentFacts,
  getFactCount,
  deleteFact,
  clearAllData
} from '../utils/storage.js';

import {
  getAuthData,
  setAuthData,
  clearAuthData,
  getAccessToken,
  isAuthenticated
} from '../utils/auth.js';

import { getBackendUrl } from '../utils/config.js';

console.log('[Singularity] Background service worker initialized');

// Initialize IndexedDB
initDB().then(() => {
  console.log('[Singularity] IndexedDB initialized');
}).catch(error => {
  console.error('[Singularity] Failed to initialize IndexedDB:', error);
});

// Handle messages from content scripts and popup
chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  handleMessage(message, sender).then(sendResponse).catch(error => {
    console.error('[Singularity] Error handling message:', error);
    sendResponse({ error: error.message });
  });

  // Return true to indicate async response
  return true;
});

async function handleMessage(message, sender) {
  const { action } = message;

  switch (action) {
    // Auth actions
    case 'login':
      return await handleLogin(message.email, message.password);

    case 'signup':
      return await handleSignup(message.email, message.password, message.inviteCode);

    case 'logout':
      return await handleLogout();

    case 'getAuthStatus':
      return await handleGetAuthStatus();

    case 'validateInviteCode':
      return await handleValidateInviteCode(message.code);

    // Context actions (require auth)
    case 'extractContext':
      return await handleExtractContext(message.message);

    case 'getRelevantContext':
      return await handleGetRelevantContext(message.message, message.platform);

    case 'getContextStats':
      return await handleGetContextStats();

    case 'toggleExtension':
      return await handleToggleExtension(message.enabled);

    case 'deleteFact':
      return await handleDeleteFact(message.factId);

    case 'clearAllContext':
      return await handleClearAllContext();

    default:
      return { error: 'Unknown action' };
  }
}

// ===================
// Auth Handlers
// ===================

async function handleLogin(email, password) {
  try {
    const backendUrl = await getBackendUrl();
    const response = await fetch(`${backendUrl}/auth/login`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password })
    });

    const data = await response.json();

    if (!response.ok) {
      return { success: false, error: data.detail || 'Login failed' };
    }

    if (data.success && data.access_token) {
      await setAuthData({
        accessToken: data.access_token,
        refreshToken: data.refresh_token,
        userId: data.user_id,
        email: data.email
      });

      return { success: true, email: data.email };
    }

    return { success: false, error: 'Login failed' };
  } catch (error) {
    console.error('[Singularity] Login error:', error);
    return { success: false, error: 'Connection failed. Is the server running?' };
  }
}

async function handleSignup(email, password, inviteCode) {
  try {
    const backendUrl = await getBackendUrl();
    const response = await fetch(`${backendUrl}/auth/signup`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        email,
        password,
        invite_code: inviteCode
      })
    });

    const data = await response.json();

    if (!response.ok) {
      return { success: false, error: data.detail || 'Signup failed' };
    }

    if (data.success) {
      // If we got tokens back, store them (Supabase might require email verification)
      if (data.access_token) {
        await setAuthData({
          accessToken: data.access_token,
          refreshToken: data.refresh_token,
          userId: data.user_id,
          email: data.email
        });
      }

      return {
        success: true,
        message: data.message,
        requiresVerification: !data.access_token
      };
    }

    return { success: false, error: 'Signup failed' };
  } catch (error) {
    console.error('[Singularity] Signup error:', error);
    return { success: false, error: 'Connection failed. Is the server running?' };
  }
}

async function handleLogout() {
  await clearAuthData();
  console.log('[Singularity] User logged out');
  return { success: true };
}

async function handleGetAuthStatus() {
  const auth = await getAuthData();

  if (!auth) {
    return { authenticated: false };
  }

  return {
    authenticated: true,
    email: auth.email,
    userId: auth.userId
  };
}

async function handleValidateInviteCode(code) {
  try {
    const backendUrl = await getBackendUrl();
    const response = await fetch(`${backendUrl}/auth/validate-invite/${code}`);

    if (!response.ok) {
      return { valid: false };
    }

    const data = await response.json();
    return { valid: data.valid };
  } catch (error) {
    console.error('[Singularity] Invite validation error:', error);
    return { valid: false, error: 'Connection failed' };
  }
}

// ===================
// Context Handlers (with auth)
// ===================

async function makeAuthenticatedRequest(url, options = {}) {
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

// Extract context from a conversation message
async function handleExtractContext(message) {
  try {
    // Store the raw conversation message locally
    await storeConversation(message);

    // Check if authenticated
    const authenticated = await isAuthenticated();
    if (!authenticated) {
      // Fall back to simple extraction if not logged in
      console.log('[Singularity] Not authenticated, using fallback extraction');
      const simpleFacts = simpleKeywordExtraction(message);
      for (const fact of simpleFacts) {
        await storeFact(fact);
      }
      return { success: true, factsExtracted: simpleFacts.length, fallback: true, needsAuth: true };
    }

    // Send to backend for AI-powered context extraction
    const backendUrl = await getBackendUrl();
    const response = await makeAuthenticatedRequest(`${backendUrl}/api/extract`, {
      method: 'POST',
      body: JSON.stringify({ message })
    });

    if (!response.ok) {
      if (response.status === 401) {
        // Token expired or invalid
        await clearAuthData();
        return { success: false, error: 'Session expired. Please log in again.', needsAuth: true };
      }
      throw new Error('Backend extraction failed');
    }

    const result = await response.json();

    // Store extracted facts locally
    if (result.facts && result.facts.length > 0) {
      for (const fact of result.facts) {
        await storeFact({
          ...fact,
          extractedAt: new Date().toISOString(),
          sourceMessage: message.text
        });
      }
      console.log(`[Singularity] Stored ${result.facts.length} facts`);
    }

    return { success: true, factsExtracted: result.facts?.length || 0 };
  } catch (error) {
    console.error('[Singularity] Context extraction failed:', error);

    // Fallback: simple keyword extraction without backend
    const simpleFacts = simpleKeywordExtraction(message);
    for (const fact of simpleFacts) {
      await storeFact(fact);
    }

    return { success: true, factsExtracted: simpleFacts.length, fallback: true };
  }
}

// Simple fallback extraction when backend is unavailable
function simpleKeywordExtraction(message) {
  const facts = [];
  const text = message.text.toLowerCase();

  // Simple pattern matching for preferences
  const preferencePatterns = [
    /i (?:like|love|prefer|enjoy) ([^.,!?]+)/gi,
    /i am (a |an )?([^.,!?]+)/gi,
    /my (?:favorite|favourite) ([^.,!?]+) is ([^.,!?]+)/gi,
  ];

  for (const pattern of preferencePatterns) {
    const matches = [...text.matchAll(pattern)];
    for (const match of matches) {
      facts.push({
        text: match[0],
        category: 'preference',
        confidence: 0.5,
        platform: message.platform,
        timestamp: message.timestamp
      });
    }
  }

  return facts;
}

// Get relevant context for a query
async function handleGetRelevantContext(query, platform) {
  try {
    // Check if authenticated
    const authenticated = await isAuthenticated();
    if (!authenticated) {
      // Fall back to simple search if not logged in
      console.log('[Singularity] Not authenticated, using fallback search');
      return await fallbackSearch(query, platform);
    }

    // Try backend first (uses AI for semantic search)
    const backendUrl = await getBackendUrl();
    const response = await makeAuthenticatedRequest(`${backendUrl}/api/retrieve`, {
      method: 'POST',
      body: JSON.stringify({ query, platform, limit: 5 })
    });

    if (!response.ok) {
      if (response.status === 401) {
        await clearAuthData();
        return { context: [], needsAuth: true };
      }
      throw new Error('Backend retrieval failed');
    }

    const result = await response.json();
    return { context: result.context || [] };
  } catch (error) {
    console.error('[Singularity] Context retrieval failed, using fallback:', error);
    return await fallbackSearch(query, platform);
  }
}

async function fallbackSearch(query, platform) {
  const allFacts = await getAllFacts();
  const relevantFacts = allFacts
    .filter(fact => {
      // Don't return facts from the same platform
      if (fact.platform === platform) return false;

      // Simple keyword matching
      const queryWords = query.toLowerCase().split(' ');
      const factText = fact.text.toLowerCase();
      return queryWords.some(word => word.length > 3 && factText.includes(word));
    })
    .slice(0, 3)
    .map(fact => fact.text);

  return { context: relevantFacts };
}

// Get context statistics
async function handleGetContextStats() {
  try {
    const count = await getFactCount();
    const recentFacts = await getRecentFacts(50);

    // Also get auth status
    const authStatus = await handleGetAuthStatus();

    return {
      count,
      recentFacts,
      authenticated: authStatus.authenticated,
      email: authStatus.email
    };
  } catch (error) {
    console.error('[Singularity] Failed to get stats:', error);
    return { count: 0, recentFacts: [], authenticated: false };
  }
}

// Toggle extension enabled/disabled
async function handleToggleExtension(enabled) {
  await chrome.storage.local.set({ enabled });
  console.log(`[Singularity] Extension ${enabled ? 'enabled' : 'disabled'}`);

  // Notify all content scripts
  const tabs = await chrome.tabs.query({});
  for (const tab of tabs) {
    try {
      await chrome.tabs.sendMessage(tab.id, {
        action: 'toggleExtension',
        enabled
      });
    } catch (error) {
      // Tab might not have content script
    }
  }

  return { success: true };
}

// Delete a specific fact
async function handleDeleteFact(factId) {
  try {
    await deleteFact(factId);
    console.log(`[Singularity] Deleted fact with ID: ${factId}`);
    return { success: true };
  } catch (error) {
    console.error('[Singularity] Failed to delete fact:', error);
    return { success: false, error: error.message };
  }
}

// Clear all context
async function handleClearAllContext() {
  try {
    // Clear IndexedDB
    await clearAllData();
    console.log('[Singularity] IndexedDB context cleared');

    // Clear backend cache if authenticated
    const authenticated = await isAuthenticated();
    if (authenticated) {
      try {
        const backendUrl = await getBackendUrl();
        const response = await makeAuthenticatedRequest(`${backendUrl}/api/clear`, {
          method: 'POST'
        });

        if (response.ok) {
          console.log('[Singularity] Backend cache cleared');
        } else {
          console.warn('[Singularity] Failed to clear backend cache');
        }
      } catch (backendError) {
        console.warn('[Singularity] Backend not available for cache clearing:', backendError);
      }
    }

    return { success: true };
  } catch (error) {
    console.error('[Singularity] Failed to clear context:', error);
    return { success: false, error: error.message };
  }
}

// Check backend health periodically
setInterval(async () => {
  try {
    const backendUrl = await getBackendUrl();
    const response = await fetch(`${backendUrl}/health`, {
      method: 'GET'
    });
    if (response.ok) {
      console.log('[Singularity] Backend is healthy');
    }
  } catch (error) {
    console.log('[Singularity] Backend is not reachable');
  }
}, 60000); // Every minute
