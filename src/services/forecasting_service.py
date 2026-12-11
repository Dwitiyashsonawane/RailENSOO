"""
forecasting_service.py
Inventory & Demand Analytics with baseline Moving Average, Linear/Ridge Regression,
and Random Forest forecasting evaluated with MAE, RMSE, and MAPE.
Models are trained separately and persisted to models/inventory_forecast.pkl so
dashboard page loads never retrain on the fly.
"""

import os
from typing import Any, Dict, List, Optional

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.metrics import mean_absolute_error, mean_squared_error

from src.db.database import BASE_DIR, DatabaseManager, get_db

FORECAST_ARTIFACT_PATH = os.path.join(BASE_DIR, "models", "inventory_forecast.pkl")


def _build_supervised_features(df: pd.DataFrame) -> pd.DataFrame:
    """Constructs lag & rolling features for daily coal consumption forecasting."""
    out = df.sort_values("period_date").copy()
    out["lag_1"] = out["coal_consumed_tonnes"].shift(1)
    out["lag_2"] = out["coal_consumed_tonnes"].shift(2)
    out["lag_3"] = out["coal_consumed_tonnes"].shift(3)
    out["roll_mean_7"] = out["coal_consumed_tonnes"].rolling(7).mean().shift(1)
    out["roll_std_7"] = out["coal_consumed_tonnes"].rolling(7).std().shift(1).fillna(0.0)
    dt = pd.to_datetime(out["period_date"])
    out["day_of_week"] = dt.dt.dayofweek
    out["month"] = dt.dt.month
    return out.dropna().reset_index(drop=True)


