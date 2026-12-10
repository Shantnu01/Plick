import io
import os
import urllib.request
import numpy as np
import sherpa_onnx
import soundfile as sf
import streamlit as st

from src.database.teacher_db import find_class_students_by_voice
from src.pipelines.face_pipeline import match_face

MODEL_PATH = "models/wespeaker_en_voxceleb_resnet34.onnx"
MODEL_URL = "https://github.com/k2-fsa/sherpa-onnx/releases/download/speaker-recongition-models/wespeaker_en_voxceleb_resnet34.onnx"


# load and cache sherpa-onnx speaker extractor (used in embed_samples)
@st.cache_resource
def load_voice_encoder():
    if not os.path.exists(MODEL_PATH):
        os.makedirs(os.path.dirname(MODEL_PATH), exist_ok=True)
        urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)

    config = sherpa_onnx.SpeakerEmbeddingExtractorConfig(
        model=MODEL_PATH,
        num_threads=1,
        provider="cpu",
    )
    return sherpa_onnx.SpeakerEmbeddingExtractor(config)


# check audio length is within max_seconds (used in student_screen.py, teacher_screen.py)
def is_audio_valid(audio_bytes, max_seconds=10):
    try:
        samples, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
        return (len(samples) / sr) <= max_seconds
    except Exception:
        return False


# extract L2-normalized 256d voice vector from audio samples (used in get_voice_embedding, process_bulk_audio)
def embed_samples(samples, sr):
    if samples.ndim > 1:
        samples = samples[:, 0]  # convert stereo -> mono
    extractor = load_voice_encoder()
    stream = extractor.create_stream()
    stream.accept_waveform(sample_rate=sr, waveform=samples)
    stream.input_finished()
    vec = np.array(extractor.compute(stream), dtype=np.float32)
    norm = np.linalg.norm(vec)
    return (vec / norm) if norm > 0 else vec


# get 256d voice embedding list from wav bytes (used in student_screen.py)
def get_voice_embedding(audio_bytes):
    try:
        samples, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
        if samples.ndim > 1:
            samples = samples[:, 0]
        # trim leading/trailing silence if speech chunks are found
        chunks = split_speech_segments(samples, sr, min_sec=0.5)
        active = np.concatenate(chunks) if chunks else samples
        return embed_samples(active, sr).tolist()
    except Exception:
        st.error("Voice recognition error. Please try again.")
        return None


# split non-silent speech chunks with a 300ms silence bridge (used in process_bulk_audio)
def split_speech_segments(samples, sr, min_sec=0.8, energy_thresh=0.005, max_silence_sec=0.3):
    win = int(sr * 0.1)  # 100ms chunks
    if win <= 0:
        return []
    max_silent_wins = int(max_silence_sec / 0.1)
    segments = []
    start = None
    silent_count = 0

    for i in range(0, len(samples), win):
        rms = np.sqrt(np.mean(samples[i:i + win] ** 2))
        if rms >= energy_thresh:
            if start is None:
                start = i
            silent_count = 0
        elif start is not None:
            silent_count += 1
            if silent_count > max_silent_wins:
                end = i - (silent_count - 1) * win
                if (end - start) >= int(sr * min_sec):
                    segments.append(samples[start:end])
                start = None
                silent_count = 0

    if start is not None and (len(samples) - start) >= int(sr * min_sec):
        segments.append(samples[start:])
    return segments


# batch match all speakers in a class voice recording (used in teacher_screen.py)
def process_bulk_audio(audio_bytes, student_class, section, subject_id, threshold=0.50):
    try:
        samples, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
        if samples.ndim > 1:
            samples = samples[:, 0]

        chunks = split_speech_segments(samples, sr)
        if not chunks:
            if len(samples) >= int(sr * 0.3):
                chunks = [samples]  # fallback to full clip if mic volume was low
            else:
                return []

        embeddings = [embed_samples(chunk, sr) for chunk in chunks]
        rows = find_class_students_by_voice(embeddings, student_class, section, subject_id)

        grouped = {}
        for row in rows:
            grouped.setdefault(row["seg_index"], []).append(row)

        present_ids = set()
        for candidates in grouped.values():
            match = match_face(candidates, threshold=threshold)
            if match:
                present_ids.add(match["student_id"])

        return list(present_ids)
    except Exception:
        st.error("Voice processing error. Please try again.")
        return []
