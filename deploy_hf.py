#!/usr/bin/env python
"""
Deploy trading system to Hugging Face Spaces.
Run: python deploy_hf.py --token YOUR_HF_TOKEN --space-name YOUR_SPACE_NAME
"""
import argparse
import os
import shutil
from pathlib import Path
from huggingface_hub import HfApi, create_repo, upload_folder


def deploy_to_hf(token: str, space_name: str, username: str = None, private: bool = False):
    """Deploy the trading system to Hugging Face Spaces."""
    api = HfApi(token=token)
    
    # Determine repo ID
    if username:
        repo_id = f"{username}/{space_name}"
    else:
        # Get current user info
        user_info = api.whoami()
        username = user_info["name"]
        repo_id = f"{username}/{space_name}"
    
    print(f"🚀 Deploying to: {repo_id}")
    
    # Create the Space repo
    try:
        create_repo(
            repo_id=repo_id,
            repo_type="space",
            space_sdk="docker",
            space_hardware="cpu-basic",
            private=private,
            token=token,
        )
        print(f"✅ Created Space: {repo_id}")
    except Exception as e:
        if "already exists" in str(e).lower():
            print(f"ℹ️  Space already exists: {repo_id}")
        else:
            raise
    
    # Prepare files for upload
    project_dir = Path(__file__).parent
    temp_dir = Path("/tmp/trading_system_deploy")
    
    # Clean and create temp directory
    if temp_dir.exists():
        shutil.rmtree(temp_dir)
    temp_dir.mkdir(parents=True)
    
    # Files to include
    include_patterns = [
        "*.py",
        "*.toml",
        "*.txt",
        "*.md",
        "trading_system/",
        ".streamlit/",
    ]
    
    exclude_patterns = [
        "__pycache__",
        "*.pyc",
        ".git",
        "cache/",
        ".env",
        "*.pkl",
        "deploy_hf.py",
    ]
    
    # Copy project files
    for item in project_dir.iterdir():
        if item.name in ['cache', '.git', '__pycache__', 'deploy_hf.py']:
            continue
        if item.name.endswith('.pyc') or item.name.endswith('.pkl'):
            continue
        
        dest = temp_dir / item.name
        if item.is_dir():
            shutil.copytree(item, dest, ignore=shutil.ignore_patterns(*exclude_patterns))
        else:
            shutil.copy2(item, dest)
    
    # Create a simple README for the Space
    readme_content = f"""---
title: {space_name}
emoji: 📈
colorFrom: green
colorTo: blue
sdk: docker
pinned: false
license: mit
---

# 📈 Multi-Strategy Crypto Trading System

A comprehensive trading system that scans **18 strategies** across **multiple timeframes** for any crypto asset.

## Features
- **18 Strategies** across 5 categories (Trend, Mean Reversion, Momentum, Volatility, Composite)
- **Multi-Timeframe Analysis**: 15m, 1h, 4h, 1d with weighted consensus
- **Multiple Exchanges**: Binance, Bybit, Kraken, Coinbase via CCXT
- **Interactive Dashboard**: Charts, heatmaps, radar charts, risk management
- **Real-time Signals**: Buy/Sell/Hold with strength indicators

## Usage
1. Select exchange and symbols from sidebar
2. Choose timeframes and strategies
3. Click "Scan Selected" to analyze
4. View signals across all tabs

## Strategies
- **Trend Following**: MA Crossover, EMA Ribbon, MACD, Donchian, Supertrend, ADX, Ichimoku
- **Mean Reversion**: Bollinger Bands, RSI, StochRSI, VWAP, Chaikin Money Flow
- **Momentum**: Rate of Change, On Balance Volume
- **Volatility**: ATR Breakout, Pivot Points
- **Composite**: Trend Composite, Mean Reversion Composite

---
Built with Streamlit, CCXT, Plotly, and ❤️
"""
    
    (temp_dir / "README.md").write_text(readme_content)
    
    # Upload to HF
    print("📤 Uploading files...")
    upload_folder(
        folder_path=str(temp_dir),
        repo_id=repo_id,
        repo_type="space",
        token=token,
        ignore_patterns=exclude_patterns,
    )
    
    print(f"✅ Deployment complete!")
    print(f"🌐 Your app will be available at: https://huggingface.co/spaces/{repo_id}")
    print(f"⏳ Note: First build may take 2-5 minutes")
    
    # Cleanup
    shutil.rmtree(temp_dir)


def main():
    parser = argparse.ArgumentParser(description="Deploy to Hugging Face Spaces")
    parser.add_argument("--token", required=True, help="Hugging Face API token (from hf.co/settings/tokens)")
    parser.add_argument("--space-name", default="crypto-trading-system", help="Name for the Space")
    parser.add_argument("--username", help="HF username (optional, auto-detected)")
    parser.add_argument("--private", action="store_true", help="Make Space private")
    
    args = parser.parse_args()
    
    deploy_to_hf(args.token, args.space_name, args.username, args.private)


if __name__ == "__main__":
    main()