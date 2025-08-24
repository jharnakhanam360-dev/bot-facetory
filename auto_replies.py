"""
Auto Replies module for Telegram sub-bots
Handles automatic replies to specific triggers/keywords
"""

import logging
import re
from typing import Dict, List, Optional
from telegram import Update
from telegram.ext import ContextTypes
from database import Database
import random

logger = logging.getLogger(__name__)

class AutoReplyManager:
    """Manages auto-reply functionality for a sub-bot"""
    
    def __init__(self, bot_id: int, database: Database):
        self.bot_id = bot_id
        self.database = database
        self.cached_replies = {}
        self.last_cache_update = 0
        self.cache_duration = 300  # 5 minutes
    
    async def check_and_reply(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Check message for triggers and send auto-reply if match found"""
        try:
            message = update.message
            if not message or not message.text:
                return
            
            # Skip in private chats unless specifically enabled
            chat = update.effective_chat
            if chat.type == 'private':
                return
            
            # Get auto-replies (cached)
            auto_replies = await self.get_cached_auto_replies()
            if not auto_replies:
                return
            
            message_text = message.text.lower().strip()
            
            # Check for exact matches first
            for reply_data in auto_replies:
                trigger = reply_data['trigger_text'].lower()
                
                if await self.is_trigger_match(message_text, trigger):
                    await self.send_auto_reply(update, context, reply_data)
                    logger.info(f"Auto-reply triggered in bot {self.bot_id}: '{trigger}'")
                    break  # Only send one reply per message
                    
        except Exception as e:
            logger.error(f"Error checking auto-replies for bot {self.bot_id}: {e}")
    
    async def get_cached_auto_replies(self) -> List[Dict]:
        """Get auto-replies with caching"""
        try:
            import time
            current_time = time.time()
            
            # Check if cache is still valid
            if (current_time - self.last_cache_update) < self.cache_duration and self.cached_replies:
                return self.cached_replies.get(self.bot_id, [])
            
            # Update cache
            replies = await self.database.get_auto_replies(self.bot_id)
            self.cached_replies[self.bot_id] = replies
            self.last_cache_update = current_time
            
            return replies
            
        except Exception as e:
            logger.error(f"Error getting cached auto-replies: {e}")
            return []
    
    async def is_trigger_match(self, message_text: str, trigger: str) -> bool:
        """Check if message matches trigger (supports various match types)"""
        try:
            # Exact match
            if trigger == message_text:
                return True
            
            # Word match (trigger as whole word)
            if re.search(r'\b' + re.escape(trigger) + r'\b', message_text):
                return True
            
            # Contains match (trigger anywhere in message)
            if trigger in message_text:
                return True
            
            # Pattern match (if trigger starts and ends with /)
            if trigger.startswith('/') and trigger.endswith('/') and len(trigger) > 2:
                pattern = trigger[1:-1]  # Remove / from start and end
                try:
                    if re.search(pattern, message_text, re.IGNORECASE):
                        return True
                except re.error:
                    # Invalid regex pattern, treat as literal text
                    if pattern.lower() in message_text:
                        return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error matching trigger: {e}")
            return False
    
    async def send_auto_reply(self, update: Update, context: ContextTypes.DEFAULT_TYPE, reply_data: Dict):
        """Send auto-reply message"""
        try:
            reply_text = reply_data['reply_text']
            
            # Process variables in reply text
            reply_text = await self.process_reply_variables(reply_text, update)
            
            # Handle multiple reply options (separated by |)
            if '|' in reply_text:
                reply_options = [opt.strip() for opt in reply_text.split('|')]
                reply_text = random.choice(reply_options)
            
            await update.message.reply_text(reply_text)
            
        except Exception as e:
            logger.error(f"Error sending auto-reply: {e}")
    
    async def process_reply_variables(self, reply_text: str, update: Update) -> str:
        """Process variables in reply text"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Available variables
            variables = {
                '{user}': user.first_name or user.username or "User",
                '{username}': f"@{user.username}" if user.username else user.first_name or "User",
                '{user_id}': str(user.id),
                '{chat}': chat.title or "this chat",
                '{chat_id}': str(chat.id),
                '{mention}': user.mention_html(),
                '{first_name}': user.first_name or "User",
                '{last_name}': user.last_name or "",
                '{full_name}': f"{user.first_name or ''} {user.last_name or ''}".strip() or "User"
            }
            
            # Replace variables
            for var, value in variables.items():
                reply_text = reply_text.replace(var, value)
            
            return reply_text
            
        except Exception as e:
            logger.error(f"Error processing reply variables: {e}")
            return reply_text
    
    async def add_auto_reply(self, trigger: str, reply: str, created_by: int) -> bool:
        """Add a new auto-reply"""
        try:
            success = await self.database.add_auto_reply(self.bot_id, trigger, reply, created_by)
            
            if success:
                # Clear cache to force refresh
                self.cached_replies.pop(self.bot_id, None)
                logger.info(f"Auto-reply added for bot {self.bot_id}: '{trigger}'")
            
            return success
            
        except Exception as e:
            logger.error(f"Error adding auto-reply: {e}")
            return False
    
    async def delete_auto_reply(self, reply_id: int) -> bool:
        """Delete an auto-reply"""
        try:
            await self.database.connection.execute(
                "DELETE FROM auto_replies WHERE id = ? AND bot_id = ?",
                (reply_id, self.bot_id)
            )
            await self.database.connection.commit()
            
            # Clear cache
            self.cached_replies.pop(self.bot_id, None)
            
            logger.info(f"Auto-reply {reply_id} deleted for bot {self.bot_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting auto-reply: {e}")
            return False
    
    async def delete_auto_reply_by_trigger(self, trigger: str) -> bool:
        """Delete auto-reply by trigger text"""
        try:
            await self.database.connection.execute(
                "DELETE FROM auto_replies WHERE bot_id = ? AND trigger_text = ?",
                (self.bot_id, trigger)
            )
            await self.database.connection.commit()
            
            # Clear cache
            self.cached_replies.pop(self.bot_id, None)
            
            logger.info(f"Auto-reply with trigger '{trigger}' deleted for bot {self.bot_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting auto-reply by trigger: {e}")
            return False
    
    async def update_auto_reply(self, reply_id: int, trigger: str = None, reply: str = None) -> bool:
        """Update an existing auto-reply"""
        try:
            updates = []
            params = []
            
            if trigger is not None:
                updates.append("trigger_text = ?")
                params.append(trigger)
            
            if reply is not None:
                updates.append("reply_text = ?")
                params.append(reply)
            
            if not updates:
                return False
            
            params.extend([reply_id, self.bot_id])
            
            query = f"UPDATE auto_replies SET {', '.join(updates)} WHERE id = ? AND bot_id = ?"
            
            await self.database.connection.execute(query, params)
            await self.database.connection.commit()
            
            # Clear cache
            self.cached_replies.pop(self.bot_id, None)
            
            logger.info(f"Auto-reply {reply_id} updated for bot {self.bot_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error updating auto-reply: {e}")
            return False
    
    async def toggle_auto_reply(self, reply_id: int) -> bool:
        """Toggle auto-reply active status"""
        try:
            # Get current status
            cursor = await self.database.connection.execute(
                "SELECT is_active FROM auto_replies WHERE id = ? AND bot_id = ?",
                (reply_id, self.bot_id)
            )
            row = await cursor.fetchone()
            
            if not row:
                return False
            
            new_status = not bool(row[0])
            
            await self.database.connection.execute(
                "UPDATE auto_replies SET is_active = ? WHERE id = ? AND bot_id = ?",
                (new_status, reply_id, self.bot_id)
            )
            await self.database.connection.commit()
            
            # Clear cache
            self.cached_replies.pop(self.bot_id, None)
            
            logger.info(f"Auto-reply {reply_id} toggled to {'active' if new_status else 'inactive'}")
            return True
            
        except Exception as e:
            logger.error(f"Error toggling auto-reply: {e}")
            return False
    
    async def get_auto_reply_by_id(self, reply_id: int) -> Optional[Dict]:
        """Get auto-reply by ID"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT * FROM auto_replies WHERE id = ? AND bot_id = ?",
                (reply_id, self.bot_id)
            )
            row = await cursor.fetchone()
            
            if row:
                columns = [description[0] for description in cursor.description]
                return dict(zip(columns, row))
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting auto-reply by ID: {e}")
            return None
    
    async def search_auto_replies(self, query: str) -> List[Dict]:
        """Search auto-replies by trigger or reply text"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT * FROM auto_replies 
                   WHERE bot_id = ? AND (trigger_text LIKE ? OR reply_text LIKE ?)
                   ORDER BY created_at DESC""",
                (self.bot_id, f"%{query}%", f"%{query}%")
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
            
        except Exception as e:
            logger.error(f"Error searching auto-replies: {e}")
            return []
    
    async def get_reply_statistics(self) -> Dict:
        """Get auto-reply statistics"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT COUNT(*) as total, COUNT(CASE WHEN is_active = 1 THEN 1 END) as active FROM auto_replies WHERE bot_id = ?",
                (self.bot_id,)
            )
            row = await cursor.fetchone()
            
            return {
                'total_replies': row[0] if row else 0,
                'active_replies': row[1] if row else 0,
                'inactive_replies': (row[0] - row[1]) if row else 0
            }
            
        except Exception as e:
            logger.error(f"Error getting reply statistics: {e}")
            return {'total_replies': 0, 'active_replies': 0, 'inactive_replies': 0}
