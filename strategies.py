"""Trading Strategies - 20+ strategies implemented with multi-timeframe support."""
import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
from dataclasses import dataclass
from enum import Enum
from abc import ABC, abstractmethod

from indicators import *
from config import STRATEGY_PARAMS, SIGNAL_TYPES


class SignalType(Enum):
    BUY = "BUY"
    SELL = "SELL"
    HOLD = "HOLD"
    NEUTRAL = "NEUTRAL"


@dataclass
class Signal:
    """Trading signal with metadata."""
    strategy: str
    signal: SignalType
    strength: float  # 0-1 confidence
    price: float
    timestamp: pd.Timestamp
    reason: str
    metadata: Dict = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict:
        return {
            'strategy': self.strategy,
            'signal': self.signal.value,
            'strength': round(self.strength, 3),
            'price': round(self.price, 6),
            'timestamp': self.timestamp.isoformat() if isinstance(self.timestamp, pd.Timestamp) else str(self.timestamp),
            'reason': self.reason,
            'emoji': SIGNAL_TYPES[self.signal.value]['emoji'],
            'color': SIGNAL_TYPES[self.signal.value]['color'],
            **self.metadata
        }


class BaseStrategy(ABC):
    """Base class for all strategies."""
    
    def __init__(self, name: str, params: Dict = None):
        self.name = name
        self.params = params or {}
    
    @abstractmethod
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        """Analyze dataframe and return signal."""
        pass
    
    def _get_latest_values(self, df: pd.DataFrame, *series_names) -> Dict:
        """Get latest values for multiple series."""
        return {name: df[name].iloc[-1] for name in series_names if name in df.columns}


# ============================================================
# TREND FOLLOWING STRATEGIES
# ============================================================

class MACrossoverStrategy(BaseStrategy):
    """Moving Average Crossover - Classic trend following."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        fast = self.params.get('fast', STRATEGY_PARAMS['ma_crossover']['fast'])
        slow = self.params.get('slow', STRATEGY_PARAMS['ma_crossover']['slow'])
        
        df['ma_fast'] = sma(df['close'], fast)
        df['ma_slow'] = sma(df['close'], slow)
        
        fast_now = df['ma_fast'].iloc[-1]
        slow_now = df['ma_slow'].iloc[-1]
        fast_prev = df['ma_fast'].iloc[-2]
        slow_prev = df['ma_slow'].iloc[-2]
        price = df['close'].iloc[-1]
        
        # Crossover detection
        if fast_prev <= slow_prev and fast_now > slow_now:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         f"MA({fast}) crossed above MA({slow})")
        elif fast_prev >= slow_prev and fast_now < slow_now:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         f"MA({fast}) crossed below MA({slow})")
        elif fast_now > slow_now:
            return Signal(self.name, SignalType.HOLD, 0.6, price, df.index[-1],
                         f"Bullish: MA({fast}) > MA({slow})")
        else:
            return Signal(self.name, SignalType.HOLD, 0.6, price, df.index[-1],
                         f"Bearish: MA({fast}) < MA({slow})")


class EMARibbonStrategy(BaseStrategy):
    """EMA Ribbon - Multiple EMAs for trend strength."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        periods = self.params.get('periods', STRATEGY_PARAMS['ema_ribbon']['periods'])
        ribbon = ema_ribbon(df['close'], periods)
        df = pd.concat([df, ribbon], axis=1)
        
        price = df['close'].iloc[-1]
        emas = [df[f'ema_{p}'].iloc[-1] for p in periods]
        emas_prev = [df[f'ema_{p}'].iloc[-2] for p in periods]
        
        # Check alignment (all EMAs in order)
        bullish_aligned = all(emas[i] > emas[i+1] for i in range(len(emas)-1))
        bearish_aligned = all(emas[i] < emas[i+1] for i in range(len(emas)-1))
        
        # Price relative to fastest EMA
        price_above_fast = price > emas[0]
        
        if bullish_aligned and price_above_fast:
            return Signal(self.name, SignalType.BUY, 0.85, price, df.index[-1],
                         f"EMA Ribbon fully bullish aligned, price above EMA{periods[0]}")
        elif bearish_aligned and not price_above_fast:
            return Signal(self.name, SignalType.SELL, 0.85, price, df.index[-1],
                         f"EMA Ribbon fully bearish aligned, price below EMA{periods[0]}")
        elif bullish_aligned:
            return Signal(self.name, SignalType.HOLD, 0.6, price, df.index[-1],
                         "EMA Ribbon bullish but price near fast EMA")
        elif bearish_aligned:
            return Signal(self.name, SignalType.HOLD, 0.6, price, df.index[-1],
                         "EMA Ribbon bearish but price near fast EMA")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         "EMA Ribbon mixed/no clear trend")


