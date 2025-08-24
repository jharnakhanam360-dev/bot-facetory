"""
Bot Factory module for creating and managing sub-bots
Handles the creation, configuration, and lifecycle of Telegram sub-bots
"""

import logging
import asyncio
from typing import Dict, Optional, List
from telegram.ext import Application
from telegram import Bot
from database import Database
from sub_bot import SubBot
from config import Config
import json

logger = logging.getLogger(__name__)

class BotFactory:
    """Factory class for creating and managing Telegram sub-bots"""
    
    def __init__(self, database: Database):
        self.database = database
        self.config = Config()
        self.active_bots = {}  # bot_id -> SubBot instance
        
    async def validate_bot_token(self, token: str) -> Optional[Dict]:
        """Validate a bot token and return bot info"""
        try:
            bot = Bot(token)
            bot_info = await bot.get_me()
            return {
                'id': bot_info.id,
                'username': bot_info.username,
                'first_name': bot_info.first_name,
                'can_join_groups': bot_info.can_join_groups,
                'can_read_all_group_messages': bot_info.can_read_all_group_messages,
                'supports_inline_queries': bot_info.supports_inline_queries
            }
        except Exception as e:
            logger.error(f"Invalid bot token: {e}")
            return None
    
    async def create_bot(self, owner_id: int, bot_token: str, bot_name: str) -> Optional[int]:
        """Create a new sub-bot"""
        try:
            # Validate bot token
            bot_info = await self.validate_bot_token(bot_token)
            if not bot_info:
                logger.error(f"Invalid bot token provided by user {owner_id}")
                return None
            
            # Check user's bot limit
            user = await self.database.get_user(owner_id)
            if not user:
                logger.error(f"User {owner_id} not found")
                return None
            
            user_bots = await self.database.get_user_bots(owner_id)
            subscription_limits = self.config.get_subscription_limits(user['subscription_type'])
            
            if len(user_bots) >= subscription_limits['max_bots']:
                logger.warning(f"User {owner_id} reached bot limit ({subscription_limits['max_bots']})")
                return None
            
            # Create bot in database
            bot_id = await self.database.create_bot(
                owner_id=owner_id,
                bot_token=bot_token,
                bot_name=bot_name,
                bot_username=bot_info['username']
            )
            
            if bot_id:
                logger.info(f"Bot {bot_id} created successfully for user {owner_id}")
                return bot_id
            else:
                logger.error(f"Failed to create bot in database for user {owner_id}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to create bot for user {owner_id}: {e}")
            return None
    
    async def create_sub_bot_instance(self, bot_data: Dict, ai_integration=None, huggingface_ai=None, enhanced_analytics=None, file_manager=None) -> Optional[SubBot]:
        """Create a SubBot instance from database data"""
        try:
            sub_bot = SubBot(
                bot_id=bot_data['id'],
                bot_token=bot_data['bot_token'],
                bot_name=bot_data['bot_name'],
                owner_id=bot_data['owner_id'],
                database=self.database,
                ai_integration=ai_integration,
                huggingface_ai=huggingface_ai,
                enhanced_analytics=enhanced_analytics,
                file_manager=file_manager
            )
            
            await sub_bot.initialize()
            return sub_bot
            
        except Exception as e:
            logger.error(f"Failed to create sub-bot instance for bot {bot_data['id']}: {e}")
            return None
    
    async def start_bot(self, bot_id: int) -> bool:
        """Start a specific bot"""
        try:
            if bot_id in self.active_bots:
                logger.warning(f"Bot {bot_id} is already running")
                return True
            
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                logger.error(f"Bot {bot_id} not found")
                return False
            
            if not bot_data['is_active']:
                logger.warning(f"Bot {bot_id} is disabled")
                return False
            
            sub_bot = await self.create_sub_bot_instance(bot_data)
            if sub_bot:
                await sub_bot.start()
                self.active_bots[bot_id] = sub_bot
                logger.info(f"Bot {bot_id} started successfully")
                return True
            else:
                logger.error(f"Failed to start bot {bot_id}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to start bot {bot_id}: {e}")
            return False
    
    async def stop_bot(self, bot_id: int) -> bool:
        """Stop a specific bot"""
        try:
            if bot_id not in self.active_bots:
                logger.warning(f"Bot {bot_id} is not running")
                return True
            
            await self.active_bots[bot_id].stop()
            del self.active_bots[bot_id]
            logger.info(f"Bot {bot_id} stopped successfully")
            return True
            
        except Exception as e:
            logger.error(f"Failed to stop bot {bot_id}: {e}")
            return False
    
    async def restart_bot(self, bot_id: int) -> bool:
        """Restart a specific bot"""
        try:
            await self.stop_bot(bot_id)
            await asyncio.sleep(1)  # Small delay
            return await self.start_bot(bot_id)
        except Exception as e:
            logger.error(f"Failed to restart bot {bot_id}: {e}")
            return False
    
    async def delete_bot(self, bot_id: int, owner_id: int) -> bool:
        """Delete a bot (only by owner or main admin)"""
        try:
            # Verify ownership
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                logger.error(f"Bot {bot_id} not found")
                return False
            
            if bot_data['owner_id'] != owner_id and owner_id != self.config.MAIN_ADMIN_ID:
                logger.warning(f"User {owner_id} attempted to delete bot {bot_id} without permission")
                return False
            
            # Stop bot if running
            await self.stop_bot(bot_id)
            
            # Delete from database
            success = await self.database.delete_bot(bot_id)
            if success:
                logger.info(f"Bot {bot_id} deleted successfully by user {owner_id}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to delete bot {bot_id}: {e}")
            return False
    
    async def toggle_bot_status(self, bot_id: int, owner_id: int) -> bool:
        """Toggle bot active/inactive status"""
        try:
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                return False
            
            # Verify ownership
            if bot_data['owner_id'] != owner_id and owner_id != self.config.MAIN_ADMIN_ID:
                return False
            
            new_status = not bot_data['is_active']
            success = await self.database.update_bot_status(bot_id, new_status)
            
            if success:
                if new_status:
                    await self.start_bot(bot_id)
                else:
                    await self.stop_bot(bot_id)
                
                logger.info(f"Bot {bot_id} status changed to {'active' if new_status else 'inactive'}")
            
            return success
            
        except Exception as e:
            logger.error(f"Failed to toggle bot {bot_id} status: {e}")
            return False
    
    def get_active_bot_count(self) -> int:
        """Get number of currently active bots"""
        return len(self.active_bots)
    
    def get_bot_status(self, bot_id: int) -> str:
        """Get current status of a bot"""
        if bot_id in self.active_bots:
            return "running"
        return "stopped"
    
    async def get_bot_statistics(self) -> Dict:
        """Get overall bot factory statistics"""
        try:
            total_bots = len(await self.database.get_active_bots())
            running_bots = len(self.active_bots)
            
            return {
                'total_bots': total_bots,
                'running_bots': running_bots,
                'stopped_bots': total_bots - running_bots,
                'active_bot_ids': list(self.active_bots.keys())
            }
        except Exception as e:
            logger.error(f"Failed to get bot statistics: {e}")
            return {}
    
    async def shutdown(self):
        """Shutdown all active bots"""
        logger.info("Shutting down all active bots...")
        
        for bot_id in list(self.active_bots.keys()):
            await self.stop_bot(bot_id)
        
        logger.info("All bots shut down successfully")
