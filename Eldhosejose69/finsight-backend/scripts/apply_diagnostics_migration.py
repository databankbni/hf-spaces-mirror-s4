import os
import sys
import psycopg2

backend_dir = r"d:\Antigravity\Stock Mobile\FinSight\backend"
sys.path.insert(0, backend_dir)
from dotenv import load_dotenv
load_dotenv(os.path.join(backend_dir, '.env'))

DB_URL = "postgresql://postgres:Ruvain3565@db.iwxrbreawsaupmgwbbik.supabase.co:5432/postgres"

def run_migration():
    print("Connecting to Supabase PostgreSQL database...")
    conn = psycopg2.connect(DB_URL)
    conn.autocommit = True
    cur = conn.cursor()

    print("Phase 1: Altering trading_orders table...")
    cur.execute("""
        ALTER TABLE public.trading_orders 
        ADD COLUMN IF NOT EXISTS exit_reason TEXT,
        ADD COLUMN IF NOT EXISTS strategy_version TEXT DEFAULT 'ORB_V1.1';
    """)
    print("  -> trading_orders table updated with exit_reason and strategy_version.")

    print("Phase 2: Creating trade_diagnostics table...")
    cur.execute("""
        CREATE TABLE IF NOT EXISTS public.trade_diagnostics (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            trade_id UUID,
            user_id UUID NOT NULL,
            symbol TEXT NOT NULL,
            strategy_version TEXT NOT NULL DEFAULT 'ORB_V1.1',
            
            -- Entry Metrics
            entry_score NUMERIC(5, 2),
            rvol NUMERIC(10, 2),
            atr NUMERIC(10, 2),
            distance_above_orb NUMERIC(10, 4),
            market_trend TEXT,
            sector_trend TEXT,
            
            -- Lifecycle Metrics
            time_to_025r NUMERIC(10, 2),
            time_to_05r NUMERIC(10, 2),
            time_to_1r NUMERIC(10, 2),
            time_to_2r NUMERIC(10, 2),
            mfe NUMERIC(10, 4),
            mae NUMERIC(10, 4),
            mfe_r NUMERIC(10, 2),
            mae_r NUMERIC(10, 2),
            highest_price_seen NUMERIC(10, 2),
            lowest_price_seen NUMERIC(10, 2),
            highest_price_time TIMESTAMP WITH TIME ZONE,
            lowest_price_time TIMESTAMP WITH TIME ZONE,
            
            -- Exit & Economics
            exit_price NUMERIC(10, 2),
            exit_r NUMERIC(10, 2),
            exit_efficiency NUMERIC(5, 4),
            gross_pnl NUMERIC(10, 2),
            charges NUMERIC(10, 2),
            net_pnl NUMERIC(10, 2),
            profit_charge_ratio NUMERIC(10, 2),
            holding_minutes NUMERIC(10, 2),
            exit_reason TEXT,
            opportunity_cost_r NUMERIC(10, 2),
            
            created_at TIMESTAMP WITH TIME ZONE DEFAULT timezone('utc'::text, now())
        );
    """)
    print("  -> trade_diagnostics table created successfully.")

    cur.close()
    conn.close()
    print("Migration completed successfully!")

if __name__ == '__main__':
    run_migration()