class MACDStrategy(BaseStrategy):
    """MACD Trend Following with histogram momentum."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        fast = self.params.get('fast', STRATEGY_PARAMS['macd']['fast'])
        slow = self.params.get('slow', STRATEGY_PARAMS['macd']['slow'])
        signal_period = self.params.get('signal', STRATEGY_PARAMS['macd']['signal'])
        
        macd_line, signal_line, hist = macd(df['close'], fast, slow, signal_period)
        df['macd'] = macd_line
        df['macd_signal'] = signal_line
        df['macd_hist'] = hist
        
        macd_now = df['macd'].iloc[-1]
        signal_now = df['macd_signal'].iloc[-1]
        hist_now = df['macd_hist'].iloc[-1]
        hist_prev = df['macd_hist'].iloc[-2]
        price = df['close'].iloc[-1]
        
        # Zero line crossover
        bullish_zero = macd_now > 0 and df['macd'].iloc[-2] <= 0
        bearish_zero = macd_now < 0 and df['macd'].iloc[-2] >= 0
        
        # Signal line crossover
        bullish_cross = macd_now > signal_now and df['macd'].iloc[-2] <= df['macd_signal'].iloc[-2]
        bearish_cross = macd_now < signal_now and df['macd'].iloc[-2] >= df['macd_signal'].iloc[-2]
        
        # Histogram momentum
        hist_increasing = hist_now > hist_prev
        
        if bullish_cross and macd_now > 0:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         "MACD bullish crossover above zero line")
        elif bearish_cross and macd_now < 0:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         "MACD bearish crossover below zero line")
        elif bullish_cross:
            return Signal(self.name, SignalType.BUY, 0.6, price, df.index[-1],
                         "MACD bullish crossover (below zero)")
        elif bearish_cross:
            return Signal(self.name, SignalType.SELL, 0.6, price, df.index[-1],
                         "MACD bearish crossover (above zero)")
        elif macd_now > signal_now and hist_increasing:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "MACD bullish, histogram expanding")
        elif macd_now < signal_now and not hist_increasing:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "MACD bearish, histogram contracting")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         "MACD mixed signals")


class DonchianChannelStrategy(BaseStrategy):
    """Donchian Channel Breakout (Turtle Trading style)."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['donchian']['period'])
        
        upper, middle, lower = donchian_channel(df['high'], df['low'], period)
        df['dc_upper'] = upper
        df['dc_lower'] = lower
        df['dc_middle'] = middle
        
        price = df['close'].iloc[-1]
        upper_now = df['dc_upper'].iloc[-1]
        lower_now = df['dc_lower'].iloc[-1]
        middle_now = df['dc_middle'].iloc[-1]
        high_prev = df['high'].iloc[-2]
        low_prev = df['low'].iloc[-2]
        upper_prev = df['dc_upper'].iloc[-2]
        lower_prev = df['dc_lower'].iloc[-2]
        
        # Breakout detection
        long_break = high_prev <= upper_prev and price > upper_now
        short_break = low_prev >= lower_prev and price < lower_now
        
        # Middle line as trend filter
        trend_up = price > middle_now
        trend_down = price < middle_now
        
        if long_break and trend_up:
            return Signal(self.name, SignalType.BUY, 0.85, price, df.index[-1],
                         f"Donchian {period}-period upper breakout with trend confirmation")
        elif short_break and trend_down:
            return Signal(self.name, SignalType.SELL, 0.85, price, df.index[-1],
                         f"Donchian {period}-period lower breakout with trend confirmation")
        elif long_break:
            return Signal(self.name, SignalType.BUY, 0.6, price, df.index[-1],
                         f"Donchian upper breakout (counter-trend)")
        elif short_break:
            return Signal(self.name, SignalType.SELL, 0.6, price, df.index[-1],
                         f"Donchian lower breakout (counter-trend)")
        elif trend_up and price > middle_now:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "Price above Donchian middle (bullish)")
        elif trend_down:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "Price below Donchian middle (bearish)")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         "Price inside Donchian channel")


