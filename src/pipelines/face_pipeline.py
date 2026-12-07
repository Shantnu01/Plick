# dlib is lib gives recognitization models for face detection tools and open recognition -> dlib uses resnet based model
import dlib
import numpy as np
from PIL import Image
import face_recognition_models
import streamlit as st

from src.database.db import find_class_students


# load and cache dlib models (used in get_face_embedding)
@st.cache_resource
def load_dlib_models():
    detector = dlib.get_frontal_face_detector()
    sp = dlib.shape_predictor(
        face_recognition_models.pose_predictor_model_location()
    )
    facerec = dlib.face_recognition_model_v1(
        face_recognition_models.face_recognition_model_location()
    )
    return detector, sp, facerec


# shrink big photos so dlib stays fast (used in get_face_embedding)
def resize_image(image_np, max_width=1280):
    h, w = image_np.shape[:2]
    if w <= max_width:
        return image_np
    new_h = int(h * (max_width / w))
    img = Image.fromarray(image_np).resize((max_width, new_h))
    return np.array(img)


# get 128d embeddings for all faces in a photo (used in predict_attendance, faceid)
def get_face_embedding(image_np):
    image_np = resize_image(image_np)
    detector, sp, facerec = load_dlib_models()

    faces = detector(image_np, 1)
    encoding = []

    for face in faces:
        shape = sp(image_np, face)
        face_descriptor = facerec.compute_face_descriptor(image_np, shape, 1)
        encoding.append(np.array(face_descriptor, dtype=np.float32))

    return encoding


# accept closest match if under threshold and not tied (used in predict_attendance, faceid)
def match_face(candidates, threshold=0.55):
    if not candidates:
        return None
    best = candidates[0]
    if best["distance"] > threshold:
        return None
    if len(candidates) > 1 and (candidates[1]["distance"] - best["distance"]) < 0.05:
        return None
    return best


# mark attendance from 1 or more class photos (used in teacher attendance)
def predict_attendance(images, student_class, section, subject_id):
    if not isinstance(images, list):
        images = [images]

    all_embeddings = []
    for image_np in images:
        all_embeddings.extend(get_face_embedding(image_np))

    if not all_embeddings:
        return []

    rows = find_class_students(all_embeddings, student_class, section, subject_id)

    # group top-2 results by face_index
    grouped = {}
    for row in rows:
        grouped.setdefault(row["face_index"], []).append(row)

    # keep lowest distance per student across multiple photos
    best_by_student = {}
    for candidates in grouped.values():
        match = match_face(candidates)
        if match:
            sid = match["student_id"]
            if sid not in best_by_student or match["distance"] < best_by_student[sid]["distance"]:
                best_by_student[sid] = match

    return list(best_by_student.keys())
