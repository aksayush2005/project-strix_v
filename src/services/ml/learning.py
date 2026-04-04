"""
Learning Service (Learning Agent Integration)

Implements AegisGuard++ Learning Layer (Section 6.7) which captures
analyst decisions and incident outcomes to improve future:

1. Risk scoring accuracy
2. Incident ranking/prioritization
3. Policy threshold optimization
4. Attack type classification

Uses Q-learning (Temporal Difference learning) to build a value function
that maps (confidence, urgency) states to optimal response scores.
"""

import json
import os
import logging
from datetime import datetime
from src.core.config import settings
from src.models.policy import PolicySnapshot

logger = logging.getLogger(__name__)


class LearningService:
    """
    Implements reinforcement learning feedback loop for policy optimization.
    
    Q-Learning State Space:
    - State: (confidence_rounded, urgency_rounded) tuple
    - Action: Response decision (authorized/suspicious/unauthorized)
    - Reward: Signal from analyst feedback
    
    Improves over time as analyst provides feedback on decision accuracy.
    """

    def __init__(self):
        self.q_table_path = settings.q_table_path
        self.q_table = {}
        self.feedback_log = []
        self._load_q_table()
        logger.info("[LearningService] Initialized with Q-table: %s", self.q_table_path)

    def _load_q_table(self):
        """Load Q-learning table from disk."""
        if os.path.exists(self.q_table_path):
            try:
                with open(self.q_table_path, 'r') as f:
                    self.q_table = json.load(f)
                logger.info("[LearningService] Loaded Q-table with %d states", len(self.q_table))
            except Exception as e:
                logger.warning("[LearningService] Failed to load Q-table: %s", str(e))
                self.q_table = {}
        else:
            logger.info("[LearningService] Q-table not found, starting with empty state")
            self.q_table = {}

    def _save_q_table(self):
        """Save Q-learning table to disk."""
        try:
            with open(self.q_table_path, 'w') as f:
                json.dump(self.q_table, f, indent=2)
            logger.debug("[LearningService] Q-table saved (%d states)", len(self.q_table))
        except Exception as e:
            logger.error("[LearningService] Failed to save Q-table: %s", str(e))

    def record_decision_outcome(self, state_key: str, action: str, reward: float) -> dict:
        """
        Record an analyst decision outcome using Q-learning update.
        
        Q-Learning Update Rule:
            Q(s,a) <- Q(s,a) + α * (r + γ*max(Q(s',a')) - Q(s,a))
        
        Where:
        - α (alpha): Learning rate (0.1 for moderate learning)
        - r (reward): Signal from analyst feedback
        - γ (gamma): Discount factor (0.99 for future consideration)
        - s,a: State and action
        - s': Next state
        
        Args:
            state_key: State identifier (e.g., "conf_0.8_urg_0.6")
            action: Action taken (authorized/suspicious/unauthorized)
            reward: Reward signal from analyst (-1.0 to 1.0)
            
        Returns:
            Q-learning update details
        """
        # Initialize state if new
        if state_key not in self.q_table:
            self.q_table[state_key] = {}
            logger.debug("[LearningService] Created new state: %s", state_key)
        
        # Initialize action if new
        if action not in self.q_table[state_key]:
            self.q_table[state_key][action] = 0.0
        
        # Q-learning parameters
        alpha = 0.1  # Learning rate
        gamma = 0.99  # Discount factor
        
        # Get current Q-value
        current_q = float(self.q_table[state_key][action])
        
        # Update using Q-learning formula
        # Since we don't have next state, use reward as terminal signal
        new_q = current_q + (alpha * (reward - current_q))
        
        # Update Q-table
        self.q_table[state_key][action] = float(int(new_q * 10000 + 0.5) / 10000.0)
        
        self._save_q_table()
        
        logger.info(
            "[LearningService] Q-update: state=%s action=%s reward=%.2f Q: %.4f -> %.4f",
            state_key, action, reward, current_q, self.q_table[state_key][action]
        )
        
        return {
            "state": state_key,
            "action": action,
            "reward": reward,
            "old_q_value": round(current_q, 4),
            "new_q_value": round(self.q_table[state_key][action], 4),
            "learning_rate": alpha,
            "timestamp": datetime.utcnow().isoformat(),
        }

    def update_reward_snapshot(self, policy: PolicySnapshot, confidence: float, 
                              urgency: float, analyst_decision: str | None = None,
                              action: str = "default_action") -> dict:
        """
        Update policy reward estimates based on incident signals and feedback.
        
        Computes:
        - Base reward from confidence and urgency
        - State discretization for Q-learning
        - Action quality estimates
        
        Args:
            policy: Active policy snapshot
            confidence: Model-predicted confidence (0-1)
            urgency: Computed urgency score (0-1)
            analyst_decision: Analyst's decision if available
            action: Response action taken
            
        Returns:
            Reward estimate and policy metrics
        """
        # Compute base reward: confidence + urgency signals
        base_reward = float(confidence * 0.6) + float(urgency * 0.4)
        
        # Discretize confidence and urgency to nearest 0.1
        c_rounded = int(float(confidence) * 10 + 0.5) / 10.0
        u_rounded = int(float(urgency) * 10 + 0.5) / 10.0
        
        # Create state key for Q-learning
        state_key = f"conf_{c_rounded}_urg_{u_rounded}"
        
        # Calculate reward signal from analyst feedback if available
        feedback_reward = 0.0
        if analyst_decision:
            # Analyst feedback improves future decisions
            if analyst_decision in ["authorized", "unauthorized"]:
                feedback_reward = 0.8  # Clear decisions have strong signal
            elif analyst_decision == "suspicious":
                feedback_reward = 0.5  # Uncertain decisions weaker signal
        
        # Update Q-learning
        if analyst_decision:
            self.record_decision_outcome(state_key, action, feedback_reward)
        
        # Compute exploration rate (decreases over time)
        new_exploration = max(0.01, policy.exploration_rate * 0.99)
        
        # Get Q-values for this state
        q_values = self.q_table.get(state_key, {})
        best_q = max(q_values.values()) if q_values else 0.0
        
        result = {
            "policy": policy.name,
            "confidence": round(confidence, 4),
            "urgency": round(urgency, 4),
            "base_reward": round(base_reward, 4),
            "feedback_reward": round(feedback_reward, 4),
            "exploration_rate": round(new_exploration, 4),
            "q_value": round(float(best_q), 4),
            "state": state_key,
            "analyst_feedback": analyst_decision,
            "timestamp": datetime.utcnow().isoformat(),
        }
        
        logger.debug(
            "[LearningService] Reward snapshot: conf=%.2f urg=%.2f reward=%.3f state=%s",
            confidence, urgency, base_reward, state_key
        )
        
        return result

    def get_policy_recommendation(self, confidence: float, urgency: float) -> dict:
        """
        Get recommended policy action based on learned Q-values.
        
        Balances exploration (try new actions) vs exploitation
        (use best learned actions).
        
        Args:
            confidence: Predicted confidence score
            urgency: Computed urgency score
            
        Returns:
            Recommendation with confidence
        """
        # Discretize to state
        c_rounded = int(float(confidence) * 10 + 0.5) / 10.0
        u_rounded = int(float(urgency) * 10 + 0.5) / 10.0
        state_key = f"conf_{c_rounded}_urg_{u_rounded}"
        
        # Get learned Q-values for this state
        q_values = self.q_table.get(state_key, {})
        
        if not q_values:
            # No learned values yet, use default heuristic
            if urgency > 0.7:
                recommended_action = "escalate"
            elif urgency > 0.4:
                recommended_action = "review"
            else:
                recommended_action = "monitor"
        else:
            # Use best learned action
            recommended_action = max(q_values, key=q_values.get)
        
        logger.debug(
            "[LearningService] Policy recommendation: state=%s action=%s q_values=%s",
            state_key, recommended_action, q_values
        )
        
        return {
            "state": state_key,
            "recommended_action": recommended_action,
            "q_values": {k: round(v, 4) for k, v in q_values.items()},
            "confidence": round(confidence, 4),
            "urgency": round(urgency, 4),
        }

    def evaluate_policy_performance(self, metrics: dict) -> dict:
        """
        Evaluate policy performance and generate improvement recommendations.
        
        Analyzes:
        - False positive/negative rates
        - Mean analyst review time
        - Decision consistency
        
        Args:
            metrics: Performance metrics dict with KPIs
            
        Returns:
            Evaluation with recommendations
        """
        recommendations = []
        warnings = []
        
        # Analyze false positive rate
        fp_rate = metrics.get("false_positive_rate", 0.0)
        if fp_rate > 0.2:
            warnings.append(f"High FP rate: {fp_rate:.1%}")
            recommendations.append("Lower confidence threshold by 0.05 to reduce false positives")
        elif fp_rate > 0.15:
            recommendations.append("Consider lowering confidence threshold slightly")
        
        # Analyze false negative rate
        fn_rate = metrics.get("false_negative_rate", 0.0)
        if fn_rate > 0.15:
            warnings.append(f"High FN rate: {fn_rate:.1%}")
            recommendations.append("Raise confidence threshold by 0.05 to catch more true positives")
        elif fn_rate > 0.10:
            recommendations.append("Consider raising confidence threshold slightly")
        
        # Analyze decision stability
        consensus_rate = metrics.get("analyst_agreement_rate", 0.0)
        if consensus_rate < 0.7:
            warnings.append(f"Low analyst agreement: {consensus_rate:.1%}")
            recommendations.append("Review and clarify decision guidelines with team")
        
        # Analyze review efficiency
        mean_review_time = metrics.get("mean_review_time_seconds", 0.0)
        if mean_review_time > 300:  # 5 minutes
            recommendations.append("Improve dashboard layout to speed up analyst review")
        
        logger.info(
            "[LearningService] Policy evaluation: %d warnings, %d recommendations",
            len(warnings), len(recommendations)
        )
        
        return {
            "evaluation_timestamp": datetime.utcnow().isoformat(),
            "metrics": metrics,
            "warnings": warnings,
            "recommendations": recommendations,
            "q_table_states": len(self.q_table),
            "overall_policy_health": "good" if not warnings else "needs_review",
        }
