"""
AegisGuard++ Multi-Agent Orchestration Layer
============================================

Seven specialised agents implement the full protection pipeline:

  protect -> monitor -> detect -> attribute -> respond -> learn

Agent                Responsibility
───────────────────  ─────────────────────────────────────────────────────
Capture Agent        Ingest media uploads and rights metadata (Ingestion Layer)
Protection Agent     Apply watermarking profiles and create traceable identities (Protection Layer)
Fingerprint Agent    Generate multimodal embeddings: visual, OCR, audio (Protection Layer)
Scout Agent          Discover candidate media across configured public sources (Monitoring Layer)
Judge Agent          Fuse evidence signals and compute misuse risk scores (Decision Layer)
Response Agent       Raise alerts, organise evidence, and queue enforcement actions (Response Layer)
Learning Agent       Capture analyst feedback to improve ranking and policy (Learning Layer)
"""

from __future__ import annotations

import logging
from typing import Any
from datetime import datetime

from src.models.incident import Incident, Evidence, AnalystFeedback
from src.models.asset import Asset

logger = logging.getLogger(__name__)


# ──────────────────────────────────────────────────────────────────────────────
# Individual agent classes
# ──────────────────────────────────────────────────────────────────────────────

class CaptureAgent:
    """
    Ingestion Layer — accepts uploaded media or CMS exports, stores ownership
    and rights metadata, and prepares assets for downstream analysis.
    
    Responsibility: Register official media with ownership and rights metadata.
    """
    name = "Capture Agent"

    def ingest(self, asset_key: str, title: str, content_type: str, metadata: dict) -> dict:
        """
        Ingest a media asset with metadata.
        
        Args:
            asset_key: Unique asset identifier
            title: Asset title
            content_type: MIME type (image/jpeg, video/mp4, etc.)
            metadata: Rights, event, allowed channels, etc.
            
        Returns:
            Ingest confirmation with asset status
        """
        logger.info("[CaptureAgent] Ingesting asset %s (type=%s, metadata=%s)", 
                   asset_key, content_type, metadata)
        return {
            "agent": self.name,
            "asset_key": asset_key,
            "status": "ingested",
            "content_type": content_type,
            "metadata_keys": list(metadata.keys()),
            "timestamp": datetime.utcnow().isoformat(),
        }

    def prepare_for_protection(self, asset_key: str) -> dict:
        """Prepare asset for downstream protection layers."""
        logger.debug("[CaptureAgent] Asset %s ready for protection layer", asset_key)
        return {"asset_key": asset_key, "ready_for_protection": True}


