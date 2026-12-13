import os
import pickle
import pandas as pd
import numpy as np

from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import Embedding, GlobalAveragePooling1D, Dense, Dropout
from tensorflow.keras.preprocessing.text import Tokenizer
from tensorflow.keras.preprocessing.sequence import pad_sequences
from tensorflow.keras.utils import to_categorical
from sklearn.model_selection import train_test_split

DATASET_PATH = "data/text_dataset.csv"
MODEL_DIR = "models/text_model"

MAX_WORDS = 10000
MAX_LEN = 100
EPOCHS = 10

os.makedirs(MODEL_DIR, exist_ok=True)

df = pd.read_csv(DATASET_PATH)

texts = df["text"].astype(str).tolist()

label_map = {"negative": 0, "neutral": 1, "positive": 2}
labels = df["airline_sentiment"].map(label_map).values
labels = to_categorical(labels, num_classes=3)

tokenizer = Tokenizer(num_words=MAX_WORDS, oov_token="<OOV>")
tokenizer.fit_on_texts(texts)

sequences = tokenizer.texts_to_sequences(texts)
X = pad_sequences(sequences, maxlen=MAX_LEN)

X_train, X_test, y_train, y_test = train_test_split(
    X, labels, test_size=0.2, random_state=42
)

model = Sequential([
    Embedding(MAX_WORDS, 128, input_length=MAX_LEN),
    GlobalAveragePooling1D(),
    Dense(64, activation="relu"),
    Dropout(0.3),
    Dense(3, activation="softmax")
])

model.compile(
    optimizer="adam",
    loss="categorical_crossentropy",
    metrics=["accuracy"]
)

model.fit(X_train, y_train, epochs=EPOCHS, validation_data=(X_test, y_test))

model.save(f"{MODEL_DIR}/text_model.h5")

with open(f"{MODEL_DIR}/tokenizer.pkl", "wb") as f:
    pickle.dump(tokenizer, f)

print("✅ Kaggle-trained model saved")
