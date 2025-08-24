"""
Protection module for Telegram sub-bots
Handles anti-spam, anti-links, flood protection, and user moderation
"""

import logging
import re
import time
from typing import Dict, List, Optional
from telegram import Update, ChatPermissions
from telegram.ext import ContextTypes
from database import Database
from datetime import datetime, timedelta
import asyncio
import json

logger = logging.getLogger(__name__)

class ProtectionManager:
    """Manages protection features for a sub-bot"""
    
    def __init__(self, bot_id: int, database: Database):
        self.bot_id = bot_id
        self.database = database
        self.flood_tracker = {}  # user_id -> [timestamp, ...]
        self.last_messages = {}  # user_id -> last_message_text
        
        # Common URL patterns
        self.url_patterns = [
            r'http[s]?://(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+',
            r'www\.(?:[a-zA-Z]|[0-9]|[$-_@.&+]|[!*\\(\\),]|(?:%[0-9a-fA-F][0-9a-fA-F]))+',
            r'(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z]{2,}',
            r't\.me/\S+',
            r'telegram\.me/\S+',
            r'@\w+bot\b'
        ]
        
        # Spam keywords (basic list)
        self.spam_keywords = [
            'free money', 'get rich quick', 'make money fast', 'guaranteed income',
            'bitcoin giveaway', 'crypto pump', 'investment opportunity', 'double your money',
            'click here', 'limited time', 'act now', 'hurry up', 'don\'t miss out'
        ]
    
    async def check_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
        """
        Check message against all protection rules
        Returns True if message was blocked, False if allowed
        """
        try:
            user = update.effective_user
            chat = update.effective_chat
            message = update.message
            
            if not message or not message.text:
                return False
            
            # Skip checks for private chats
            if chat.type == 'private':
                return False
            
            # Get protection settings
            settings = await self.database.get_protection_settings(self.bot_id)
            if not settings:
                return False
            
            # Check flood protection
            if await self.check_flood_protection(user.id, settings):
                await self.handle_flood_violation(update, context, settings)
                return True
            
            # Check anti-links
            if settings['anti_links'] and await self.check_links(message.text):
                await self.handle_link_violation(update, context, settings)
                return True
            
            # Check anti-spam
            if settings['anti_spam'] and await self.check_spam(message.text):
                await self.handle_spam_violation(update, context, settings)
                return True
            
            # Check repeated messages
            if await self.check_repeated_messages(user.id, message.text):
                await self.handle_spam_violation(update, context, settings)
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking message protection for bot {self.bot_id}: {e}")
            return False
    
    async def check_flood_protection(self, user_id: int, settings: Dict) -> bool:
        """Check if user is flooding (sending too many messages)"""
        try:
            current_time = time.time()
            flood_limit = settings.get('flood_limit', 5)
            flood_time = settings.get('flood_time', 60)
            
            # Initialize user tracking if not exists
            if user_id not in self.flood_tracker:
                self.flood_tracker[user_id] = []
            
            # Clean old messages outside time window
            user_messages = self.flood_tracker[user_id]
            user_messages = [msg_time for msg_time in user_messages 
                           if current_time - msg_time < flood_time]
            
            # Add current message
            user_messages.append(current_time)
            self.flood_tracker[user_id] = user_messages
            
            # Check if flood limit exceeded
            return len(user_messages) > flood_limit
            
        except Exception as e:
            logger.error(f"Error checking flood protection: {e}")
            return False
    
    async def check_links(self, text: str) -> bool:
        """Check if message contains links"""
        try:
            text_lower = text.lower()
            
            # Check against URL patterns
            for pattern in self.url_patterns:
                if re.search(pattern, text_lower):
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking links: {e}")
            return False
    
    async def check_spam(self, text: str) -> bool:
        """Check if message contains spam keywords"""
        try:
            text_lower = text.lower()
            
            # Check against spam keywords
            for keyword in self.spam_keywords:
                if keyword in text_lower:
                    return True
            
            # Check for excessive capitalization
            if len(text) > 10:
                caps_ratio = sum(1 for c in text if c.isupper()) / len(text)
                if caps_ratio > 0.7:  # More than 70% caps
                    return True
            
            # Check for excessive repetition of characters
            if re.search(r'(.)\1{4,}', text):  # Same character repeated 5+ times
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking spam: {e}")
            return False
    
    async def check_repeated_messages(self, user_id: int, text: str) -> bool:
        """Check if user is sending repeated messages"""
        try:
            if user_id in self.last_messages:
                last_text = self.last_messages[user_id]
                if last_text == text:
                    return True
            
            self.last_messages[user_id] = text
            return False
            
        except Exception as e:
            logger.error(f"Error checking repeated messages: {e}")
            return False
    
    async def handle_flood_violation(self, update: Update, context: ContextTypes.DEFAULT_TYPE, settings: Dict):
        """Handle flood protection violation"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Delete the message
            await update.message.delete()
            
            # Apply action based on settings
            if settings.get('auto_mute', False):
                await self.mute_user(chat.id, user.id, context, duration=300)  # 5 minutes
                logger.info(f"User {user.id} muted for flooding in bot {self.bot_id}")
            elif settings.get('auto_kick', False):
                await self.kick_user(chat.id, user.id, context)
                logger.info(f"User {user.id} kicked for flooding in bot {self.bot_id}")
            
            # Log warning
            await self.log_warning(user.id, "flood", "Excessive message sending")
            
        except Exception as e:
            logger.error(f"Error handling flood violation: {e}")
    
    async def handle_link_violation(self, update: Update, context: ContextTypes.DEFAULT_TYPE, settings: Dict):
        """Handle link posting violation"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Delete the message
            await update.message.delete()
            
            # Send warning
            warning_msg = await context.bot.send_message(
                chat_id=chat.id,
                text=f"⚠️ {user.mention_html()}, links are not allowed in this chat!",
                parse_mode='HTML'
            )
            
            # Delete warning after 10 seconds
            await asyncio.sleep(10)
            try:
                await warning_msg.delete()
            except:
                pass
            
            # Apply action if configured
            if settings.get('auto_mute', False):
                await self.mute_user(chat.id, user.id, context, duration=600)  # 10 minutes
            
            # Log warning
            await self.log_warning(user.id, "links", "Posted unauthorized link")
            
            logger.info(f"User {user.id} posted link in bot {self.bot_id}")
            
        except Exception as e:
            logger.error(f"Error handling link violation: {e}")
    
    async def handle_spam_violation(self, update: Update, context: ContextTypes.DEFAULT_TYPE, settings: Dict):
        """Handle spam violation"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Delete the spam message
            try:
                await context.bot.delete_message(chat.id, update.message.message_id)
            except Exception:
                pass  # Message might already be deleted
            
            # Issue warning
            await self.issue_warning(update, context, "spam", "Spam message detected")
            
            # Take action based on settings
            if settings.get('auto_mute', True):
                await self.mute_user(update, context, 300)  # 5 minutes mute
            elif settings.get('auto_kick', False):
                await self.kick_user(update, context)
                
        except Exception as e:
            logger.error(f"Error handling spam violation: {e}")
    
    async def issue_warning(self, update: Update, context: ContextTypes.DEFAULT_TYPE, warning_type: str, reason: str):
        """Issue a warning to a user"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Save warning to database
            await self.database.connection.execute(
                """INSERT INTO user_warnings (bot_id, user_id, warning_type, reason, warned_by) 
                   VALUES (?, ?, ?, ?, ?)""",
                (self.bot_id, user.id, warning_type, reason, user.id)
            )
            await self.database.connection.commit()
            
            # Update statistics
            await self.database.update_bot_statistics(self.bot_id, "warnings_issued")
            
            # Send warning message
            warning_text = f"""⚠️ **Warning Issued**

👤 **User:** {user.first_name} (@{user.username or 'No username'})
🚫 **Reason:** {reason}
📅 **Time:** {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

⚠️ **This is a warning. Further violations may result in temporary or permanent restrictions.**"""
            
            await context.bot.send_message(chat.id, warning_text)
            
            # Send private message to user if possible
            try:
                await context.bot.send_message(
                    user.id,
                    f"⚠️ You received a warning in {chat.title} for: {reason}"
                )
            except Exception:
                pass  # User might have blocked the bot
            
            logger.info(f"Warning issued to user {user.id} in bot {self.bot_id} for {warning_type}")
            
        except Exception as e:
            logger.error(f"Error issuing warning: {e}")
    
    async def mute_user(self, chat_id: int, user_id: int, context: ContextTypes.DEFAULT_TYPE, duration: int = 300):
        """Mute a user for specified duration (in seconds)"""
        try:
            # Create restricted permissions
            permissions = ChatPermissions(
                can_send_messages=False,
                can_send_media_messages=False,
                can_send_polls=False,
                can_send_other_messages=False,
                can_add_web_page_previews=False,
                can_change_info=False,
                can_invite_users=False,
                can_pin_messages=False
            )
            
            # Calculate unmute time
            until_date = datetime.now() + timedelta(seconds=duration)
            
            # Apply restrictions
            await context.bot.restrict_chat_member(
                chat_id=chat_id,
                user_id=user_id,
                permissions=permissions,
                until_date=until_date
            )
            
            logger.info(f"User {user_id} muted for {duration} seconds in chat {chat_id}")
            
        except Exception as e:
            logger.error(f"Error muting user {user_id}: {e}")
    
    async def kick_user(self, chat_id: int, user_id: int, context: ContextTypes.DEFAULT_TYPE):
        """Kick a user from the chat"""
        try:
            await context.bot.ban_chat_member(chat_id=chat_id, user_id=user_id)
            # Immediately unban to allow rejoin
            await context.bot.unban_chat_member(chat_id=chat_id, user_id=user_id)
            
            logger.info(f"User {user_id} kicked from chat {chat_id}")
            
        except Exception as e:
            logger.error(f"Error kicking user {user_id}: {e}")
    
    async def log_warning(self, user_id: int, warning_type: str, reason: str):
        """Log a warning to the database"""
        try:
            await self.database.connection.execute(
                """INSERT INTO user_warnings (bot_id, user_id, warning_type, reason, warned_by) 
                   VALUES (?, ?, ?, ?, ?)""",
                (self.bot_id, user_id, warning_type, reason, 0)  # 0 for system warnings
            )
            await self.database.connection.commit()
            
        except Exception as e:
            logger.error(f"Error logging warning: {e}")
    
    async def get_user_warnings(self, user_id: int) -> List[Dict]:
        """Get all warnings for a user"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT warning_type, reason, warned_at 
                   FROM user_warnings 
                   WHERE bot_id = ? AND user_id = ? 
                   ORDER BY warned_at DESC""",
                (self.bot_id, user_id)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Error getting user warnings: {e}")
            return []
    
    async def clear_user_warnings(self, user_id: int) -> bool:
        """Clear all warnings for a user"""
        try:
            await self.database.connection.execute(
                "DELETE FROM user_warnings WHERE bot_id = ? AND user_id = ?",
                (self.bot_id, user_id)
            )
            await self.database.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error clearing user warnings: {e}")
            return False
    
    async def update_protection_settings(self, settings: Dict) -> bool:
        """Update protection settings for the bot"""
        try:
            await self.database.connection.execute(
                """UPDATE protection_settings 
                   SET anti_links = ?, anti_spam = ?, flood_limit = ?, flood_time = ?, 
                       auto_kick = ?, auto_mute = ?, settings = ?
                   WHERE bot_id = ?""",
                (
                    settings.get('anti_links', True),
                    settings.get('anti_spam', True),
                    settings.get('flood_limit', 5),
                    settings.get('flood_time', 60),
                    settings.get('auto_kick', False),
                    settings.get('auto_mute', True),
                    json.dumps(settings.get('extra_settings', {})),
                    self.bot_id
                )
            )
            await self.database.connection.commit()
            return True
            
        except Exception as e:
            logger.error(f"Error updating protection settings: {e}")
            return False
