#!/usr/bin/env python
"""Launch the Streamlit dashboard."""
import subprocess
import sys
import os

# Add project root to path
project_root = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, project_root)

if __name__ == "__main__":
    dashboard_path = os.path.join(project_root, "dashboard.py")
    subprocess.run([sys.executable, "-m", "streamlit", "run", dashboard_path])