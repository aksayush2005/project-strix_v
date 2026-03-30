class WatermarkService:
    def recommend_strength(self, requested_strength: float, content_type: str) -> float:
        if content_type.startswith("audio/"):
            return min(requested_strength, 0.76)
        if content_type.startswith("video/"):
            return max(requested_strength, 0.82)
        return requested_strength
