import faiss
import numpy as np

from src.models.policy import PolicySnapshot
from src.models.scan import ScanObservation

class DecisionService:
    def __init__(self):
        # Real FAISS L2 distance index for matching 512-dim fingerprint embeddings
        self.dimension = 512
        self.index = faiss.IndexFlatL2(self.dimension)
        # Store metadata mapping if vectors are pushed
        self.metadata = []

    def build_decision(self, observations: list[ScanObservation], policy: PolicySnapshot) -> dict:
        if not observations:
            return {
                "confidence": 0.0,
                "urgency": 0.0,
                "attack_type": "none",
                "summary": "No suspicious distribution found in the current scan.",
                "attribution": None,
            }

        peak_similarity = max(obs.similarity_score for obs in observations)
        peak_watermark = max(obs.watermark_match_score for obs in observations)
        confidence = round((peak_similarity * 0.55) + (peak_watermark * 0.45), 3)
        urgency = round(min(1.0, confidence + (0.08 * len(observations))), 3)
        highest = max(observations, key=lambda item: item.watermark_match_score)
        return {
            "confidence": confidence,
            "urgency": urgency,
            "attack_type": "redistributed_clip" if len(observations) > 1 else "single_upload",
            "summary": f"Detected {len(observations)} suspicious observations across {len({o.platform for o in observations})} platforms.",
            "attribution": f"Likely leak path anchored at {highest.source_reference}",
            "policy_threshold": policy.confidence_threshold,
        }
