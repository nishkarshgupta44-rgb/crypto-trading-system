"""CCXT-based data fetcher with caching and multi-timeframe support."""
import ccxt
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple
import time
import pickle
import os
from pathlib import Path

from config import EXCHANGE_CONFIG, DEFAULT_EXCHANGE, TIMEFRAMES, DASHBOARD_CONFIG


class DataFetcher:
    """Fetches and caches OHLCV data from crypto exchanges via CCXT."""
    
    def __init__(self, exchange_id: str = DEFAULT_EXCHANGE, cache_dir: str = 'cache'):
        self.exchange_id = exchange_id
        self.exchange = self._init_exchange(exchange_id)
        self.cache_dir = Path(cache_dir)
        self.cache_dir.mkdir(exist_ok=True)
        self._markets_loaded = False
    
    def _init_exchange(self, exchange_id: str) -> ccxt.Exchange:
        """Initialize CCXT exchange with config."""
        exchange_class = getattr(ccxt, exchange_id)
        config = EXCHANGE_CONFIG.get(exchange_id, {}).copy()
        
        # Ensure spot market for all exchanges
        if 'options' not in config:
            config['options'] = {}
        config['options']['defaultType'] = 'spot'
        
        exchange = exchange_class(config)
        
        # Force load spot markets only
        if exchange_id == 'binance':
            exchange.options['defaultType'] = 'spot'
            # Pre-load markets to avoid auto-detection
            try:
                exchange.load_markets()
            except Exception:
                pass
        
        return exchange
    
    def load_markets(self) -> Dict:
        """Load and cache market symbols."""
        if not self._markets_loaded:
            self.exchange.load_markets()
            self._markets_loaded = True
        return self.exchange.markets
    
    def get_symbols(self, quote: str = 'USDT', only_active: bool = True) -> List[str]:
        """Get all trading symbols for a quote currency."""
        markets = self.load_markets()
        symbols = []
        for symbol, market in markets.items():
            if market['quote'] == quote and market['active'] == (not only_active or True):
                symbols.append(symbol)
        return sorted(symbols)
    
    def _get_cache_path(self, symbol: str, timeframe: str) -> Path:
        """Get cache file path for symbol/timeframe."""
        safe_symbol = symbol.replace('/', '_')
        return self.cache_dir / f"{self.exchange_id}_{safe_symbol}_{timeframe}.pkl"
    
    def _load_cache(self, symbol: str, timeframe: str) -> Optional[pd.DataFrame]:
        """Load cached data if fresh enough."""
        cache_path = self._get_cache_path(symbol, timeframe)
        if not cache_path.exists():
            return None
        
        # Check cache age (max 5 min for intraday, 1 hour for daily)
        max_age = 300 if timeframe in ['1m', '5m', '15m', '1h', '4h'] else 3600
        if time.time() - cache_path.stat().st_mtime > max_age:
            return None
        
        try:
            with open(cache_path, 'rb') as f:
                return pickle.load(f)
        except Exception:
            return None
    
    def _save_cache(self, symbol: str, timeframe: str, df: pd.DataFrame):
        """Save data to cache."""
        cache_path = self._get_cache_path(symbol, timeframe)
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump(df, f)
        except Exception as e:
            print(f"Cache save failed for {symbol} {timeframe}: {e}")
    
    def fetch_ohlcv(self, symbol: str, timeframe: str = '1d', 
                    limit: int = 500, use_cache: bool = True) -> pd.DataFrame:
        """
        Fetch OHLCV data for a symbol/timeframe.
        
        Args:
            symbol: Trading pair (e.g., 'BTC/USDT')
            timeframe: CCXT timeframe (e.g., '1d', '4h', '1h', '15m')
            limit: Number of candles to fetch
            use_cache: Whether to use cached data
            
        Returns:
            DataFrame with columns: timestamp, open, high, low, close, volume
        """
        # Try cache first
        if use_cache:
            cached = self._load_cache(symbol, timeframe)
            if cached is not None and len(cached) >= limit:
                return cached.tail(limit)
        
        # Ensure markets are loaded
        self.load_markets()
        
        # Fetch from exchange - force spot market
        try:
            # Force spot market for Binance
            if self.exchange_id == 'binance':
                self.exchange.options['defaultType'] = 'spot'
            
            ohlcv = self.exchange.fetch_ohlcv(symbol, timeframe, limit=limit)
            df = pd.DataFrame(ohlcv, columns=['timestamp', 'open', 'high', 'low', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='ms')
            df.set_index('timestamp', inplace=True)
            
            # Save to cache
            if use_cache:
                self._save_cache(symbol, timeframe, df)
            
            return df
            
        except Exception as e:
            print(f"Error fetching {symbol} {timeframe}: {e}")
            # Try cache even if stale
            cached = self._load_cache(symbol, timeframe)
            if cached is not None:
                return cached.tail(limit)
            raise
    
    def fetch_multi_timeframe(self, symbol: str, timeframes: List[str] = None,
                              limit: int = 500) -> Dict[str, pd.DataFrame]:
        """Fetch data for multiple timeframes."""
        if timeframes is None:
            timeframes = list(TIMEFRAMES.keys())
        
        results = {}
        for tf in timeframes:
            try:
                results[tf] = self.fetch_ohlcv(symbol, tf, limit)
                time.sleep(0.1)  # Rate limiting
            except Exception as e:
                print(f"Failed to fetch {symbol} {tf}: {e}")
                results[tf] = pd.DataFrame()
        
        return results
    
    def get_current_price(self, symbol: str) -> float:
        """Get current ticker price."""
        try:
            ticker = self.exchange.fetch_ticker(symbol)
            return ticker['last']
        except Exception:
            return None
    
    def get_24h_stats(self, symbol: str) -> Dict:
        """Get 24h ticker statistics."""
        try:
            ticker = self.exchange.fetch_ticker(symbol)
            return {
                'last': ticker.get('last'),
                'change': ticker.get('change'),
                'percentage': ticker.get('percentage'),
                'high': ticker.get('high'),
                'low': ticker.get('low'),
                'volume': ticker.get('baseVolume'),
                'quote_volume': ticker.get('quoteVolume'),
            }
        except Exception as e:
            print(f"Error getting 24h stats for {symbol}: {e}")
            return {}


# Convenience function
def create_fetcher(exchange_id: str = DEFAULT_EXCHANGE) -> DataFetcher:
    """Create a DataFetcher instance."""
    return DataFetcher(exchange_id)