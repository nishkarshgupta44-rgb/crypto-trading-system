"""Multi-Strategy Crypto Trading System."""
__version__ = "1.0.0"
__author__ = "Trading System"

from .config import *
from .data_fetcher import DataFetcher, create_fetcher
from .indicators import *
from .strategies import *
from .analyzer import StrategyAnalyzer, analyze_symbol, scan_watchlist

__all__ = [
    'DataFetcher', 'create_fetcher',
    'StrategyAnalyzer', 'analyze_symbol', 'scan_watchlist',
    'ALL_STRATEGIES', 'STRATEGY_CATEGORIES',
    'Signal', 'SignalType', 'BaseStrategy',
]