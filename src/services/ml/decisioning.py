"""
Misuse Risk Scoring Engine

Implements AegisGuard++ Decision Layer (Section 6.5) which:
1. Estimates infringement confidence from multimodal evidence
2. Classifies as likely authorized vs suspicious vs unauthorized usage
3. Computes severity (urgency) based on propagation and confidence

Evidence signals evaluated (README Section 8):
- visual_similarity: Image/frame matching confidence (0-1)
- ocr_overlap: OCR text extraction match (0-1)
- watermark_score: Watermark recoverability (0-1)
- source_trust: Source reputation (0-1, inverse penalty applied)
- propagation_speed: Spread velocity (0-1)

Risk Formula (README Section 5.3):
    risk = 0.35*visual + 0.20*ocr + 0.20*watermark + 0.15*propagation + 0.10*(1-trust)

Classification (README Example Outputs):
    risk >= 0.75: Unauthorized (strong evidence of misuse)
    0.45 <= risk < 0.75: Suspicious (high likelihood, missing policy match/trust)
    risk < 0.45: Authorized (expected use or weak evidence)
"""

import faiss
import numpy as np
import logging
from datetime import datetime

from src.models.policy import PolicySnapshot
from src.models.scan import ScanObservation

logger = logging.getLogger(__name__)


