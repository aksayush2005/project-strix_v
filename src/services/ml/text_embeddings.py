"""
Text Embedding Service

Generates semantic embeddings for text content using sentence-transformers.
Enables embedding-based similarity matching for pirated content detection.

Embeddings are used for:
- Title/description matching with better semantic understanding
- Stream detection (matching stream descriptions to live matches)
- Content fingerprinting (identifying reuploads with paraphrased titles)
"""

import logging
import numpy as np
from typing import Optional
from sentence_transformers import SentenceTransformer, util

logger = logging.getLogger(__name__)


class TextEmbeddingService:
    """Generates and compares semantic text embeddings for content matching."""
    
    def __init__(self, model_name: str = "all-MiniLM-L6-v2"):
        """
        Initialize text embedding service.
        
        Args:
            model_name: Sentence-transformers model to use. Defaults to all-MiniLM-L6-v2
                       which is lightweight (22M params) and fast.
        """
        try:
            self.model = SentenceTransformer(model_name)
            self.embedding_dim = self.model.get_sentence_embedding_dimension()
            logger.info(f"Loaded text embedding model: {model_name} (dim={self.embedding_dim})")
        except Exception as e:
            logger.error(f"Failed to load embedding model {model_name}: {e}")
            raise
    
    def encode(self, texts: str | list[str], batch_size: int = 32) -> np.ndarray:
        """
        Encode text(s) to embeddings.
        
        Args:
            texts: Single text or list of texts to encode
            batch_size: Batch size for encoding
            
        Returns:
            numpy array of shape (n_texts, embedding_dim)
        """
        if isinstance(texts, str):
            texts = [texts]
        
        try:
            embeddings = self.model.encode(texts, batch_size=batch_size, convert_to_numpy=True)
            return embeddings
        except Exception as e:
            logger.error(f"Embedding encoding failed: {e}")
            raise
    
    def semantic_similarity(self, text1: str, text2: str) -> float:
        """
        Calculate semantic similarity between two texts (0-1).
        
        Args:
            text1: First text
            text2: Second text
            
        Returns:
            Similarity score from 0 (completely different) to 1 (identical meaning)
        """
        try:
            embeddings = self.model.encode([text1, text2], convert_to_numpy=True)
            similarity = util.cos_sim(embeddings[0], embeddings[1]).item()
            return float(similarity)
        except Exception as e:
            logger.error(f"Similarity calculation failed: {e}")
            return 0.0
    
    def batch_similarity(self, query: str, candidates: list[str]) -> list[float]:
        """
        Calculate similarity between query and multiple candidates.
        
        Args:
            query: Query text
            candidates: List of candidate texts
            
        Returns:
            List of similarity scores (one per candidate)
        """
        try:
            query_embedding = self.model.encode(query, convert_to_numpy=True)
            candidate_embeddings = self.model.encode(candidates, convert_to_numpy=True)
            
            similarities = util.cos_sim(query_embedding, candidate_embeddings)[0]
            return [float(sim) for sim in similarities]
        except Exception as e:
            logger.error(f"Batch similarity calculation failed: {e}")
            return [0.0] * len(candidates)
    
    def find_top_matches(self, query: str, candidates: list[str], top_k: int = 5) -> list[tuple[str, float]]:
        """
        Find top-k most similar candidates to query.
        
        Args:
            query: Query text
            candidates: List of candidate texts
            top_k: Number of top matches to return
            
        Returns:
            List of (candidate, similarity_score) tuples, sorted by similarity
        """
        if not candidates:
            return []
        
        try:
            similarities = self.batch_similarity(query, candidates)
            ranked = sorted(zip(candidates, similarities), key=lambda x: x[1], reverse=True)
            return ranked[:top_k]
        except Exception as e:
            logger.error(f"Top matches search failed: {e}")
            return []
    
    def get_sports_context_embedding(self, sport: str, league: str, teams: list[str]) -> dict:
        """
        Create semantic context for a live sports match.
        
        Generates embeddings for match context to improve detection
        of pirated streams with variations in title/description.
        
        Args:
            sport: Sport type (soccer, basketball, cricket, etc.)
            league: League name (Premier League, NBA, IPL, etc.)
            teams: List of team names
            
        Returns:
            Dict with embeddings and metadata for context matching
        """
        try:
            # Create diverse phrasings of the match
            context_phrases = [
                f"{league} {' vs '.join(teams)} live",
                f"{sport} match {teams[0]} {teams[1]}",
                f"{league} live stream {teams[0]} vs {teams[1]}",
                f"Watch {' vs '.join(teams)} {sport}",
                f"Live {sport}: {league} - {teams[0]} vs {teams[1]}",
            ]
            
            embeddings = self.model.encode(context_phrases, convert_to_numpy=True)
            
            return {
                "sport": sport,
                "league": league,
                "teams": teams,
                "context_phrases": context_phrases,
                "embeddings": embeddings,
                "embedding_dim": self.embedding_dim,
            }
        except Exception as e:
            logger.error(f"Failed to create sports context embedding: {e}")
            return {}
    
    def match_against_sports_context(self, text: str, context: dict, threshold: float = 0.5) -> Optional[float]:
        """
        Check if text matches a sports match context.
        
        Args:
            text: Text to check
            context: Sports context dict from get_sports_context_embedding
            threshold: Minimum similarity threshold to consider a match
            
        Returns:
            Max similarity score if above threshold, None otherwise
        """
        if not context or "embeddings" not in context:
            return None
        
        try:
            text_embedding = self.model.encode(text, convert_to_numpy=True)
            similarities = util.cos_sim(text_embedding, context["embeddings"])[0]
            max_similarity = float(similarities.max())
            
            if max_similarity >= threshold:
                return max_similarity
            return None
        except Exception as e:
            logger.error(f"Sports context matching failed: {e}")
            return None
