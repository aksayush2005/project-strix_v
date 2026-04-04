"""
Watermarking Service

Implements AegisGuard++ Protection Layer (Section 6.2) watermark embedding.

Supports:
- Invisible LSB (Least Significant Bit) watermarking for images
- Optional visible watermarks (future)
- Watermark extraction for evidence collection
- Strength tuning by content type

Watermarks create traceable asset identities enabling:
- Content origin attribution
- Infringement evidence
- Supply chain tracking (remix/repost detection)
"""

from typing import Any
import logging
import cv2
import numpy as np

logger = logging.getLogger(__name__)


class WatermarkService:
    """Embeds and extracts invisible watermarks from media assets."""

    def recommend_strength(self, requested_strength: float, content_type: str) -> float:
        """
        Recommend watermark strength based on content type.
        
        Audio: Lower strength to avoid perceptual artifacts
        Video/Image: Higher strength for robustness
        
        Args:
            requested_strength: User-requested strength (0.0-1.0)
            content_type: MIME type
            
        Returns:
            Adjusted strength recommendation
        """
        if content_type.startswith("audio/"):
            # Audio is perceptually sensitive; cap strength
            adjusted = min(requested_strength, 0.76)
            logger.debug("[WatermarkService] Audio strength limited to %.2f", adjusted)
            return adjusted
        
        if content_type.startswith("video/") or content_type.startswith("image/"):
            # Visual media can support strong watermarks
            adjusted = max(requested_strength, 0.82)
            logger.debug("[WatermarkService] Visual strength boosted to %.2f", adjusted)
            return adjusted
        
        return requested_strength

    def embed_watermark(self, image_path: str, watermark_text: str, output_path: str) -> bool:
        """
        Embed invisible binary watermark via LSB on blue channel.
        
        LSB (Least Significant Bit) embedding:
        - Modifies least significant bits of blue channel
        - Imperceptible to human eye
        - Recoverable if image not heavily modified
        
        Args:
            image_path: Input image file path
            watermark_text: Text to embed (up to ~1000 chars)
            output_path: Output image file path
            
        Returns:
            True if embedding succeeded, False otherwise
        """
        try:
            img: Any = cv2.imread(image_path)
            if img is None:
                logger.warning("[WatermarkService] Failed to read image: %s", image_path)
                return False
            
            # Convert text to binary with a distinct end delimiter
            binary_watermark: str = ''.join(format(ord(c), '08b') for c in watermark_text)
            binary_watermark += '1111111111111110'  # End marker
            
            data_index: int = 0
            data_len: int = len(binary_watermark)
            
            # Embed binary data into blue channel LSBs
            for row in img:
                for pixel in row:
                    if data_index < data_len:
                        # Modify LSB of blue channel
                        current_val: int = int(pixel[0])
                        new_val: int = (current_val & ~1) | int(binary_watermark[data_index])
                        pixel[0] = new_val
                        data_index = int(data_index) + 1
                    else:
                        break
                if data_index >= data_len:
                    break
            
            # Write watermarked image
            cv2.imwrite(output_path, img)
            logger.info("[WatermarkService] Watermark embedded: %s -> %s (%d bits)", 
                       image_path, output_path, data_len)
            return True
            
        except Exception as e:
            logger.error("[WatermarkService] Watermark embedding failed: %s", str(e))
            return False

    def extract_watermark(self, image_path: str) -> str:
        """
        Extract LSB watermark from image.
        
        Reverses LSB embedding to recover hidden text.
        
        Args:
            image_path: Image file path
            
        Returns:
            Extracted watermark text (empty string if extraction fails)
        """
        try:
            img: Any = cv2.imread(image_path)
            if img is None:
                logger.warning("[WatermarkService] Failed to read image: %s", image_path)
                return ""
            
            # Extract LSBs from blue channel
            binary_list: list[str] = []
            for row in img:
                for pixel in row:
                    binary_list.append(str(int(pixel[0]) & 1))
            
            binary_data: str = "".join(binary_list)
            
            # Find end marker and extract data
            extracted_bin: str = binary_data.split('1111111111111110')[0]
            bin_len: int = len(extracted_bin)
            
            # Convert binary chunks to characters
            bytes_list: list[str] = []
            for i in range(0, bin_len, 8):
                chunk: str = extracted_bin[i:i + 8]
                bytes_list.append(chunk)
            
            watermark_text = "".join([chr(int(b, 2)) for b in bytes_list if len(b) == 8])
            logger.info("[WatermarkService] Watermark extracted from %s (%d chars)", 
                       image_path, len(watermark_text))
            return watermark_text
            
        except Exception as e:
            logger.error("[WatermarkService] Watermark extraction failed: %s", str(e))
            return ""

    def verify_watermark(self, image_path: str, expected_watermark: str) -> dict:
        """
        Verify watermark presence and integrity.
        
        Args:
            image_path: Image file path
            expected_watermark: Expected watermark text
            
        Returns:
            Verification result with confidence
        """
        extracted = self.extract_watermark(image_path)
        
        if not extracted:
            return {
                "present": False,
                "confidence": 0.0,
                "matching": False,
                "extracted_length": 0,
            }
        
        # Check if extracted watermark matches (allowing for minor corruption)
        if extracted == expected_watermark:
            matching = True
            confidence = 1.0
        elif expected_watermark in extracted or extracted in expected_watermark:
            matching = True
            confidence = 0.9
        else:
            # Calculate partial match
            matching_chars = sum(1 for i, c in enumerate(expected_watermark) 
                               if i < len(extracted) and extracted[i] == c)
            confidence = matching_chars / len(expected_watermark) if expected_watermark else 0.0
            matching = confidence > 0.5
        
        logger.info("[WatermarkService] Watermark verification: present=True confidence=%.2f matching=%s",
                   confidence, matching)
        
        return {
            "present": True,
            "confidence": min(1.0, confidence),
            "matching": matching,
            "extracted_length": len(extracted),
            "expected_length": len(expected_watermark),
        }

    def compute_robustness_score(self, original_path: str, modified_path: str, 
                                watermark_text: str) -> float:
        """
        Assess watermark robustness against modifications.
        
        Tests watermark survival through:
        - Resizing
        - Compression
        - Cropping
        - Re-encoding
        
        Args:
            original_path: Path to original watermarked image
            modified_path: Path to potentially modified image
            watermark_text: Expected watermark text
            
        Returns:
            Robustness score (0.0-1.0)
        """
        extracted_original = self.extract_watermark(original_path)
        extracted_modified = self.extract_watermark(modified_path)
        
        if not extracted_original:
            logger.warning("[WatermarkService] Original watermark not found, cannot assess robustness")
            return 0.0
        
        # Measure survival
        if extracted_modified == extracted_original:
            robustness = 1.0
        else:
            # Partial survival
            match_count = 0
            for i, char in enumerate(extracted_original):
                if i < len(extracted_modified) and extracted_modified[i] == char:
                    match_count += 1
            robustness = match_count / len(extracted_original) if extracted_original else 0.0
        
        logger.debug("[WatermarkService] Watermark robustness calculated: %.2f", robustness)
        return float(robustness)