class DecisionService:
    """Decision Layer: Evidence fusion and misuse risk scoring."""

    def __init__(self):
        # Real FAISS L2 distance index for matching 512-dim fingerprint embeddings
        self.dimension = 512
        self.index = faiss.IndexFlatL2(self.dimension)
        self.metadata = []

    def build_decision(self, observations: list[ScanObservation], policy: PolicySnapshot) -> dict:
        """
        Build comprehensive decision from scan observations.
        
        Evaluates all observations and computes:
        - infringement_confidence: Overall misuse likelihood
        - urgency_score: Response priority
        - attack_type: Category of misuse (single_upload, redistributed_clip, etc.)
        - summary: Human-readable finding
        - attribution: Likely origin hypothesis
        
        Args:
            observations: List of ScanObservation objects (candidates found)
            policy: Active policy for thresholds
            
        Returns:
            Decision dictionary with all scoring details
        """
        if not observations:
            return {
                "confidence": 0.0,
                "urgency": 0.0,
                "attack_type": "none",
                "summary": "No suspicious distribution found in the current scan.",
                "attribution": None,
                "policy_threshold": policy.confidence_threshold,
            }

        logger.info("[DecisionService] Building decision from %d observations", len(observations))
        
        # Extract individual signals
        peak_similarity = max(obs.similarity_score for obs in observations)
        peak_ocr = max(obs.ocr_overlap_score for obs in observations)
        peak_watermark = max(obs.watermark_match_score for obs in observations)
        unique_platforms = len({o.platform for o in observations})
        
        # Compute confidence using weighted risk formula (README Section 5.3)
        # Note: source_trust = 1.0 by default for unknown sources (conservative penalty)
        source_trust = 0.0  # Unknown source default: no trust
        propagation_speed = min(1.0, len(observations) / 5.0)  # 5+ obs = max propagation signal
        
        risk_score = (
            0.35 * peak_similarity
            + 0.20 * peak_ocr
            + 0.20 * peak_watermark
            + 0.15 * propagation_speed
            + 0.10 * (1.0 - source_trust)
        )
        
        confidence = min(1.0, risk_score)
        
        # Classify findings
        if risk_score >= 0.75:
            classification = "unauthorized"
            severity = "high"
        elif risk_score >= 0.45:
            classification = "suspicious"
            severity = "medium"
        else:
            classification = "authorized"
            severity = "low"
        
        # Urgency combines confidence with propagation (more copies = more urgent)
        urgency = min(1.0, confidence + (0.08 * len(observations)))
        
        # Determine attack type
        if len(observations) > 1 and unique_platforms > 1:
            attack_type = "cross_platform_distribution"
        elif len(observations) > 1:
            attack_type = "redistributed_clip"
        else:
            attack_type = "single_upload"
        
        # Build summary
        summary = (
            f"Detected {len(observations)} suspicious observations across "
            f"{unique_platforms} platform(s). "
            f"Peak similarity: {peak_similarity:.2%}, "
            f"Watermark match: {peak_watermark:.2%}"
        )
        
        # Attribution hypothesis (likely leak path)
        highest = max(observations, key=lambda item: float(item.watermark_match_score))
        attribution = f"Likely leak path anchored at {highest.source_reference}"
        
        logger.info(
            "[DecisionService] Decision: classification=%s urgency=%.3f confidence=%.3f",
            classification, urgency, confidence
        )
        
        return {
            "confidence": round(confidence, 4),
            "urgency": round(urgency, 4),
            "classification": classification,
            "severity": severity,
            "attack_type": attack_type,
            "summary": summary,
            "attribution": attribution,
            "policy_threshold": policy.confidence_threshold,
            "platforms_affected": unique_platforms,
            "total_observations": len(observations),
            "peak_similarity": round(peak_similarity, 4),
            "peak_ocr_overlap": round(peak_ocr, 4),
            "peak_watermark": round(peak_watermark, 4),
            "propagation_speed": round(propagation_speed, 4),
            "timestamp": datetime.utcnow().isoformat(),
        }

    def score_evidence_multimodal(self, evidence_signals: dict) -> dict:
        """
        Score multimodal evidence combination.
        
        Evidence signals can include:
        - visual_similarity: Direct visual match (0-1)
        - ocr_overlap: Text content match (0-1)
        - watermark_score: Watermark recovery confidence (0-1)
        - source_trust: Source reputation (0-1)
        - propagation_speed: Temporal spread (0-1)
        - policy_mismatch: Does source violate rights policy? (bool)
        
        Returns comprehensive signal analysis.
        """
        visual = evidence_signals.get("visual_similarity", 0.0)
        ocr = evidence_signals.get("ocr_overlap", 0.0)
        watermark = evidence_signals.get("watermark_score", 0.0)
        source_trust = evidence_signals.get("source_trust", 0.0)
        propagation = evidence_signals.get("propagation_speed", 0.0)
        policy_mismatch = evidence_signals.get("policy_mismatch", False)
        
        # Apply weights (README Section 5.3)
        risk = (
            0.35 * visual
            + 0.20 * ocr
            + 0.20 * watermark
            + 0.15 * propagation
            + 0.10 * (1.0 - source_trust)
        )
        
        # Policy mismatch increases suspicion
        if policy_mismatch:
            risk = min(1.0, risk + 0.15)
        
        # Determine classification
        if risk >= 0.75:
            classification = "unauthorized"
        elif risk >= 0.45:
            classification = "suspicious"
        else:
            classification = "authorized"
        
        logger.debug(
            "[DecisionService] Evidence scored: risk=%.4f class=%s",
            risk, classification
        )
        
        return {
            "risk_score": round(risk, 4),
            "classification": classification,
            "visual_weight": round(0.35 * visual, 4),
            "ocr_weight": round(0.20 * ocr, 4),
            "watermark_weight": round(0.20 * watermark, 4),
            "propagation_weight": round(0.15 * propagation, 4),
            "trust_weight": round(0.10 * (1.0 - source_trust), 4),
            "policy_mismatch_penalty": 0.15 if policy_mismatch else 0.0,
            "all_signals_present": all([
                visual > 0, ocr > 0, watermark > 0, source_trust >= 0, propagation >= 0
            ])
        }

    def detect_tampering(self, original_fingerprint: list, candidate_fingerprint: list) -> dict:
        """
        Detect potential tampering (crop, resize, re-encode).
        
        Compares fingerprint vectors to detect modifications.
        Small edit distance = original content (maybe resized/cropped)
        Large edit distance = significant tampering
        
        Returns:
            Tampering analysis with confidence
        """
        if not original_fingerprint or not candidate_fingerprint:
            return {"tampering_detected": False, "confidence": 0.0, "edit_score": 0.0}
        
        # Convert to numpy arrays
        orig = np.array(original_fingerprint, dtype=np.float32)
        cand = np.array(candidate_fingerprint, dtype=np.float32)
        
        # Compute L2 distance (similarity in embedding space)
        if len(orig) == len(cand):
            distance = np.linalg.norm(orig - cand)
            # Normalize by vector magnitude
            magnitude = np.linalg.norm(orig)
            edit_score = min(1.0, distance / magnitude if magnitude > 0 else 0.0)
        else:
            edit_score = 0.5  # Different dimensions = possible tampering
        
        # Classify tampering
        if edit_score > 0.7:
            tampering_detected = True
            tampering_type = "significant"
        elif edit_score > 0.3:
            tampering_detected = True
            tampering_type = "light"
        else:
            tampering_detected = False
            tampering_type = "none"
        
        logger.debug(
            "[DecisionService] Tampering analysis: type=%s edit_score=%.4f",
            tampering_type, edit_score
        )
        
        return {
            "tampering_detected": tampering_detected,
            "tampering_type": tampering_type,
            "edit_score": round(edit_score, 4),
            "confidence": round(1.0 - edit_score if tampering_detected else edit_score, 4),
        }

    def assess_source_credibility(self, source_metadata: dict) -> float:
        """
        Assess source credibility based on metadata.
        
        Signals:
        - Known partner/allowlisted publisher: high trust (0.8-1.0)
        - Official platform (YouTube, Twitter): medium trust (0.5-0.8)
        - Unknown/suspicious source: low trust (0.0-0.3)
        
        Args:
            source_metadata: Platform, URL, account age, verification, etc.
            
        Returns:
            Trust score (0.0 = untrusted, 1.0 = fully trusted)
        """
        trust_score = 0.0
        
        platform = source_metadata.get("platform", "unknown")
        is_verified = source_metadata.get("verified", False)
        account_age_days = source_metadata.get("account_age_days", 0)
        is_partner = source_metadata.get("is_partner", False)
        
        # Partner sources get highest trust
        if is_partner:
            trust_score = 0.9
        # Official platforms with verification
        elif platform in ["youtube", "twitter", "instagram", "tiktok"]:
            trust_score = 0.6 + (0.2 if is_verified else 0.0)
        # Older accounts slightly more trusted
        elif account_age_days > 365:
            trust_score = 0.3
        else:
            trust_score = 0.1
        
        logger.debug(
            "[DecisionService] Source credibility: platform=%s verified=%s trust=%.2f",
            platform, is_verified, trust_score
        )
        
        return min(1.0, max(0.0, trust_score))

    def rank_incidents_by_urgency(self, incidents_data: list[dict]) -> list[dict]:
        """
        Rank incidents by urgency for dashboard display.
        
        Urgency combines:
        - Confidence (risk likelihood)
        - Propagation (number/speed of copies)
        - Policy violation (rights mismatch)
        
        Args:
            incidents_data: List of incident decision dicts
            
        Returns:
            Sorted list by urgency (descending)
        """
        def urgency_key(inc: dict) -> tuple:
            conf = inc.get("confidence", 0.0)
            urgency = inc.get("urgency", 0.0)
            priority = 2 if inc.get("policy_mismatch") else 1
            return (priority, urgency, conf)
        
        ranked = sorted(incidents_data, key=urgency_key, reverse=True)
        
        logger.debug("[DecisionService] Ranked %d incidents by urgency", len(ranked))
        
        return ranked
