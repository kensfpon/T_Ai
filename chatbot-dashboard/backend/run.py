#!/usr/bin/env python
"""
RAG Backend Startup Script (Python cross-platform alternative)
"""

import os
import sys
import subprocess
import shutil

def main():
    print("[START] Starting RAG Chatbot Backend...")
    
    # Create .env if it doesn't exist
    if not os.path.exists(".env"):
        print("[ENV] Creating .env file from template...")
        if os.path.exists(".env.example"):
            shutil.copy(".env.example", ".env")
            print("[WARNING] Please configure .env with your settings (API keys, database URL)")
        else:
            print("[WARNING] .env.example not found")
    
    # Create necessary directories
    os.makedirs("uploads", exist_ok=True)
    os.makedirs("data/chroma_db", exist_ok=True)
    
    print("[DEP] Installing dependencies...")
    subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=False)
    
    print("[OK] Starting FastAPI server on http://localhost:8000")
    subprocess.run([
        sys.executable, "-m", "uvicorn",
        "main:app",
        "--reload",
        "--host", "0.0.0.0",
        "--port", "8000"
    ])


if __name__ == "__main__":
    main()
