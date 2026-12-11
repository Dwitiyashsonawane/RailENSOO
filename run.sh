#!/usr/bin/env bash
set -e
echo "===================================================================="
echo "RAILENSO INTELLIGENCE - Climate-Aware Coal Supply Chain Intelligence"
echo "===================================================================="
echo ""

if [ ! -f "models/risk_model.pkl" ]; then
    echo "Base climate-railway model not found. Generating data and training XGBoost model..."
    python src/generate_demo_data.py
    python src/train.py
fi

if [ ! -f "data/railenso.db" ]; then
    echo "Initializing SQLite coal supply-chain database..."
    python src/db/seed_coal_network.py
fi

echo "Starting RailENSO Intelligence API and Web Platform on http://localhost:8000 ..."
python -m uvicorn app.api:app --host 0.0.0.0 --port 8000
