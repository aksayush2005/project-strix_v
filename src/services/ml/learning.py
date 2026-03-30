from src.models.policy import PolicySnapshot


class LearningService:
    def update_reward_snapshot(self, policy: PolicySnapshot, confidence: float, urgency: float) -> dict:
        reward = round((confidence * 0.6) + (urgency * 0.4), 3)
        return {
            "policy": policy.name,
            "reward_estimate": reward,
            "exploration_rate": policy.exploration_rate,
        }
