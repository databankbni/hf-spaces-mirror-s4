-- Options Contracts Cache Table
CREATE TABLE IF NOT EXISTS public.option_contracts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    symbol TEXT NOT NULL,
    underlying TEXT NOT NULL,
    expiry DATE NOT NULL,
    strike NUMERIC(10, 2) NOT NULL,
    instrument_type TEXT NOT NULL, -- 'CE' or 'PE'
    lot_size INTEGER NOT NULL,
    instrument_token INTEGER,
    exchange TEXT NOT NULL DEFAULT 'NFO',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Option Live Quotes Cache Table
CREATE TABLE IF NOT EXISTS public.option_quotes (
    contract_id UUID PRIMARY KEY REFERENCES public.option_contracts(id) ON DELETE CASCADE,
    ltp NUMERIC(10, 2) NOT NULL,
    bid NUMERIC(10, 2),
    ask NUMERIC(10, 2),
    open_interest INTEGER,
    implied_volatility NUMERIC(6, 4),
    delta NUMERIC(6, 4),
    theta NUMERIC(10, 4),
    vega NUMERIC(10, 4),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Options Paper/Live Positions Table
CREATE TABLE IF NOT EXISTS public.option_positions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    contract_id UUID NOT NULL REFERENCES public.option_contracts(id),
    quantity INTEGER NOT NULL,
    average_price NUMERIC(10, 2) NOT NULL,
    current_price NUMERIC(10, 2),
    status TEXT NOT NULL DEFAULT 'open', -- 'open' or 'closed'
    mode TEXT NOT NULL DEFAULT 'paper', -- 'paper' or 'live'
    stop_loss NUMERIC(10, 2),
    target NUMERIC(10, 2),
    realized_pnl NUMERIC(10, 2) DEFAULT 0.00,
    unrealized_pnl NUMERIC(10, 2) DEFAULT 0.00,
    theta_decay NUMERIC(10, 2) DEFAULT 0.00,
    iv NUMERIC(6, 4),
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Options Orders Table
CREATE TABLE IF NOT EXISTS public.option_orders (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL,
    contract_id UUID NOT NULL REFERENCES public.option_contracts(id),
    order_type TEXT NOT NULL, -- 'buy' or 'sell'
    status TEXT NOT NULL DEFAULT 'pending', -- 'pending', 'executed', 'rejected'
    price NUMERIC(10, 2) NOT NULL,
    quantity INTEGER NOT NULL,
    mode TEXT NOT NULL DEFAULT 'paper', -- 'paper' or 'live'
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Options Recommendations Audit Trail Table
CREATE TABLE IF NOT EXISTS public.option_strategy_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    date TIMESTAMP WITH TIME ZONE NOT NULL,
    underlying TEXT NOT NULL,
    strategy TEXT NOT NULL, -- 'Buy ATM Call', 'Covered Call', etc.
    confidence INTEGER NOT NULL, -- 0-100
    expected_return NUMERIC(10, 2),
    worst_case NUMERIC(10, 2),
    pop_pct INTEGER, -- 0-100
    risk_rating TEXT, -- 'low', 'medium', 'high'
    iv_regime TEXT, -- 'low', 'medium', 'high'
    market_regime TEXT, -- 'Strong Bull', 'Bull', etc.
    entry_premium NUMERIC(10, 2),
    exit_premium NUMERIC(10, 2),
    holding_days INTEGER,
    exit_reason TEXT, -- 'target', 'stop', 'expiry', etc.
    pnl NUMERIC(10, 2),
    outcome TEXT DEFAULT 'pending', -- 'win', 'loss', 'pending'
    audit_context JSONB, -- Stores explainability weights breakdown & alternatives considered
    signal_engine_version TEXT NOT NULL,
    strategy_engine_version TEXT NOT NULL,
    pricing_engine_version TEXT NOT NULL,
    backtest_engine_version TEXT NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Research Experiments Log Table
CREATE TABLE IF NOT EXISTS public.research_experiments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    objective TEXT NOT NULL,
    config_version JSONB NOT NULL, -- Full JSON configuration snapshot
    start_date DATE NOT NULL,
    end_date DATE NOT NULL,
    notes TEXT,
    outcome_metrics JSONB, -- CAGR, win rate, Sharpe, Max DD
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
);

-- Feature Store Cache Table
CREATE TABLE IF NOT EXISTS public.feature_store (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    date DATE NOT NULL,
    symbol TEXT NOT NULL,
    features JSONB NOT NULL, -- Calculated RSI, EMAs, ML scores
    created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now()),
    UNIQUE(date, symbol)
);
