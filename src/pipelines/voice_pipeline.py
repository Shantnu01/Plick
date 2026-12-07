# Resemblyzer is a Python library that uses a pretrained deep learning model to generate 256-dimensional voice embeddings representing a speaker's vocal characteristics.
from resemblyzer  import VoiceEncoder,preprocess_wav
import  numpy as np
# Instead of saving it to disk and reading it again, you can process it directly from memory using io.BytesIO().
import io
#used for audio processing and audio feature exctraction
import librosa

import streamlit as st



@st.cache_resource
def load_voice_encoder():
  # VoiceEncoder()->Loads the pretrained model
  return VoiceEncoder()


# check audio length is within max_seconds (used in screens/student_screen.py)
def is_audio_valid(audio_bytes, max_seconds=10):
  try:
    audio, sr = librosa.load(io.BytesIO(audio_bytes), sr=16000)
    return (len(audio) / sr) <= max_seconds
  except Exception:
    return False


def get_voice_embedding(audio_bytes):
  try:
    encoder =load_voice_encoder()

    audio, sr =librosa.load(io.BytesIO(audio_bytes),sr=16000)

#  preprocess_wav()	Prepares and cleans the audio
    wav =preprocess_wav(audio)
  # embed_utterance()	Generates the speaker embedding
    embedding=encoder.embed_utterance(wav)

    return embedding.tolist()
  except Exception as e:
    st.error("Voice Recog Error!")
    return None


def identify_speaker(new_embedding,candidate_dict,threshold=0.65):
    if new_embedding is None or not candidate_dict:
      return None,0.0

    best_sid=None
    best_score=-1.0

    for sid,stored_embedding in candidate_dict.items():
      if stored_embedding:
        sim=np.dot(new_embedding,stored_embedding)

        if sim>best_score:
          best_score=sim
          best_sid=sid

    if best_score>=threshold:
      return best_sid ,best_score

    return None ,best_score

def process_bulk_audio(audio_bytes, candidates_dict, threshold=0.65):
    try:
      encoder=load_voice_encoder()

      audio,sr =librosa.load(io.BytesIO(audio_bytes), sr=16000)
      # The function detects the non-silent portions and returns their starting and ending sample indices.
      segments=librosa.effects.split(audio,top_db=30)

      results={}

      for start ,end in segments:

        if (end-start)<sr*0.5:
          continue

        segment_audio = audio[start:end]
        wav=preprocess_wav(segment_audio)
        embedding=encoder.embed_utterance(wav)

        sid,score = identify_speaker(embedding, candidates_dict, threshold)

        if sid:
          if sid not in results or score >results[sid]:
            results[sid]=score

      return results
    except Exception as e:
      st.error('Bulk process  error')
      return {}
    
    
    