class SupertrendStrategy(BaseStrategy):
    """Supertrend - ATR-based trailing stop."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['supertrend']['period'])
        multiplier = self.params.get('multiplier', STRATEGY_PARAMS['supertrend']['multiplier'])
        
        st, direction = supertrend(df['high'], df['low'], df['close'], period, multiplier)
        df['supertrend'] = st
        df['st_direction'] = direction
        
        price = df['close'].iloc[-1]
        st_now = df['supertrend'].iloc[-1]
        dir_now = df['st_direction'].iloc[-1]
        dir_prev = df['st_direction'].iloc[-2]
        
        # Direction change
        if dir_prev == -1 and dir_now == 1:
            return Signal(self.name, SignalType.BUY, 0.85, price, df.index[-1],
                         f"Supertrend flipped bullish (ATR {period}, mult {multiplier})")
        elif dir_prev == 1 and dir_now == -1:
            return Signal(self.name, SignalType.SELL, 0.85, price, df.index[-1],
                         f"Supertrend flipped bearish (ATR {period}, mult {multiplier})")
        elif dir_now == 1:
            dist = (price - st_now) / price * 100
            return Signal(self.name, SignalType.HOLD, 0.7, price, df.index[-1],
                         f"Supertrend bullish, {dist:.2f}% above stop", {'stop': st_now})
        else:
            dist = (st_now - price) / price * 100
            return Signal(self.name, SignalType.HOLD, 0.7, price, df.index[-1],
                         f"Supertrend bearish, {dist:.2f}% below stop", {'stop': st_now})


class ADXStrategy(BaseStrategy):
    """ADX - Trend Strength Filter."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['adx']['period'])
        threshold = self.params.get('threshold', STRATEGY_PARAMS['adx']['threshold'])
        
        adx_val, plus_di, minus_di = adx(df['high'], df['low'], df['close'], period)
        df['adx'] = adx_val
        df['plus_di'] = plus_di
        df['minus_di'] = minus_di
        
        adx_now = df['adx'].iloc[-1]
        plus_now = df['plus_di'].iloc[-1]
        minus_now = df['minus_di'].iloc[-1]
        price = df['close'].iloc[-1]
        
        strong_trend = adx_now > threshold
        bullish = plus_now > minus_now
        bearish = minus_now > plus_now
        
        if strong_trend and bullish:
            return Signal(self.name, SignalType.BUY, 0.75, price, df.index[-1],
                         f"Strong trend (ADX={adx_now:.1f}), +DI > -DI")
        elif strong_trend and bearish:
            return Signal(self.name, SignalType.SELL, 0.75, price, df.index[-1],
                         f"Strong trend (ADX={adx_now:.1f}), -DI > +DI")
        elif not strong_trend:
            return Signal(self.name, SignalType.NEUTRAL, 0.5, price, df.index[-1],
                         f"Weak/no trend (ADX={adx_now:.1f} < {threshold})")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         f"ADX={adx_now:.1f}, DI crossover unclear")


