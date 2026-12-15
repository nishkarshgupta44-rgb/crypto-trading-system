"""Technical indicators implementation using pandas/numpy."""
import pandas as pd
import numpy as np
from typing import Tuple, Optional
from config import STRATEGY_PARAMS


def sma(series: pd.Series, period: int) -> pd.Series:
    """Simple Moving Average."""
    return series.rolling(window=period, min_periods=1).mean()


def ema(series: pd.Series, period: int) -> pd.Series:
    """Exponential Moving Average."""
    return series.ewm(span=period, adjust=False, min_periods=1).mean()


def rsi(series: pd.Series, period: int = 14) -> pd.Series:
    """Relative Strength Index."""
    delta = series.diff()
    gain = (delta.where(delta > 0, 0)).rolling(window=period, min_periods=1).mean()
    loss = (-delta.where(delta < 0, 0)).rolling(window=period, min_periods=1).mean()
    rs = gain / loss.replace(0, np.nan)
    rsi_val = 100 - (100 / (1 + rs))
    return rsi_val.fillna(50)


def macd(series: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """MACD: returns (macd_line, signal_line, histogram)."""
    ema_fast = ema(series, fast)
    ema_slow = ema(series, slow)
    macd_line = ema_fast - ema_slow
    signal_line = ema(macd_line, signal)
    histogram = macd_line - signal_line
    return macd_line, signal_line, histogram


def bollinger_bands(series: pd.Series, period: int = 20, std: float = 2) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Bollinger Bands: returns (upper, middle, lower)."""
    middle = sma(series, period)
    std_dev = series.rolling(window=period, min_periods=1).std()
    upper = middle + (std_dev * std)
    lower = middle - (std_dev * std)
    return upper, middle, lower


def atr(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> pd.Series:
    """Average True Range."""
    tr1 = high - low
    tr2 = abs(high - close.shift(1))
    tr3 = abs(low - close.shift(1))
    tr = pd.concat([tr1, tr2, tr3], axis=1).max(axis=1)
    return tr.rolling(window=period, min_periods=1).mean()


def donchian_channel(high: pd.Series, low: pd.Series, period: int = 20) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Donchian Channel: returns (upper, middle, lower)."""
    upper = high.rolling(window=period, min_periods=1).max()
    lower = low.rolling(window=period, min_periods=1).min()
    middle = (upper + lower) / 2
    return upper, middle, lower


def vwap(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, period: int = 20) -> pd.Series:
    """Volume Weighted Average Price."""
    typical_price = (high + low + close) / 3
    vwap_num = (typical_price * volume).rolling(window=period, min_periods=1).sum()
    vwap_den = volume.rolling(window=period, min_periods=1).sum()
    return vwap_num / vwap_den.replace(0, np.nan)


def roc(series: pd.Series, period: int = 12) -> pd.Series:
    """Rate of Change."""
    return ((series - series.shift(period)) / series.shift(period).replace(0, np.nan)) * 100


def stoch_rsi(series: pd.Series, period: int = 14, smooth_k: int = 3, smooth_d: int = 3) -> Tuple[pd.Series, pd.Series]:
    """Stochastic RSI."""
    rsi_val = rsi(series, period)
    stoch = (rsi_val - rsi_val.rolling(period, min_periods=1).min()) / \
            (rsi_val.rolling(period, min_periods=1).max() - rsi_val.rolling(period, min_periods=1).min().replace(0, np.nan))
    stoch = stoch * 100
    k = stoch.rolling(smooth_k, min_periods=1).mean()
    d = k.rolling(smooth_d, min_periods=1).mean()
    return k, d


def supertrend(high: pd.Series, low: pd.Series, close: pd.Series, 
               period: int = 10, multiplier: float = 3) -> Tuple[pd.Series, pd.Series]:
    """Supertrend indicator: returns (supertrend_line, direction). 1=up, -1=down."""
    atr_val = atr(high, low, close, period)
    hl2 = (high + low) / 2
    
    upper_band = hl2 + (multiplier * atr_val)
    lower_band = hl2 - (multiplier * atr_val)
    
    supertrend = pd.Series(index=close.index, dtype=float)
    direction = pd.Series(index=close.index, dtype=int)
    
    for i in range(len(close)):
        if i == 0:
            supertrend.iloc[i] = lower_band.iloc[i]
            direction.iloc[i] = 1
        else:
            prev_st = supertrend.iloc[i-1]
            prev_dir = direction.iloc[i-1]
            
            if prev_dir == 1:
                if close.iloc[i] <= prev_st:
                    supertrend.iloc[i] = upper_band.iloc[i]
                    direction.iloc[i] = -1
                else:
                    supertrend.iloc[i] = max(prev_st, lower_band.iloc[i])
                    direction.iloc[i] = 1
            else:
                if close.iloc[i] >= prev_st:
                    supertrend.iloc[i] = lower_band.iloc[i]
                    direction.iloc[i] = 1
                else:
                    supertrend.iloc[i] = min(prev_st, upper_band.iloc[i])
                    direction.iloc[i] = -1
    
    return supertrend, direction


def ichimoku(high: pd.Series, low: pd.Series, close: pd.Series,
             tenkan: int = 9, kijun: int = 26, senkou_b: int = 52) -> dict:
    """Ichimoku Cloud components."""
    tenkan_sen = (high.rolling(tenkan, min_periods=1).max() + low.rolling(tenkan, min_periods=1).min()) / 2
    kijun_sen = (high.rolling(kijun, min_periods=1).max() + low.rolling(kijun, min_periods=1).min()) / 2
    senkou_span_a = ((tenkan_sen + kijun_sen) / 2).shift(kijun)
    senkou_span_b = ((high.rolling(senkou_b, min_periods=1).max() + low.rolling(senkou_b, min_periods=1).min()) / 2).shift(kijun)
    chikou_span = close.shift(-kijun)
    
    return {
        'tenkan_sen': tenkan_sen,
        'kijun_sen': kijun_sen,
        'senkou_span_a': senkou_span_a,
        'senkou_span_b': senkou_span_b,
        'chikou_span': chikou_span,
    }


def adx(high: pd.Series, low: pd.Series, close: pd.Series, period: int = 14) -> Tuple[pd.Series, pd.Series, pd.Series]:
    """Average Directional Index: returns (adx, plus_di, minus_di)."""
    plus_dm = high.diff()
    minus_dm = low.diff().abs()
    
    plus_dm[plus_dm < 0] = 0
    minus_dm[minus_dm < 0] = 0
    
    # When +DM > -DM, -DM = 0, and vice versa
    condition = plus_dm > minus_dm
    minus_dm[condition] = 0
    plus_dm[~condition] = 0
    
    tr = pd.concat([
        high - low,
        abs(high - close.shift(1)),
        abs(low - close.shift(1))
    ], axis=1).max(axis=1)
    
    atr_val = tr.rolling(period, min_periods=1).mean()
    plus_di = 100 * (plus_dm.rolling(period, min_periods=1).mean() / atr_val.replace(0, np.nan))
    minus_di = 100 * (minus_dm.rolling(period, min_periods=1).mean() / atr_val.replace(0, np.nan))
    
    dx = 100 * abs(plus_di - minus_di) / (plus_di + minus_di).replace(0, np.nan)
    adx_val = dx.rolling(period, min_periods=1).mean()
    
    return adx_val, plus_di, minus_di


def obv(close: pd.Series, volume: pd.Series) -> pd.Series:
    """On Balance Volume."""
    obv_val = pd.Series(index=close.index, dtype=float)
    obv_val.iloc[0] = volume.iloc[0]
    
    for i in range(1, len(close)):
        if close.iloc[i] > close.iloc[i-1]:
            obv_val.iloc[i] = obv_val.iloc[i-1] + volume.iloc[i]
        elif close.iloc[i] < close.iloc[i-1]:
            obv_val.iloc[i] = obv_val.iloc[i-1] - volume.iloc[i]
        else:
            obv_val.iloc[i] = obv_val.iloc[i-1]
    
    return obv_val


def cmf(high: pd.Series, low: pd.Series, close: pd.Series, volume: pd.Series, period: int = 20) -> pd.Series:
    """Chaikin Money Flow."""
    mfm = ((close - low) - (high - close)) / (high - low).replace(0, np.nan)
    mfv = mfm * volume
    cmf_val = mfv.rolling(period, min_periods=1).sum() / volume.rolling(period, min_periods=1).sum().replace(0, np.nan)
    return cmf_val


def ema_ribbon(close: pd.Series, periods: list = None) -> pd.DataFrame:
    """Multiple EMAs as ribbon."""
    if periods is None:
        periods = STRATEGY_PARAMS['ema_ribbon']['periods']
    return pd.DataFrame({f'ema_{p}': ema(close, p) for p in periods})


def true_range(high: pd.Series, low: pd.Series, close: pd.Series) -> pd.Series:
    """True Range."""
    return pd.concat([
        high - low,
        abs(high - close.shift(1)),
        abs(low - close.shift(1))
    ], axis=1).max(axis=1)


def pivot_points(high: pd.Series, low: pd.Series, close: pd.Series) -> dict:
    """Standard Pivot Points."""
    pp = (high + low + close) / 3
    r1 = 2 * pp - low
    s1 = 2 * pp - high
    r2 = pp + (high - low)
    s2 = pp - (high - low)
    r3 = high + 2 * (pp - low)
    s3 = low - 2 * (high - pp)
    return {'pp': pp, 'r1': r1, 'r2': r2, 'r3': r3, 's1': s1, 's2': s2, 's3': s3}