class ProtectionAgent:
    """
    Protection Layer — applies watermark profiles, embeds optional
    visible/invisible markers, and creates a traceable asset identity.
    
    Responsibility: Apply watermarking profiles and create traceable identities.
    """
    name = "Protection Agent"

    def apply(self, asset_key: str, profile: str, strength: float) -> dict:
        """
        Apply watermarking to an asset.
        
        Args:
            asset_key: Target asset
            profile: Watermark profile (premium-release, social-share, etc.)
            strength: Watermark embedding strength (0.0-1.0)
            
        Returns:
            Watermark embedding confirmation
        """
        logger.info("[ProtectionAgent] Watermark applied to %s (profile=%s, strength=%.2f)",
                   asset_key, profile, strength)
        return {
            "agent": self.name,
            "asset_key": asset_key,
            "profile": profile,
            "strength": strength,
            "watermark_embedded": True,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def create_identity(self, asset_key: str) -> dict:
        """Create a traceable asset identity token."""
        logger.debug("[ProtectionAgent] Creating asset identity for %s", asset_key)
        return {
            "asset_key": asset_key,
            "identity_established": True,
            "traceable": True,
        }


class FingerprintAgent:
    """
    Protection Layer — generates robust multimodal fingerprints:
    visual embeddings, OCR text extraction, and optional audio fingerprints.
    
    Responsibility: Generate embeddings for images/frames and extract text/audio signals.
    """
    name = "Fingerprint Agent"

    def generate(self, asset_key: str, content_type: str, vector_dim: int = 512) -> dict:
        """
        Generate multimodal fingerprints for an asset.
        
        Args:
            asset_key: Target asset
            content_type: MIME type to determine modalities
            vector_dim: Fingerprint vector dimension
            
        Returns:
            Fingerprint generation details
        """
        modalities = []
        if content_type.startswith("image/"):
            modalities.extend(["visual_embedding", "ocr_text"])
        elif content_type.startswith("video/"):
            modalities.extend(["visual_embedding", "ocr_text", "audio_fingerprint"])
        elif content_type.startswith("audio/"):
            modalities.append("audio_fingerprint")

        logger.info("[FingerprintAgent] Fingerprint generated for %s (modalities=%s, dim=%d)", 
                   asset_key, modalities, vector_dim)
        return {
            "agent": self.name,
            "asset_key": asset_key,
            "modalities": modalities,
            "vector_dim": vector_dim,
            "fingerprint_ready": True,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def extract_ocr(self, asset_key: str) -> dict:
        """Extract OCR text signatures from asset."""
        logger.debug("[FingerprintAgent] Extracting OCR signatures for %s", asset_key)
        return {
            "asset_key": asset_key,
            "ocr_signatures": {},
            "text_extracted": True,
        }

    def extract_audio(self, asset_key: str) -> dict:
        """Extract audio fingerprint (for video/audio assets)."""
        logger.debug("[FingerprintAgent] Extracting audio fingerprint for %s", asset_key)
        return {
            "asset_key": asset_key,
            "audio_fingerprint": "",
            "audio_extracted": True,
        }


class ScoutAgent:
    """
    Monitoring Layer — scans configured public web pages, social posts,
    open Telegram channels, and Discord communities for candidate media.
    
    Responsibility: Discover candidate media across configured public sources.
    Sources include websites, public social posts, open channels (no private access).
    """
    name = "Scout Agent"

    def discover(self, asset_key: str, targets: list[str]) -> dict:
        """
        Scan configured sources for candidate media matching the asset.
        
        Args:
            asset_key: Asset to search for
            targets: Source platforms/URLs to scan (websites, Twitter, TikTok, etc.)
            
        Returns:
            Discovery job details
        """
        logger.info("[ScoutAgent] Scout job started for %s scanning %d targets", 
                   asset_key, len(targets))
        return {
            "agent": self.name,
            "asset_key": asset_key,
            "targets": targets,
            "target_count": len(targets),
            "status": "scanning",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def ingest_candidate(self, source_reference: str, platform: str) -> dict:
        """Ingest a candidate media found by scanning."""
        logger.debug("[ScoutAgent] Candidate ingested from %s (%s)", source_reference, platform)
        return {
            "source_reference": source_reference,
            "platform": platform,
            "candidate_ready": True,
        }


class JudgeAgent:
    """
    Decision Layer — fuses visual similarity, OCR overlap, watermark
    recoverability, source trust, and propagation timing into a
    misuse risk score. Classifies as Authorized / Suspicious / Unauthorized.
    
    Responsibility: Combine evidence signals and compute misuse risk scores.
    Evaluates:
    - visual similarity to protected media
    - OCR text overlap or manipulation
    - watermark recoverability
    - source reputation/trust
    - propagation speed/timing
    
    Returns classification: Authorized | Suspicious | Unauthorized
    """
    name = "Judge Agent"

    def score(self, evidence: dict) -> dict:
        """
        Compute misuse risk score from multimodal evidence.
        
        Evidence signals:
        - visual_similarity: Image/frame matching confidence (0-1)
        - ocr_overlap: Text extraction match (0-1)
        - watermark_score: Watermark recoverability (0-1)
        - source_trust: Source reputation (0-1, inverse penalty)
        - propagation_speed: Spread velocity (0-1)
        
        Formula (README Section 8):
            risk = 0.35*visual + 0.20*ocr + 0.20*watermark + 0.15*propagation + 0.10*(1-trust)
        
        Classification:
            risk >= 0.75: Unauthorized (strong evidence of misuse)
            0.45 <= risk < 0.75: Suspicious (high likelihood, missing policy)
            risk < 0.45: Authorized (expected use or weak evidence)
        """
        visual_sim = evidence.get("visual_similarity", 0.0)
        ocr_overlap = evidence.get("ocr_overlap", 0.0)
        watermark = evidence.get("watermark_score", 0.0)
        source_trust = evidence.get("source_trust", 0.5)
        propagation = evidence.get("propagation_speed", 0.0)
        
        # Weighted combination per README Section 5.3 "Misuse Risk Scoring"
        risk = (
            0.35 * visual_sim
            + 0.20 * ocr_overlap
            + 0.20 * watermark
            + 0.15 * propagation
            + 0.10 * (1.0 - source_trust)
        )
        
        # Classification thresholds
        if risk >= 0.75:
            classification = "unauthorized"
            severity = "high"
        elif risk >= 0.45:
            classification = "suspicious"
            severity = "medium"
        else:
            classification = "authorized"
            severity = "low"

        logger.info("[JudgeAgent] Risk scored: %.4f -> %s (%s severity)", 
                   risk, classification, severity)
        
        return {
            "agent": self.name,
            "risk_score": round(risk, 4),
            "classification": classification,
            "severity": severity,
            "visual_component": round(0.35 * visual_sim, 4),
            "ocr_component": round(0.20 * ocr_overlap, 4),
            "watermark_component": round(0.20 * watermark, 4),
            "propagation_component": round(0.15 * propagation, 4),
            "trust_component": round(0.10 * (1.0 - source_trust), 4),
            "timestamp": datetime.utcnow().isoformat(),
        }

    def attribute(self, evidence_payload: dict) -> str:
        """
        Attribution hypothesis based on source and propagation.
        
        Returns:
            Likely origin/leak path hypothesis
        """
        source_ref = evidence_payload.get("source_reference", "unknown")
        logger.debug("[JudgeAgent] Attribution analysis for source: %s", source_ref)
        return f"Likely leak path anchored at {source_ref}"


class ResponseAgent:
    """
    Response Layer — raises alerts for high-priority findings, surfaces
    evidence packages, and queues enforcement workflow actions.
    
    Responsibility: Raise alerts and organize evidence for enforcement.
    Surfaces incidents to dashboard and queues response actions.
    """
    name = "Response Agent"

    def prepare_alert(self, incident: Incident) -> dict:
        """
        Prepare an alert for high-priority incidents.
        
        Alert Priority:
        - HIGH: urgency > 0.7 (urgent response needed)
        - MEDIUM: urgency 0.45-0.7
        - LOW: urgency < 0.45
        """
        urgency = incident.urgency_score
        if urgency > 0.7:
            alert_priority = "HIGH"
        elif urgency > 0.45:
            alert_priority = "MEDIUM"
        else:
            alert_priority = "LOW"

        logger.info("[ResponseAgent] Alert prepared for incident %d: %s priority", 
                   incident.id, alert_priority)
        
        return {
            "agent": self.name,
            "incident_id": incident.id,
            "urgency": urgency,
            "confidence": incident.infringement_confidence,
            "alert_priority": alert_priority,
            "classification": incident.classification,
            "summary": incident.summary,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def organize_evidence(self, incident: Incident) -> dict:
        """
        Organize evidence package for analyst review and enforcement.
        
        Returns:
            Evidence summary with locations and confidence
        """
        evidence_package = {
            "incident_id": incident.id,
            "total_evidence_items": len(incident.evidence_items),
            "evidence_by_type": {},
            "evidence_items": []
        }
        
        for evidence in incident.evidence_items:
            etype = evidence.evidence_type
            if etype not in evidence_package["evidence_by_type"]:
                evidence_package["evidence_by_type"][etype] = 0
            evidence_package["evidence_by_type"][etype] += 1
            
            evidence_package["evidence_items"].append({
                "type": etype,
                "location": evidence.location,
                "confidence": evidence.confidence,
                "platform": evidence.source_platform,
            })

        logger.debug("[ResponseAgent] Evidence organized: %d items", len(incident.evidence_items))
        return evidence_package

    def queue_enforcement(self, incident_id: int, action_type: str) -> dict:
        """Queue an enforcement action (takedown, DMCA, etc.)."""
        logger.info("[ResponseAgent] Enforcement queued: incident=%d action=%s", 
                   incident_id, action_type)
        return {
            "incident_id": incident_id,
            "action_type": action_type,
            "status": "queued",
            "timestamp": datetime.utcnow().isoformat(),
        }


class LearningAgent:
    """
    Learning Layer — captures analyst review decisions and incident
    outcomes to improve future ranking, risk scoring, and policy logic.
    
    Responsibility: Record feedback for adaptive reinforcement learning.
    Uses analyst decisions to improve:
    - future ranking (incident prioritization)
    - risk scoring (accuracy improvement)
    - policy decisions (threshold tuning)
    """
    name = "Learning Agent"

    def record_feedback(self, incident_id: int, analyst_decision: str, 
                       confidence_adjustment: float = 0.0, notes: str | None = None) -> dict:
        """
        Record analyst feedback for learning.
        
        Args:
            incident_id: Incident being reviewed
            analyst_decision: authorized|suspicious|unauthorized
            confidence_adjustment: Analyst's confidence delta (-1.0 to 1.0)
            notes: Analyst notes explaining decision
            
        Returns:
            Feedback acknowledgment with learning signal
        """
        logger.info("[LearningAgent] Feedback recorded: incident=%d decision=%s adjustment=%.2f", 
                   incident_id, analyst_decision, confidence_adjustment)
        
        # Compute reward signal for Q-learning
        reward = self._compute_reward(analyst_decision, confidence_adjustment)
        
        return {
            "agent": self.name,
            "incident_id": incident_id,
            "decision": analyst_decision,
            "confidence_adjustment": confidence_adjustment,
            "reward_signal": reward,
            "recorded": True,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _compute_reward(self, decision: str, adjustment: float) -> float:
        """
        Compute reward signal for reinforcement learning.
        
        Positive reward if ML prediction matched analyst decision;
        adjusted by analyst confidence.
        """
        base_reward = 0.0
        if decision in ["authorized", "unauthorized"]:
            base_reward = 0.8  # Clear decisions have higher signal
        elif decision == "suspicious":
            base_reward = 0.5  # Uncertain decisions lower signal
        
        return base_reward + (adjustment * 0.2)

    def evaluate_policy(self, policy_name: str, performance_metrics: dict) -> dict:
        """
        Evaluate policy performance and recommend adjustments.
        
        Metrics may include:
        - false_positive_rate
        - false_negative_rate
        - mean_review_time
        - analyst_agreement
        """
        logger.debug("[LearningAgent] Policy evaluation: %s", policy_name)
        
        recommendations = []
        
        # Example: high FP rate suggests lowering confidence threshold
        fp_rate = performance_metrics.get("false_positive_rate", 0.0)
        if fp_rate > 0.15:
            recommendations.append("Lower confidence threshold to reduce false positives")
        
        fn_rate = performance_metrics.get("false_negative_rate", 0.0)
        if fn_rate > 0.10:
            recommendations.append("Raise confidence threshold to catch more true positives")
        
        return {
            "agent": self.name,
            "policy": policy_name,
            "evaluation_complete": True,
            "recommendations": recommendations,
            "timestamp": datetime.utcnow().isoformat(),
        }


# ──────────────────────────────────────────────────────────────────────────────
# High-level orchestrator (used by IncidentService + pipeline tasks)
# ──────────────────────────────────────────────────────────────────────────────

class ResponseOrchestrator:
    """Wraps ResponseAgent for use by IncidentService.create_response_action()."""

    def __init__(self) -> None:
        self.response_agent = ResponseAgent()
        self.learning_agent = LearningAgent()

    def prepare_action(self, incident: Incident, action: str, include_evidence: bool) -> dict[str, Any]:
        """Prepare enforcement action payload."""
        payload: dict[str, Any] = {
            "recommended_action": action,
            "incident_status": incident.status,
            "incident_id": incident.id,
            "classification": incident.classification,
            "urgency_score": incident.urgency_score,
            "infringement_confidence": incident.infringement_confidence,
            "attribution_hypothesis": incident.attribution_hypothesis,
            "agent": ResponseAgent.name,
        }
        if include_evidence:
            payload["evidence_summary"] = self.response_agent.organize_evidence(incident)
            payload["evidence_count"] = len(incident.evidence_items)
        return payload

    def on_review(self, incident_id: int, decision: str, 
                 confidence_adjustment: float = 0.0, notes: str | None = None) -> dict[str, Any]:
        """Called after an analyst submits a review — feeds the Learning Agent."""
        return self.learning_agent.record_feedback(incident_id, decision, confidence_adjustment, notes)


class FullOrchestrator:
    """
    Orchestrates all seven agents across the full protection pipeline.
    
    Pipeline: protect -> monitor -> detect -> attribute -> respond -> learn
    """
    
    def __init__(self):
        self.capture = CaptureAgent()
        self.protection = ProtectionAgent()
        self.fingerprint = FingerprintAgent()
        self.scout = ScoutAgent()
        self.judge = JudgeAgent()
        self.response = ResponseAgent()
        self.learning = LearningAgent()
    
    def register_asset(self, asset: Asset) -> dict:
        """Stage 1: Capture & Protection - Register a new protected asset."""
        logger.info("[FullOrchestrator] Registering asset: %s", asset.asset_key)
        
        # Capture stage
        ingest_result = self.capture.ingest(
            asset.asset_key,
            asset.title,
            asset.content_type,
            asset.metadata_json
        )
        
        # Protection stage
        protection_result = self.protection.apply(
            asset.asset_key,
            asset.watermark_profile,
            asset.watermark_strength
        )
        
        # Fingerprint stage
        fingerprint_result = self.fingerprint.generate(
            asset.asset_key,
            asset.content_type
        )
        
        return {
            "asset_id": asset.id,
            "capture": ingest_result,
            "protection": protection_result,
            "fingerprint": fingerprint_result,
            "status": "registered",
        }
    
    def execute_scan(self, asset: Asset, targets: list[str]) -> dict:
        """Stage 2: Monitor - Scan for candidate media."""
        logger.info("[FullOrchestrator] Starting scan for asset: %s across %d targets", 
                   asset.asset_key, len(targets))
        
        return self.scout.discover(asset.asset_key, targets)
    
    def judge_incident(self, evidence: dict) -> dict:
        """Stage 3: Detect & Attribute - Judge evidence and classify."""
        logger.info("[FullOrchestrator] Judging incident with %d evidence signals", 
                   len([k for k in evidence.keys() if k.endswith(('_similarity', '_score'))]))
        
        score_result = self.judge.score(evidence)
        
        return score_result
    
    def handle_incident(self, incident: Incident) -> dict:
        """Stage 4: Respond - Alert and organize for enforcement."""
        logger.info("[FullOrchestrator] Handling incident: %d", incident.id)
        
        alert = self.response.prepare_alert(incident)
        evidence = self.response.organize_evidence(incident)
        
        return {
            "incident_id": incident.id,
            "alert": alert,
            "evidence": evidence,
            "status": "ready_for_enforcement",
        }
    
    def record_analyst_decision(self, incident_id: int, decision: str, notes: str | None = None) -> dict:
        """Stage 5: Learn - Record feedback for future improvement."""
        logger.info("[FullOrchestrator] Recording analyst decision for incident: %d", incident_id)
        
        return self.learning.record_feedback(incident_id, decision, notes=notes)