class IchimokuStrategy(BaseStrategy):
    """Ichimoku Cloud - Complete trend system."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        tenkan = self.params.get('tenkan', STRATEGY_PARAMS['ichimoku']['tenkan'])
        kijun = self.params.get('kijun', STRATEGY_PARAMS['ichimoku']['kijun'])
        senkou_b = self.params.get('senkou_b', STRATEGY_PARAMS['ichimoku']['senkou_b'])
        
        ich = ichimoku(df['high'], df['low'], df['close'], tenkan, kijun, senkou_b)
        for k, v in ich.items():
            df[k] = v
        
        price = df['close'].iloc[-1]
        tenkan_now = df['tenkan_sen'].iloc[-1]
        kijun_now = df['kijun_sen'].iloc[-1]
        span_a_now = df['senkou_span_a'].iloc[-1]
        span_b_now = df['senkou_span_b'].iloc[-1]
        
        # Cloud boundaries
        cloud_top = max(span_a_now, span_b_now)
        cloud_bottom = min(span_a_now, span_b_now)
        
        # Signals
        tk_cross_bull = tenkan_now > kijun_now and df['tenkan_sen'].iloc[-2] <= df['kijun_sen'].iloc[-2]
        tk_cross_bear = tenkan_now < kijun_now and df['tenkan_sen'].iloc[-2] >= df['kijun_sen'].iloc[-2]
        
        price_above_cloud = price > cloud_top
        price_below_cloud = price < cloud_bottom
        price_in_cloud = cloud_bottom <= price <= cloud_top
        
        cloud_bullish = span_a_now > span_b_now
        cloud_bearish = span_b_now > span_a_now
        
        reasons = []
        if tk_cross_bull: reasons.append("TK cross bullish")
        if tk_cross_bear: reasons.append("TK cross bearish")
        if price_above_cloud: reasons.append("Price above cloud")
        if price_below_cloud: reasons.append("Price below cloud")
        if price_in_cloud: reasons.append("Price in cloud")
        if cloud_bullish: reasons.append("Bullish cloud")
        if cloud_bearish: reasons.append("Bearish cloud")
        
        bullish_signals = sum([tk_cross_bull, price_above_cloud, cloud_bullish])
        bearish_signals = sum([tk_cross_bear, price_below_cloud, cloud_bearish])
        
        if bullish_signals >= 2:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         "; ".join(reasons))
        elif bearish_signals >= 2:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         "; ".join(reasons))
        elif bullish_signals == 1:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "; ".join(reasons))
        elif bearish_signals == 1:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "; ".join(reasons))
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         "; ".join(reasons))


# ============================================================
# MEAN REVERSION STRATEGIES
# ============================================================

class BollingerBandsStrategy(BaseStrategy):
    """Bollinger Bands Mean Reversion."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['bollinger']['period'])
        std = self.params.get('std', STRATEGY_PARAMS['bollinger']['std'])
        
        upper, middle, lower = bollinger_bands(df['close'], period, std)
        df['bb_upper'] = upper
        df['bb_middle'] = middle
        df['bb_lower'] = lower
        df['bb_width'] = (upper - lower) / middle
        df['bb_pct'] = (df['close'] - lower) / (upper - lower).replace(0, np.nan)
        
        price = df['close'].iloc[-1]
        upper_now = df['bb_upper'].iloc[-1]
        lower_now = df['bb_lower'].iloc[-1]
        middle_now = df['bb_middle'].iloc[-1]
        pct_now = df['bb_pct'].iloc[-1]
        width_now = df['bb_width'].iloc[-1]
        width_prev = df['bb_width'].iloc[-2]
        
        # Squeeze detection
        squeeze = width_now < width_prev * 0.8
        
        if price <= lower_now:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         f"Price at/below lower BB ({period},{std}) - oversold", 
                         {'bb_pct': pct_now, 'squeeze': squeeze})
        elif price >= upper_now:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         f"Price at/above upper BB ({period},{std}) - overbought",
                         {'bb_pct': pct_now, 'squeeze': squeeze})
        elif pct_now < 0.2:
            return Signal(self.name, SignalType.BUY, 0.6, price, df.index[-1],
                         f"Price near lower BB ({pct_now:.0%})",
                         {'bb_pct': pct_now})
        elif pct_now > 0.8:
            return Signal(self.name, SignalType.SELL, 0.6, price, df.index[-1],
                         f"Price near upper BB ({pct_now:.0%})",
                         {'bb_pct': pct_now})
        elif squeeze:
            return Signal(self.name, SignalType.NEUTRAL, 0.5, price, df.index[-1],
                         "Bollinger Band squeeze - breakout imminent",
                         {'squeeze': True})
        else:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Price at {pct_now:.0%} of BB range",
                         {'bb_pct': pct_now})


