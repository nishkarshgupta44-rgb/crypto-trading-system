# 🚀 Cloud Deployment Guide

Deploy your trading system to free cloud platforms in minutes.

---

## Option 1: Hugging Face Spaces (Recommended) ⭐

**Free, native Streamlit support, custom domain, auto-sleep/wake**

### Quick Deploy (2 minutes)

1. **Get HF Token:**
   - Go to https://huggingface.co/settings/tokens
   - Click "New token" → Type: "Write" → Name: "spaces-deploy"
   - Copy the token

2. **Run deployment:**
   ```bash
   cd trading_system
   python deploy_hf.py --token YOUR_HF_TOKEN --space-name my-crypto-trader
   ```

3. **Access your app:**
   - URL: `https://huggingface.co/spaces/YOUR_USERNAME/my-crypto-trader`
   - First build takes 2-5 minutes
   - App auto-sleeps after 1hr inactivity, wakes on visit

### Customize
```bash
# Private space
python deploy_hf.py --token YOUR_TOKEN --space-name my-trader --private

# Custom username
python deploy_hf.py --token YOUR_TOKEN --space-name my-trader --username yourname
```

---

## Option 2: Streamlit Community Cloud (Free)

**Official Streamlit hosting, connects to GitHub**

### Steps:

1. **Push to GitHub:**
   ```bash
   cd trading_system
   git init
   git add .
   git commit -m "Initial commit"
   # Create repo at github.com/new
   git remote add origin https://github.com/YOUR_USERNAME/crypto-trading-system.git
   git push -u origin main
   ```

2. **Deploy on Streamlit Cloud:**
   - Go to https://share.streamlit.io/
   - Click "New app"
   - Connect GitHub → Select repo → Branch: main
   - Main file: `app.py`
   - Click "Deploy!"

3. **Access:**
   - URL: `https://YOUR_APP_NAME.streamlit.app`

---

## Option 3: Railway (Free Tier)

**$5/month credit, auto-deploy from GitHub**

1. Go to https://railway.app/
2. "New Project" → "Deploy from GitHub"
3. Select your repo
4. Add environment variable: `PORT=8501`
5. Deploy!

---

## Option 4: Render (Free Tier)

**Free web services, auto-deploy from GitHub**

1. Go to https://render.com/
2. "New" → "Web Service"
3. Connect GitHub repo
4. Settings:
   - Build Command: `pip install -r requirements.txt`
   - Start Command: `streamlit run app.py --server.port $PORT --server.address 0.0.0.0`
5. Deploy!

---

## Option 5: Replit (Free)

**Browser-based IDE with hosting**

1. Go to https://replit.com/
2. "Create Repl" → Import from GitHub
3. Paste your GitHub URL
4. Replit auto-detects Streamlit
5. Click "Run" → Get public URL

---

## 🔧 Required Files for All Platforms

Your project already has these:

| File | Purpose |
|------|---------|
| `app.py` | Entry point (imports dashboard.main) |
| `requirements.txt` | Python dependencies |
| `.streamlit/config.toml` | Streamlit server config |
| `README.md` | Space description (for HF) |

---

## 🐛 Troubleshooting

### Build Fails
- Check `requirements.txt` has all deps
- Ensure Python version compatibility (3.10+)
- Check logs in platform dashboard

### App Loads but No Data
- CCXT may need API keys for some exchanges
- Binance public API works without keys
- Rate limits: add delays in `data_fetcher.py`

### Memory Issues
- Reduce `candles_to_show` in config.py
- Limit symbols/timeframes scanned
- Use lighter strategies

### Slow Performance
- Enable caching (already in data_fetcher.py)
- Reduce concurrent workers
- Use smaller lookback periods

---

## 🔐 Security Notes

- **Never commit API keys** to GitHub
- Use platform secrets/environment variables:
  ```python
  # In your code
  import os
  api_key = os.getenv("BINANCE_API_KEY")
  ```
- Set secrets in platform dashboard:
  - HF Spaces: Settings → Repository secrets
  - Streamlit Cloud: Advanced settings → Secrets
  - Railway/Render: Environment variables

---

## 📱 Custom Domain (Optional)

| Platform | Custom Domain |
|----------|---------------|
| HF Spaces | Settings → Custom domain |
| Streamlit Cloud | Settings → Custom domain |
| Railway | Settings → Domains |
| Render | Settings → Custom Domains |

---

## 🎯 Recommended: Start with Hugging Face Spaces

**Why:**
- ✅ Completely free forever
- ✅ Native Streamlit support
- ✅ Auto HTTPS
- ✅ Easy updates (git push)
- ✅ Public or private
- ✅ Community discoverability

**Deploy now:**
```bash
cd trading_system
python deploy_hf.py --token YOUR_HF_TOKEN --space-name crypto-trader
```