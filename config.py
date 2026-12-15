"""Configuration for the trading system."""
import os

# CCXT Exchange Configuration
EXCHANGE_CONFIG = {
    'binance': {
        'enableRateLimit': True,
        'options': {'defaultType': 'spot'},
    },
    'bybit': {
        'enableRateLimit': True,
        'options': {'defaultType': 'spot'},
    },
    'kraken': {
        'enableRateLimit': True,
    },
    'coinbase': {
        'enableRateLimit': True,
    },
}

DEFAULT_EXCHANGE = 'binance'

# Timeframes to analyze (CCXT format)
TIMEFRAMES = {
    '1d': 'Daily',
    '4h': '4-Hour',
    '1h': '1-Hour',
    '15m': '15-Minute',
}

# Strategy Parameters
STRATEGY_PARAMS = {
    'ma_crossover': {'fast': 10, 'slow': 30},
    'donchian': {'period': 20},
    'bollinger': {'period': 20, 'std': 2},
    'rsi': {'period': 14, 'oversold': 30, 'overbought': 70},
    'macd': {'fast': 12, 'slow': 26, 'signal': 9},
    'vwap': {'period': 20},
    'roc': {'period': 12},
    'atr': {'period': 14},
    'supertrend': {'period': 10, 'multiplier': 3},
    'ema_ribbon': {'periods': [8, 13, 21, 34, 55, 89]},
    'stoch_rsi': {'period': 14, 'smooth_k': 3, 'smooth_d': 3},
    'ichimoku': {'tenkan': 9, 'kijun': 26, 'senkou_b': 52},
    'adx': {'period': 14, 'threshold': 25},
    'obv': {'period': 20},
    'cmf': {'period': 20},
}

# Risk Management
RISK_CONFIG = {
    'max_position_size': 0.1,  # 10% per trade
    'stop_loss_atr_mult': 2.0,
    'take_profit_atr_mult': 3.0,
    'risk_per_trade': 0.02,  # 2% account risk
}

# Dashboard Config
DASHBOARD_CONFIG = {
    'title': 'Multi-Strategy Crypto Scanner',
    'theme': 'plotly_dark',
    'candles_to_show': 200,
    'auto_refresh_seconds': 300,
    'default_symbols': ['BTC/USDT', 'ETH/USDT', 'SOL/USDT', 'BNB/USDT', 'XRP/USDT'],
}

# Signal Types
SIGNAL_TYPES = {
    'BUY': {'color': '#00C853', 'emoji': '🟢'},
    'SELL': {'color': '#FF1744', 'emoji': '🔴'},
    'HOLD': {'color': '#FFD600', 'emoji': '🟡'},
    'NEUTRAL': {'color': '#64B5F6', 'emoji': '⚪'},
}