class RSIStrategy(BaseStrategy):
    """RSI Mean Reversion with Divergence."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['rsi']['period'])
        oversold = self.params.get('oversold', STRATEGY_PARAMS['rsi']['oversold'])
        overbought = self.params.get('overbought', STRATEGY_PARAMS['rsi']['overbought'])
        
        df['rsi'] = rsi(df['close'], period)
        
        rsi_now = df['rsi'].iloc[-1]
        rsi_prev = df['rsi'].iloc[-2]
        price = df['close'].iloc[-1]
        price_prev = df['close'].iloc[-2]
        
        # Divergence detection (simplified)
        bullish_div = price < price_prev and rsi_now > rsi_prev and rsi_now < oversold
        bearish_div = price > price_prev and rsi_now < rsi_prev and rsi_now > overbought
        
        if rsi_now <= oversold and bullish_div:
            return Signal(self.name, SignalType.BUY, 0.85, price, df.index[-1],
                         f"RSI oversold ({rsi_now:.1f}) with bullish divergence")
        elif rsi_now <= oversold:
            return Signal(self.name, SignalType.BUY, 0.75, price, df.index[-1],
                         f"RSI oversold ({rsi_now:.1f})")
        elif rsi_now >= overbought and bearish_div:
            return Signal(self.name, SignalType.SELL, 0.85, price, df.index[-1],
                         f"RSI overbought ({rsi_now:.1f}) with bearish divergence")
        elif rsi_now >= overbought:
            return Signal(self.name, SignalType.SELL, 0.75, price, df.index[-1],
                         f"RSI overbought ({rsi_now:.1f})")
        elif rsi_now < 50:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"RSI bearish ({rsi_now:.1f})")
        else:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"RSI bullish ({rsi_now:.1f})")


class StochRSIStrategy(BaseStrategy):
    """Stochastic RSI - More sensitive momentum."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['stoch_rsi']['period'])
        smooth_k = self.params.get('smooth_k', STRATEGY_PARAMS['stoch_rsi']['smooth_k'])
        smooth_d = self.params.get('smooth_d', STRATEGY_PARAMS['stoch_rsi']['smooth_d'])
        
        k, d = stoch_rsi(df['close'], period, smooth_k, smooth_d)
        df['stoch_rsi_k'] = k
        df['stoch_rsi_d'] = d
        
        k_now = df['stoch_rsi_k'].iloc[-1]
        d_now = df['stoch_rsi_d'].iloc[-1]
        k_prev = df['stoch_rsi_k'].iloc[-2]
        d_prev = df['stoch_rsi_d'].iloc[-2]
        price = df['close'].iloc[-1]
        
        # Crossovers
        bullish_cross = k_prev <= d_prev and k_now > d_now
        bearish_cross = k_prev >= d_prev and k_now < d_now
        
        # Levels
        oversold = k_now < 20 and d_now < 20
        overbought = k_now > 80 and d_now > 80
        
        if bullish_cross and oversold:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         f"StochRSI bullish cross in oversold (K={k_now:.1f})")
        elif bearish_cross and overbought:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         f"StochRSI bearish cross in overbought (K={k_now:.1f})")
        elif bullish_cross:
            return Signal(self.name, SignalType.BUY, 0.6, price, df.index[-1],
                         f"StochRSI bullish cross (K={k_now:.1f})")
        elif bearish_cross:
            return Signal(self.name, SignalType.SELL, 0.6, price, df.index[-1],
                         f"StochRSI bearish cross (K={k_now:.1f})")
        elif oversold:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"StochRSI oversold (K={k_now:.1f})")
        elif overbought:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"StochRSI overbought (K={k_now:.1f})")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         f"StochRSI neutral (K={k_now:.1f})")


class VWAPStrategy(BaseStrategy):
    """VWAP Mean Reversion."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['vwap']['period'])
        
        df['vwap'] = vwap(df['high'], df['low'], df['close'], df['volume'], period)
        
        price = df['close'].iloc[-1]
        vwap_now = df['vwap'].iloc[-1]
        vwap_prev = df['vwap'].iloc[-2]
        
        # Distance from VWAP
        dist_pct = (price - vwap_now) / vwap_now * 100
        
        # VWAP slope
        vwap_slope = (vwap_now - vwap_prev) / vwap_prev * 100
        
        if dist_pct < -2 and vwap_slope > 0:
            return Signal(self.name, SignalType.BUY, 0.75, price, df.index[-1],
                         f"Price {dist_pct:.2f}% below rising VWAP")
        elif dist_pct > 2 and vwap_slope < 0:
            return Signal(self.name, SignalType.SELL, 0.75, price, df.index[-1],
                         f"Price {dist_pct:.2f}% above falling VWAP")
        elif dist_pct < -1:
            return Signal(self.name, SignalType.BUY, 0.6, price, df.index[-1],
                         f"Price {dist_pct:.2f}% below VWAP")
        elif dist_pct > 1:
            return Signal(self.name, SignalType.SELL, 0.6, price, df.index[-1],
                         f"Price {dist_pct:.2f}% above VWAP")
        else:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Price near VWAP ({dist_pct:.2f}%)")


class CMFStrategy(BaseStrategy):
    """Chaikin Money Flow - Volume-weighted momentum."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['cmf']['period'])
        
        df['cmf'] = cmf(df['high'], df['low'], df['close'], df['volume'], period)
        
        cmf_now = df['cmf'].iloc[-1]
        cmf_prev = df['cmf'].iloc[-2]
        price = df['close'].iloc[-1]
        
        if cmf_now > 0.1 and cmf_now > cmf_prev:
            return Signal(self.name, SignalType.BUY, 0.7, price, df.index[-1],
                         f"CMF positive and rising ({cmf_now:.3f})")
        elif cmf_now < -0.1 and cmf_now < cmf_prev:
            return Signal(self.name, SignalType.SELL, 0.7, price, df.index[-1],
                         f"CMF negative and falling ({cmf_now:.3f})")
        elif cmf_now > 0:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"CMF positive ({cmf_now:.3f})")
        elif cmf_now < 0:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"CMF negative ({cmf_now:.3f})")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         f"CMF neutral ({cmf_now:.3f})")


