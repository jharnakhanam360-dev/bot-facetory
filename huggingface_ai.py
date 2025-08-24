"""
Hugging Face AI Integration module for BotForge
Handles local and cloud-based Hugging Face models
"""

import logging
import json
import asyncio
from typing import Dict, List, Optional, Any
import os
from datetime import datetime
import torch
from transformers import (
    AutoTokenizer, AutoModelForCausalLM, AutoModelForSequenceClassification,
    pipeline, TextGenerationPipeline, TextClassificationPipeline
)
from sentence_transformers import SentenceTransformer
import requests
from database import Database
from config import Config

logger = logging.getLogger(__name__)

class HuggingFaceAI:
    """Hugging Face AI integration for BotForge"""
    
    def __init__(self, database: Database, config: Config):
        self.database = database
        self.config = config
        self.models = {}
        self.pipelines = {}
        self.conversation_history = {}
        
        # Create model cache directory
        if not os.path.exists(self.config.MODEL_CACHE_DIR):
            os.makedirs(self.config.MODEL_CACHE_DIR)
        
        # Initialize models based on configuration
        self._initialize_models()
        
        logger.info("Hugging Face AI integration initialized")
    
    def _initialize_models(self):
        """Initialize AI models based on configuration"""
        try:
            if self.config.AI_PROVIDER == "huggingface":
                if self.config.LOCAL_MODELS_ENABLED:
                    self._load_local_models()
                else:
                    self._setup_cloud_models()
            elif self.config.AI_PROVIDER == "local":
                self._load_local_models()
            
            logger.info(f"AI models initialized with provider: {self.config.AI_PROVIDER}")
            
        except Exception as e:
            logger.error(f"Failed to initialize models: {e}")
    
    def _load_local_models(self):
        """Load local Hugging Face models"""
        try:
            device = self._get_device()
            
            # Text generation model
            if self.config.LOCAL_MODEL_TYPE == "text-generation":
                model_path = self.config.LOCAL_MODEL_PATH or self.config.HUGGINGFACE_MODEL
                
                logger.info(f"Loading text generation model: {model_path}")
                
                tokenizer = AutoTokenizer.from_pretrained(
                    model_path,
                    cache_dir=self.config.MODEL_CACHE_DIR,
                    trust_remote_code=True
                )
                
                model = AutoModelForCausalLM.from_pretrained(
                    model_path,
                    cache_dir=self.config.MODEL_CACHE_DIR,
                    torch_dtype=torch.float16 if device == "cuda" else torch.float32,
                    device_map="auto" if device == "cuda" else None,
                    trust_remote_code=True
                )
                
                if device == "cpu":
                    model = model.to(device)
                
                # Add padding token if not present
                if tokenizer.pad_token is None:
                    tokenizer.pad_token = tokenizer.eos_token
                
                self.models["text_generation"] = {
                    "model": model,
                    "tokenizer": tokenizer,
                    "device": device
                }
                
                # Create pipeline
                self.pipelines["text_generation"] = TextGenerationPipeline(
                    model=model,
                    tokenizer=tokenizer,
                    device=0 if device == "cuda" else -1
                )
            
            # Sentiment analysis model
            logger.info("Loading sentiment analysis model")
            sentiment_model = AutoModelForSequenceClassification.from_pretrained(
                "cardiffnlp/twitter-roberta-base-sentiment-latest",
                cache_dir=self.config.MODEL_CACHE_DIR
            )
            sentiment_tokenizer = AutoTokenizer.from_pretrained(
                "cardiffnlp/twitter-roberta-base-sentiment-latest",
                cache_dir=self.config.MODEL_CACHE_DIR
            )
            
            self.models["sentiment"] = {
                "model": sentiment_model,
                "tokenizer": sentiment_tokenizer,
                "device": device
            }
            
            self.pipelines["sentiment"] = TextClassificationPipeline(
                model=sentiment_model,
                tokenizer=sentiment_tokenizer,
                device=0 if device == "cuda" else -1
            )
            
            # Translation model
            logger.info("Loading translation model")
            translation_pipeline = pipeline(
                "translation",
                model="Helsinki-NLP/opus-mt-en-es",  # English to Spanish as default
                cache_dir=self.config.MODEL_CACHE_DIR,
                device=0 if device == "cuda" else -1
            )
            
            self.pipelines["translation"] = translation_pipeline
            
            # Sentence embeddings for similarity
            logger.info("Loading sentence embeddings model")
            self.models["embeddings"] = SentenceTransformer(
                'all-MiniLM-L6-v2',
                cache_folder=self.config.MODEL_CACHE_DIR
            )
            
            logger.info("Local models loaded successfully")
            
        except Exception as e:
            logger.error(f"Error loading local models: {e}")
            raise
    
    def _setup_cloud_models(self):
        """Setup cloud-based Hugging Face models"""
        try:
            if not self.config.HUGGINGFACE_API_KEY:
                logger.warning("No Hugging Face API key provided, using local models")
                self._load_local_models()
                return
            
            # For cloud models, we'll use the Hugging Face Inference API
            self.models["cloud"] = {
                "api_key": self.config.HUGGINGFACE_API_KEY,
                "base_url": "https://api-inference.huggingface.co/models"
            }
            
            logger.info("Cloud models setup completed")
            
        except Exception as e:
            logger.error(f"Error setting up cloud models: {e}")
            raise
    
    def _get_device(self):
        """Get the appropriate device for model inference"""
        if self.config.MODEL_DEVICE == "auto":
            if torch.cuda.is_available() and self.config.USE_GPU:
                return "cuda"
            elif torch.backends.mps.is_available():
                return "mps"
            else:
                return "cpu"
        else:
            return self.config.MODEL_DEVICE
    
    async def generate_response(self, user_id: int, message: str, bot_context: str = "", 
                              conversation_id: str = None) -> Optional[str]:
        """Generate AI response for user message"""
        try:
            if not self.config.HUGGINGFACE_ENABLED:
                return None
            
            # Get conversation history
            history = await self.get_conversation_history(user_id, conversation_id)
            
            # Build context
            context = self._build_context(bot_context, history, message)
            
            # Generate response based on provider
            if self.config.AI_PROVIDER == "huggingface":
                if self.config.LOCAL_MODELS_ENABLED:
                    response = await self._generate_local_response(context)
                else:
                    response = await self._generate_cloud_response(context)
            else:
                response = await self._generate_local_response(context)
            
            if response:
                # Update conversation history
                await self.update_conversation_history(user_id, conversation_id, "user", message)
                await self.update_conversation_history(user_id, conversation_id, "assistant", response)
            
            return response
            
        except Exception as e:
            logger.error(f"Error generating AI response: {e}")
            return None
    
    async def _generate_local_response(self, context: str) -> Optional[str]:
        """Generate response using local model"""
        try:
            if "text_generation" not in self.pipelines:
                return None
            
            pipeline = self.pipelines["text_generation"]
            
            # Generate response
            result = pipeline(
                context,
                max_length=self.config.AI_MAX_TOKENS + len(context),
                num_return_sequences=1,
                temperature=0.7,
                do_sample=True,
                pad_token_id=pipeline.tokenizer.eos_token_id
            )
            
            if result and len(result) > 0:
                generated_text = result[0]['generated_text']
                # Extract only the new part
                response = generated_text[len(context):].strip()
                return response
            
            return None
            
        except Exception as e:
            logger.error(f"Error generating local response: {e}")
            return None
    
    async def _generate_cloud_response(self, context: str) -> Optional[str]:
        """Generate response using Hugging Face cloud API"""
        try:
            if "cloud" not in self.models:
                return None
            
            cloud_config = self.models["cloud"]
            
            headers = {
                "Authorization": f"Bearer {cloud_config['api_key']}",
                "Content-Type": "application/json"
            }
            
            payload = {
                "inputs": context,
                "parameters": {
                    "max_length": self.config.AI_MAX_TOKENS,
                    "temperature": 0.7,
                    "do_sample": True
                }
            }
            
            response = requests.post(
                f"{cloud_config['base_url']}/{self.config.HUGGINGFACE_MODEL}",
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code == 200:
                result = response.json()
                if isinstance(result, list) and len(result) > 0:
                    return result[0].get('generated_text', '').strip()
            
            return None
            
        except Exception as e:
            logger.error(f"Error generating cloud response: {e}")
            return None
    
    async def analyze_sentiment(self, message: str) -> Dict[str, Any]:
        """Analyze message sentiment"""
        try:
            if "sentiment" not in self.pipelines:
                return {"sentiment": "neutral", "confidence": 0.5}
            
            pipeline = self.pipelines["sentiment"]
            result = pipeline(message)
            
            if result and len(result) > 0:
                prediction = result[0]
                label = prediction['label']
                score = prediction['score']
                
                # Map labels to sentiment
                sentiment_map = {
                    'LABEL_0': 'negative',
                    'LABEL_1': 'neutral', 
                    'LABEL_2': 'positive'
                }
                
                return {
                    "sentiment": sentiment_map.get(label, "neutral"),
                    "confidence": score,
                    "emotions": [label],
                    "toxicity_score": 1 - score if label == 'LABEL_0' else 0
                }
            
            return {"sentiment": "neutral", "confidence": 0.5}
            
        except Exception as e:
            logger.error(f"Error analyzing sentiment: {e}")
            return {"sentiment": "neutral", "confidence": 0.5}
    
    async def detect_spam(self, message: str, user_id: int) -> Dict[str, Any]:
        """Detect spam using AI"""
        try:
            # Use sentiment analysis to detect negative/spam patterns
            sentiment_result = await self.analyze_sentiment(message)
            
            # Simple spam detection based on sentiment and keywords
            spam_keywords = ['buy now', 'click here', 'limited time', 'free money', 'lottery', 'winner']
            message_lower = message.lower()
            
            spam_score = 0
            for keyword in spam_keywords:
                if keyword in message_lower:
                    spam_score += 0.3
            
            # Add sentiment-based spam detection
            if sentiment_result['sentiment'] == 'negative':
                spam_score += 0.2
            
            is_spam = spam_score > 0.5
            
            return {
                "is_spam": is_spam,
                "confidence": min(spam_score, 1.0),
                "spam_type": "advertising" if is_spam else "none",
                "reason": f"Spam score: {spam_score:.2f}"
            }
            
        except Exception as e:
            logger.error(f"Error detecting spam: {e}")
            return {"is_spam": False, "confidence": 0.5}
    
    async def translate_message(self, message: str, target_language: str) -> Optional[str]:
        """Translate message to target language"""
        try:
            if "translation" not in self.pipelines:
                return None
            
            pipeline = self.pipelines["translation"]
            
            # Map language codes to model names
            language_models = {
                "es": "Helsinki-NLP/opus-mt-en-es",
                "fr": "Helsinki-NLP/opus-mt-en-fr",
                "de": "Helsinki-NLP/opus-mt-en-de",
                "it": "Helsinki-NLP/opus-mt-en-it",
                "pt": "Helsinki-NLP/opus-mt-en-pt",
                "ru": "Helsinki-NLP/opus-mt-en-ru",
                "zh": "Helsinki-NLP/opus-mt-en-zh",
                "ja": "Helsinki-NLP/opus-mt-en-jap",
                "ko": "Helsinki-NLP/opus-mt-en-ko"
            }
            
            model_name = language_models.get(target_language.lower())
            if not model_name:
                logger.warning(f"Translation model not available for language: {target_language}")
                return None
            
            # For now, use the default model (English to Spanish)
            # In a full implementation, you'd dynamically load the appropriate model
            result = pipeline(message)
            
            if result and len(result) > 0:
                return result[0]['translation_text']
            
            return None
            
        except Exception as e:
            logger.error(f"Error translating message: {e}")
            return None
    
    async def summarize_conversation(self, conversation_history: List[Dict]) -> Optional[str]:
        """Summarize conversation history"""
        try:
            if not conversation_history:
                return None
            
            # Convert history to text
            conversation_text = "\n".join([
                f"{msg['role']}: {msg['content']}" 
                for msg in conversation_history[-20:]  # Last 20 messages
            ])
            
            # Use text generation to create summary
            summary_prompt = f"Summarize this conversation in 2-3 sentences:\n\n{conversation_text}\n\nSummary:"
            
            if self.config.AI_PROVIDER == "huggingface":
                if self.config.LOCAL_MODELS_ENABLED:
                    summary = await self._generate_local_response(summary_prompt)
                else:
                    summary = await self._generate_cloud_response(summary_prompt)
            else:
                summary = await self._generate_local_response(summary_prompt)
            
            return summary
            
        except Exception as e:
            logger.error(f"Error summarizing conversation: {e}")
            return None
    
    def _build_context(self, bot_context: str, history: List[Dict], current_message: str) -> str:
        """Build context for AI model"""
        context_parts = []
        
        # Add bot context
        if bot_context:
            context_parts.append(f"Bot Context: {bot_context}")
        
        # Add conversation history
        if history:
            history_text = "\n".join([
                f"{msg['role']}: {msg['content']}" 
                for msg in history[-10:]  # Last 10 messages
            ])
            context_parts.append(f"Conversation History:\n{history_text}")
        
        # Add current message
        context_parts.append(f"User: {current_message}")
        context_parts.append("Assistant:")
        
        return "\n\n".join(context_parts)
    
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
    
    async def get_model_info(self) -> Dict[str, Any]:
        """Get information about loaded models"""
        try:
            info = {
                "provider": self.config.AI_PROVIDER,
                "local_models_enabled": self.config.LOCAL_MODELS_ENABLED,
                "cloud_enabled": self.config.HUGGINGFACE_ENABLED,
                "device": self._get_device(),
                "loaded_models": list(self.models.keys()),
                "available_pipelines": list(self.pipelines.keys()),
                "model_cache_dir": self.config.MODEL_CACHE_DIR
            }
            
            return info
            
        except Exception as e:
            logger.error(f"Error getting model info: {e}")
            return {}
    
    async def download_model(self, model_name: str) -> bool:
        """Download a Hugging Face model locally"""
        try:
            logger.info(f"Downloading model: {model_name}")
            
            # Download tokenizer
            tokenizer = AutoTokenizer.from_pretrained(
                model_name,
                cache_dir=self.config.MODEL_CACHE_DIR
            )
            
            # Download model
            model = AutoModelForCausalLM.from_pretrained(
                model_name,
                cache_dir=self.config.MODEL_CACHE_DIR
            )
            
            logger.info(f"Model {model_name} downloaded successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error downloading model {model_name}: {e}")
            return False
    
    def is_available(self) -> bool:
        """Check if Hugging Face AI integration is available"""
        return (self.config.HUGGINGFACE_ENABLED and 
                (self.config.LOCAL_MODELS_ENABLED or self.config.HUGGINGFACE_API_KEY))
