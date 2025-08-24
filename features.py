"""
Advanced Features Module for BotForge
Adds premium features like analytics, automation, and advanced management
"""

import logging
import asyncio
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
import json
import aiohttp

logger = logging.getLogger(__name__)

class AdvancedFeatures:
    """Advanced features for BotForge"""
    
    def __init__(self, database, config):
        self.database = database
        self.config = config
    
    async def get_advanced_analytics(self, bot_id: int, days: int = 30) -> Dict:
        """Get advanced analytics for a bot"""
        try:
            # Get basic stats
            basic_stats = await self.database.get_bot_statistics(bot_id, days)
            
            # Calculate growth rate
            previous_stats = await self.database.get_bot_statistics(bot_id, days * 2)
            current_stats = await self.database.get_bot_statistics(bot_id, days)
            
            growth_rate = 0
            if previous_stats.get('total_messages', 0) > 0:
                growth_rate = ((current_stats.get('total_messages', 0) - previous_stats.get('total_messages', 0)) / 
                              previous_stats.get('total_messages', 0)) * 100
            
            # Get user engagement
            total_users = await self.get_bot_users_count(bot_id)
            active_users = await self.get_active_users_count(bot_id, days)
            
            engagement_rate = 0
            if total_users > 0:
                engagement_rate = (active_users / total_users) * 100
            
            return {
                'basic_stats': basic_stats,
                'growth_rate': round(growth_rate, 2),
                'total_users': total_users,
                'active_users': active_users,
                'engagement_rate': round(engagement_rate, 2),
                'period_days': days
            }
        except Exception as e:
            logger.error(f"Error getting advanced analytics: {e}")
            return {}
    
    async def get_bot_users_count(self, bot_id: int) -> int:
        """Get total users count for a bot"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT COUNT(DISTINCT user_id) FROM user_warnings WHERE bot_id = ?",
                (bot_id,)
            )
            row = await cursor.fetchone()
            return row[0] if row else 0
        except Exception as e:
            logger.error(f"Error getting bot users count: {e}")
            return 0
    
    async def get_active_users_count(self, bot_id: int, days: int) -> int:
        """Get active users count for a bot in last N days"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT COUNT(DISTINCT user_id) FROM user_warnings 
                   WHERE bot_id = ? AND warned_at >= date('now', '-{} days')""".format(days),
                (bot_id,)
            )
            row = await cursor.fetchone()
            return row[0] if row else 0
        except Exception as e:
            logger.error(f"Error getting active users count: {e}")
            return 0
    
    async def create_automated_task(self, bot_id: int, task_type: str, schedule: str, 
                                   action: str, created_by: int) -> bool:
        """Create automated task for a bot"""
        try:
            await self.database.connection.execute(
                """INSERT INTO automated_tasks (bot_id, task_type, schedule, action, created_by, is_active) 
                   VALUES (?, ?, ?, ?, ?, 1)""",
                (bot_id, task_type, schedule, action, created_by)
            )
            await self.database.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error creating automated task: {e}")
            return False
    
    async def get_automated_tasks(self, bot_id: int) -> List[Dict]:
        """Get automated tasks for a bot"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT * FROM automated_tasks WHERE bot_id = ? AND is_active = 1",
                (bot_id,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Error getting automated tasks: {e}")
            return []
    
    async def create_backup(self, bot_id: int) -> Dict:
        """Create backup of bot data"""
        try:
            # Get bot data
            bot_data = await self.database.get_bot(bot_id)
            protection_settings = await self.database.get_protection_settings(bot_id)
            auto_replies = await self.database.get_auto_replies(bot_id)
            
            backup_data = {
                'bot_info': bot_data,
                'protection_settings': protection_settings,
                'auto_replies': auto_replies,
                'backup_date': datetime.now().isoformat(),
                'version': '1.0'
            }
            
            # Save backup to database
            backup_json = json.dumps(backup_data)
            await self.database.connection.execute(
                """INSERT INTO bot_backups (bot_id, backup_data, created_by) 
                   VALUES (?, ?, ?)""",
                (bot_id, backup_json, bot_data['owner_id'])
            )
            await self.database.connection.commit()
            
            return backup_data
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return {}
    
    async def restore_backup(self, bot_id: int, backup_id: int) -> bool:
        """Restore bot from backup"""
        try:
            # Get backup data
            cursor = await self.database.connection.execute(
                "SELECT backup_data FROM bot_backups WHERE id = ? AND bot_id = ?",
                (backup_id, bot_id)
            )
            row = await cursor.fetchone()
            if not row:
                return False
            
            backup_data = json.loads(row[0])
            
            # Restore protection settings
            if backup_data.get('protection_settings'):
                settings = backup_data['protection_settings']
                await self.database.connection.execute(
                    """UPDATE protection_settings SET 
                       anti_links = ?, anti_spam = ?, flood_limit = ?, auto_mute = ?
                       WHERE bot_id = ?""",
                    (settings.get('anti_links', True), settings.get('anti_spam', True),
                     settings.get('flood_limit', 5), settings.get('auto_mute', True), bot_id)
                )
            
            # Restore auto replies
            if backup_data.get('auto_replies'):
                # Clear existing replies
                await self.database.connection.execute(
                    "DELETE FROM auto_replies WHERE bot_id = ?", (bot_id,)
                )
                
                # Add backup replies
                for reply in backup_data['auto_replies']:
                    await self.database.add_auto_reply(
                        bot_id, reply['trigger_text'], reply['reply_text'], bot_data['owner_id']
                    )
            
            await self.database.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error restoring backup: {e}")
            return False
    
    async def get_backups(self, bot_id: int) -> List[Dict]:
        """Get all backups for a bot"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT id, backup_data, created_at FROM bot_backups WHERE bot_id = ? ORDER BY created_at DESC",
                (bot_id,)
            )
            rows = await cursor.fetchall()
            backups = []
            for row in rows:
                backup_data = json.loads(row[1])
                backups.append({
                    'id': row[0],
                    'backup_date': backup_data.get('backup_date', 'Unknown'),
                    'created_at': row[2],
                    'auto_replies_count': len(backup_data.get('auto_replies', []))
                })
            return backups
        except Exception as e:
            logger.error(f"Error getting backups: {e}")
            return []
    
    async def send_scheduled_message(self, bot_id: int, message: str, schedule_time: datetime) -> bool:
        """Schedule a message to be sent at specific time"""
        try:
            await self.database.connection.execute(
                """INSERT INTO scheduled_messages (bot_id, message_text, schedule_time, is_sent) 
                   VALUES (?, ?, ?, 0)""",
                (bot_id, message, schedule_time)
            )
            await self.database.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error scheduling message: {e}")
            return False
    
    async def get_scheduled_messages(self, bot_id: int) -> List[Dict]:
        """Get scheduled messages for a bot"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT id, message_text, schedule_time, is_sent 
                   FROM scheduled_messages 
                   WHERE bot_id = ? AND is_sent = 0 
                   ORDER BY schedule_time""",
                (bot_id,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Error getting scheduled messages: {e}")
            return []
    
    async def create_custom_command(self, bot_id: int, command: str, response: str, 
                                   created_by: int) -> bool:
        """Create custom command for a bot"""
        try:
            await self.database.connection.execute(
                """INSERT INTO custom_commands (bot_id, command_name, response_text, created_by, is_active) 
                   VALUES (?, ?, ?, ?, 1)""",
                (bot_id, command.lower(), response, created_by)
            )
            await self.database.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Error creating custom command: {e}")
            return False
    
    async def get_custom_commands(self, bot_id: int) -> List[Dict]:
        """Get custom commands for a bot"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT * FROM custom_commands WHERE bot_id = ? AND is_active = 1",
                (bot_id,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Error getting custom commands: {e}")
            return []
    
    async def get_command_response(self, bot_id: int, command: str) -> Optional[str]:
        """Get response for a custom command"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT response_text FROM custom_commands WHERE bot_id = ? AND command_name = ? AND is_active = 1",
                (bot_id, command.lower())
            )
            row = await cursor.fetchone()
            return row[0] if row else None
        except Exception as e:
            logger.error(f"Error getting command response: {e}")
            return None