# ============================================================
# MOMENTUM STRATEGIES
# ============================================================

class ROCStrategy(BaseStrategy):
    """Rate of Change - Pure Momentum."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['roc']['period'])
        
        df['roc'] = roc(df['close'], period)
        
        roc_now = df['roc'].iloc[-1]
        roc_prev = df['roc'].iloc[-2]
        price = df['close'].iloc[-1]
        
        if roc_now > 5 and roc_now > roc_prev:
            return Signal(self.name, SignalType.BUY, 0.7, price, df.index[-1],
                         f"Strong positive momentum (ROC={roc_now:.2f}%)")
        elif roc_now < -5 and roc_now < roc_prev:
            return Signal(self.name, SignalType.SELL, 0.7, price, df.index[-1],
                         f"Strong negative momentum (ROC={roc_now:.2f}%)")
        elif roc_now > 0:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Positive momentum (ROC={roc_now:.2f}%)")
        elif roc_now < 0:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Negative momentum (ROC={roc_now:.2f}%)")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         f"Neutral momentum (ROC={roc_now:.2f}%)")


class OBVStrategy(BaseStrategy):
    """On Balance Volume - Volume confirmation."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['obv']['period'])
        
        df['obv'] = obv(df['close'], df['volume'])
        df['obv_sma'] = sma(df['obv'], period)
        
        obv_now = df['obv'].iloc[-1]
        obv_sma_now = df['obv_sma'].iloc[-1]
        obv_prev = df['obv'].iloc[-2]
        price = df['close'].iloc[-1]
        price_prev = df['close'].iloc[-2]
        
        # Divergence
        bullish_div = price < price_prev and obv_now > obv_prev
        bearish_div = price > price_prev and obv_now < obv_prev
        
        obv_above_sma = obv_now > obv_sma_now
        
        if bullish_div and obv_above_sma:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         "OBV bullish divergence + above SMA")
        elif bearish_div and not obv_above_sma:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         "OBV bearish divergence + below SMA")
        elif bullish_div:
            return Signal(self.name, SignalType.BUY, 0.6, price, df.index[-1],
                         "OBV bullish divergence")
        elif bearish_div:
            return Signal(self.name, SignalType.SELL, 0.6, price, df.index[-1],
                         "OBV bearish divergence")
        elif obv_above_sma:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "OBV above SMA (bullish volume)")
        else:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         "OBV below SMA (bearish volume)")


# ============================================================
# VOLATILITY / BREAKOUT STRATEGIES
# ============================================================

