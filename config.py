"""
Configuration module for Telegram Bot Factory
Handles environment variables and bot settings
"""

import os
import json
import logging
from typing import Dict, Any

logger = logging.getLogger(__name__)

class Config:
    """Configuration management class"""
    
    def __init__(self):
        # Main bot configuration
        self.MAIN_BOT_TOKEN = os.getenv("MAIN_BOT_TOKEN", "7045327114:AAE_l_8xkgQHKuSpQLWmgkjiuRdFMxwrI8E")
        self.MAIN_ADMIN_ID = int(os.getenv("MAIN_ADMIN_ID", "6251161332"))
        
        # Database configuration
        self.DATABASE_PATH = os.getenv("DATABASE_PATH", "bot_factory.db")
        
        # Bot factory settings
        self.MAX_BOTS_PER_USER = int(os.getenv("MAX_BOTS_PER_USER", "1"))
        self.MAX_BOTS_PER_VIP_USER = int(os.getenv("MAX_BOTS_PER_VIP_USER", "6"))
        
        # Protection settings
        self.DEFAULT_FLOOD_LIMIT = int(os.getenv("DEFAULT_FLOOD_LIMIT", "5"))
        self.DEFAULT_FLOOD_TIME = int(os.getenv("DEFAULT_FLOOD_TIME", "60"))
        
        # AI Integration settings
        self.OPENAI_API_KEY = os.getenv("OPENAI_API_KEY", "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")
        self.OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        self.AI_ENABLED = os.getenv("AI_ENABLED", "false").lower() == "true"
        self.AI_MAX_TOKENS = int(os.getenv("AI_MAX_TOKENS", "150"))
        
        # Hugging Face settings
        self.HUGGINGFACE_API_KEY = os.getenv("HUGGINGFACE_API_KEY", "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")
        self.HUGGINGFACE_MODEL = os.getenv("HUGGINGFACE_MODEL", "microsoft/DialoGPT-medium")
        self.HUGGINGFACE_ENABLED = os.getenv("HUGGINGFACE_ENABLED", "true").lower() == "true"
        self.LOCAL_MODELS_ENABLED = os.getenv("LOCAL_MODELS_ENABLED", "false").lower() == "true"
        self.MODEL_CACHE_DIR = os.getenv("MODEL_CACHE_DIR", "models")
        self.AI_PROVIDER = os.getenv("AI_PROVIDER", "huggingface")  # openai, huggingface, local
        
        # Local model settings
        self.LOCAL_MODEL_PATH = os.getenv("LOCAL_MODEL_PATH", "")
        self.LOCAL_MODEL_TYPE = os.getenv("LOCAL_MODEL_TYPE", "text-generation")  # text-generation, text-classification, translation
        self.USE_GPU = os.getenv("USE_GPU", "false").lower() == "true"
        self.MODEL_DEVICE = os.getenv("MODEL_DEVICE", "auto")  # auto, cpu, cuda, mps
        
        # Web Dashboard settings
        self.WEB_DASHBOARD_ENABLED = os.getenv("WEB_DASHBOARD_ENABLED", "true").lower() == "true"
        self.WEB_PORT = int(os.getenv("WEB_PORT", "8000"))
        self.WEB_HOST = os.getenv("WEB_HOST", "0.0.0.0")
        self.SECRET_KEY = os.getenv("SECRET_KEY", "your-secret-key-change-this")
        
        # Redis settings for caching and queues
        self.REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")
        self.REDIS_ENABLED = os.getenv("REDIS_ENABLED", "false").lower() == "true"
        
        # File storage settings
        self.UPLOAD_DIR = os.getenv("UPLOAD_DIR", "uploads")
        self.MAX_FILE_SIZE = int(os.getenv("MAX_FILE_SIZE", "10485760"))  # 10MB
        
        # Analytics settings
        self.ANALYTICS_ENABLED = os.getenv("ANALYTICS_ENABLED", "true").lower() == "true"
        self.ANALYTICS_RETENTION_DAYS = int(os.getenv("ANALYTICS_RETENTION_DAYS", "90"))
        
        # Security settings
        self.JWT_SECRET = os.getenv("JWT_SECRET", "your-jwt-secret-change-this")
        self.JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")
        self.JWT_EXPIRY_HOURS = int(os.getenv("JWT_EXPIRY_HOURS", "24"))
        
        # Rank system
        self.RANKS = {
            "OWNER": 100,
            "ADMIN": 80,
            "VIP": 60,
            "MEMBER": 20,
            "RESTRICTED": 0
        }
        
        # Enhanced subscription types with new features
        self.SUBSCRIPTION_TYPES = {
            "FREE": {
                "max_bots": self.MAX_BOTS_PER_USER, 
                "features": ["basic_protection", "auto_replies", "web_dashboard"]
            },
            "VIP": {
                "max_bots": self.MAX_BOTS_PER_VIP_USER, 
                "features": [
                    "advanced_protection", "auto_replies", "custom_commands", 
                    "analytics", "ai_chatbot", "file_upload", "advanced_automation",
                    "web_dashboard", "api_access", "priority_support"
                ]
            },
            "ENTERPRISE": {
                "max_bots": 50,
                "features": [
                    "all_vip_features", "multi_platform", "white_label", 
                    "custom_integrations", "dedicated_support", "sla_guarantee"
                ]
            }
        }
        
        # Validate critical configuration
        self._validate_config()
    
    def _validate_config(self):
        """Validate critical configuration values"""
        if not self.MAIN_BOT_TOKEN or self.MAIN_BOT_TOKEN == "YOUR_BOT_TOKEN_HERE":
            raise ValueError("MAIN_BOT_TOKEN environment variable is required. Please set it to your bot token from @BotFather")
        
        if not self.MAIN_ADMIN_ID or self.MAIN_ADMIN_ID <= 0:
            raise ValueError("MAIN_ADMIN_ID environment variable is required. Please set it to your Telegram user ID")
        
        # Create upload directory if it doesn't exist
        if not os.path.exists(self.UPLOAD_DIR):
            os.makedirs(self.UPLOAD_DIR)
        
        logger.info("Configuration validated successfully")
    
    def get_rank_level(self, rank_name: str) -> int:
        """Get numerical level for a rank"""
        return self.RANKS.get(rank_name.upper(), 0)
    
    def has_permission(self, user_rank: str, required_rank: str) -> bool:
        """Check if user rank has required permissions"""
        user_level = self.get_rank_level(user_rank)
        required_level = self.get_rank_level(required_rank)
        return user_level >= required_level
    
    def get_subscription_limits(self, subscription_type: str) -> Dict[str, Any]:
        """Get limits for a subscription type"""
        return self.SUBSCRIPTION_TYPES.get(subscription_type.upper(), self.SUBSCRIPTION_TYPES["FREE"])
    
    def has_feature(self, subscription_type: str, feature: str) -> bool:
        """Check if subscription type has a specific feature"""
        limits = self.get_subscription_limits(subscription_type)
        return feature in limits.get("features", [])
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert config to dictionary (excluding sensitive data)"""
        return {
            "max_bots_per_user": self.MAX_BOTS_PER_USER,
            "max_bots_per_vip_user": self.MAX_BOTS_PER_VIP_USER,
            "default_flood_limit": self.DEFAULT_FLOOD_LIMIT,
            "default_flood_time": self.DEFAULT_FLOOD_TIME,
            "ranks": self.RANKS,
            "subscription_types": self.SUBSCRIPTION_TYPES,
            "ai_enabled": self.AI_ENABLED,
            "web_dashboard_enabled": self.WEB_DASHBOARD_ENABLED,
            "analytics_enabled": self.ANALYTICS_ENABLED
        }

# Global config instance
config = Config()
