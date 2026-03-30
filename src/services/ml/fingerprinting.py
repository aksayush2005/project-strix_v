class FingerprintService:
    def generate_asset_fingerprint(self, asset_key: str, title: str) -> list[float]:
        seed = sum(ord(char) for char in f"{asset_key}:{title}")
        return [round(((seed + offset * 17) % 100) / 100, 2) for offset in range(8)]
