"""
Sub-bot handlers for Telegram Bot Factory
Additional handlers and utilities for sub-bot functionality
"""

import logging
import asyncio
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
from telegram.ext import ContextTypes
from database import Database
from config import Config
from languages import get_text, detect_language
from utils import BotUtils, MessageFormatter, safe_delete_message

logger = logging.getLogger(__name__)

class SubBotHandlers:
    """Additional handlers for sub-bot functionality"""
    
    def __init__(self, bot_id: int, database: Database):
        self.bot_id = bot_id
        self.database = database
        self.config = Config()
        self.flood_tracker = {}
        self.user_warnings = {}
    
    async def advanced_kick_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Advanced kick command with options"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            language = detect_language(update.message.text)
            
            # Check permissions
            from ranks import RankManager
            rank_manager = RankManager(self.bot_id, self.database, 0)  # owner_id will be set properly
            
            if not await rank_manager.has_permission(user.id, "kick_users"):
                await update.message.reply_text(get_text("no_permission", language))
                return
            
            # Parse command arguments
            args = update.message.text.split()[1:]
            if not args:
                usage_text = "❓ **Usage:** `/kick <user_id|username|reply> [reason]`\n\n**Examples:**\n• `/kick @username spamming`\n• `/kick 123456789 violation of rules`\n• Reply to a message and use `/kick`"
                if language == "ar":
                    usage_text = "❓ **الاستخدام:** `/kick <معرف_المستخدم|اسم_المستخدم|رد> [السبب]`\n\n**أمثلة:**\n• `/kick @username إرسال رسائل مزعجة`\n• `/kick 123456789 انتهاك القوانين`\n• رد على رسالة واستخدم `/kick`"
                
                await update.message.reply_text(usage_text)
                return
            
            # Get target user
            target_user = await self.parse_user_target(update, args[0])
            if not target_user:
                await update.message.reply_text("❌ User not found." if language == "en" else "❌ المستخدم غير موجود.")
                return
            
            reason = " ".join(args[1:]) if len(args) > 1 else "No reason provided"
            
            # Check if target can be kicked
            target_rank = await rank_manager.get_user_rank(target_user.id)
            if await rank_manager.has_rank_level(target_user.id, "ADMIN"):
                await update.message.reply_text("❌ Cannot kick administrators." if language == "en" else "❌ لا يمكن طرد المشرفين.")
                return
            
            # Perform kick
            try:
                await context.bot.ban_chat_member(chat_id=chat.id, user_id=target_user.id)
                await context.bot.unban_chat_member(chat_id=chat.id, user_id=target_user.id)
                
                # Log the action
                await self.log_moderation_action("kick", target_user.id, user.id, reason)
                
                # Send confirmation
                success_text = f"✅ {target_user.mention_html()} has been kicked.\n📝 Reason: {reason}"
                if language == "ar":
                    success_text = f"✅ تم طرد {target_user.mention_html()}.\n📝 السبب: {reason}"
                
                await update.message.reply_text(success_text, parse_mode='HTML')
                
                logger.info(f"User {target_user.id} kicked from bot {self.bot_id} by {user.id}")
                
            except Exception as e:
                logger.error(f"Error kicking user: {e}")
                await update.message.reply_text("❌ Failed to kick user." if language == "en" else "❌ فشل في طرد المستخدم.")
            
        except Exception as e:
            logger.error(f"Error in advanced kick command: {e}")
            await update.message.reply_text("❌ Error processing kick command.")
    
    async def advanced_mute_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Advanced mute command with duration options"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            language = detect_language(update.message.text)
            
            # Check permissions
            from ranks import RankManager
            rank_manager = RankManager(self.bot_id, self.database, 0)
            
            if not await rank_manager.has_permission(user.id, "mute_users"):
                await update.message.reply_text(get_text("no_permission", language))
                return
            
            args = update.message.text.split()[1:]
            if not args:
                usage_text = "❓ **Usage:** `/mute <user> [duration] [reason]`\n\n**Duration examples:**\n• `5m` - 5 minutes\n• `1h` - 1 hour\n• `1d` - 1 day\n• `permanent` - Forever"
                if language == "ar":
                    usage_text = "❓ **الاستخدام:** `/mute <المستخدم> [المدة] [السبب]`\n\n**أمثلة على المدة:**\n• `5m` - 5 دقائق\n• `1h` - ساعة واحدة\n• `1d` - يوم واحد\n• `permanent` - دائم"
                
                await update.message.reply_text(usage_text)
                return
            
            target_user = await self.parse_user_target(update, args[0])
            if not target_user:
                await update.message.reply_text("❌ User not found." if language == "en" else "❌ المستخدم غير موجود.")
                return
            
            # Parse duration
            duration_seconds = None
            reason_start_index = 1
            
            if len(args) > 1:
                duration_str = args[1]
                duration_seconds = self.parse_duration(duration_str)
                if duration_seconds is not None:
                    reason_start_index = 2
                else:
                    duration_seconds = 3600  # Default 1 hour
                    reason_start_index = 1
            else:
                duration_seconds = 3600  # Default 1 hour
            
            reason = " ".join(args[reason_start_index:]) if len(args) > reason_start_index else "No reason provided"
            
            # Check if target can be muted
            target_rank = await rank_manager.get_user_rank(target_user.id)
            if await rank_manager.has_rank_level(target_user.id, "ADMIN"):
                await update.message.reply_text("❌ Cannot mute administrators." if language == "en" else "❌ لا يمكن كتم المشرفين.")
                return
            
            # Perform mute
            try:
                permissions = ChatPermissions(
                    can_send_messages=False,
                    can_send_media_messages=False,
                    can_send_polls=False,
                    can_send_other_messages=False,
                    can_add_web_page_previews=False
                )
                
                until_date = None
                if duration_seconds and duration_seconds > 0:
                    until_date = datetime.now() + timedelta(seconds=duration_seconds)
                
                await context.bot.restrict_chat_member(
                    chat_id=chat.id,
                    user_id=target_user.id,
                    permissions=permissions,
                    until_date=until_date
                )
                
                # Log the action
                await self.log_moderation_action("mute", target_user.id, user.id, reason, duration_seconds)
                
                # Send confirmation
                duration_text = self.format_duration(duration_seconds, language) if duration_seconds else ("permanently" if language == "en" else "دائماً")
                success_text = f"🔇 {target_user.mention_html()} has been muted for {duration_text}.\n📝 Reason: {reason}"
                if language == "ar":
                    success_text = f"🔇 تم كتم {target_user.mention_html()} لمدة {duration_text}.\n📝 السبب: {reason}"
                
                await update.message.reply_text(success_text, parse_mode='HTML')
                
                logger.info(f"User {target_user.id} muted in bot {self.bot_id} by {user.id} for {duration_seconds}s")
                
            except Exception as e:
                logger.error(f"Error muting user: {e}")
                await update.message.reply_text("❌ Failed to mute user." if language == "en" else "❌ فشل في كتم المستخدم.")
            
        except Exception as e:
            logger.error(f"Error in advanced mute command: {e}")
            await update.message.reply_text("❌ Error processing mute command.")
    
    async def advanced_ban_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Advanced ban command with options"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            language = detect_language(update.message.text)
            
            # Check permissions
            from ranks import RankManager
            rank_manager = RankManager(self.bot_id, self.database, 0)
            
            if not await rank_manager.has_permission(user.id, "ban_users"):
                await update.message.reply_text(get_text("no_permission", language))
                return
            
            args = update.message.text.split()[1:]
            if not args:
                usage_text = "❓ **Usage:** `/ban <user> [reason]`\n\n**Examples:**\n• `/ban @username repeated violations`\n• `/ban 123456789 spam and harassment`"
                if language == "ar":
                    usage_text = "❓ **الاستخدام:** `/ban <المستخدم> [السبب]`\n\n**أمثلة:**\n• `/ban @username انتهاكات متكررة`\n• `/ban 123456789 رسائل مزعجة ومضايقات`"
                
                await update.message.reply_text(usage_text)
                return
            
            target_user = await self.parse_user_target(update, args[0])
            if not target_user:
                await update.message.reply_text("❌ User not found." if language == "en" else "❌ المستخدم غير موجود.")
                return
            
            reason = " ".join(args[1:]) if len(args) > 1 else "No reason provided"
            
            # Check if target can be banned
            target_rank = await rank_manager.get_user_rank(target_user.id)
            if await rank_manager.has_rank_level(target_user.id, "ADMIN"):
                await update.message.reply_text("❌ Cannot ban administrators." if language == "en" else "❌ لا يمكن حظر المشرفين.")
                return
            
            # Show confirmation for ban
            confirm_text = f"⚠️ Are you sure you want to ban {target_user.mention_html()}?\n\n📝 Reason: {reason}\n\n⚠️ This action will permanently remove them from the group."
            if language == "ar":
                confirm_text = f"⚠️ هل أنت متأكد من حظر {target_user.mention_html()}؟\n\n📝 السبب: {reason}\n\n⚠️ هذا الإجراء سيزيلهم نهائياً من المجموعة."
            
            keyboard = [
                [
                    InlineKeyboardButton("✅ Confirm" if language == "en" else "✅ تأكيد", 
                                       callback_data=f"ban_confirm_{target_user.id}"),
                    InlineKeyboardButton("❌ Cancel" if language == "en" else "❌ إلغاء", 
                                       callback_data="ban_cancel")
                ]
            ]
            
            # Store data for callback
            context.user_data[f'ban_target_{target_user.id}'] = {
                'reason': reason,
                'moderator_id': user.id
            }
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(confirm_text, reply_markup=reply_markup, parse_mode='HTML')
            
        except Exception as e:
            logger.error(f"Error in advanced ban command: {e}")
            await update.message.reply_text("❌ Error processing ban command.")
    
    async def warning_system_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Advanced warning system"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            language = detect_language(update.message.text)
            
            # Check permissions
            from ranks import RankManager
            rank_manager = RankManager(self.bot_id, self.database, 0)
            
            if not await rank_manager.has_permission(user.id, "warn_users"):
                await update.message.reply_text(get_text("no_permission", language))
                return
            
            args = update.message.text.split()[1:]
            if not args:
                usage_text = "❓ **Usage:** `/warn <user> [reason]`\n\n**Warning System:**\n• 3 warnings = 1 hour mute\n• 5 warnings = 1 day mute\n• 7 warnings = permanent ban"
                if language == "ar":
                    usage_text = "❓ **الاستخدام:** `/warn <المستخدم> [السبب]`\n\n**نظام التحذيرات:**\n• 3 تحذيرات = كتم لساعة واحدة\n• 5 تحذيرات = كتم ليوم واحد\n• 7 تحذيرات = حظر دائم"
                
                await update.message.reply_text(usage_text)
                return
            
            target_user = await self.parse_user_target(update, args[0])
            if not target_user:
                await update.message.reply_text("❌ User not found." if language == "en" else "❌ المستخدم غير موجود.")
                return
            
            reason = " ".join(args[1:]) if len(args) > 1 else "No reason provided"
            
            # Check if target can be warned
            target_rank = await rank_manager.get_user_rank(target_user.id)
            if await rank_manager.has_rank_level(target_user.id, "ADMIN"):
                await update.message.reply_text("❌ Cannot warn administrators." if language == "en" else "❌ لا يمكن تحذير المشرفين.")
                return
            
            # Add warning to database
            await self.database.connection.execute(
                """INSERT INTO user_warnings (bot_id, user_id, warning_type, reason, warned_by) 
                   VALUES (?, ?, ?, ?, ?)""",
                (self.bot_id, target_user.id, "manual", reason, user.id)
            )
            await self.database.connection.commit()
            
            # Get total warnings for user
            cursor = await self.database.connection.execute(
                "SELECT COUNT(*) FROM user_warnings WHERE bot_id = ? AND user_id = ?",
                (self.bot_id, target_user.id)
            )
            warning_count = (await cursor.fetchone())[0]
            
            # Send warning message
            warning_text = f"⚠️ {target_user.mention_html()} has been warned ({warning_count}/7).\n\n📝 Reason: {reason}"
            if language == "ar":
                warning_text = f"⚠️ تم تحذير {target_user.mention_html()} ({warning_count}/7).\n\n📝 السبب: {reason}"
            
            # Apply automatic punishment based on warning count
            punishment_applied = False
            if warning_count >= 7:
                # Ban user
                try:
                    await context.bot.ban_chat_member(chat_id=chat.id, user_id=target_user.id)
                    warning_text += f"\n\n🚫 User has been banned for reaching 7 warnings!"
                    if language == "ar":
                        warning_text += f"\n\n🚫 تم حظر المستخدم لوصوله إلى 7 تحذيرات!"
                    punishment_applied = True
                except Exception as e:
                    logger.error(f"Error banning user after warnings: {e}")
            
            elif warning_count >= 5:
                # Mute for 1 day
                try:
                    permissions = ChatPermissions(can_send_messages=False)
                    until_date = datetime.now() + timedelta(days=1)
                    await context.bot.restrict_chat_member(
                        chat_id=chat.id, user_id=target_user.id,
                        permissions=permissions, until_date=until_date
                    )
                    warning_text += f"\n\n🔇 User has been muted for 1 day (5+ warnings)!"
                    if language == "ar":
                        warning_text += f"\n\n🔇 تم كتم المستخدم ليوم واحد (5+ تحذيرات)!"
                    punishment_applied = True
                except Exception as e:
                    logger.error(f"Error muting user after warnings: {e}")
            
            elif warning_count >= 3:
                # Mute for 1 hour
                try:
                    permissions = ChatPermissions(can_send_messages=False)
                    until_date = datetime.now() + timedelta(hours=1)
                    await context.bot.restrict_chat_member(
                        chat_id=chat.id, user_id=target_user.id,
                        permissions=permissions, until_date=until_date
                    )
                    warning_text += f"\n\n🔇 User has been muted for 1 hour (3+ warnings)!"
                    if language == "ar":
                        warning_text += f"\n\n🔇 تم كتم المستخدم لساعة واحدة (3+ تحذيرات)!"
                    punishment_applied = True
                except Exception as e:
                    logger.error(f"Error muting user after warnings: {e}")
            
            await update.message.reply_text(warning_text, parse_mode='HTML')
            
            # Log the warning
            if punishment_applied:
                await self.log_moderation_action("auto_punishment", target_user.id, user.id, f"Automatic punishment for {warning_count} warnings")
            
            logger.info(f"User {target_user.id} warned in bot {self.bot_id} by {user.id} (total: {warning_count})")
            
        except Exception as e:
            logger.error(f"Error in warning system command: {e}")
            await update.message.reply_text("❌ Error processing warning.")
    
    async def user_info_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Show detailed user information"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            
            args = update.message.text.split()[1:]
            if not args and not update.message.reply_to_message:
                await update.message.reply_text("❓ Usage: `/userinfo <user>` or reply to a message" if language == "en" else "❓ الاستخدام: `/userinfo <المستخدم>` أو رد على رسالة")
                return
            
            # Get target user
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                target_user = await self.parse_user_target(update, args[0])
            
            if not target_user:
                await update.message.reply_text("❌ User not found." if language == "en" else "❌ المستخدم غير موجود.")
                return
            
            # Get user rank and info
            from ranks import RankManager
            rank_manager = RankManager(self.bot_id, self.database, 0)
            user_info = await rank_manager.get_user_info(target_user.id)
            
            # Get warnings
            cursor = await self.database.connection.execute(
                "SELECT COUNT(*) FROM user_warnings WHERE bot_id = ? AND user_id = ?",
                (self.bot_id, target_user.id)
            )
            warning_count = (await cursor.fetchone())[0]
            
            # Format user info
            if language == "ar":
                info_text = f"""👤 **معلومات المستخدم**

🆔 **المعرف:** `{target_user.id}`
📝 **الاسم:** {target_user.first_name or 'غير محدد'}
👤 **اسم المستخدم:** @{target_user.username or 'لا يوجد'}
⭐ **الرتبة:** {user_info.get('rank', 'عضو')}
💎 **الاشتراك:** {user_info.get('subscription_type', 'مجاني')}
⚠️ **التحذيرات:** {warning_count}/7
"""
            else:
                info_text = f"""👤 **User Information**

🆔 **User ID:** `{target_user.id}`
📝 **Name:** {target_user.first_name or 'Not set'}
👤 **Username:** @{target_user.username or 'None'}
⭐ **Rank:** {user_info.get('rank', 'Member')}
💎 **Subscription:** {user_info.get('subscription_type', 'Free')}
⚠️ **Warnings:** {warning_count}/7
"""
            
            # Add admin controls if user has permission
            if await rank_manager.has_permission(user.id, "manage_users"):
                keyboard = [
                    [
                        InlineKeyboardButton("⚠️ Warn" if language == "en" else "⚠️ تحذير", 
                                           callback_data=f"warn_user_{target_user.id}"),
                        InlineKeyboardButton("🔇 Mute" if language == "en" else "🔇 كتم", 
                                           callback_data=f"mute_user_{target_user.id}")
                    ],
                    [
                        InlineKeyboardButton("👢 Kick" if language == "en" else "👢 طرد", 
                                           callback_data=f"kick_user_{target_user.id}"),
                        InlineKeyboardButton("🚫 Ban" if language == "en" else "🚫 حظر", 
                                           callback_data=f"ban_user_{target_user.id}")
                    ]
                ]
                reply_markup = InlineKeyboardMarkup(keyboard)
            else:
                reply_markup = None
            
            await update.message.reply_text(info_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in user info command: {e}")
            await update.message.reply_text("❌ Error retrieving user information.")
    
    async def clear_warnings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Clear user warnings"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            
            # Check permissions
            from ranks import RankManager
            rank_manager = RankManager(self.bot_id, self.database, 0)
            
            if not await rank_manager.has_permission(user.id, "warn_users"):
                await update.message.reply_text(get_text("no_permission", language))
                return
            
            args = update.message.text.split()[1:]
            if not args:
                await update.message.reply_text("❓ Usage: `/clearwarnings <user>`" if language == "en" else "❓ الاستخدام: `/clearwarnings <المستخدم>`")
                return
            
            target_user = await self.parse_user_target(update, args[0])
            if not target_user:
                await update.message.reply_text("❌ User not found." if language == "en" else "❌ المستخدم غير موجود.")
                return
            
            # Clear warnings
            cursor = await self.database.connection.execute(
                "DELETE FROM user_warnings WHERE bot_id = ? AND user_id = ?",
                (self.bot_id, target_user.id)
            )
            deleted_count = cursor.rowcount
            await self.database.connection.commit()
            
            success_text = f"✅ Cleared {deleted_count} warnings for {target_user.mention_html()}."
            if language == "ar":
                success_text = f"✅ تم حذف {deleted_count} تحذيرات لـ {target_user.mention_html()}."
            
            await update.message.reply_text(success_text, parse_mode='HTML')
            
            logger.info(f"Cleared {deleted_count} warnings for user {target_user.id} in bot {self.bot_id}")
            
        except Exception as e:
            logger.error(f"Error clearing warnings: {e}")
            await update.message.reply_text("❌ Error clearing warnings.")
    
    # Helper methods
    async def parse_user_target(self, update: Update, target_str: str):
        """Parse user target from string (ID, username, or reply)"""
        try:
            # Check if it's a reply
            if update.message.reply_to_message:
                return update.message.reply_to_message.from_user
            
            # Check if it's a user ID
            if target_str.isdigit():
                user_id = int(target_str)
                try:
                    chat_member = await update.effective_chat.get_member(user_id)
                    return chat_member.user
                except:
                    return None
            
            # Check if it's a username
            if target_str.startswith('@'):
                username = target_str[1:]
                # Try to find user in chat members (this would require additional implementation)
                # For now, return None as we can't easily resolve usernames to user objects
                return None
            
            return None
            
        except Exception as e:
            logger.error(f"Error parsing user target: {e}")
            return None
    
    def parse_duration(self, duration_str: str) -> Optional[int]:
        """Parse duration string to seconds"""
        try:
            if duration_str.lower() in ['permanent', 'forever', 'perm']:
                return None  # Permanent
            
            if duration_str.isdigit():
                return int(duration_str) * 60  # Default to minutes
            
            # Parse format like 5m, 1h, 2d
            import re
            match = re.match(r'^(\d+)([mhd])$', duration_str.lower())
            if match:
                amount = int(match.group(1))
                unit = match.group(2)
                
                if unit == 'm':
                    return amount * 60
                elif unit == 'h':
                    return amount * 3600
                elif unit == 'd':
                    return amount * 86400
            
            return None
            
        except Exception:
            return None
    
    def format_duration(self, seconds: int, language: str = "en") -> str:
        """Format duration in human readable format"""
        try:
            if seconds < 60:
                unit = "seconds" if language == "en" else "ثانية"
                return f"{seconds} {unit}"
            elif seconds < 3600:
                minutes = seconds // 60
                unit = "minutes" if language == "en" else "دقيقة"
                return f"{minutes} {unit}"
            elif seconds < 86400:
                hours = seconds // 3600
                unit = "hours" if language == "en" else "ساعة"
                return f"{hours} {unit}"
            else:
                days = seconds // 86400
                unit = "days" if language == "en" else "يوم"
                return f"{days} {unit}"
                
        except Exception:
            return f"{seconds}s"
    
    async def log_moderation_action(self, action: str, target_user_id: int, moderator_id: int, 
                                  reason: str, duration: int = None):
        """Log moderation action to database"""
        try:
            # You could extend the database schema to include a moderation_log table
            # For now, we'll use the user_warnings table with a special type
            log_data = {
                'action': action,
                'target': target_user_id,
                'moderator': moderator_id,
                'reason': reason,
                'duration': duration,
                'timestamp': datetime.now().isoformat()
            }
            
            await self.database.connection.execute(
                """INSERT INTO user_warnings (bot_id, user_id, warning_type, reason, warned_by) 
                   VALUES (?, ?, ?, ?, ?)""",
                (self.bot_id, target_user_id, f"mod_log:{action}", 
                 f"{reason} | Duration: {duration}s" if duration else reason, moderator_id)
            )
            await self.database.connection.commit()
            
        except Exception as e:
            logger.error(f"Error logging moderation action: {e}")
    
    async def get_user_moderation_history(self, user_id: int) -> List[Dict]:
        """Get moderation history for a user"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT warning_type, reason, warned_by, warned_at 
                   FROM user_warnings 
                   WHERE bot_id = ? AND user_id = ? 
                   ORDER BY warned_at DESC""",
                (self.bot_id, user_id)
            )
            rows = await cursor.fetchall()
            
            history = []
            for row in rows:
                history.append({
                    'type': row[0],
                    'reason': row[1],
                    'moderator_id': row[2],
                    'timestamp': row[3]
                })
            
            return history
            
        except Exception as e:
            logger.error(f"Error getting moderation history: {e}")
            return []
