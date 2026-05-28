import os
import numpy as np
from sentence_transformers import SentenceTransformer
from python.app.config import load_system_config

# Singleton pattern for the SentenceTransformer model
_model = None

def get_embedding_model():
    global _model
    if _model is None:
        config = load_system_config()
        model_name = config.get("embedding_model", "BAAI/bge-small-en-v1.5")
        print(f"Loading embedding model '{model_name}' into memory...")
        # Force CPU/GPU locally
        _model = SentenceTransformer(model_name)
    return _model

def generate_embedding(text: str) -> np.ndarray:
    model = get_embedding_model()
    # Normalize embeddings to get direct dot-product cosine similarity
    embedding = model.encode(text, normalize_embeddings=True)
    return embedding

def get_or_create_candidate_embedding(candidate_id: str, text: str, force_recompute: bool = False) -> np.ndarray:
    embedding_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/embeddings"))
    os.makedirs(embedding_dir, exist_ok=True)
    file_path = os.path.join(embedding_dir, f"{candidate_id}.npy")

    if not force_recompute and os.path.exists(file_path):
        try:
            return np.load(file_path)
        except Exception as e:
            print(f"Error loading cached embedding for {candidate_id}: {e}. Recomputing...")

    embedding = generate_embedding(text)
    np.save(file_path, embedding)
    print(f"Saved candidate embedding for {candidate_id} to {file_path}")
    return embedding

def get_or_create_jd_embedding(jd_name: str, text: str, force_recompute: bool = False) -> np.ndarray:
    embedding_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../data/embeddings"))
    os.makedirs(embedding_dir, exist_ok=True)
    file_path = os.path.join(embedding_dir, f"jd_{jd_name}.npy")

    if not force_recompute and os.path.exists(file_path):
        try:
            return np.load(file_path)
        except Exception as e:
            print(f"Error loading cached embedding for JD {jd_name}: {e}. Recomputing...")

    embedding = generate_embedding(text)
    np.save(file_path, embedding)
    print(f"Saved JD embedding for {jd_name} to {file_path}")
    return embedding
