"""
AI Manager module for BotForge
Unified interface for OpenAI and Hugging Face AI models
"""

import logging
from typing import Dict, List, Optional, Any
from ai_integration import AIIntegration
from huggingface_ai import HuggingFaceAI
from database import Database
from config import Config

logger = logging.getLogger(__name__)

class AIManager:
    """Unified AI manager for BotForge"""
    
    def __init__(self, database: Database, config: Config, 
                 openai_ai: AIIntegration = None, 
                 huggingface_ai: HuggingFaceAI = None):
        self.database = database
        self.config = config
        self.openai_ai = openai_ai
        self.huggingface_ai = huggingface_ai
        
        # Determine primary AI provider
        self.primary_provider = self._determine_primary_provider()
        
        logger.info(f"AI Manager initialized with primary provider: {self.primary_provider}")
    
    def _determine_primary_provider(self) -> str:
        """Determine the primary AI provider based on configuration"""
        if self.config.AI_PROVIDER == "openai" and self.openai_ai and self.openai_ai.is_available():
            return "openai"
        elif self.config.AI_PROVIDER == "huggingface" and self.huggingface_ai and self.huggingface_ai.is_available():
            return "huggingface"
        elif self.config.AI_PROVIDER == "local" and self.huggingface_ai and self.huggingface_ai.is_available():
            return "local"
        else:
            # Fallback logic
            if self.huggingface_ai and self.huggingface_ai.is_available():
                return "huggingface"
            elif self.openai_ai and self.openai_ai.is_available():
                return "openai"
            else:
                return "none"
    
    async def generate_response(self, user_id: int, message: str, bot_context: str = "", 
                              conversation_id: str = None, provider: str = None) -> Optional[str]:
        """Generate AI response using the specified or primary provider"""
        try:
            # Use specified provider or fall back to primary
            target_provider = provider or self.primary_provider
            
            if target_provider == "openai" and self.openai_ai:
                return await self.openai_ai.generate_response(user_id, message, bot_context, conversation_id)
            elif target_provider in ["huggingface", "local"] and self.huggingface_ai:
                return await self.huggingface_ai.generate_response(user_id, message, bot_context, conversation_id)
            else:
                logger.warning(f"No AI provider available for: {target_provider}")
                return None
                
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return None
    
    async def analyze_sentiment(self, message: str, provider: str = None) -> Dict[str, Any]:
        """Analyze message sentiment"""
        try:
            target_provider = provider or self.primary_provider
            
            if target_provider == "openai" and self.openai_ai:
                return await self.openai_ai.analyze_sentiment(message)
            elif target_provider in ["huggingface", "local"] and self.huggingface_ai:
                return await self.huggingface_ai.analyze_sentiment(message)
            else:
                return {"sentiment": "neutral", "confidence": 0.5}
                
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {e}")
            return {"sentiment": "neutral", "confidence": 0.5}
    
    async def detect_spam(self, message: str, user_id: int, provider: str = None) -> Dict[str, Any]:
        """Detect spam using AI"""
        try:
            target_provider = provider or self.primary_provider
            
            if target_provider == "openai" and self.openai_ai:
                return await self.openai_ai.detect_spam(message, user_id)
            elif target_provider in ["huggingface", "local"] and self.huggingface_ai:
                return await self.huggingface_ai.detect_spam(message, user_id)
            else:
                return {"is_spam": False, "confidence": 0.5}
                
        except Exception as e:
            logger.error(f"Error detecting spam: {e}")
            return {"is_spam": False, "confidence": 0.5}
    
    async def translate_message(self, message: str, target_language: str, provider: str = None) -> Optional[str]:
        """Translate message to target language"""
        try:
            target_provider = provider or self.primary_provider
            
            if target_provider == "openai" and self.openai_ai:
                return await self.openai_ai.translate_message(message, target_language)
            elif target_provider in ["huggingface", "local"] and self.huggingface_ai:
                return await self.huggingface_ai.translate_message(message, target_language)
            else:
                return None
                
        except Exception as e:
            logger.error(f"Error translating message: {e}")
            return None
    
    async def summarize_conversation(self, conversation_history: List[Dict], provider: str = None) -> Optional[str]:
        """Summarize conversation history"""
        try:
            target_provider = provider or self.primary_provider
            
            if target_provider == "openai" and self.openai_ai:
                return await self.openai_ai.summarize_conversation(conversation_history)
            elif target_provider in ["huggingface", "local"] and self.huggingface_ai:
                return await self.huggingface_ai.summarize_conversation(conversation_history)
            else:
                return None
                
        except Exception as e:
            logger.error(f"Error summarizing conversation: {e}")
            return None
    
    async def get_conversation_history(self, user_id: int, conversation_id: str = None) -> List[Dict]:
        """Get conversation history from the primary provider"""
        try:
            if self.primary_provider == "openai" and self.openai_ai:
                return await self.openai_ai.get_conversation_history(user_id, conversation_id)
            elif self.primary_provider in ["huggingface", "local"] and self.huggingface_ai:
                return await self.huggingface_ai.get_conversation_history(user_id, conversation_id)
            else:
                return []
                
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []
    
    async def update_conversation_history(self, user_id: int, conversation_id: str, 
                                        role: str, content: str):
        """Update conversation history in the primary provider"""
        try:
            if self.primary_provider == "openai" and self.openai_ai:
                await self.openai_ai.update_conversation_history(user_id, conversation_id, role, content)
            elif self.primary_provider in ["huggingface", "local"] and self.huggingface_ai:
                await self.huggingface_ai.update_conversation_history(user_id, conversation_id, role, content)
                
        except Exception as e:
            logger.error(f"Error updating conversation history: {e}")
    
    async def clear_conversation_history(self, user_id: int, conversation_id: str = None):
        """Clear conversation history from the primary provider"""
        try:
            if self.primary_provider == "openai" and self.openai_ai:
                await self.openai_ai.clear_conversation_history(user_id, conversation_id)
            elif self.primary_provider in ["huggingface", "local"] and self.huggingface_ai:
                await self.huggingface_ai.clear_conversation_history(user_id, conversation_id)
                
        except Exception as e:
            logger.error(f"Error clearing conversation history: {e}")
    
    async def get_ai_status(self) -> Dict[str, Any]:
        """Get status of all AI providers"""
        try:
            status = {
                "primary_provider": self.primary_provider,
                "config_provider": self.config.AI_PROVIDER,
                "providers": {}
            }
            
            # OpenAI status
            if self.openai_ai:
                status["providers"]["openai"] = {
                    "available": self.openai_ai.is_available(),
                    "enabled": self.config.AI_ENABLED
                }
            
            # Hugging Face status
            if self.huggingface_ai:
                status["providers"]["huggingface"] = {
                    "available": self.huggingface_ai.is_available(),
                    "enabled": self.config.HUGGINGFACE_ENABLED,
                    "local_models": self.config.LOCAL_MODELS_ENABLED,
                    "model_info": await self.huggingface_ai.get_model_info()
                }
            
            return status
            
        except Exception as e:
            logger.error(f"Error getting AI status: {e}")
            return {"error": str(e)}
    
    async def switch_provider(self, provider: str) -> bool:
        """Switch the primary AI provider"""
        try:
            if provider == "openai" and self.openai_ai and self.openai_ai.is_available():
                self.primary_provider = "openai"
                logger.info("Switched to OpenAI provider")
                return True
            elif provider in ["huggingface", "local"] and self.huggingface_ai and self.huggingface_ai.is_available():
                self.primary_provider = provider
                logger.info(f"Switched to {provider} provider")
                return True
            else:
                logger.warning(f"Cannot switch to provider: {provider} - not available")
                return False
                
        except Exception as e:
            logger.error(f"Error switching provider: {e}")
            return False
    
    def is_available(self) -> bool:
        """Check if any AI provider is available"""
        return self.primary_provider != "none"
    
    def get_available_providers(self) -> List[str]:
        """Get list of available AI providers"""
        providers = []
        
        if self.openai_ai and self.openai_ai.is_available():
            providers.append("openai")
        
        if self.huggingface_ai and self.huggingface_ai.is_available():
            if self.config.LOCAL_MODELS_ENABLED:
                providers.append("local")
            else:
                providers.append("huggingface")
        
        return providers
