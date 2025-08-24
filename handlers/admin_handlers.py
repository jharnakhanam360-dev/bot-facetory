"""
Admin handlers for the Telegram Bot Factory
Handles administrative commands and features for the main bot
"""

import logging
import asyncio
from typing import Dict, List, Optional
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from database import Database
from bot_factory import BotFactory
from config import Config
from languages import get_text, detect_language
from utils import (
    BotUtils, MessageFormatter, rate_limiter, extract_command_args,
    safe_delete_message
)

logger = logging.getLogger(__name__)

class AdminHandlers:
    """Administrative command handlers"""
    
    def __init__(self, bot_factory: BotFactory, database: Database):
        self.bot_factory = bot_factory
        self.database = database
        self.config = Config()
    
    def is_admin(self, user_id: int) -> bool:
        """Check if user is main admin"""
        return user_id == self.config.MAIN_ADMIN_ID
    
    async def admin_stats_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show system statistics"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            # Get comprehensive statistics
            stats = await self.get_system_statistics()
            
            stats_text = self.format_admin_statistics(stats)
            
            keyboard = [
                [
                    InlineKeyboardButton("🔄 Refresh", callback_data="admin_stats_refresh"),
                    InlineKeyboardButton("📊 Detailed", callback_data="admin_stats_detailed")
                ],
                [
                    InlineKeyboardButton("🤖 Bot Management", callback_data="admin_bots"),
                    InlineKeyboardButton("👥 User Management", callback_data="admin_users")
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(stats_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in admin stats command: {e}")
            await update.message.reply_text("❌ Error retrieving statistics.")
    
    async def get_system_statistics(self) -> Dict:
        """Get comprehensive system statistics"""
        try:
            stats = {}
            
            # Bot statistics
            bot_stats = await self.bot_factory.get_bot_statistics()
            stats.update(bot_stats)
            
            # User statistics
            cursor = await self.database.connection.execute(
                """SELECT 
                    COUNT(*) as total_users,
                    COUNT(CASE WHEN subscription_type = 'VIP' THEN 1 END) as vip_users,
                    COUNT(CASE WHEN subscription_type = 'FREE' THEN 1 END) as free_users,
                    COUNT(CASE WHEN is_banned = 1 THEN 1 END) as banned_users
                   FROM users"""
            )
            user_stats = await cursor.fetchone()
            
            if user_stats:
                stats.update({
                    'total_users': user_stats[0],
                    'vip_users': user_stats[1],
                    'free_users': user_stats[2],
                    'banned_users': user_stats[3]
                })
            
            # Bot creation statistics (last 24 hours)
            yesterday = datetime.now() - timedelta(days=1)
            cursor = await self.database.connection.execute(
                "SELECT COUNT(*) FROM bots WHERE created_at > ?",
                (yesterday.isoformat(),)
            )
            recent_bots = await cursor.fetchone()
            stats['bots_created_24h'] = recent_bots[0] if recent_bots else 0
            
            # Active users (last 24 hours)
            cursor = await self.database.connection.execute(
                "SELECT COUNT(*) FROM users WHERE last_active > ?",
                (yesterday.isoformat(),)
            )
            active_users = await cursor.fetchone()
            stats['active_users_24h'] = active_users[0] if active_users else 0
            
            # Top bot owners
            cursor = await self.database.connection.execute(
                """SELECT u.telegram_id, u.first_name, u.username, COUNT(b.id) as bot_count
                   FROM users u
                   LEFT JOIN bots b ON u.telegram_id = b.owner_id
                   GROUP BY u.telegram_id
                   ORDER BY bot_count DESC
                   LIMIT 5"""
            )
            top_owners = await cursor.fetchall()
            stats['top_bot_owners'] = [
                {
                    'user_id': row[0],
                    'name': row[1] or row[2] or f"User{row[0]}",
                    'bot_count': row[3]
                }
                for row in top_owners
            ]
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting system statistics: {e}")
            return {}
    
    def format_admin_statistics(self, stats: Dict) -> str:
        """Format statistics for admin display"""
        text = "📊 **System Statistics**\n\n"
        
        # Bot statistics
        text += "🤖 **Bots:**\n"
        text += f"• Total: {stats.get('total_bots', 0)}\n"
        text += f"• Running: {stats.get('running_bots', 0)}\n"
        text += f"• Stopped: {stats.get('stopped_bots', 0)}\n"
        text += f"• Created (24h): {stats.get('bots_created_24h', 0)}\n\n"
        
        # User statistics
        text += "👥 **Users:**\n"
        text += f"• Total: {stats.get('total_users', 0)}\n"
        text += f"• VIP: {stats.get('vip_users', 0)}\n"
        text += f"• Free: {stats.get('free_users', 0)}\n"
        text += f"• Banned: {stats.get('banned_users', 0)}\n"
        text += f"• Active (24h): {stats.get('active_users_24h', 0)}\n\n"
        
        # Top bot owners
        if stats.get('top_bot_owners'):
            text += "🏆 **Top Bot Owners:**\n"
            for i, owner in enumerate(stats['top_bot_owners'][:3], 1):
                text += f"{i}. {owner['name']} - {owner['bot_count']} bots\n"
        
        return text
    
    async def admin_users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show user management panel"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            # Get recent users
            cursor = await self.database.connection.execute(
                """SELECT telegram_id, first_name, username, subscription_type, 
                          created_at, last_active, is_banned
                   FROM users 
                   ORDER BY created_at DESC 
                   LIMIT 10"""
            )
            users = await cursor.fetchall()
            
            if not users:
                await update.message.reply_text("📭 No users found.")
                return
            
            text = "👥 **Recent Users:**\n\n"
            
            for user_data in users:
                status_emoji = "🚫" if user_data[6] else "✅"
                subscription_emoji = "⭐" if user_data[3] == "VIP" else "🆓"
                
                name = user_data[1] or user_data[2] or f"User{user_data[0]}"
                text += f"{status_emoji} {subscription_emoji} **{name}**\n"
                text += f"   🆔 `{user_data[0]}`\n"
                text += f"   📅 {BotUtils.format_datetime(user_data[4]) if user_data[4] else 'Unknown'}\n\n"
            
            keyboard = [
                [
                    InlineKeyboardButton("🔍 Search User", callback_data="admin_search_user"),
                    InlineKeyboardButton("📊 User Stats", callback_data="admin_user_stats")
                ],
                [
                    InlineKeyboardButton("📋 All Users", callback_data="admin_all_users_1"),
                    InlineKeyboardButton("🚫 Banned Users", callback_data="admin_banned_users")
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in admin users command: {e}")
            await update.message.reply_text("❌ Error retrieving users.")
    
    async def admin_bots_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show bot management panel"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            # Get recent bots
            cursor = await self.database.connection.execute(
                """SELECT b.id, b.bot_name, b.bot_username, b.is_active, 
                          b.created_at, u.first_name, u.username
                   FROM bots b
                   LEFT JOIN users u ON b.owner_id = u.telegram_id
                   ORDER BY b.created_at DESC 
                   LIMIT 10"""
            )
            bots = await cursor.fetchall()
            
            if not bots:
                await update.message.reply_text("📭 No bots found.")
                return
            
            text = "🤖 **Recent Bots:**\n\n"
            
            for bot_data in bots:
                status_emoji = "🟢" if bot_data[3] else "🔴"
                owner_name = bot_data[5] or bot_data[6] or "Unknown"
                
                text += f"{status_emoji} **{bot_data[1]}**\n"
                text += f"   🆔 `{bot_data[0]}`\n"
                text += f"   👤 @{bot_data[2] or 'N/A'}\n"
                text += f"   👨‍💼 {owner_name}\n"
                text += f"   📅 {BotUtils.format_datetime(bot_data[4]) if bot_data[4] else 'Unknown'}\n\n"
            
            keyboard = [
                [
                    InlineKeyboardButton("▶️ Start All", callback_data="admin_start_all_bots"),
                    InlineKeyboardButton("⏹️ Stop All", callback_data="admin_stop_all_bots")
                ],
                [
                    InlineKeyboardButton("📋 All Bots", callback_data="admin_all_bots_1"),
                    InlineKeyboardButton("🔴 Inactive", callback_data="admin_inactive_bots")
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in admin bots command: {e}")
            await update.message.reply_text("❌ Error retrieving bots.")
    
    async def admin_broadcast_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle broadcast message to all users"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            args = extract_command_args(update)
            if not args:
                await update.message.reply_text(
                    "❓ **Usage:** `/broadcast <message>`\n\n"
                    "**Example:** `/broadcast Hello everyone! New features are now available.`"
                )
                return
            
            message = " ".join(args)
            
            # Confirm broadcast
            confirm_text = f"📢 **Broadcast Message:**\n\n{message}\n\n⚠️ This will be sent to all users. Continue?"
            
            keyboard = [
                [
                    InlineKeyboardButton("✅ Send", callback_data=f"broadcast_confirm"),
                    InlineKeyboardButton("❌ Cancel", callback_data="broadcast_cancel")
                ]
            ]
            
            # Store message in context
            context.user_data['broadcast_message'] = message
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(confirm_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in admin broadcast command: {e}")
            await update.message.reply_text("❌ Error preparing broadcast.")
    
    async def execute_broadcast(self, context: ContextTypes.DEFAULT_TYPE, message: str, admin_chat_id: int):
        """Execute broadcast to all users"""
        try:
            # Get all users
            cursor = await self.database.connection.execute(
                "SELECT telegram_id FROM users WHERE is_banned = 0"
            )
            users = await cursor.fetchall()
            
            if not users:
                await context.bot.send_message(admin_chat_id, "📭 No users to broadcast to.")
                return
            
            success_count = 0
            failed_count = 0
            
            status_message = await context.bot.send_message(
                admin_chat_id, 
                f"📢 Broadcasting to {len(users)} users..."
            )
            
            for i, (user_id,) in enumerate(users):
                try:
                    await context.bot.send_message(user_id, message)
                    success_count += 1
                    
                    # Update status every 10 users
                    if (i + 1) % 10 == 0:
                        await context.bot.edit_message_text(
                            f"📢 Broadcasting... {i + 1}/{len(users)}\n✅ Sent: {success_count}\n❌ Failed: {failed_count}",
                            chat_id=admin_chat_id,
                            message_id=status_message.message_id
                        )
                    
                    # Small delay to avoid rate limiting
                    await asyncio.sleep(0.1)
                    
                except Exception as e:
                    failed_count += 1
                    logger.warning(f"Failed to send broadcast to user {user_id}: {e}")
            
            # Final status
            final_text = f"📢 **Broadcast Complete!**\n\n✅ Successfully sent: {success_count}\n❌ Failed: {failed_count}\n📊 Total users: {len(users)}"
            
            await context.bot.edit_message_text(
                final_text,
                chat_id=admin_chat_id,
                message_id=status_message.message_id
            )
            
            logger.info(f"Broadcast completed: {success_count} success, {failed_count} failed")
            
        except Exception as e:
            logger.error(f"Error executing broadcast: {e}")
            await context.bot.send_message(admin_chat_id, "❌ Error executing broadcast.")
    
    async def admin_ban_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Ban a user from the system"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            args = extract_command_args(update)
            if not args:
                await update.message.reply_text("❓ Usage: `/banuser <user_id> [reason]`")
                return
            
            try:
                target_user_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid user ID.")
                return
            
            reason = " ".join(args[1:]) if len(args) > 1 else "Banned by admin"
            
            # Update user ban status
            await self.database.connection.execute(
                "UPDATE users SET is_banned = 1 WHERE telegram_id = ?",
                (target_user_id,)
            )
            await self.database.connection.commit()
            
            # Stop all user's bots
            user_bots = await self.database.get_user_bots(target_user_id)
            for bot in user_bots:
                await self.bot_factory.stop_bot(bot['id'])
                await self.database.update_bot_status(bot['id'], False)
            
            await update.message.reply_text(
                f"✅ User {target_user_id} has been banned.\n"
                f"📝 Reason: {reason}\n"
                f"🤖 Stopped {len(user_bots)} bots."
            )
            
            # Notify user
            try:
                await context.bot.send_message(
                    target_user_id,
                    f"🚫 You have been banned from the bot factory.\n\nReason: {reason}\n\nContact admin if you believe this is an error."
                )
            except:
                pass  # User might have blocked the bot
            
            logger.info(f"Admin {user.id} banned user {target_user_id}: {reason}")
            
        except Exception as e:
            logger.error(f"Error in ban user command: {e}")
            await update.message.reply_text("❌ Error banning user.")
    
    async def admin_unban_user_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Unban a user"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            args = extract_command_args(update)
            if not args:
                await update.message.reply_text("❓ Usage: `/unbanuser <user_id>`")
                return
            
            try:
                target_user_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid user ID.")
                return
            
            # Update user ban status
            await self.database.connection.execute(
                "UPDATE users SET is_banned = 0 WHERE telegram_id = ?",
                (target_user_id,)
            )
            await self.database.connection.commit()
            
            await update.message.reply_text(f"✅ User {target_user_id} has been unbanned.")
            
            # Notify user
            try:
                await context.bot.send_message(
                    target_user_id,
                    "✅ You have been unbanned from the bot factory. Welcome back!"
                )
            except:
                pass
            
            logger.info(f"Admin {user.id} unbanned user {target_user_id}")
            
        except Exception as e:
            logger.error(f"Error in unban user command: {e}")
            await update.message.reply_text("❌ Error unbanning user.")
    
    async def admin_force_stop_bot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Force stop a bot (admin only)"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            args = extract_command_args(update)
            if not args:
                await update.message.reply_text("❓ Usage: `/forcestop <bot_id>`")
                return
            
            try:
                bot_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid bot ID.")
                return
            
            # Get bot info
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                await update.message.reply_text("❌ Bot not found.")
                return
            
            # Force stop the bot
            success = await self.bot_factory.stop_bot(bot_id)
            await self.database.update_bot_status(bot_id, False)
            
            if success:
                await update.message.reply_text(
                    f"✅ Bot {bot_id} ({bot_data['bot_name']}) has been force stopped."
                )
                
                # Notify owner
                try:
                    await context.bot.send_message(
                        bot_data['owner_id'],
                        f"⚠️ Your bot '{bot_data['bot_name']}' has been stopped by an administrator."
                    )
                except:
                    pass
                
                logger.info(f"Admin {user.id} force stopped bot {bot_id}")
            else:
                await update.message.reply_text("❌ Failed to stop bot.")
            
        except Exception as e:
            logger.error(f"Error in force stop bot command: {e}")
            await update.message.reply_text("❌ Error stopping bot.")
    
    async def admin_system_info_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show system information"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            import psutil
            import sys
            from datetime import datetime
            
            # System info
            cpu_percent = psutil.cpu_percent(interval=1)
            memory = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Bot factory info
            active_bots = self.bot_factory.get_active_bot_count()
            
            info_text = f"""🖥️ **System Information**

💻 **System:**
• CPU Usage: {cpu_percent}%
• Memory: {memory.percent}% ({BotUtils.format_file_size(memory.used)}/{BotUtils.format_file_size(memory.total)})
• Disk: {disk.percent}% ({BotUtils.format_file_size(disk.used)}/{BotUtils.format_file_size(disk.total)})

🐍 **Python:**
• Version: {sys.version.split()[0]}
• Process ID: {os.getpid() if 'os' in globals() else 'N/A'}

🤖 **Bot Factory:**
• Active Bots: {active_bots}
• Uptime: {format_uptime(datetime.now())}

📊 **Database:**
• Path: {self.database.db_path}
• Size: {BotUtils.format_file_size(os.path.getsize(self.database.db_path)) if os.path.exists(self.database.db_path) else 'N/A'}
"""
            
            await update.message.reply_text(info_text)
            
        except Exception as e:
            logger.error(f"Error in system info command: {e}")
            await update.message.reply_text("❌ Error retrieving system information.")
    
    async def admin_maintenance_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Enter maintenance mode"""
        try:
            user = update.effective_user
            if not self.is_admin(user.id):
                await update.message.reply_text("❌ Access denied.")
                return
            
            # Implementation for maintenance mode
            maintenance_text = "🔧 **Maintenance Mode**\n\nSelect maintenance action:"
            
            keyboard = [
                [
                    InlineKeyboardButton("🗄️ Database Cleanup", callback_data="maintenance_cleanup"),
                    InlineKeyboardButton("🔄 Restart All Bots", callback_data="maintenance_restart_bots")
                ],
                [
                    InlineKeyboardButton("📊 Generate Report", callback_data="maintenance_report"),
                    InlineKeyboardButton("🔍 Check Health", callback_data="maintenance_health")
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(maintenance_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in maintenance command: {e}")
            await update.message.reply_text("❌ Error accessing maintenance mode.")
    
    # Callback handlers for admin operations
    async def handle_admin_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE, callback_data: str):
        """Handle admin-related callbacks"""
        try:
            query = update.callback_query
            user = query.from_user
            
            if not self.is_admin(user.id):
                await query.answer("❌ Access denied.")
                return
            
            if callback_data == "admin_stats_refresh":
                await self.refresh_admin_stats(query)
            elif callback_data == "broadcast_confirm":
                message = context.user_data.get('broadcast_message')
                if message:
                    await query.edit_message_text("📢 Starting broadcast...")
                    await self.execute_broadcast(context, message, query.message.chat_id)
                else:
                    await query.edit_message_text("❌ No message to broadcast.")
            elif callback_data == "broadcast_cancel":
                await query.edit_message_text("❌ Broadcast cancelled.")
            elif callback_data.startswith("admin_start_all_bots"):
                await self.start_all_bots(query)
            elif callback_data.startswith("admin_stop_all_bots"):
                await self.stop_all_bots(query)
            # Add more admin callback handlers
            
        except Exception as e:
            logger.error(f"Error handling admin callback: {e}")
            await query.answer("❌ Error processing request.")
    
    async def refresh_admin_stats(self, query):
        """Refresh admin statistics"""
        try:
            stats = await self.get_system_statistics()
            stats_text = self.format_admin_statistics(stats)
            
            await query.edit_message_text(stats_text, reply_markup=query.message.reply_markup)
            await query.answer("🔄 Statistics refreshed!")
            
        except Exception as e:
            logger.error(f"Error refreshing admin stats: {e}")
            await query.answer("❌ Error refreshing statistics.")
    
    async def start_all_bots(self, query):
        """Start all inactive bots"""
        try:
            # Get inactive bots
            cursor = await self.database.connection.execute(
                "SELECT id FROM bots WHERE is_active = 0"
            )
            inactive_bots = await cursor.fetchall()
            
            if not inactive_bots:
                await query.answer("ℹ️ No inactive bots to start.")
                return
            
            started_count = 0
            for (bot_id,) in inactive_bots:
                if await self.bot_factory.start_bot(bot_id):
                    started_count += 1
            
            await query.answer(f"✅ Started {started_count}/{len(inactive_bots)} bots.")
            
        except Exception as e:
            logger.error(f"Error starting all bots: {e}")
            await query.answer("❌ Error starting bots.")
    
    async def stop_all_bots(self, query):
        """Stop all active bots"""
        try:
            active_bot_ids = list(self.bot_factory.active_bots.keys())
            
            if not active_bot_ids:
                await query.answer("ℹ️ No active bots to stop.")
                return
            
            stopped_count = 0
            for bot_id in active_bot_ids:
                if await self.bot_factory.stop_bot(bot_id):
                    stopped_count += 1
            
            await query.answer(f"⏹️ Stopped {stopped_count}/{len(active_bot_ids)} bots.")
            
        except Exception as e:
            logger.error(f"Error stopping all bots: {e}")
            await query.answer("❌ Error stopping bots.")

# Helper function
def format_uptime(start_time: datetime) -> str:
    """Format uptime duration"""
    try:
        uptime = datetime.now() - start_time
        days = uptime.days
        hours, remainder = divmod(uptime.seconds, 3600)
        minutes, _ = divmod(remainder, 60)
        
        if days > 0:
            return f"{days}d {hours}h {minutes}m"
        elif hours > 0:
            return f"{hours}h {minutes}m"
        else:
            return f"{minutes}m"
    except Exception:
        return "Unknown"
