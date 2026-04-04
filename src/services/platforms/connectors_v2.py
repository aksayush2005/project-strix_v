"""
PlatformConnectorService - Enhanced with comprehensive logging and aggressive piracy detection
"""

# THIS IS A REFERENCE/STUB - Main implementation is in connectors.py
# This file shows the key improvements needed:

# KEY FIXES:
# 1. Add comprehensive logging at EVERY step to see what's happening
# 2. Lower thresholds from 0.1 to 0.01 to catch MORE matches
# 3. Add more piracy keywords: movies, series, watch, crack
# 4. Increase limits: YouTube 20->30, Telegram 25->100, Discord 50->100
# 5. Better error messages with exc_info=True
# 6. Return actual web URLs with snippet text
# 7. Check if APIs are actually getting responses

# EXAMPLE LOGGING ADDITIONS IN collect_observations():

"""
logger.info(f"[Collect] Starting search for: {asset.title} (owner: {asset.rights_owner})")
logger.info(f"[Collect] Targets: {targets}")

# For YouTube:
logger.info(f"[YouTube] Searching for: {search_query}")
logger.info(f"[YouTube] Standard search found {len(videos)} videos")
logger.error(f"[YouTube] Search failed: {type(exc).__name__}: {exc}", exc_info=True)

# For Web:
logger.info(f"[Web] Starting comprehensive search...")
logger.info(f"[Web] Deep search found {len(web_results)} results")
logger.info(f"[Web] Direct checks found {len(piracy_results)} piracy site matches")

# For Telegram:
logger.info(f"[Telegram] Fetching updates...")
logger.info(f"[Telegram] Received {len(tg_updates)} messages")
logger.info(f"[Telegram] Generated {tg_obs_count} observations")

# For Discord:
logger.info(f"[Discord] Fetching messages from channel {channel_id}...")
logger.info(f"[Discord] Received {len(messages)} messages")
logger.info(f"[Discord] Generated {discord_obs_count} observations")
"""

# THRESHOLD CHANGES:
# OLD: if text_match_score > 0.1 or has_piracy_keywords:
# NEW: if text_match_score > 0.01 or has_piracy_keywords:

# MESSAGE LIMITS:
# YouTube: 15 -> 20
# Telegram: 25 -> 100
# Discord: 50 -> 100

# SCORE BOOST:
# OLD: +0.15 for piracy keywords
# NEW: +0.25 for piracy keywords (more aggressive)

# KEYWORDS ADDED:
# OLD: ["download", "free", "stream", "pirated", "leaked"]
# NEW: ["download", "free", "stream", "pirated", "leaked", "watch", "movies", "series"]
#      FOR DISCORD: also add "crack"
