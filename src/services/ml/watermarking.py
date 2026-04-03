import cv2
import numpy as np

class WatermarkService:
    def recommend_strength(self, requested_strength: float, content_type: str) -> float:
        if content_type.startswith("audio/"):
            return min(requested_strength, 0.76)
        if content_type.startswith("video/") or content_type.startswith("image/"):
            return max(requested_strength, 0.82)
        return requested_strength

    def embed_watermark(self, image_path: str, watermark_text: str, output_path: str) -> bool:
        """Embeds an invisible binary watermark via LSB on the blue channel."""
        try:
            img = cv2.imread(image_path)
            if img is None:
                return False
            
            # Convert text to binary with a distinct end delimiter
            binary_watermark = ''.join(format(ord(c), '08b') for c in watermark_text)
            binary_watermark += '1111111111111110' 
            
            data_index = 0
            data_len = len(binary_watermark)
            
            for row in img:
                for pixel in row:
                    if data_index < data_len:
                        # Modify the LSB of the blue channel (index 0)
                        pixel[0] = int(bin(pixel[0])[2:-1] + binary_watermark[data_index], 2)
                        data_index += 1
                    else:
                        break
                if data_index >= data_len:
                    break
                    
            cv2.imwrite(output_path, img)
            return True
        except Exception:
            return False

    def extract_watermark(self, image_path: str) -> str:
        """Extracts the LSB watermark."""
        try:
            img = cv2.imread(image_path)
            if img is None:
                return ""
                
            binary_data = ""
            for row in img:
                for pixel in row:
                    binary_data += bin(pixel[0])[-1]
            
            extracted_bin = binary_data.split('1111111111111110')[0]
            bytes_list = [extracted_bin[i: i+8] for i in range(0, len(extracted_bin), 8)]
            return "".join([chr(int(b, 2)) for b in bytes_list if len(b) == 8])
        except Exception:
            return ""
