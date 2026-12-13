# save_rf_model.py
import os
import pickle
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score

# -----------------------------
# CONFIG
# -----------------------------
DATA_PATH = "data/Sleep_health_and_lifestyle_dataset.csv"
MODEL_DIR = "models"
os.makedirs(MODEL_DIR, exist_ok=True)

# -----------------------------
# LOAD DATA
# -----------------------------
df = pd.read_csv(DATA_PATH)
print("Columns in dataset:", df.columns)

# -----------------------------
# SELECT 4 FEATURE COLUMNS
# -----------------------------
features_cols = ['sleep_duration', 'heart_rate', 'physical_activity_level', 'stress_level']
df = df[features_cols]

# -----------------------------
# CREATE TARGET LABEL
# -----------------------------
# We'll use 'stress_level' as proxy for stability
def stability_label(row):
    # stress_level: lower is more stable, higher is less stable
    stress = row['stress_level']
    if stress >= 4:
        return 0  # At Risk
    elif stress == 3:
        return 1  # Moderate
    else:
        return 2  # Stable

df['stability_label'] = df.apply(stability_label, axis=1)

# -----------------------------
# FEATURES AND TARGET
# -----------------------------
X = df[features_cols].values
y = df['stability_label'].values

# -----------------------------
# TRAIN / TEST SPLIT
# -----------------------------
X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)

# -----------------------------
# TRAIN RANDOM FOREST
# -----------------------------
rf_model = RandomForestClassifier(n_estimators=200, random_state=42)
rf_model.fit(X_train, y_train)

# Evaluate
y_pred = rf_model.predict(X_test)
acc = accuracy_score(y_test, y_pred)
print(f"Behavior Model Test Accuracy: {acc*100:.2f}%")

# -----------------------------
# SAVE MODEL
# -----------------------------
rf_path = os.path.join(MODEL_DIR, "rf_model.pkl")
with open(rf_path, "wb") as f:
    pickle.dump(rf_model, f, protocol=4)

print(f"Random Forest behavior model saved successfully at {rf_path}")
