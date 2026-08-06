-- Virtual Wallets Table
CREATE TABLE IF NOT EXISTS public.virtual_wallets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL, -- Link to auth.users if you have auth, otherwise just a string/uuid
    balance NUMERIC(10, 2) NOT NULL DEFAULT 2000.00,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Virtual Transactions Table
CREATE TABLE IF NOT EXISTS public.virtual_transactions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    wallet_id UUID NOT NULL REFERENCES public.virtual_wallets(id) ON DELETE CASCADE,
    amount NUMERIC(10, 2) NOT NULL,
    transaction_type TEXT NOT NULL, -- 'deposit', 'withdraw', 'trade_profit', 'trade_loss'
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Portfolios Table
CREATE TABLE IF NOT EXISTS public.portfolios (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    symbol TEXT NOT NULL,
    quantity INTEGER NOT NULL,
    average_price NUMERIC(10, 2) NOT NULL,
    current_price NUMERIC(10, 2),
    status TEXT NOT NULL DEFAULT 'open', -- 'open', 'closed'
    mode TEXT NOT NULL DEFAULT 'paper', -- 'paper', 'live'
    stop_loss NUMERIC(10, 2),
    target NUMERIC(10, 2),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Trading Orders Table
CREATE TABLE IF NOT EXISTS public.trading_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    symbol TEXT NOT NULL,
    order_type TEXT NOT NULL, -- 'buy', 'sell'
    status TEXT NOT NULL DEFAULT 'pending', -- 'pending', 'executed', 'rejected'
    price NUMERIC(10, 2) NOT NULL,
    quantity INTEGER NOT NULL,
    mode TEXT NOT NULL DEFAULT 'paper', -- 'paper', 'live'
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Trading Settings Table
CREATE TABLE IF NOT EXISTS public.trading_settings (
    user_id UUID PRIMARY KEY,
    mode TEXT NOT NULL DEFAULT 'paper', -- 'paper', 'live'
    max_allocation_per_trade NUMERIC(10, 2) NOT NULL DEFAULT 500.00,
    is_session_active BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);
