#!/bin/bash
# Klik dua kali file ini (macOS) untuk membuka aplikasi Cetak Faktur di browser.
cd "$(dirname "$0")"
.venv/bin/streamlit run app.py
