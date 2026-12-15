# 🚀 Deploy to Streamlit Community Cloud (FREE)

**Native Streamlit hosting, connects to GitHub, auto-deploys on push**

---

## ✅ **Prerequisites**
- GitHub account
- Your code pushed to a GitHub repository

---

## 📋 **Step-by-Step (5 minutes)**

### 1. Create GitHub Repository
```bash
cd C:\Users\pc\Documents\Default Project\trading_system

# Initialize git (if not already)
git init
git add .
git commit -m "Initial commit: Multi-strategy crypto trading system"

# Create repo on GitHub.com first (https://github.com/new)
# Name: crypto-trading-system (or your choice)
# Public or Private

# Then push:
git remote add origin https://github.com/YOUR_USERNAME/crypto-trading-system.git
git branch -M main
git push -u origin main
```

### 2. Deploy on Streamlit Cloud
1. Go to: **https://share.streamlit.io/**
2. Click **"New app"** → Sign in with GitHub
3. **Repository:** Select your repo (e.g., `YOUR_USERNAME/crypto-trading-system`)
4. **Branch:** `main`
5. **Main file path:** `app.py`
6. Click **"Deploy!"**

### 3. Your Live URL
- **Format:** `https://YOUR_APP_NAME.streamlit.app`
- Example: `https://crypto-trader-abc123.streamlit.app`
- Updates auto-deploy on every `git push`

---

## 🔧 **Required Files (Already in your project)**
```
trading_system/
├── app.py                 ✅ Entry point
├── requirements.txt       ✅ Dependencies
├── .streamlit/config.toml ✅ Streamlit config
├── dashboard.py           ✅ Main app
├── analyzer.py            ✅ Engine
├── strategies.py          ✅ 18 strategies
├── data_fetcher.py        ✅ CCXT + cache
├── indicators.py          ✅ 20+ indicators
├── config.py              ✅ Settings
└── cli.py                 ✅ CLI tool
```

---

## 🎯 **After Deployment**

### Access Your Dashboard
- Select exchange (Binance, Bybit, Kraken, Coinbase)
- Pick symbols (BTC/USDT, ETH/USDT, SOL/USDT, etc.)
- Choose timeframes (15m, 1h, 4h, 1d)
- Enable strategies by category
- Click **"Scan Selected"**

### Features Available
- 📊 **Signal Heatmap** - Strategies × Timeframes
- 📈 **Charts** - Candlesticks with indicators per timeframe
- 📋 **Signals Table** - Sortable, CSV export
- 🎯 **Category Radar** - Multi-timeframe alignment
- ⚖️ **Risk Setup** - Position sizing, ATR stops

---

## 🔄 **Updating Your App**
```bash
# Make changes locally
# Then push:
git add .
git commit -m "Updated strategy parameters"
git push
# Auto-deploys in ~1-2 minutes
```

---

## 🐛 **Troubleshooting**

### Build Fails
- Check `requirements.txt` has all deps
- Ensure Python 3.10+ compatible
- View logs in Streamlit Cloud dashboard

### App Loads But No Data
- Binance public API works without keys
- Rate limits may apply - add delays if needed
- Check browser console for errors

### Memory Issues
- Reduce `candles_to_show` in `config.py`
- Limit concurrent symbols/timeframes
- Free tier has 1GB RAM limit

---

## 🌐 **Custom Domain (Optional)**
1. In Streamlit Cloud: Settings → Custom domain
2. Add CNAME record: `yourdomain.com` → `YOUR_APP.streamlit.app`

---

## 💡 **Why Streamlit Cloud?**
| Feature | Streamlit Cloud | HF Spaces (Free) |
|---------|----------------|------------------|
| Streamlit native | ✅ | ❌ (needs Docker/PRO) |
| Free forever | ✅ | ✅ (static only) |
| Auto-deploy on push | ✅ | ✅ |
| Custom domain | ✅ | ✅ |
| Private repos | ✅ | ✅ |
| Resource limits | 1GB RAM | Limited |

---

## 🎉 **You're Ready!**
1. Push to GitHub
2. Connect at share.streamlit.io
3. Get live URL in 2 minutes
4. Share with anyone!