import json
import os
from src.models.policy import PolicySnapshot

class LearningService:
    def __init__(self):
        self.q_table_path = "q_table.json"
        self._load_q_table()

    def _load_q_table(self):
        if os.path.exists(self.q_table_path):
            with open(self.q_table_path, 'r') as f:
                self.q_table = json.load(f)
        else:
            self.q_table = {}

    def _save_q_table(self):
        with open(self.q_table_path, 'w') as f:
            json.dump(self.q_table, f)

    def update_reward_snapshot(self, policy: PolicySnapshot, confidence: float, urgency: float, action: str = "default_action") -> dict:
        base_reward = (confidence * 0.6) + (urgency * 0.4)
        state_key = f"conf_{round(confidence, 1)}_urg_{round(urgency, 1)}"
        
        if state_key not in self.q_table:
            self.q_table[state_key] = {}
        if action not in self.q_table[state_key]:
            self.q_table[state_key][action] = 0.0
            
        alpha = 0.1
        current_q = self.q_table[state_key][action]
        new_q = current_q + alpha * (base_reward - current_q)
        self.q_table[state_key][action] = round(new_q, 4)
        self._save_q_table()
        
        return {
            "policy": policy.name,
            "reward_estimate": round(base_reward, 3),
            "exploration_rate": max(0.01, policy.exploration_rate * 0.99),
            "q_value": self.q_table[state_key][action]
        }
