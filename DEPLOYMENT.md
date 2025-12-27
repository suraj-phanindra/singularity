# Singularity Deployment Guide

This guide walks you through deploying Singularity for Chrome Web Store release.

## Overview

**Stack (All Free Tier):**
- **Supabase**: Authentication + PostgreSQL database
- **Railway**: Backend hosting (Python FastAPI)
- **Chrome Web Store**: Extension distribution

## Step 1: Set Up Supabase (5 minutes)

1. Go to [supabase.com](https://supabase.com) and create a free account
2. Create a new project (remember your database password!)
3. Wait for the project to provision (~2 minutes)

### Get Your Credentials

Go to **Settings > API** and copy:
- **Project URL** → `SUPABASE_URL`
- **anon public** key → `SUPABASE_ANON_KEY`
- **service_role** key → `SUPABASE_SERVICE_KEY` (keep secret!)
- **JWT Secret** → `SUPABASE_JWT_SECRET`

### Create Database Tables

1. Go to **SQL Editor** in your Supabase dashboard
2. Copy the contents of `backend/supabase_setup.sql`
3. Run the SQL to create tables and policies

### Create Your First Invite Codes

In the SQL Editor, run:
```sql
INSERT INTO invite_codes (code, note) VALUES ('FRIEND001', 'First friend');
INSERT INTO invite_codes (code, note) VALUES ('FRIEND002', 'Second friend');
-- Add more as needed
```

## Step 2: Deploy Backend to Railway (5 minutes)

1. Go to [railway.app](https://railway.app) and sign up (GitHub login works)
2. Click **New Project** > **Deploy from GitHub repo**
3. Select your Singularity repo
4. Railway will auto-detect it's a Python project

### Configure Environment Variables

In Railway, go to your project's **Variables** tab and add:

```
ANTHROPIC_API_KEY=sk-ant-api03-...
VOYAGE_API_KEY=pa-...
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=eyJhbGc...
SUPABASE_SERVICE_KEY=eyJhbGc...
SUPABASE_JWT_SECRET=your-jwt-secret
ADMIN_SECRET=your-secret-for-admin-api
PORT=8000
```

### Set Root Directory

Railway may need to know the backend is in a subdirectory:
- Go to **Settings** > **Root Directory** > Set to `backend`

### Get Your Backend URL

After deployment, Railway gives you a URL like:
```
https://singularity-backend.up.railway.app
```

Copy this URL!

## Step 3: Update Extension for Production

### Update Backend URL

Edit `extension/src/utils/config.js` and update:

```javascript
const PRODUCTION_BACKEND_URL = 'https://YOUR-RAILWAY-URL.up.railway.app';
```

### Update Manifest (if needed)

Edit `extension/manifest.json` and ensure your Railway URL is in `host_permissions`:

```json
"host_permissions": [
  ...
  "https://YOUR-RAILWAY-URL.up.railway.app/*",
  ...
]
```

### Build the Extension

```bash
cd extension
npm install
npm run build
```

The built extension is in `extension/dist/`.

## Step 4: Publish to Chrome Web Store

### Prepare Assets

You'll need:
- **Icon**: 128x128 PNG (for store listing)
- **Screenshots**: At least 1280x800 or 640x400
- **Description**: Short and detailed descriptions
- **Privacy Policy**: Required for extensions that handle user data

### Create Developer Account

1. Go to [Chrome Web Store Developer Dashboard](https://chrome.google.com/webstore/devconsole)
2. Pay the one-time $5 registration fee
3. Verify your identity

### Upload Extension

1. Click **New Item**
2. Upload a ZIP of your `extension/dist/` folder:
   ```bash
   cd extension/dist
   zip -r ../singularity-extension.zip .
   ```
3. Fill in the listing details:
   - **Name**: Singularity
   - **Summary**: Your context across all AI platforms
   - **Description**: See below
   - **Category**: Productivity
   - **Language**: English

### Suggested Description

```
Singularity remembers your conversations across AI platforms so you never have to repeat yourself.

FEATURES:
• Automatic context extraction from Claude, ChatGPT, and Gemini
• Smart context injection when you switch between platforms
• Privacy-first: Your data stays with you
• Invite-only access during beta

HOW IT WORKS:
1. Sign up with your invite code
2. Chat with any supported AI
3. Singularity learns your preferences and context
4. When you switch to another AI, relevant context is automatically included

SUPPORTED PLATFORMS:
• Claude (claude.ai)
• ChatGPT (chat.openai.com, chatgpt.com)
• Google Gemini (gemini.google.com)

PRIVACY:
Your conversation data is processed securely and only used to enhance your AI interactions. We never sell or share your data.
```

### Submit for Review

Chrome review typically takes 1-3 business days.

## Step 5: Managing Users

### Create New Invite Codes

Option 1: Via Supabase SQL Editor:
```sql
INSERT INTO invite_codes (code, note) VALUES ('NEWCODE', 'For my friend John');
```

Option 2: Via API (requires ADMIN_SECRET):
```bash
curl -X POST "https://YOUR-RAILWAY-URL/auth/admin/create-invite?admin_secret=YOUR_ADMIN_SECRET" \
  -H "Content-Type: application/json" \
  -d '{"note": "For my friend John"}'
```

### View Users and Stats

In Supabase SQL Editor:
```sql
-- View all users
SELECT email, created_at FROM users ORDER BY created_at DESC;

-- View invite code usage
SELECT code, used, used_by, note FROM invite_codes ORDER BY created_at DESC;

-- Count active users
SELECT COUNT(*) FROM users WHERE is_active = true;
```

## Troubleshooting

### Backend Not Connecting

1. Check Railway logs for errors
2. Verify all environment variables are set
3. Test the health endpoint: `curl https://YOUR-URL/health`

### Authentication Errors

1. Check Supabase is set up correctly
2. Verify JWT secret matches between Supabase and Railway
3. Check if email verification is required in Supabase settings

### Extension Not Working

1. Open Chrome DevTools > Console and check for errors
2. Check the background script logs (chrome://extensions > Singularity > Service Worker)
3. Verify the backend URL is correct in config.js

## Cost Estimates

**Monthly costs for ~50 users:**
- Supabase: $0 (free tier: 500MB DB, 50k MAU)
- Railway: $0-5 (free tier: 500 hours/month, then $5/month)
- Anthropic API: ~$5-20 (depends on usage, ~100 requests/user/month)
- Voyage AI: ~$1-5 (embedding costs)
- Chrome Web Store: $5 one-time fee

**Total: ~$10-30/month** after initial setup

## Security Notes

1. Never commit `.env` files or API keys
2. Keep your `SUPABASE_SERVICE_KEY` secret
3. Rotate your `ADMIN_SECRET` periodically
4. Monitor Railway logs for unusual activity
5. Set up rate limiting alerts in Supabase if needed
