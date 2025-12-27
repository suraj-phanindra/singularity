-- Supabase Database Setup for Singularity
-- Run this in the Supabase SQL Editor (https://supabase.com/dashboard/project/YOUR_PROJECT/sql)

-- ===================
-- Invite Codes Table
-- ===================
CREATE TABLE IF NOT EXISTS invite_codes (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    code VARCHAR(20) UNIQUE NOT NULL,
    created_by VARCHAR(255) DEFAULT 'admin',
    note TEXT DEFAULT '',
    used BOOLEAN DEFAULT FALSE,
    used_by UUID REFERENCES auth.users(id),
    used_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Index for fast code lookups
CREATE INDEX IF NOT EXISTS idx_invite_codes_code ON invite_codes(code);
CREATE INDEX IF NOT EXISTS idx_invite_codes_used ON invite_codes(used);

-- ===================
-- Users Profile Table
-- ===================
CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email VARCHAR(255) NOT NULL,
    invite_code_used VARCHAR(20),
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- ===================
-- Row Level Security (RLS) Policies
-- ===================

-- Enable RLS on tables
ALTER TABLE invite_codes ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;

-- Invite codes: Only service role can read/write (backend uses service key)
CREATE POLICY "Service role full access to invite_codes"
    ON invite_codes
    FOR ALL
    USING (auth.role() = 'service_role');

-- Users: Users can read their own profile
CREATE POLICY "Users can read own profile"
    ON users
    FOR SELECT
    USING (auth.uid() = id);

-- Users: Service role can do anything
CREATE POLICY "Service role full access to users"
    ON users
    FOR ALL
    USING (auth.role() = 'service_role');

-- ===================
-- Initial Invite Codes (Optional - create some codes to start)
-- ===================
-- Uncomment and run these to create initial invite codes:
-- INSERT INTO invite_codes (code, note) VALUES ('FRIEND001', 'First friend invite');
-- INSERT INTO invite_codes (code, note) VALUES ('FRIEND002', 'Second friend invite');
-- INSERT INTO invite_codes (code, note) VALUES ('BETA2024', 'Beta tester code');

-- ===================
-- Useful Queries
-- ===================
-- View all invite codes:
-- SELECT * FROM invite_codes ORDER BY created_at DESC;

-- View unused codes:
-- SELECT code, note, created_at FROM invite_codes WHERE used = FALSE;

-- View registered users:
-- SELECT u.email, u.invite_code_used, u.created_at FROM users u ORDER BY created_at DESC;