class ATRBreakoutStrategy(BaseStrategy):
    """ATR-based Volatility Breakout."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        period = self.params.get('period', STRATEGY_PARAMS['atr']['period'])
        
        df['atr'] = atr(df['high'], df['low'], df['close'], period)
        df['atr_pct'] = df['atr'] / df['close'] * 100
        
        atr_now = df['atr'].iloc[-1]
        atr_pct_now = df['atr_pct'].iloc[-1]
        atr_pct_prev = df['atr_pct'].iloc[-2]
        price = df['close'].iloc[-1]
        high_now = df['high'].iloc[-1]
        low_now = df['low'].iloc[-1]
        close_prev = df['close'].iloc[-2]
        
        # Volatility expansion/contraction
        vol_expanding = atr_pct_now > atr_pct_prev * 1.2
        vol_contracting = atr_pct_now < atr_pct_prev * 0.8
        
        # Breakout levels
        upper_break = close_prev + atr_now * 1.5
        lower_break = close_prev - atr_now * 1.5
        
        if high_now > upper_break and vol_expanding:
            return Signal(self.name, SignalType.BUY, 0.8, price, df.index[-1],
                         f"Volatility breakout up (ATR={atr_pct_now:.2f}%)")
        elif low_now < lower_break and vol_expanding:
            return Signal(self.name, SignalType.SELL, 0.8, price, df.index[-1],
                         f"Volatility breakout down (ATR={atr_pct_now:.2f}%)")
        elif vol_contracting:
            return Signal(self.name, SignalType.NEUTRAL, 0.5, price, df.index[-1],
                         f"Volatility contracting (ATR={atr_pct_now:.2f}%) - watch for breakout")
        else:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Normal volatility (ATR={atr_pct_now:.2f}%)")


class PivotPointStrategy(BaseStrategy):
    """Pivot Points - Intraday Support/Resistance."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        # Use previous day's HLC for pivots
        if len(df) < 2:
            return Signal(self.name, SignalType.NEUTRAL, 0.3, df['close'].iloc[-1], df.index[-1],
                         "Insufficient data")
        
        prev_high = df['high'].iloc[-2]
        prev_low = df['low'].iloc[-2]
        prev_close = df['close'].iloc[-2]
        
        pivots = pivot_points(
            pd.Series([prev_high]), 
            pd.Series([prev_low]), 
            pd.Series([prev_close])
        )
        
        price = df['close'].iloc[-1]
        high_now = df['high'].iloc[-1]
        low_now = df['low'].iloc[-1]
        
        # Current levels
        pp = pivots['pp'].iloc[0]
        r1, r2, r3 = pivots['r1'].iloc[0], pivots['r2'].iloc[0], pivots['r3'].iloc[0]
        s1, s2, s3 = pivots['s1'].iloc[0], pivots['s2'].iloc[0], pivots['s3'].iloc[0]
        
        # Test levels
        at_r1 = abs(high_now - r1) / price < 0.002
        at_s1 = abs(low_now - s1) / price < 0.002
        at_r2 = abs(high_now - r2) / price < 0.002
        at_s2 = abs(low_now - s2) / price < 0.002
        
        # Bounces
        bounce_r1 = at_r1 and price < r1
        bounce_s1 = at_s1 and price > s1
        break_r1 = price > r1
        break_s1 = price < s1
        
        if bounce_s1:
            return Signal(self.name, SignalType.BUY, 0.75, price, df.index[-1],
                         f"Bounce off S1 ({s1:.4f})")
        elif bounce_r1:
            return Signal(self.name, SignalType.SELL, 0.75, price, df.index[-1],
                         f"Rejection at R1 ({r1:.4f})")
        elif break_r1 and price > r2:
            return Signal(self.name, SignalType.BUY, 0.7, price, df.index[-1],
                         f"Break above R1, targeting R2")
        elif break_s1 and price < s2:
            return Signal(self.name, SignalType.SELL, 0.7, price, df.index[-1],
                         f"Break below S1, targeting S2")
        elif price > pp:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Above pivot ({pp:.4f}), bias bullish")
        else:
            return Signal(self.name, SignalType.HOLD, 0.5, price, df.index[-1],
                         f"Below pivot ({pp:.4f}), bias bearish")


# ============================================================
# COMPOSITE / ENSEMBLE STRATEGIES
# ============================================================

