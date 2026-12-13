import cv2
import os

# -----------------------------
# Paths
# -----------------------------
INPUT_DIR = "data/dataset"
OUTPUT_DIR = "data/dataset_faces"

os.makedirs(OUTPUT_DIR, exist_ok=True)

# Load Haar Cascade
face_cascade = cv2.CascadeClassifier(
    cv2.data.haarcascades + "haarcascade_frontalface_default.xml"
)

IMG_SIZE = 48

# -----------------------------
# Process Each Emotion Folder
# -----------------------------
for emotion in os.listdir(INPUT_DIR):
    input_emotion_path = os.path.join(INPUT_DIR, emotion)
    output_emotion_path = os.path.join(OUTPUT_DIR, emotion)

    os.makedirs(output_emotion_path, exist_ok=True)

    for img_name in os.listdir(input_emotion_path):
        img_path = os.path.join(input_emotion_path, img_name)

        img = cv2.imread(img_path)
        if img is None:
            continue

        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        faces = face_cascade.detectMultiScale(
            gray,
            scaleFactor=1.3,
            minNeighbors=5
        )

        for (x, y, w, h) in faces:
            face = gray[y:y+h, x:x+w]
            face = cv2.resize(face, (IMG_SIZE, IMG_SIZE))

            save_path = os.path.join(output_emotion_path, img_name)
            cv2.imwrite(save_path, face)
            break  # save only first detected face

print("✅ Face preprocessing completed successfully!")
