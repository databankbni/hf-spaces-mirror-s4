import pandas as pd
from ta.trend import SMAIndicator, MACD, ADXIndicator
from ta.momentum import RSIIndicator
from ta.volatility import AverageTrueRange, BollingerBands

def calculate_technical_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Calculates key technical indicators for a given stock dataframe.
    Assumes df has 'Close', 'High', 'Low', 'Volume' columns.
    """
    if df.empty or len(df) < 200:
        return df # Need sufficient data

    # 50 DMA and 200 DMA
    df['SMA_20'] = SMAIndicator(close=df['Close'], window=20).sma_indicator()
    df['SMA_50'] = SMAIndicator(close=df['Close'], window=50).sma_indicator()
    df['SMA_200'] = SMAIndicator(close=df['Close'], window=200).sma_indicator()
    df['EMA_200'] = df['Close'].ewm(span=200, adjust=False).mean()
    
    # Golden Cross / Death Cross indicator
    df['Golden_Cross'] = (df['SMA_50'] > df['SMA_200']).astype(int)

    # RSI
    df['RSI'] = RSIIndicator(close=df['Close'], window=14).rsi()

    # MACD
    macd = MACD(close=df['Close'])
    df['MACD'] = macd.macd()
    df['MACD_Signal'] = macd.macd_signal()
    df['MACD_Hist'] = macd.macd_diff()

    # Trend Strength (ADX)
    adx_ind = ADXIndicator(high=df['High'], low=df['Low'], close=df['Close'], window=14)
    df['ADX'] = adx_ind.adx()
    df['DI_Plus'] = adx_ind.adx_pos()
    df['DI_Minus'] = adx_ind.adx_neg()

    # Volatility (ATR)
    df['ATR'] = AverageTrueRange(high=df['High'], low=df['Low'], close=df['Close'], window=14).average_true_range()
    df['ATR_SMA20'] = df['ATR'].rolling(window=20).mean()

    # Bollinger Bands & Volatility Expansion (VE) Indicators
    bb = BollingerBands(close=df['Close'], window=20, window_dev=2)
    df['BB_upper'] = bb.bollinger_hband()
    df['BB_lower'] = bb.bollinger_lband()
    # Normalized BB Width
    raw_bb_width = df['BB_upper'] - df['BB_lower']
    df['BB_width'] = raw_bb_width / df['SMA_200'].where(df['SMA_200'] > 0, df['Close'])
    # Wait, the user asked for normalized BB_width: `(BB_upper - BB_lower) / SMA20`
    # Let's compute SMA20 first, or just use BB central band (which is SMA20)
    df['BB_mid'] = bb.bollinger_mavg()
    df['BB_width'] = raw_bb_width / df['BB_mid']
    df['BB_width_SMA20'] = df['BB_width'].rolling(window=20).mean()

    # Mean Reversion Indicators (The Sniper Core)
    df['RSI_2'] = RSIIndicator(close=df['Close'], window=2).rsi()
    df['RSI_5'] = RSIIndicator(close=df['Close'], window=5).rsi()
    df['SMA_5'] = SMAIndicator(close=df['Close'], window=5).sma_indicator()
    
    # Consecutive Down Days (v7 Filter)
    # 1 if price < prev_price, else 0, then cumsum on groups of consecutive 1s
    price_diff = df['Close'].diff()
    is_down = (price_diff < 0).astype(int)
    df['Consecutive_Down'] = is_down * (is_down.groupby((is_down != is_down.shift()).cumsum()).cumcount() + 1)

    # Volume Analysis
    df['Vol_SMA_20'] = df['Volume'].rolling(window=20).mean()

    return df
