"""
AI Integration module for BotForge
Handles OpenAI GPT integration and intelligent bot responses
"""

import logging
import json
import asyncio
from typing import Dict, List, Optional, Any
from telegram import Update
from telegram.ext import ContextTypes
from database import Database
from config import Config
import openai
import aiohttp

logger = logging.getLogger(__name__)

class AIIntegration:
    """AI integration for intelligent bot responses"""
    
    def __init__(self, database: Database, config: Config):
        self.database = database
        self.config = config
        self.client = None
        self.conversation_history = {}  # user_id -> conversation history
        
        if config.AI_ENABLED and config.OPENAI_API_KEY:
            try:
                openai.api_key = config.OPENAI_API_KEY
                self.client = openai.AsyncOpenAI(api_key=config.OPENAI_API_KEY)
                logger.info("AI integration initialized successfully")
            except Exception as e:
                logger.error(f"Failed to initialize AI integration: {e}")
                self.client = None
    
    async def generate_response(self, user_id: int, message: str, bot_context: str = "", 
                              conversation_id: str = None) -> Optional[str]:
        """Generate AI response for user message"""
        try:
            if not self.client or not self.config.AI_ENABLED:
                return None
            
            # Get conversation history
            history = await self.get_conversation_history(user_id, conversation_id)
            
            # Build system prompt
            system_prompt = self._build_system_prompt(bot_context)
            
            # Prepare messages for OpenAI
            messages = [{"role": "system", "content": system_prompt}]
            
            # Add conversation history
            for msg in history[-10:]:  # Last 10 messages
                messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
            
            # Add current message
            messages.append({"role": "user", "content": message})
            
            # Generate response
            response = await self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=messages,
                max_tokens=self.config.AI_MAX_TOKENS,
                temperature=0.7,
                presence_penalty=0.1,
                frequency_penalty=0.1
            )
            
            ai_response = response.choices[0].message.content.strip()
            
            # Update conversation history
            await self.update_conversation_history(user_id, conversation_id, "user", message)
            await self.update_conversation_history(user_id, conversation_id, "assistant", ai_response)
            
            return ai_response
            
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return None
    
    async def analyze_sentiment(self, message: str) -> Dict[str, Any]:
        """Analyze message sentiment"""
        try:
            if not self.client or not self.config.AI_ENABLED:
                return {"sentiment": "neutral", "confidence": 0.5}
            
            prompt = f"""
            Analyze the sentiment of this message and return a JSON response with:
            - sentiment: positive, negative, or neutral
            - confidence: float between 0 and 1
            - emotions: list of detected emotions
            - toxicity_score: float between 0 and 1
            
            Message: "{message}"
            """
            
            response = await self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.3
            )
            
            try:
                result = json.loads(response.choices[0].message.content)
                return result
            except json.JSONDecodeError:
                return {"sentiment": "neutral", "confidence": 0.5}
                
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {e}")
            return {"sentiment": "neutral", "confidence": 0.5}
    
    async def detect_spam(self, message: str, user_id: int) -> Dict[str, Any]:
        """Detect spam using AI"""
        try:
            if not self.client or not self.config.AI_ENABLED:
                return {"is_spam": False, "confidence": 0.5}
            
            prompt = f"""
            Analyze this message for spam characteristics and return a JSON response with:
            - is_spam: boolean
            - confidence: float between 0 and 1
            - spam_type: string (advertising, phishing, scam, etc.)
            - reason: string explaining the classification
            
            Message: "{message}"
            """
            
            response = await self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.3
            )
            
            try:
                result = json.loads(response.choices[0].message.content)
                return result
            except json.JSONDecodeError:
                return {"is_spam": False, "confidence": 0.5}
                
        except Exception as e:
            logger.error(f"Error detecting spam: {e}")
            return {"is_spam": False, "confidence": 0.5}
    
    async def translate_message(self, message: str, target_language: str) -> Optional[str]:
        """Translate message to target language"""
        try:
            if not self.client or not self.config.AI_ENABLED:
                return None
            
            prompt = f"Translate this message to {target_language}. Only return the translation, nothing else:\n\n{message}"
            
            response = await self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.3
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error translating message: {e}")
            return None
    
    async def summarize_conversation(self, conversation_history: List[Dict]) -> Optional[str]:
        """Summarize conversation history"""
        try:
            if not self.client or not self.config.AI_ENABLED:
                return None
            
            # Convert history to text
            conversation_text = "\n".join([
                f"{msg['role']}: {msg['content']}" 
                for msg in conversation_history[-20:]  # Last 20 messages
            ])
            
            prompt = f"""
            Summarize this conversation in 2-3 sentences, focusing on the main topics and key points:
            
            {conversation_text}
            """
            
            response = await self.client.chat.completions.create(
                model=self.config.OPENAI_MODEL,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=150,
                temperature=0.5
            )
            
            return response.choices[0].message.content.strip()
            
        except Exception as e:
            logger.error(f"Error summarizing conversation: {e}")
            return None
    
    def _build_system_prompt(self, bot_context: str) -> str:
        """Build system prompt for AI"""
        base_prompt = """You are a helpful and friendly Telegram bot assistant. You should:
1. Be concise and helpful in your responses
2. Maintain a friendly and professional tone
3. Provide accurate and relevant information
4. Respect user privacy and data protection
5. Avoid generating harmful or inappropriate content
6. Keep responses under 200 words unless specifically asked for more detail

"""
        
        if bot_context:
            base_prompt += f"Bot Context: {bot_context}\n\n"
        
        base_prompt += "Remember to be helpful, respectful, and concise in your responses."
        return base_prompt
    
    async def get_conversation_history(self, user_id: int, conversation_id: str = None) -> List[Dict]:
        """Get conversation history for user"""
        try:
            key = f"{user_id}_{conversation_id}" if conversation_id else str(user_id)
            return self.conversation_history.get(key, [])
        except Exception as e:
            logger.error(f"Error getting conversation history: {e}")
            return []
    
    async def update_conversation_history(self, user_id: int, conversation_id: str, 
                                        role: str, content: str):
        """Update conversation history"""
        try:
            key = f"{user_id}_{conversation_id}" if conversation_id else str(user_id)
            
            if key not in self.conversation_history:
                self.conversation_history[key] = []
            
            self.conversation_history[key].append({
                "role": role,
                "content": content,
                "timestamp": asyncio.get_event_loop().time()
            })
            
            # Keep only last 50 messages to prevent memory issues
            if len(self.conversation_history[key]) > 50:
                self.conversation_history[key] = self.conversation_history[key][-50:]
                
        except Exception as e:
            logger.error(f"Error updating conversation history: {e}")
    
    async def clear_conversation_history(self, user_id: int, conversation_id: str = None):
        """Clear conversation history for user"""
        try:
            key = f"{user_id}_{conversation_id}" if conversation_id else str(user_id)
            if key in self.conversation_history:
                del self.conversation_history[key]
        except Exception as e:
            logger.error(f"Error clearing conversation history: {e}")
    
    async def get_ai_usage_stats(self, user_id: int, days: int = 30) -> Dict[str, Any]:
        """Get AI usage statistics for user"""
        try:
            # This would typically query a database table for AI usage
            # For now, return basic stats
            return {
                "total_requests": 0,
                "total_tokens": 0,
                "average_response_time": 0,
                "most_used_features": []
            }
        except Exception as e:
            logger.error(f"Error getting AI usage stats: {e}")
            return {}
    
    def is_available(self) -> bool:
        """Check if AI integration is available"""
        return self.client is not None and self.config.AI_ENABLED