class TrendCompositeStrategy(BaseStrategy):
    """Composite of multiple trend indicators."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        # Run sub-strategies
        ma = MACrossoverStrategy('MA').analyze(df.copy(), timeframe)
        macd = MACDStrategy('MACD').analyze(df.copy(), timeframe)
        supertrend = SupertrendStrategy('Supertrend').analyze(df.copy(), timeframe)
        adx = ADXStrategy('ADX').analyze(df.copy(), timeframe)
        ema_ribbon = EMARibbonStrategy('EMA_Ribbon').analyze(df.copy(), timeframe)
        
        signals = [ma, macd, supertrend, adx, ema_ribbon]
        price = df['close'].iloc[-1]
        
        buy_count = sum(1 for s in signals if s.signal == SignalType.BUY)
        sell_count = sum(1 for s in signals if s.signal == SignalType.SELL)
        hold_buy = sum(1 for s in signals if s.signal == SignalType.HOLD and 'bullish' in s.reason.lower())
        hold_sell = sum(1 for s in signals if s.signal == SignalType.HOLD and 'bearish' in s.reason.lower())
        
        total_bullish = buy_count + hold_buy
        total_bearish = sell_count + hold_sell
        
        if total_bullish >= 4:
            return Signal(self.name, SignalType.BUY, 0.9, price, df.index[-1],
                         f"Strong trend consensus: {total_bullish}/5 bullish")
        elif total_bearish >= 4:
            return Signal(self.name, SignalType.SELL, 0.9, price, df.index[-1],
                         f"Strong trend consensus: {total_bearish}/5 bearish")
        elif total_bullish >= 3:
            return Signal(self.name, SignalType.BUY, 0.7, price, df.index[-1],
                         f"Moderate trend consensus: {total_bullish}/5 bullish")
        elif total_bearish >= 3:
            return Signal(self.name, SignalType.SELL, 0.7, price, df.index[-1],
                         f"Moderate trend consensus: {total_bearish}/5 bearish")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         f"Mixed trend signals: {total_bullish} bullish, {total_bearish} bearish")


class MeanReversionCompositeStrategy(BaseStrategy):
    """Composite of mean reversion indicators."""
    
    def analyze(self, df: pd.DataFrame, timeframe: str) -> Signal:
        bb = BollingerBandsStrategy('BB').analyze(df.copy(), timeframe)
        rsi = RSIStrategy('RSI').analyze(df.copy(), timeframe)
        stoch = StochRSIStrategy('StochRSI').analyze(df.copy(), timeframe)
        vwap = VWAPStrategy('VWAP').analyze(df.copy(), timeframe)
        cmf = CMFStrategy('CMF').analyze(df.copy(), timeframe)
        
        signals = [bb, rsi, stoch, vwap, cmf]
        price = df['close'].iloc[-1]
        
        buy_count = sum(1 for s in signals if s.signal == SignalType.BUY)
        sell_count = sum(1 for s in signals if s.signal == SignalType.SELL)
        
        if buy_count >= 4:
            return Signal(self.name, SignalType.BUY, 0.85, price, df.index[-1],
                         f"Strong mean reversion buy: {buy_count}/5 indicators")
        elif sell_count >= 4:
            return Signal(self.name, SignalType.SELL, 0.85, price, df.index[-1],
                         f"Strong mean reversion sell: {sell_count}/5 indicators")
        elif buy_count >= 3:
            return Signal(self.name, SignalType.BUY, 0.65, price, df.index[-1],
                         f"Moderate mean reversion buy: {buy_count}/5 indicators")
        elif sell_count >= 3:
            return Signal(self.name, SignalType.SELL, 0.65, price, df.index[-1],
                         f"Moderate mean reversion sell: {sell_count}/5 indicators")
        else:
            return Signal(self.name, SignalType.NEUTRAL, 0.4, price, df.index[-1],
                         f"Mixed mean reversion: {buy_count} buy, {sell_count} sell")


# ============================================================
# STRATEGY REGISTRY
# ============================================================

STRATEGY_REGISTRY = {
    # Trend Following
    'ma_crossover': MACrossoverStrategy,
    'ema_ribbon': EMARibbonStrategy,
    'macd': MACDStrategy,
    'donchian': DonchianChannelStrategy,
    'supertrend': SupertrendStrategy,
    'adx': ADXStrategy,
    'ichimoku': IchimokuStrategy,
    
    # Mean Reversion
    'bollinger': BollingerBandsStrategy,
    'rsi': RSIStrategy,
    'stoch_rsi': StochRSIStrategy,
    'vwap': VWAPStrategy,
    'cmf': CMFStrategy,
    
    # Momentum
    'roc': ROCStrategy,
    'obv': OBVStrategy,
    
    # Volatility/Breakout
    'atr_breakout': ATRBreakoutStrategy,
    'pivot_points': PivotPointStrategy,
    
    # Composites
    'trend_composite': TrendCompositeStrategy,
    'mean_reversion_composite': MeanReversionCompositeStrategy,
}

STRATEGY_CATEGORIES = {
    'Trend Following': ['ma_crossover', 'ema_ribbon', 'macd', 'donchian', 'supertrend', 'adx', 'ichimoku'],
    'Mean Reversion': ['bollinger', 'rsi', 'stoch_rsi', 'vwap', 'cmf'],
    'Momentum': ['roc', 'obv'],
    'Volatility/Breakout': ['atr_breakout', 'pivot_points'],
    'Composite': ['trend_composite', 'mean_reversion_composite'],
}

ALL_STRATEGIES = list(STRATEGY_REGISTRY.keys())


def create_strategy(name: str, params: Dict = None) -> BaseStrategy:
    """Factory function to create strategy instance."""
    if name not in STRATEGY_REGISTRY:
        raise ValueError(f"Unknown strategy: {name}. Available: {list(STRATEGY_REGISTRY.keys())}")
    return STRATEGY_REGISTRY[name](name, params)


def get_all_strategies(params: Dict = None) -> List[BaseStrategy]:
    """Create instances of all strategies."""
    return [create_strategy(name, params.get(name) if params else None) 
            for name in ALL_STRATEGIES]


def get_strategies_by_category(category: str, params: Dict = None) -> List[BaseStrategy]:
    """Get strategies for a specific category."""
    if category not in STRATEGY_CATEGORIES:
        raise ValueError(f"Unknown category: {category}. Available: {list(STRATEGY_CATEGORIES.keys())}")
    names = STRATEGY_CATEGORIES[category]
    return [create_strategy(name, params.get(name) if params else None) for name in names]