def train_and_save_forecast_models(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    """Offline training pipeline for plant consumption forecasting models."""
    db = db or get_db()
    rows = db.query_all(
        """
        SELECT pc.plant_id, pc.period_date, pc.coal_consumed_tonnes, pc.expected_requirement_tonnes,
               pp.installed_capacity_mw
        FROM plant_consumption pc
        JOIN power_plants pp ON pp.plant_id = pc.plant_id
        ORDER BY pc.plant_id, pc.period_date
        """
    )
    df = pd.DataFrame(rows)
    if df.empty:
        raise ValueError("No plant_consumption records available for forecasting training.")

    feature_cols = ["lag_1", "lag_2", "lag_3", "roll_mean_7", "roll_std_7", "day_of_week", "month", "installed_capacity_mw"]
    train_parts = []
    test_parts = []
    for pid, grp in df.groupby("plant_id"):
        feat_df = _build_supervised_features(grp)
        if len(feat_df) < 25:
            continue
        split_idx = int(len(feat_df) * 0.8)
        train_parts.append(feat_df.iloc[:split_idx])
        test_parts.append(feat_df.iloc[split_idx:])

    train_df = pd.concat(train_parts, ignore_index=True)
    test_df = pd.concat(test_parts, ignore_index=True)

    X_train, y_train = train_df[feature_cols], train_df["coal_consumed_tonnes"]
    X_test, y_test = test_df[feature_cols], test_df["coal_consumed_tonnes"]

    # 1. Baseline: 7-day Moving Average
    y_pred_ma = test_df["roll_mean_7"].values

    # 2. Linear / Ridge Regression
    ridge = Ridge(alpha=1.0)
    ridge.fit(X_train, y_train)
    y_pred_ridge = ridge.predict(X_test)

    # 3. Random Forest Regressor
    rf = RandomForestRegressor(n_estimators=80, max_depth=8, random_state=42, n_jobs=-1)
    rf.fit(X_train, y_train)
    y_pred_rf = rf.predict(X_test)

    def _metrics(y_true, y_hat) -> Dict[str, float]:
        mae = float(mean_absolute_error(y_true, y_hat))
        rmse = float(np.sqrt(mean_squared_error(y_true, y_hat)))
        mape = float(np.mean(np.abs((y_true - y_hat) / np.maximum(y_true, 1.0))) * 100.0)
        return {"mae": round(mae, 1), "rmse": round(rmse, 1), "mape_pct": round(mape, 2)}

    eval_summary = {
        "moving_average_7d": _metrics(y_test, y_pred_ma),
        "ridge_regression": _metrics(y_test, y_pred_ridge),
        "random_forest": _metrics(y_test, y_pred_rf),
    }

    best_model_name = min(eval_summary.keys(), key=lambda k: eval_summary[k]["rmse"])
    artifact = {
        "feature_cols": feature_cols,
        "ridge": ridge,
        "random_forest": rf,
        "best_model_name": best_model_name,
        "evaluation": eval_summary,
        "train_samples": len(train_df),
        "test_samples": len(test_df),
    }
    os.makedirs(os.path.dirname(FORECAST_ARTIFACT_PATH), exist_ok=True)
    joblib.dump(artifact, FORECAST_ARTIFACT_PATH)
    return eval_summary


def _load_forecast_artifact(db: Optional[DatabaseManager] = None) -> Dict[str, Any]:
    if not os.path.exists(FORECAST_ARTIFACT_PATH):
        train_and_save_forecast_models(db)
    return joblib.load(FORECAST_ARTIFACT_PATH)


def get_inventory_demand_analytics(
    plant_id: Optional[str] = None,
    horizon_days: int = 14,
    model_choice: str = "ridge_regression",
    db: Optional[DatabaseManager] = None,
) -> Dict[str, Any]:
    db = db or get_db()
    artifact = _load_forecast_artifact(db)

    plants = db.query_all(
        """
        SELECT pp.*, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days, ci.inventory_status
        FROM power_plants pp
        JOIN coal_inventory ci ON ci.plant_id = pp.plant_id AND ci.is_latest = 1
        ORDER BY ci.coverage_days ASC
        """
    )
    if not plants:
        return {"plants": [], "selected_plant": None}

    if plant_id is not None and not any(p["plant_id"] == plant_id for p in plants):
        raise ValueError(f"Power plant {plant_id} not found")
    selected = next((p for p in plants if p["plant_id"] == plant_id), plants[0])
    pid = selected["plant_id"]

    history_rows = db.query_all(
        """
        SELECT ci.observation_date AS date, ci.stock_tonnes, ci.incoming_tonnes, ci.coverage_days,
               pc.coal_consumed_tonnes, pc.expected_requirement_tonnes, pc.plf_pct
        FROM coal_inventory ci
        JOIN plant_consumption pc ON pc.plant_id = ci.plant_id AND pc.period_date = ci.observation_date
        WHERE ci.plant_id = ?
        ORDER BY ci.observation_date ASC
        """,
        (pid,),
    )

    df_hist = pd.DataFrame(history_rows)
    feat_df = _build_supervised_features(
        df_hist.rename(columns={"date": "period_date"}).assign(installed_capacity_mw=selected["installed_capacity_mw"])
    )

    feature_cols = artifact["feature_cols"]
    # Historical backtest fitted vs actual on last 18 test points
    backtest = []
    if not feat_df.empty:
        tail = feat_df.tail(18).copy()
        if model_choice == "random_forest":
            preds = artifact["random_forest"].predict(tail[feature_cols])
        elif model_choice == "moving_average_7d":
            preds = tail["roll_mean_7"].values
        else:
            preds = artifact["ridge"].predict(tail[feature_cols])

        for (_, row), p_val in zip(tail.iterrows(), preds):
            backtest.append({
                "date": row["period_date"],
                "actual_tonnes": round(float(row["coal_consumed_tonnes"]), 0),
                "predicted_tonnes": round(float(max(0.0, p_val)), 0),
                "series_type": "Historical Backtest",
            })

    # Iterative forward forecast (distinguishing Historical | Forecast | Scenario assumption)
    horizon_days = max(7, min(30, int(horizon_days)))
    recent_cons = [float(x) for x in df_hist["coal_consumed_tonnes"].tail(7).tolist()]
    last_date = pd.to_datetime(df_hist["date"].iloc[-1])
    running_stock = float(selected["stock_tonnes"])
    avg_incoming = float(df_hist["incoming_tonnes"].tail(14).mean())

    forecast_series = []
    for step in range(1, horizon_days + 1):
        f_date = last_date + pd.Timedelta(days=step)
        roll_7 = float(np.mean(recent_cons[-7:]))
        std_7 = float(np.std(recent_cons[-7:]))
        row_vec = pd.DataFrame([{
            "lag_1": recent_cons[-1],
            "lag_2": recent_cons[-2],
            "lag_3": recent_cons[-3],
            "roll_mean_7": roll_7,
            "roll_std_7": std_7,
            "day_of_week": f_date.dayofweek,
            "month": f_date.month,
            "installed_capacity_mw": selected["installed_capacity_mw"],
        }])[feature_cols]

        if model_choice == "random_forest":
            pred_cons = float(artifact["random_forest"].predict(row_vec)[0])
        elif model_choice == "moving_average_7d":
            pred_cons = roll_7
        else:
            pred_cons = float(artifact["ridge"].predict(row_vec)[0])

        pred_cons = max(selected["daily_consumption_tonnes"] * 0.75, pred_cons)
        running_stock = max(0.0, running_stock + avg_incoming - pred_cons)
        proj_days = round(running_stock / max(pred_cons, 1.0), 2)

        forecast_series.append({
            "date": f_date.strftime("%Y-%m-%d"),
            "predicted_consumption_tonnes": round(pred_cons, 0),
            "assumed_incoming_tonnes": round(avg_incoming, 0),
            "projected_stock_tonnes": round(running_stock, 0),
            "projected_coverage_days": proj_days,
            "series_type": "Forecast",
        })
        recent_cons.append(pred_cons)

    return {
        "plants": [
            {
                "plant_id": p["plant_id"],
                "name": p["name"],
                "state": p["state"],
                "stock_tonnes": p["stock_tonnes"],
                "daily_consumption_tonnes": p["daily_consumption_tonnes"],
                "incoming_tonnes": p["incoming_tonnes"],
                "coverage_days": p["coverage_days"],
                "inventory_status": p["inventory_status"],
                "projected_shortage_tpd": max(0.0, round(p["daily_consumption_tonnes"] - p["incoming_tonnes"], 0)),
            }
            for p in plants
        ],
        "selected_plant": selected,
        "historical_90d": history_rows,
        "backtest_actual_vs_predicted": backtest,
        "forecast_series": forecast_series,
        "model_evaluation": artifact["evaluation"],
        "selected_model": model_choice,
        "recommended_model": artifact["best_model_name"],
        "methodology_note": (
            "Forecasts are generated by pre-trained offline regression models (Moving Average baseline, "
            "Ridge Regression, Random Forest) evaluated on an 80/20 chronological split. Projected stock "
            "assumes continuation of the trailing 14-day incoming rake average (Scenario Assumption)."
        ),
    }
