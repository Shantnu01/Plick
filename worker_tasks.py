import io
import numpy as np
from PIL import Image, ImageOps

from src.database.db import find_student_by_face, get_student_by_username
from src.pipelines.face_pipeline import get_face_embedding, match_face, predict_attendance
from src.pipelines.voice_pipeline import get_voice_embedding, is_audio_valid, process_bulk_audio


# decode image bytes with EXIF orientation fix (used by face jobs)
def _bytes_to_rgb(photo_bytes):
    img = ImageOps.exif_transpose(Image.open(io.BytesIO(photo_bytes))).convert("RGB")
    return np.array(img)


# background job for classroom photo scan (run by rq worker)
def run_face_scan_job(photo_bytes_list, student_class, section, subject_id):
    images = [_bytes_to_rgb(b) for b in photo_bytes_list]
    return predict_attendance(images, student_class, section, subject_id)


# background job for classroom voice scan (run by rq worker)
def run_voice_scan_job(audio_bytes, student_class, section, subject_id):
    return process_bulk_audio(audio_bytes, student_class, section, subject_id)


# background job for student faceid login (run by rq worker)
def run_faceid_login_job(photo_bytes):
    img = _bytes_to_rgb(photo_bytes)
    faces = get_face_embedding(img)
    if len(faces) == 0:
        return "warn", "Face not found. Ensure good lighting and face the camera."
    if len(faces) > 1:
        return "warn", "Multiple faces found. Only one person should be in frame."

    candidates = find_student_by_face(faces[0])
    student = match_face(candidates, threshold=0.62)
    if not student:
        if not candidates:
            return "not_found", "Face not recognized! No matching student found."
        best_dist = candidates[0]["distance"]
        if best_dist <= 0.62 and len(candidates) > 1:
            return "not_found", f"Ambiguous match (distance {best_dist:.2f}) — duplicate face account detected."
        return "not_found", f"Face not recognized! Closest distance: {best_dist:.2f} (max allowed: 0.62)."

    full_student = get_student_by_username(student["username"]) or student
    return "ok", full_student


# background job to extract 1 student face embedding (run by rq worker)
def run_face_embed_job(photo_bytes):
    img = _bytes_to_rgb(photo_bytes)
    faces = get_face_embedding(img)
    if len(faces) != 1:
        return False, "Please show exactly 1 face in the photo."
    return True, faces[0].tolist()


# background job to extract 1 student voice embedding (run by rq worker)
def run_voice_embed_job(audio_bytes):
    if not is_audio_valid(audio_bytes, max_seconds=10):
        return False, "Voice recording must be 10 seconds or less."
    emb = get_voice_embedding(audio_bytes)
    if emb is None:
        return False, "Could not process voice recording. Try again."
    return True, emb


# background job for student registration biometrics (run by rq worker)
def run_student_biometrics_job(photo_bytes, audio_bytes):
    ok_face, face_res = run_face_embed_job(photo_bytes)
    if not ok_face:
        return False, face_res
    ok_voice, voice_res = run_voice_embed_job(audio_bytes)
    if not ok_voice:
        return False, voice_res
    return True, (face_res, voice_res)
