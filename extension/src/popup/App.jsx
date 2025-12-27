import React, { useState, useEffect } from 'react';

function App() {
  // Auth state
  const [authState, setAuthState] = useState('loading'); // 'loading', 'login', 'signup', 'authenticated'
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [inviteCode, setInviteCode] = useState('');
  const [authError, setAuthError] = useState('');
  const [authLoading, setAuthLoading] = useState(false);
  const [userEmail, setUserEmail] = useState('');

  // Main state
  const [isEnabled, setIsEnabled] = useState(true);
  const [backendStatus, setBackendStatus] = useState('checking');
  const [contextCount, setContextCount] = useState(0);
  const [recentFacts, setRecentFacts] = useState([]);

  useEffect(() => {
    // Check auth status first
    checkAuthStatus();
  }, []);

  const checkAuthStatus = async () => {
    try {
      const response = await chrome.runtime.sendMessage({ action: 'getAuthStatus' });
      if (response.authenticated) {
        setAuthState('authenticated');
        setUserEmail(response.email);
        // Load main app data
        checkBackendStatus();
        loadContextData();
        loadEnabledState();
      } else {
        setAuthState('login');
      }
    } catch (error) {
      console.error('Failed to check auth status:', error);
      setAuthState('login');
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setAuthError('');
    setAuthLoading(true);

    try {
      const response = await chrome.runtime.sendMessage({
        action: 'login',
        email,
        password
      });

      if (response.success) {
        setUserEmail(response.email);
        setAuthState('authenticated');
        checkBackendStatus();
        loadContextData();
        loadEnabledState();
      } else {
        setAuthError(response.error || 'Login failed');
      }
    } catch (error) {
      setAuthError('Connection failed');
    } finally {
      setAuthLoading(false);
    }
  };

  const handleSignup = async (e) => {
    e.preventDefault();
    setAuthError('');
    setAuthLoading(true);

    try {
      const response = await chrome.runtime.sendMessage({
        action: 'signup',
        email,
        password,
        inviteCode
      });

      if (response.success) {
        if (response.requiresVerification) {
          setAuthError('Check your email to verify your account, then log in.');
          setAuthState('login');
        } else {
          setUserEmail(email);
          setAuthState('authenticated');
          checkBackendStatus();
          loadContextData();
          loadEnabledState();
        }
      } else {
        setAuthError(response.error || 'Signup failed');
      }
    } catch (error) {
      setAuthError('Connection failed');
    } finally {
      setAuthLoading(false);
    }
  };

  const handleLogout = async () => {
    await chrome.runtime.sendMessage({ action: 'logout' });
    setAuthState('login');
    setUserEmail('');
    setEmail('');
    setPassword('');
    setInviteCode('');
  };

  const loadEnabledState = async () => {
    try {
      const result = await chrome.storage.local.get(['enabled']);
      setIsEnabled(result.enabled !== false);
    } catch (error) {
      console.error('Failed to load enabled state:', error);
    }
  };

  const checkBackendStatus = async () => {
    try {
      const response = await chrome.runtime.sendMessage({ action: 'getContextStats' });
      if (response) {
        setBackendStatus('connected');
      }
    } catch (error) {
      setBackendStatus('disconnected');
    }
  };

  const loadContextData = async () => {
    try {
      const response = await chrome.runtime.sendMessage({
        action: 'getContextStats'
      });

      if (response) {
        setContextCount(response.count || 0);
        setRecentFacts(response.recentFacts || []);
      }
    } catch (error) {
      console.error('Failed to load context data:', error);
    }
  };

  const toggleEnabled = async () => {
    const newState = !isEnabled;
    setIsEnabled(newState);
    await chrome.storage.local.set({ enabled: newState });
    await chrome.runtime.sendMessage({
      action: 'toggleExtension',
      enabled: newState
    });
  };

  const clearAllContext = async () => {
    if (confirm('Are you sure you want to clear all stored context?')) {
      await chrome.runtime.sendMessage({ action: 'clearAllContext' });
      setContextCount(0);
      setRecentFacts([]);
    }
  };

  const deleteSingleFact = async (factId) => {
    if (confirm('Delete this context item?')) {
      const response = await chrome.runtime.sendMessage({
        action: 'deleteFact',
        factId: factId
      });

      if (response.success) {
        await loadContextData();
      }
    }
  };

  const getStatusColor = () => {
    switch (backendStatus) {
      case 'connected': return '#4ade80';
      case 'disconnected': return '#f87171';
      case 'checking': return '#fbbf24';
      default: return '#9ca3af';
    }
  };

  // Loading screen
  if (authState === 'loading') {
    return (
      <div className="app auth-screen">
        <div className="auth-container">
          <h1 className="auth-title">Singularity</h1>
          <p className="auth-subtitle">Loading...</p>
        </div>
      </div>
    );
  }

  // Login screen
  if (authState === 'login') {
    return (
      <div className="app auth-screen">
        <div className="auth-container">
          <h1 className="auth-title">Singularity</h1>
          <p className="auth-subtitle">Your context across all AI platforms</p>

          <form onSubmit={handleLogin} className="auth-form">
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="auth-input"
              required
            />
            <input
              type="password"
              placeholder="Password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="auth-input"
              required
            />
            {authError && <p className="auth-error">{authError}</p>}
            <button
              type="submit"
              className="btn btn-primary auth-btn"
              disabled={authLoading}
            >
              {authLoading ? 'Logging in...' : 'Log In'}
            </button>
          </form>

          <div className="auth-switch">
            <span>Have an invite code? </span>
            <button
              onClick={() => { setAuthState('signup'); setAuthError(''); }}
              className="auth-link"
            >
              Sign Up
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Signup screen
  if (authState === 'signup') {
    return (
      <div className="app auth-screen">
        <div className="auth-container">
          <h1 className="auth-title">Join Singularity</h1>
          <p className="auth-subtitle">Invite-only access</p>

          <form onSubmit={handleSignup} className="auth-form">
            <input
              type="text"
              placeholder="Invite Code"
              value={inviteCode}
              onChange={(e) => setInviteCode(e.target.value.toUpperCase())}
              className="auth-input invite-code-input"
              required
            />
            <input
              type="email"
              placeholder="Email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="auth-input"
              required
            />
            <input
              type="password"
              placeholder="Password (min 6 characters)"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="auth-input"
              minLength={6}
              required
            />
            {authError && <p className="auth-error">{authError}</p>}
            <button
              type="submit"
              className="btn btn-primary auth-btn"
              disabled={authLoading}
            >
              {authLoading ? 'Creating account...' : 'Sign Up'}
            </button>
          </form>

          <div className="auth-switch">
            <span>Already have an account? </span>
            <button
              onClick={() => { setAuthState('login'); setAuthError(''); }}
              className="auth-link"
            >
              Log In
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Main authenticated app
  return (
    <div className="app">
      <header className="header">
        <div className="header-top">
          <h1>Singularity</h1>
          <button onClick={handleLogout} className="logout-btn">Log out</button>
        </div>
        <div className="user-info">
          <span className="user-email">{userEmail}</span>
        </div>
        <div className="status-indicator">
          <div
            className="status-dot"
            style={{ backgroundColor: getStatusColor() }}
          />
          <span className="status-text">
            {backendStatus === 'connected' ? 'Connected' :
             backendStatus === 'disconnected' ? 'Backend Offline' :
             'Checking...'}
          </span>
        </div>
      </header>

      <div className="controls">
        <label className="toggle-switch">
          <input
            type="checkbox"
            checked={isEnabled}
            onChange={toggleEnabled}
          />
          <span className="slider"></span>
          <span className="label">{isEnabled ? 'Enabled' : 'Disabled'}</span>
        </label>
      </div>

      <div className="stats">
        <div className="stat-card">
          <div className="stat-value">{contextCount}</div>
          <div className="stat-label">Facts Stored</div>
        </div>
      </div>

      <div className="recent-facts">
        <h3>Manage Context & Memories</h3>
        {recentFacts.length === 0 ? (
          <p className="empty-state">No context captured yet</p>
        ) : (
          <div className="fact-list-container">
            <ul className="fact-list">
              {recentFacts.map((fact, index) => (
                <li key={fact.id || index} className="fact-item">
                  <div className="fact-content">
                    <div className="fact-text">{fact.text}</div>
                    <div className="fact-meta">
                      <span className="fact-platform">{fact.platform}</span>
                      <span className="fact-time">{formatTime(fact.timestamp)}</span>
                    </div>
                  </div>
                  <button
                    className="delete-btn"
                    onClick={() => deleteSingleFact(fact.id)}
                    title="Delete this fact"
                  >
                    ×
                  </button>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      <div className="actions">
        <button
          className="btn btn-secondary"
          onClick={() => { checkBackendStatus(); loadContextData(); }}
        >
          Refresh
        </button>
        <button
          className="btn btn-danger"
          onClick={clearAllContext}
          disabled={contextCount === 0}
        >
          Clear All Data
        </button>
      </div>
    </div>
  );
}

function formatTime(timestamp) {
  if (!timestamp) return '';
  const date = new Date(timestamp);
  const now = new Date();
  const diff = now - date;

  const minutes = Math.floor(diff / 60000);
  const hours = Math.floor(diff / 3600000);
  const days = Math.floor(diff / 86400000);

  if (minutes < 1) return 'just now';
  if (minutes < 60) return `${minutes}m ago`;
  if (hours < 24) return `${hours}h ago`;
  return `${days}d ago`;
}

export default App;
