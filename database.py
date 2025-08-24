"""
Database module for Telegram Bot Factory
Handles SQLite database operations for users, bots, and configurations
"""

import sqlite3
import aiosqlite
import json
import logging
from datetime import datetime
from typing import Dict, List, Optional, Any
import asyncio

logger = logging.getLogger(__name__)

class Database:
    """Database management class"""
    
    def __init__(self, db_path: str = "bot_factory.db"):
        self.db_path = db_path
        self.connection = None
    
    async def initialize(self):
        """Initialize database connection and create tables"""
        try:
            self.connection = await aiosqlite.connect(self.db_path)
            await self.create_tables()
            logger.info("Database initialized successfully")
        except Exception as e:
            logger.error(f"Failed to initialize database: {e}")
            raise
    
    async def create_tables(self):
        """Create all necessary database tables"""
        tables = [
            # Users table
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY,
                telegram_id INTEGER UNIQUE NOT NULL,
                username TEXT,
                first_name TEXT,
                subscription_type TEXT DEFAULT 'FREE',
                rank TEXT DEFAULT 'MEMBER',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_banned BOOLEAN DEFAULT 0
            )
            """,
            
            # Bots table
            """
            CREATE TABLE IF NOT EXISTS bots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_id INTEGER NOT NULL,
                bot_token TEXT NOT NULL,
                bot_username TEXT,
                bot_name TEXT NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                last_active TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                settings TEXT DEFAULT '{}',
                FOREIGN KEY (owner_id) REFERENCES users (telegram_id)
            )
            """,
            
            # Bot admins table
            """
            CREATE TABLE IF NOT EXISTS bot_admins (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                rank TEXT DEFAULT 'ADMIN',
                added_by INTEGER NOT NULL,
                added_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (user_id) REFERENCES users (telegram_id),
                FOREIGN KEY (added_by) REFERENCES users (telegram_id),
                UNIQUE(bot_id, user_id)
            )
            """,
            
            # Auto replies table
            """
            CREATE TABLE IF NOT EXISTS auto_replies (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                trigger_text TEXT NOT NULL,
                reply_text TEXT NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (created_by) REFERENCES users (telegram_id)
            )
            """,
            
            # Protection settings table
            """
            CREATE TABLE IF NOT EXISTS protection_settings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                anti_links BOOLEAN DEFAULT 1,
                anti_spam BOOLEAN DEFAULT 1,
                flood_limit INTEGER DEFAULT 5,
                flood_time INTEGER DEFAULT 60,
                auto_kick BOOLEAN DEFAULT 0,
                auto_mute BOOLEAN DEFAULT 1,
                settings TEXT DEFAULT '{}',
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                UNIQUE(bot_id)
            )
            """,
            
            # User warnings table
            """
            CREATE TABLE IF NOT EXISTS user_warnings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                warning_type TEXT NOT NULL,
                reason TEXT,
                warned_by INTEGER NOT NULL,
                warned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (warned_by) REFERENCES users (telegram_id)
            )
            """,
            
            # Bot statistics table
            """
            CREATE TABLE IF NOT EXISTS bot_statistics (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                stat_date DATE DEFAULT CURRENT_DATE,
                messages_processed INTEGER DEFAULT 0,
                users_joined INTEGER DEFAULT 0,
                users_left INTEGER DEFAULT 0,
                warnings_issued INTEGER DEFAULT 0,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                UNIQUE(bot_id, stat_date)
            )
            """,
            
            # Automated tasks table
            """
            CREATE TABLE IF NOT EXISTS automated_tasks (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                task_type TEXT NOT NULL,
                schedule TEXT NOT NULL,
                action TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (created_by) REFERENCES users (telegram_id)
            )
            """,
            
            # Bot backups table
            """
            CREATE TABLE IF NOT EXISTS bot_backups (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                backup_data TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (created_by) REFERENCES users (telegram_id)
            )
            """,
            
            # Scheduled messages table
            """
            CREATE TABLE IF NOT EXISTS scheduled_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                message_text TEXT NOT NULL,
                schedule_time TIMESTAMP NOT NULL,
                is_sent BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id)
            )
            """,
            
            # Custom commands table
            """
            CREATE TABLE IF NOT EXISTS custom_commands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                command_name TEXT NOT NULL,
                response_text TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT 1,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (created_by) REFERENCES users (telegram_id),
                UNIQUE(bot_id, command_name)
            )
            """,
            
            # Bot templates table
            """
            CREATE TABLE IF NOT EXISTS bot_templates (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                template_name TEXT NOT NULL,
                template_data TEXT NOT NULL,
                created_by INTEGER NOT NULL,
                is_public BOOLEAN DEFAULT 0,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (created_by) REFERENCES users (telegram_id)
            )
            """,
            
            # User activity logs table
            """
            CREATE TABLE IF NOT EXISTS user_activity_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                activity_type TEXT NOT NULL,
                activity_data TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (user_id) REFERENCES users (telegram_id)
            )
            """,
            
            # Bot files table
            """
            CREATE TABLE IF NOT EXISTS bot_files (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                original_filename TEXT NOT NULL,
                unique_filename TEXT NOT NULL,
                file_path TEXT NOT NULL,
                file_type TEXT NOT NULL,
                file_size INTEGER NOT NULL,
                mime_type TEXT,
                file_hash TEXT NOT NULL,
                metadata TEXT,
                uploaded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (user_id) REFERENCES users (telegram_id)
            )
            """,
            
            # AI usage logs table
            """
            CREATE TABLE IF NOT EXISTS ai_usage_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                bot_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                feature_type TEXT NOT NULL,
                tokens_used INTEGER DEFAULT 0,
                response_time REAL DEFAULT 0,
                success BOOLEAN DEFAULT 1,
                error_message TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (bot_id) REFERENCES bots (id),
                FOREIGN KEY (user_id) REFERENCES users (telegram_id)
            )
            """,
            
            # Web dashboard sessions table
            """
            CREATE TABLE IF NOT EXISTS web_sessions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                session_token TEXT UNIQUE NOT NULL,
                ip_address TEXT,
                user_agent TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                expires_at TIMESTAMP NOT NULL,
                is_active BOOLEAN DEFAULT 1,
                FOREIGN KEY (user_id) REFERENCES users (telegram_id)
            )
            """
        ]
        
        for table_sql in tables:
            await self.connection.execute(table_sql)
        
        await self.connection.commit()
        logger.info("Database tables created successfully")
    
    # User management methods
    async def create_user(self, telegram_id: int, username: str = None, 
                         first_name: str = None, subscription_type: str = "FREE") -> bool:
        """Create a new user"""
        try:
            await self.connection.execute(
                """INSERT OR REPLACE INTO users 
                   (telegram_id, username, first_name, subscription_type) 
                   VALUES (?, ?, ?, ?)""",
                (telegram_id, username, first_name, subscription_type)
            )
            await self.connection.commit()
            logger.info(f"User {telegram_id} created successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to create user {telegram_id}: {e}")
            return False
    
    async def get_user(self, telegram_id: int) -> Optional[Dict]:
        """Get user by Telegram ID"""
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM users WHERE telegram_id = ?", (telegram_id,)
            )
            row = await cursor.fetchone()
            if row:
                columns = [description[0] for description in cursor.description]
                return dict(zip(columns, row))
            return None
        except Exception as e:
            logger.error(f"Failed to get user {telegram_id}: {e}")
            return None
    
    async def update_user_subscription(self, telegram_id: int, subscription_type: str) -> bool:
        """Update user subscription type"""
        try:
            await self.connection.execute(
                "UPDATE users SET subscription_type = ? WHERE telegram_id = ?",
                (subscription_type, telegram_id)
            )
            await self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to update subscription for user {telegram_id}: {e}")
            return False
    
    async def update_user_rank(self, telegram_id: int, rank: str) -> bool:
        """Update user rank"""
        try:
            await self.connection.execute(
                "UPDATE users SET rank = ? WHERE telegram_id = ?",
                (rank, telegram_id)
            )
            await self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to update rank for user {telegram_id}: {e}")
            return False
    
    # Bot management methods
    async def create_bot(self, owner_id: int, bot_token: str, bot_name: str, 
                        bot_username: str = None) -> Optional[int]:
        """Create a new bot"""
        try:
            cursor = await self.connection.execute(
                """INSERT INTO bots (owner_id, bot_token, bot_name, bot_username) 
                   VALUES (?, ?, ?, ?)""",
                (owner_id, bot_token, bot_name, bot_username)
            )
            await self.connection.commit()
            
            bot_id = cursor.lastrowid
            
            # Create default protection settings
            await self.create_protection_settings(bot_id)
            
            logger.info(f"Bot {bot_id} created successfully for user {owner_id}")
            return bot_id
        except Exception as e:
            logger.error(f"Failed to create bot for user {owner_id}: {e}")
            return None
    
    async def get_bot(self, bot_id: int) -> Optional[Dict]:
        """Get bot by ID"""
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM bots WHERE id = ?", (bot_id,)
            )
            row = await cursor.fetchone()
            if row:
                columns = [description[0] for description in cursor.description]
                bot_data = dict(zip(columns, row))
                # Parse settings JSON
                bot_data['settings'] = json.loads(bot_data.get('settings', '{}'))
                return bot_data
            return None
        except Exception as e:
            logger.error(f"Failed to get bot {bot_id}: {e}")
            return None
    
    async def get_user_bots(self, owner_id: int) -> List[Dict]:
        """Get all bots owned by a user"""
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM bots WHERE owner_id = ? ORDER BY created_at DESC",
                (owner_id,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            bots = []
            for row in rows:
                bot_data = dict(zip(columns, row))
                bot_data['settings'] = json.loads(bot_data.get('settings', '{}'))
                bots.append(bot_data)
            return bots
        except Exception as e:
            logger.error(f"Failed to get bots for user {owner_id}: {e}")
            return []
    
    async def get_active_bots(self) -> List[Dict]:
        """Get all active bots"""
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM bots WHERE is_active = 1"
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            bots = []
            for row in rows:
                bot_data = dict(zip(columns, row))
                bot_data['settings'] = json.loads(bot_data.get('settings', '{}'))
                bots.append(bot_data)
            return bots
        except Exception as e:
            logger.error(f"Failed to get active bots: {e}")
            return []
    
    async def update_bot_status(self, bot_id: int, is_active: bool) -> bool:
        """Update bot active status"""
        try:
            await self.connection.execute(
                "UPDATE bots SET is_active = ? WHERE id = ?",
                (is_active, bot_id)
            )
            await self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to update bot {bot_id} status: {e}")
            return False
    
    async def delete_bot(self, bot_id: int) -> bool:
        """Delete a bot and all related data"""
        try:
            # Delete related data first
            await self.connection.execute("DELETE FROM bot_admins WHERE bot_id = ?", (bot_id,))
            await self.connection.execute("DELETE FROM auto_replies WHERE bot_id = ?", (bot_id,))
            await self.connection.execute("DELETE FROM protection_settings WHERE bot_id = ?", (bot_id,))
            await self.connection.execute("DELETE FROM user_warnings WHERE bot_id = ?", (bot_id,))
            await self.connection.execute("DELETE FROM bot_statistics WHERE bot_id = ?", (bot_id,))
            
            # Delete the bot
            await self.connection.execute("DELETE FROM bots WHERE id = ?", (bot_id,))
            await self.connection.commit()
            
            logger.info(f"Bot {bot_id} deleted successfully")
            return True
        except Exception as e:
            logger.error(f"Failed to delete bot {bot_id}: {e}")
            return False
    
    # Protection settings methods
    async def create_protection_settings(self, bot_id: int) -> bool:
        """Create default protection settings for a bot"""
        try:
            await self.connection.execute(
                """INSERT OR REPLACE INTO protection_settings 
                   (bot_id, anti_links, anti_spam, flood_limit, flood_time, auto_mute) 
                   VALUES (?, 1, 1, 5, 60, 1)""",
                (bot_id,)
            )
            await self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to create protection settings for bot {bot_id}: {e}")
            return False
    
    async def get_protection_settings(self, bot_id: int) -> Optional[Dict]:
        """Get protection settings for a bot"""
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM protection_settings WHERE bot_id = ?", (bot_id,)
            )
            row = await cursor.fetchone()
            if row:
                columns = [description[0] for description in cursor.description]
                settings = dict(zip(columns, row))
                settings['settings'] = json.loads(settings.get('settings', '{}'))
                return settings
            return None
        except Exception as e:
            logger.error(f"Failed to get protection settings for bot {bot_id}: {e}")
            return None
    
    # Auto replies methods
    async def add_auto_reply(self, bot_id: int, trigger: str, reply: str, created_by: int) -> bool:
        """Add an auto reply"""
        try:
            await self.connection.execute(
                """INSERT INTO auto_replies (bot_id, trigger_text, reply_text, created_by) 
                   VALUES (?, ?, ?, ?)""",
                (bot_id, trigger, reply, created_by)
            )
            await self.connection.commit()
            return True
        except Exception as e:
            logger.error(f"Failed to add auto reply for bot {bot_id}: {e}")
            return False
    
    async def get_auto_replies(self, bot_id: int) -> List[Dict]:
        """Get all auto replies for a bot"""
        try:
            cursor = await self.connection.execute(
                "SELECT * FROM auto_replies WHERE bot_id = ? AND is_active = 1",
                (bot_id,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Failed to get auto replies for bot {bot_id}: {e}")
            return []
    
    async def close(self):
        """Close database connection"""
        if self.connection:
            await self.connection.close()
            logger.info("Database connection closed")
    
    # Statistics methods
    async def get_bot_statistics(self, bot_id: int, days: int = 7) -> Dict:
        """Get bot statistics for the last N days"""
        try:
            cursor = await self.connection.execute(
                """SELECT 
                    SUM(messages_processed) as total_messages,
                    SUM(users_joined) as total_joins,
                    SUM(users_left) as total_leaves,
                    SUM(warnings_issued) as total_warnings
                   FROM bot_statistics 
                   WHERE bot_id = ? AND stat_date >= date('now', '-{} days')""".format(days),
                (bot_id,)
            )
            row = await cursor.fetchone()
            
            if row and row[0] is not None:
                return {
                    'total_messages': row[0],
                    'total_joins': row[1],
                    'total_leaves': row[2],
                    'total_warnings': row[3]
                }
            return {
                'total_messages': 0,
                'total_joins': 0,
                'total_leaves': 0,
                'total_warnings': 0
            }
        except Exception as e:
            logger.error(f"Failed to get statistics for bot {bot_id}: {e}")
            return {
                'total_messages': 0,
                'total_joins': 0,
                'total_leaves': 0,
                'total_warnings': 0
            }
    
    async def update_bot_statistics(self, bot_id: int, stat_type: str, value: int = 1):
        """Update bot statistics"""
        try:
            today = datetime.now().date()
            
            # Check if record exists for today
            cursor = await self.connection.execute(
                "SELECT id FROM bot_statistics WHERE bot_id = ? AND stat_date = ?",
                (bot_id, today)
            )
            row = await cursor.fetchone()
            
            if row:
                # Update existing record
                await self.connection.execute(
                    f"UPDATE bot_statistics SET {stat_type} = {stat_type} + ? WHERE bot_id = ? AND stat_date = ?",
                    (value, bot_id, today)
                )
            else:
                # Create new record
                await self.connection.execute(
                    f"""INSERT INTO bot_statistics (bot_id, stat_date, {stat_type}) 
                       VALUES (?, ?, ?)""",
                    (bot_id, today, value)
                )
            
            await self.connection.commit()
        except Exception as e:
            logger.error(f"Failed to update statistics for bot {bot_id}: {e}")
    
    # User management methods
    async def get_all_users(self, limit: int = 100) -> List[Dict]:
        """Get all users with pagination"""
        try:
            cursor = await self.connection.execute(
                """SELECT telegram_id, username, first_name, subscription_type, rank, created_at, last_active 
                   FROM users ORDER BY last_active DESC LIMIT ?""",
                (limit,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Failed to get users: {e}")
            return []
    
    async def get_user_count(self) -> int:
        """Get total user count"""
        try:
            cursor = await self.connection.execute("SELECT COUNT(*) FROM users")
            row = await cursor.fetchone()
            return row[0] if row else 0
        except Exception as e:
            logger.error(f"Failed to get user count: {e}")
            return 0
    
    async def get_vip_users(self) -> List[Dict]:
        """Get all VIP users"""
        try:
            cursor = await self.connection.execute(
                """SELECT telegram_id, username, first_name, created_at 
                   FROM users WHERE subscription_type = 'VIP' ORDER BY created_at DESC"""
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            return [dict(zip(columns, row)) for row in rows]
        except Exception as e:
            logger.error(f"Failed to get VIP users: {e}")
            return []
    
    # Bot management methods
    async def get_bot_detailed_info(self, bot_id: int) -> Optional[Dict]:
        """Get detailed bot information including statistics"""
        try:
            bot = await self.get_bot(bot_id)
            if not bot:
                return None
            
            # Get statistics
            stats = await self.get_bot_statistics(bot_id)
            
            # Get auto replies count
            replies = await self.get_auto_replies(bot_id)
            
            # Get protection settings
            protection = await self.get_protection_settings(bot_id)
            
            bot['statistics'] = stats
            bot['auto_replies_count'] = len(replies)
            bot['protection_settings'] = protection
            
            return bot
        except Exception as e:
            logger.error(f"Failed to get detailed bot info for {bot_id}: {e}")
            return None
    
    async def get_total_bots_count(self) -> int:
        """Get total bots count"""
        try:
            cursor = await self.connection.execute("SELECT COUNT(*) FROM bots")
            row = await cursor.fetchone()
            return row[0] if row else 0
        except Exception as e:
            logger.error(f"Failed to get bots count: {e}")
            return 0
    
    async def get_active_bots_count(self) -> int:
        """Get active bots count"""
        try:
            cursor = await self.connection.execute("SELECT COUNT(*) FROM bots WHERE is_active = 1")
            row = await cursor.fetchone()
            return row[0] if row else 0
        except Exception as e:
            logger.error(f"Failed to get active bots count: {e}")
            return 0
