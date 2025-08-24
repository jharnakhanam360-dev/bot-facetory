"""
Sub-Bot module for individual bot instances
Handles the functionality of each individual bot created by the factory
"""

import logging
import asyncio
from typing import Dict, Optional, List
from telegram.ext import Application, CommandHandler, MessageHandler, filters, CallbackQueryHandler
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ChatPermissions
from telegram.ext import ContextTypes
from database import Database
from protection import ProtectionManager
from auto_replies import AutoReplyManager
from ranks import RankManager
from languages import get_text
import json
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class SubBot:
    """Individual sub-bot instance"""
    
    def __init__(self, bot_id: int, bot_token: str, bot_name: str, owner_id: int, database: Database, ai_integration=None, huggingface_ai=None, enhanced_analytics=None, file_manager=None):
        self.bot_id = bot_id
        self.bot_token = bot_token
        self.bot_name = bot_name
        self.owner_id = owner_id
        self.database = database
        self.ai_integration = ai_integration
        self.huggingface_ai = huggingface_ai
        self.enhanced_analytics = enhanced_analytics
        self.file_manager = file_manager
        
        self.application = None
        self.protection_manager = None
        self.auto_reply_manager = None
        self.rank_manager = None
        
        self.is_running = False
    
    async def initialize(self):
        """Initialize the sub-bot"""
        try:
            # Create application
            self.application = Application.builder().token(self.bot_token).build()
            
            # Initialize managers
            self.protection_manager = ProtectionManager(self.bot_id, self.database)
            self.auto_reply_manager = AutoReplyManager(self.bot_id, self.database)
            self.rank_manager = RankManager(self.bot_id, self.database, self.owner_id)
            
            # Setup handlers
            await self.setup_handlers()
            
            logger.info(f"Sub-bot {self.bot_id} initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize sub-bot {self.bot_id}: {e}")
            raise
    
    async def setup_handlers(self):
        """Setup command and message handlers"""
        try:
            # Command handlers
            self.application.add_handler(CommandHandler("start", self.start_command))
            self.application.add_handler(CommandHandler("help", self.help_command))
            self.application.add_handler(CommandHandler("id", self.id_command))
            self.application.add_handler(CommandHandler("admin", self.admin_command))
            self.application.add_handler(CommandHandler("settings", self.settings_command))
            self.application.add_handler(CommandHandler("addreply", self.add_reply_command))
            self.application.add_handler(CommandHandler("delreply", self.delete_reply_command))
            self.application.add_handler(CommandHandler("listreplies", self.list_replies_command))
            self.application.add_handler(CommandHandler("warn", self.warn_command))
            self.application.add_handler(CommandHandler("warnings", self.warnings_command))
            self.application.add_handler(CommandHandler("clearwarnings", self.clearwarnings_command))
            self.application.add_handler(CommandHandler("kick", self.kick_command))
            self.application.add_handler(CommandHandler("mute", self.mute_command))
            self.application.add_handler(CommandHandler("unmute", self.unmute_command))
            self.application.add_handler(CommandHandler("ban", self.ban_command))
            self.application.add_handler(CommandHandler("unban", self.unban_command))
            
            # Advanced commands
            self.application.add_handler(CommandHandler("analytics", self.analytics_command))
            self.application.add_handler(CommandHandler("backup", self.backup_command))
            self.application.add_handler(CommandHandler("restore", self.restore_command))
            self.application.add_handler(CommandHandler("schedule", self.schedule_command))
            self.application.add_handler(CommandHandler("customcmd", self.custom_command))
            self.application.add_handler(CommandHandler("templates", self.templates_command))
            
            # Callback query handler for inline buttons
            self.application.add_handler(CallbackQueryHandler(self.button_callback))
            
            # Message handler for auto-replies and protection
            self.application.add_handler(
                MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
            )
            
            # New member handler
            self.application.add_handler(
                MessageHandler(filters.StatusUpdate.NEW_CHAT_MEMBERS, self.new_member_handler)
            )
            
            logger.info(f"Handlers setup completed for sub-bot {self.bot_id}")
            
        except Exception as e:
            logger.error(f"Failed to setup handlers for sub-bot {self.bot_id}: {e}")
            raise
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Create user if not exists
            await self.database.create_user(user.id, user.username, user.first_name)
            
            welcome_text = get_text("welcome", "en").format(
                user_name=user.first_name or user.username,
                bot_name=self.bot_name
            )
            
            keyboard = [
                [InlineKeyboardButton(get_text("help_button", "en"), callback_data="help")],
                [InlineKeyboardButton(get_text("settings_button", "en"), callback_data="settings")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(welcome_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in start command for bot {self.bot_id}: {e}")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        try:
            user_rank = await self.rank_manager.get_user_rank(update.effective_user.id)
            help_text = get_text("help_text", "en").format(rank=user_rank)
            
            if user_rank in ["OWNER", "ADMIN"]:
                help_text += "\n\n" + get_text("admin_help", "en")
            
            await update.message.reply_text(help_text)
            
        except Exception as e:
            logger.error(f"Error in help command for bot {self.bot_id}: {e}")
    
    async def id_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /id command - show user ID"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            id_text = get_text("id_info", "en").format(
                user_id=user.id,
                chat_id=chat.id,
                username=user.username or "N/A"
            )
            
            await update.message.reply_text(id_text)
            
        except Exception as e:
            logger.error(f"Error in id command for bot {self.bot_id}: {e}")
    
    async def admin_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /admin command - show admin panel"""
        try:
            user_id = update.effective_user.id
            user_rank = await self.rank_manager.get_user_rank(user_id)
            
            if user_rank not in ["OWNER", "ADMIN"]:
                await update.message.reply_text(get_text("no_permission", "en"))
                return
            
            keyboard = [
                [InlineKeyboardButton(get_text("protection_settings", "en"), callback_data="protection")],
                [InlineKeyboardButton(get_text("auto_replies", "en"), callback_data="auto_replies")],
                [InlineKeyboardButton(get_text("user_management", "en"), callback_data="users")],
                [InlineKeyboardButton(get_text("bot_stats", "en"), callback_data="stats")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(get_text("admin_panel", "en"), reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in admin command for bot {self.bot_id}: {e}")
    
    async def settings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /settings command"""
        try:
            user_id = update.effective_user.id
            user_rank = await self.rank_manager.get_user_rank(user_id)
            
            settings_text = get_text("current_settings", "en")
            protection_settings = await self.database.get_protection_settings(self.bot_id)
            
            if protection_settings:
                settings_text += f"\n\n🛡️ {get_text('protection', 'en')}:\n"
                settings_text += f"• {get_text('anti_links', 'en')}: {'✅' if protection_settings['anti_links'] else '❌'}\n"
                settings_text += f"• {get_text('anti_spam', 'en')}: {'✅' if protection_settings['anti_spam'] else '❌'}\n"
                settings_text += f"• {get_text('flood_limit', 'en')}: {protection_settings['flood_limit']}\n"
                settings_text += f"• {get_text('auto_mute', 'en')}: {'✅' if protection_settings['auto_mute'] else '❌'}"
            
            keyboard = []
            if user_rank in ["OWNER", "ADMIN"]:
                keyboard.append([InlineKeyboardButton(get_text("edit_settings", "en"), callback_data="edit_settings")])
            
            reply_markup = InlineKeyboardMarkup(keyboard) if keyboard else None
            await update.message.reply_text(settings_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in settings command for bot {self.bot_id}: {e}")
    
    async def add_reply_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /addreply command"""
        try:
            user_id = update.effective_user.id
            user_rank = await self.rank_manager.get_user_rank(user_id)
            
            if user_rank not in ["OWNER", "ADMIN"]:
                await update.message.reply_text(get_text("no_permission", "en"))
                return
            
            if len(context.args) < 2:
                await update.message.reply_text(get_text("addreply_usage", "en"))
                return
            
            trigger = context.args[0].lower()
            reply = " ".join(context.args[1:])
            
            success = await self.database.add_auto_reply(self.bot_id, trigger, reply, user_id)
            
            if success:
                await update.message.reply_text(get_text("reply_added", "en").format(trigger=trigger))
            else:
                await update.message.reply_text(get_text("reply_add_failed", "en"))
            
        except Exception as e:
            logger.error(f"Error in add_reply command for bot {self.bot_id}: {e}")
    
    async def list_replies_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /listreplies command"""
        try:
            replies = await self.database.get_auto_replies(self.bot_id)
            
            if not replies:
                await update.message.reply_text(get_text("no_replies", "en"))
                return
            
            reply_text = get_text("reply_list_header", "en") + "\n\n"
            for reply in replies:
                reply_text += f"• {reply['trigger_text']} → {reply['reply_text'][:50]}...\n"
            
            await update.message.reply_text(reply_text)
            
        except Exception as e:
            logger.error(f"Error in list_replies command for bot {self.bot_id}: {e}")
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle regular messages for protection and auto-replies"""
        try:
            # Check protection first
            if await self.protection_manager.check_message(update, context):
                return  # Message was blocked by protection
            
            # Check auto-replies
            await self.auto_reply_manager.check_and_reply(update, context)
            
        except Exception as e:
            logger.error(f"Error handling message in bot {self.bot_id}: {e}")
    
    async def new_member_handler(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle new members joining"""
        try:
            for member in update.message.new_chat_members:
                # Create user in database
                await self.database.create_user(member.id, member.username, member.first_name)
                
                # Send welcome message if configured
                welcome_text = get_text("welcome_new_member", "en").format(
                    user_name=member.first_name or member.username,
                    chat_name=update.effective_chat.title
                )
                
                await update.message.reply_text(welcome_text)
                
        except Exception as e:
            logger.error(f"Error handling new member in bot {self.bot_id}: {e}")
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline button callbacks"""
        try:
            query = update.callback_query
            await query.answer()
            
            data = query.data
            
            if data == "help":
                await self.help_command(update, context)
            elif data == "settings":
                await self.settings_command(update, context)
            elif data == "protection":
                await self.show_protection_settings(query)
            elif data == "auto_replies":
                await self.show_auto_replies(query)
            elif data == "users":
                await self.show_user_management(query)
            elif data == "stats":
                await self.show_bot_stats(query)
            elif data == "edit_settings":
                await self.show_edit_settings(query)
            elif data == "back_to_admin":
                await self.show_admin_panel(query)
            elif data == "back_to_main":
                await self.show_main_menu(query)
            elif data.startswith("toggle_"):
                await self.handle_toggle_setting(query, data)
            elif data.startswith("set_flood_"):
                await self.handle_flood_setting(query, data)
            # Add more callback handlers as needed
            
        except Exception as e:
            logger.error(f"Error handling button callback in bot {self.bot_id}: {e}")
    
    async def show_protection_settings(self, query):
        """Show protection settings panel"""
        try:
            protection_settings = await self.database.get_protection_settings(self.bot_id)
            
            text = "🛡️ **Protection Settings Panel**\n\n"
            text += "**Current Configuration:**\n"
            if protection_settings:
                text += f"• Anti-Links: {'✅' if protection_settings['anti_links'] else '❌'}\n"
                text += f"• Anti-Spam: {'✅' if protection_settings['anti_spam'] else '❌'}\n"
                text += f"• Flood Limit: {protection_settings['flood_limit']} messages per minute\n"
                text += f"• Auto-Mute: {'✅' if protection_settings.get('auto_mute', True) else '❌'}\n"
            else:
                text += "• Default settings applied\n"
            
            text += "\n💡 **What each setting does:**\n"
            text += "• **Anti-Links:** Blocks messages containing links\n"
            text += "• **Anti-Spam:** Detects and blocks spam messages\n"
            text += "• **Flood Limit:** Limits messages per user per minute\n"
            text += "• **Auto-Mute:** Automatically mutes users who violate rules\n"
            
            keyboard = [
                [InlineKeyboardButton("⚙️ Edit Settings", callback_data="edit_settings")],
                [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="back_to_admin")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing protection settings for bot {self.bot_id}: {e}")
    
    async def show_auto_replies(self, query):
        """Show auto replies panel"""
        try:
            replies = await self.database.get_auto_replies(self.bot_id)
            
            text = "🤖 **Auto-Replies Panel**\n\n"
            if replies:
                text += f"**Total Replies Configured:** {len(replies)}\n\n"
                text += "**Recent Auto-Replies:**\n"
                for i, reply in enumerate(replies[:5], 1):
                    text += f"{i}. **{reply['trigger_text']}** → {reply['reply_text'][:30]}...\n"
                
                if len(replies) > 5:
                    text += f"\n... and {len(replies) - 5} more replies"
            else:
                text += "**No auto-replies configured yet.**\n\n"
                text += "💡 **How to add auto-replies:**\n"
                text += "Use `/addreply <trigger> <response>` command\n"
                text += "Example: `/addreply hello Hi there! How can I help you?`"
            
            text += "\n\n🔧 **Available Commands:**\n"
            text += "• `/addreply <trigger> <response>` - Add new auto-reply\n"
            text += "• `/delreply <trigger>` - Delete auto-reply\n"
            text += "• `/listreplies` - List all auto-replies"
            
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="back_to_admin")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing auto replies for bot {self.bot_id}: {e}")
    
    async def show_user_management(self, query):
        """Show user management panel"""
        try:
            text = "👥 **User Management Panel**\n\n"
            text += "🔧 **Available Actions:**\n"
            text += "• Use /warn <user> <reason> to warn users\n"
            text += "• Use /warnings <user> to view user warnings\n"
            text += "• Use /clearwarnings <user> to clear warnings\n"
            text += "• Use /kick <user> to kick users\n"
            text += "• Use /mute <user> [hours] to mute users\n"
            text += "• Use /unmute <user> to unmute users\n"
            text += "• Use /ban <user> to ban users\n"
            text += "• Use /unban <user> to unban users\n\n"
            text += "⚠️ **Note:** Reply to a user's message or provide their user ID."
            
            keyboard = [[InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="back_to_admin")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing user management for bot {self.bot_id}: {e}")
    
    async def show_bot_stats(self, query):
        """Show bot statistics"""
        try:
            stats = await self.database.get_bot_statistics(self.bot_id, days=7)
            
            text = "📊 **Bot Statistics (Last 7 Days)**\n\n"
            text += f"📨 **Messages Processed:** {stats.get('total_messages', 0)}\n"
            text += f"👥 **Users Joined:** {stats.get('total_joins', 0)}\n"
            text += f"👋 **Users Left:** {stats.get('total_leaves', 0)}\n"
            text += f"⚠️ **Warnings Issued:** {stats.get('total_warnings', 0)}\n\n"
            
            # Get auto-replies count
            replies = await self.database.get_auto_replies(self.bot_id)
            text += f"🤖 **Auto-Replies Configured:** {len(replies)}\n"
            
            # Get protection settings
            protection = await self.database.get_protection_settings(self.bot_id)
            if protection:
                text += f"🛡️ **Protection Active:** {'✅' if protection.get('anti_links') or protection.get('anti_spam') else '❌'}\n"
            
            keyboard = [[InlineKeyboardButton("🔙 Back to Admin Panel", callback_data="back_to_admin")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing bot stats for bot {self.bot_id}: {e}")
    
    async def show_edit_settings(self, query):
        """Show edit settings panel"""
        try:
            protection_settings = await self.database.get_protection_settings(self.bot_id)
            
            text = "⚙️ **Edit Protection Settings**\n\n"
            text += "Click the buttons below to toggle settings:\n\n"
            
            anti_links_status = "✅" if protection_settings.get('anti_links', True) else "❌"
            anti_spam_status = "✅" if protection_settings.get('anti_spam', True) else "❌"
            auto_mute_status = "✅" if protection_settings.get('auto_mute', True) else "❌"
            flood_limit = protection_settings.get('flood_limit', 5)
            
            keyboard = [
                [InlineKeyboardButton(f"🔗 Anti-Links: {anti_links_status}", callback_data="toggle_anti_links")],
                [InlineKeyboardButton(f"🚫 Anti-Spam: {anti_spam_status}", callback_data="toggle_anti_spam")],
                [InlineKeyboardButton(f"🔇 Auto-Mute: {auto_mute_status}", callback_data="toggle_auto_mute")],
                [InlineKeyboardButton(f"🌊 Flood Limit: {flood_limit}", callback_data="set_flood_limit")],
                [InlineKeyboardButton("🔙 Back to Settings", callback_data="settings")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing edit settings for bot {self.bot_id}: {e}")
    
    async def show_admin_panel(self, query):
        """Show admin panel"""
        try:
            keyboard = [
                [InlineKeyboardButton(get_text("protection_settings", "en"), callback_data="protection")],
                [InlineKeyboardButton(get_text("auto_replies", "en"), callback_data="auto_replies")],
                [InlineKeyboardButton(get_text("user_management", "en"), callback_data="users")],
                [InlineKeyboardButton(get_text("bot_stats", "en"), callback_data="stats")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(get_text("admin_panel", "en"), reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing admin panel for bot {self.bot_id}: {e}")
    
    async def show_main_menu(self, query):
        """Show main menu"""
        try:
            keyboard = [
                [InlineKeyboardButton(get_text("help_button", "en"), callback_data="help")],
                [InlineKeyboardButton(get_text("settings_button", "en"), callback_data="settings")]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            welcome_text = get_text("welcome", "en").format(
                user_name=query.from_user.first_name or query.from_user.username,
                bot_name=self.bot_name
            )
            
            await query.edit_message_text(welcome_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing main menu for bot {self.bot_id}: {e}")
    
    async def handle_toggle_setting(self, query, data):
        """Handle toggle settings"""
        try:
            setting = data.replace("toggle_", "")
            protection_settings = await self.database.get_protection_settings(self.bot_id)
            
            # Toggle the setting
            current_value = protection_settings.get(setting, True)
            new_value = not current_value
            
            # Update the setting
            await self.database.connection.execute(
                f"UPDATE protection_settings SET {setting} = ? WHERE bot_id = ?",
                (new_value, self.bot_id)
            )
            await self.database.connection.commit()
            
            # Show updated settings
            await self.show_edit_settings(query)
            
        except Exception as e:
            logger.error(f"Error handling toggle setting for bot {self.bot_id}: {e}")
    
    async def handle_flood_setting(self, query, data):
        """Handle flood limit setting"""
        try:
            # For now, just show a message about manual configuration
            text = "🌊 **Flood Limit Configuration**\n\n"
            text += "To change the flood limit, contact the bot owner.\n"
            text += "Current limit: 5 messages per minute\n\n"
            text += "This setting controls how many messages a user can send before being considered flooding."
            
            keyboard = [[InlineKeyboardButton("🔙 Back to Settings", callback_data="edit_settings")]]
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error handling flood setting for bot {self.bot_id}: {e}")
    
    async def start(self):
        """Start the sub-bot"""
        try:
            await self.application.initialize()
            await self.application.start()
            await self.application.updater.start_polling()
            self.is_running = True
            logger.info(f"Sub-bot {self.bot_id} started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start sub-bot {self.bot_id}: {e}")
            raise
    
    async def stop(self):
        """Stop the sub-bot"""
        try:
            if self.application and self.is_running:
                await self.application.updater.stop()
                await self.application.stop()
                await self.application.shutdown()
                self.is_running = False
                logger.info(f"Sub-bot {self.bot_id} stopped successfully")
                
        except Exception as e:
            logger.error(f"Failed to stop sub-bot {self.bot_id}: {e}")
    
    # Placeholder methods for admin commands
    async def delete_reply_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /delreply command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Check if this is a reply to a message
            if not update.message.reply_to_message:
                await update.message.reply_text("❌ Please reply to the message you want to delete.")
                return
            
            # Delete the replied message
            try:
                await context.bot.delete_message(chat.id, update.message.reply_to_message.message_id)
                await update.message.reply_text("✅ Message deleted successfully!")
            except Exception as e:
                await update.message.reply_text("❌ Failed to delete message. Make sure I have delete permissions.")
                logger.error(f"Failed to delete message: {e}")
                
        except Exception as e:
            logger.error(f"Error in delete_reply_command: {e}")
            await update.message.reply_text("❌ An error occurred while deleting the message.")
    
    async def kick_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /kick command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                    except (ValueError, Exception):
                        pass
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to kick.")
                return
            
            # Check if target is admin
            if await self.is_user_admin(target_user.id, chat.id):
                await update.message.reply_text("❌ Cannot kick an admin.")
                return
            
            # Kick the user
            try:
                await context.bot.ban_chat_member(chat.id, target_user.id)
                await context.bot.unban_chat_member(chat.id, target_user.id)  # Unban immediately to allow rejoin
                await update.message.reply_text(f"👢 User {target_user.first_name} has been kicked!")
            except Exception as e:
                await update.message.reply_text("❌ Failed to kick user. Make sure I have ban permissions.")
                logger.error(f"Failed to kick user: {e}")
                
        except Exception as e:
            logger.error(f"Error in kick_command: {e}")
            await update.message.reply_text("❌ An error occurred while kicking the user.")
    
    async def mute_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /mute command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                    except (ValueError, Exception):
                        pass
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to mute.")
                return
            
            # Check if target is admin
            if await self.is_user_admin(target_user.id, chat.id):
                await update.message.reply_text("❌ Cannot mute an admin.")
                return
            
            # Get mute duration (default 1 hour)
            duration = 3600  # 1 hour in seconds
            args = context.args
            if len(args) >= 2:
                try:
                    duration = int(args[1]) * 3600  # Convert hours to seconds
                except ValueError:
                    pass
            
            # Mute the user
            try:
                until_date = datetime.now() + timedelta(seconds=duration)
                permissions = ChatPermissions(
                    can_send_messages=False,
                    can_send_media_messages=False,
                    can_send_other_messages=False,
                    can_add_web_page_previews=False
                )
                await context.bot.restrict_chat_member(chat.id, target_user.id, permissions, until_date)
                
                duration_text = f"{duration // 3600} hour(s)" if duration >= 3600 else f"{duration // 60} minute(s)"
                await update.message.reply_text(f"🔇 User {target_user.first_name} has been muted for {duration_text}!")
            except Exception as e:
                await update.message.reply_text("❌ Failed to mute user. Make sure I have restrict permissions.")
                logger.error(f"Failed to mute user: {e}")
                
        except Exception as e:
            logger.error(f"Error in mute_command: {e}")
            await update.message.reply_text("❌ An error occurred while muting the user.")
    
    async def unmute_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /unmute command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                    except (ValueError, Exception):
                        pass
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to unmute.")
                return
            
            # Unmute the user
            try:
                permissions = ChatPermissions(
                    can_send_messages=True,
                    can_send_media_messages=True,
                    can_send_other_messages=True,
                    can_add_web_page_previews=True
                )
                await context.bot.restrict_chat_member(chat.id, target_user.id, permissions)
                await update.message.reply_text(f"🔊 User {target_user.first_name} has been unmuted!")
            except Exception as e:
                await update.message.reply_text("❌ Failed to unmute user. Make sure I have restrict permissions.")
                logger.error(f"Failed to unmute user: {e}")
                
        except Exception as e:
            logger.error(f"Error in unmute_command: {e}")
            await update.message.reply_text("❌ An error occurred while unmuting the user.")
    
    async def ban_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /ban command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                    except (ValueError, Exception):
                        pass
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to ban.")
                return
            
            # Check if target is admin
            if await self.is_user_admin(target_user.id, chat.id):
                await update.message.reply_text("❌ Cannot ban an admin.")
                return
            
            # Ban the user
            try:
                await context.bot.ban_chat_member(chat.id, target_user.id)
                await update.message.reply_text(f"🚫 User {target_user.first_name} has been banned!")
            except Exception as e:
                await update.message.reply_text("❌ Failed to ban user. Make sure I have ban permissions.")
                logger.error(f"Failed to ban user: {e}")
                
        except Exception as e:
            logger.error(f"Error in ban_command: {e}")
            await update.message.reply_text("❌ An error occurred while banning the user.")
    
    async def unban_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /unban command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user ID
            target_user_id = None
            if update.message.reply_to_message:
                target_user_id = update.message.reply_to_message.from_user.id
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        target_user_id = int(args[0])
                    except ValueError:
                        await update.message.reply_text("❌ Please provide a valid user ID.")
                        return
            
            if not target_user_id:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to unban.")
                return
            
            # Unban the user
            try:
                await context.bot.unban_chat_member(chat.id, target_user_id)
                await update.message.reply_text(f"✅ User {target_user_id} has been unbanned!")
            except Exception as e:
                await update.message.reply_text("❌ Failed to unban user. Make sure I have ban permissions.")
                logger.error(f"Failed to unban user: {e}")
                
        except Exception as e:
            logger.error(f"Error in unban_command: {e}")
            await update.message.reply_text("❌ An error occurred while unbanning the user.")
    
    async def is_user_admin(self, user_id: int, chat_id: int) -> bool:
        """Check if user is admin in the chat"""
        try:
            member = await self.application.bot.get_chat_member(chat_id, user_id)
            return member.status in ['creator', 'administrator']
        except Exception:
            return False
    
    # Warning commands
    async def warn_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /warn command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            reason = "No reason provided"
            
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
                # Get reason from command arguments
                args = context.args
                if args:
                    reason = " ".join(args)
            else:
                # Try to get user from command arguments
                args = context.args
                if len(args) >= 2:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                        reason = " ".join(args[1:])
                    except (ValueError, Exception):
                        pass
                elif len(args) == 1:
                    await update.message.reply_text("❌ Please provide a reason for the warning.")
                    return
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID and reason.")
                return
            
            # Check if target is admin
            if await self.is_user_admin(target_user.id, chat.id):
                await update.message.reply_text("❌ Cannot warn an admin.")
                return
            
            # Issue warning
            await self.protection_manager.issue_warning(update, context, "manual", reason)
            await update.message.reply_text(f"⚠️ Warning issued to {target_user.first_name} for: {reason}")
            
        except Exception as e:
            logger.error(f"Error in warn_command: {e}")
            await update.message.reply_text("❌ An error occurred while issuing the warning.")
    
    async def warnings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /warnings command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                    except (ValueError, Exception):
                        pass
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to check warnings.")
                return
            
            # Get user warnings
            warnings = await self.protection_manager.get_user_warnings(target_user.id)
            
            if not warnings:
                await update.message.reply_text(f"✅ {target_user.first_name} has no warnings.")
                return
            
            text = f"⚠️ **Warnings for {target_user.first_name}:**\n\n"
            
            for i, warning in enumerate(warnings[:10], 1):  # Show last 10 warnings
                warning_type = warning.get('warning_type', 'Unknown')
                reason = warning.get('reason', 'No reason')
                warned_at = warning.get('warned_at', 'Unknown')
                
                text += f"{i}. **{warning_type.upper()}** - {reason}\n"
                text += f"   📅 {warned_at}\n\n"
            
            if len(warnings) > 10:
                text += f"... and {len(warnings) - 10} more warnings"
            
            await update.message.reply_text(text)
            
        except Exception as e:
            logger.error(f"Error in warnings_command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching warnings.")
    
    async def clearwarnings_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /clearwarnings command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get target user
            target_user = None
            
            if update.message.reply_to_message:
                target_user = update.message.reply_to_message.from_user
            else:
                # Try to get user from command arguments
                args = context.args
                if args:
                    try:
                        user_id = int(args[0])
                        target_user = await context.bot.get_chat_member(chat.id, user_id)
                        target_user = target_user.user
                    except (ValueError, Exception):
                        pass
            
            if not target_user:
                await update.message.reply_text("❌ Please reply to a user or provide a user ID to clear warnings.")
                return
            
            # Clear user warnings
            success = await self.protection_manager.clear_user_warnings(target_user.id)
            
            if success:
                await update.message.reply_text(f"✅ All warnings cleared for {target_user.first_name}!")
            else:
                await update.message.reply_text("❌ Failed to clear warnings.")
            
        except Exception as e:
            logger.error(f"Error in clearwarnings_command: {e}")
            await update.message.reply_text("❌ An error occurred while clearing warnings.")
    
    # Advanced commands
    async def analytics_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /analytics command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get analytics data
            from features import AdvancedFeatures
            advanced_features = AdvancedFeatures(self.database, None)
            analytics = await advanced_features.get_advanced_analytics(self.bot_id, days=30)
            
            if not analytics:
                await update.message.reply_text("❌ No analytics data available.")
                return
            
            basic_stats = analytics.get('basic_stats', {})
            
            text = "📊 **Advanced Analytics (Last 30 Days)**\n\n"
            text += f"📨 **Messages Processed:** {basic_stats.get('total_messages', 0)}\n"
            text += f"👥 **Users Joined:** {basic_stats.get('total_joins', 0)}\n"
            text += f"👋 **Users Left:** {basic_stats.get('total_leaves', 0)}\n"
            text += f"⚠️ **Warnings Issued:** {basic_stats.get('total_warnings', 0)}\n\n"
            text += f"📈 **Growth Rate:** {analytics.get('growth_rate', 0)}%\n"
            text += f"👥 **Total Users:** {analytics.get('total_users', 0)}\n"
            text += f"🟢 **Active Users:** {analytics.get('active_users', 0)}\n"
            text += f"💫 **Engagement Rate:** {analytics.get('engagement_rate', 0)}%\n"
            
            await update.message.reply_text(text)
            
        except Exception as e:
            logger.error(f"Error in analytics_command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching analytics.")
    
    async def backup_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /backup command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Create backup
            from features import AdvancedFeatures
            advanced_features = AdvancedFeatures(self.database, None)
            backup_data = await advanced_features.create_backup(self.bot_id)
            
            if backup_data:
                auto_replies_count = len(backup_data.get('auto_replies', []))
                text = f"✅ **Backup Created Successfully!**\n\n"
                text += f"📅 **Backup Date:** {backup_data.get('backup_date', 'Unknown')}\n"
                text += f"🤖 **Auto-Replies:** {auto_replies_count}\n"
                text += f"🛡️ **Protection Settings:** Included\n"
                text += f"📝 **Bot Info:** Included\n\n"
                text += "💾 **Backup includes:**\n"
                text += "• All auto-replies\n"
                text += "• Protection settings\n"
                text += "• Bot configuration\n"
                text += "• User warnings data"
                
                await update.message.reply_text(text)
            else:
                await update.message.reply_text("❌ Failed to create backup.")
            
        except Exception as e:
            logger.error(f"Error in backup_command: {e}")
            await update.message.reply_text("❌ An error occurred while creating backup.")
    
    async def restore_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /restore command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get backup ID from command
            args = context.args
            if not args:
                await update.message.reply_text("❓ Usage: /restore <backup_id>")
                return
            
            try:
                backup_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid backup ID.")
                return
            
            # Restore backup
            from features import AdvancedFeatures
            advanced_features = AdvancedFeatures(self.database, None)
            success = await advanced_features.restore_backup(self.bot_id, backup_id)
            
            if success:
                await update.message.reply_text("✅ **Backup Restored Successfully!**\n\nAll settings and auto-replies have been restored from the backup.")
            else:
                await update.message.reply_text("❌ Failed to restore backup. Backup not found or invalid.")
            
        except Exception as e:
            logger.error(f"Error in restore_command: {e}")
            await update.message.reply_text("❌ An error occurred while restoring backup.")
    
    async def schedule_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /schedule command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get message and time from command
            args = context.args
            if len(args) < 2:
                await update.message.reply_text("❓ Usage: /schedule <time> <message>\nExample: /schedule 2024-01-01 10:00 Hello everyone!")
                return
            
            time_str = args[0]
            message = " ".join(args[1:])
            
            try:
                schedule_time = datetime.strptime(time_str, "%Y-%m-%d %H:%M")
            except ValueError:
                await update.message.reply_text("❌ Invalid time format. Use: YYYY-MM-DD HH:MM")
                return
            
            # Schedule message
            from features import AdvancedFeatures
            advanced_features = AdvancedFeatures(self.database, None)
            success = await advanced_features.send_scheduled_message(self.bot_id, message, schedule_time)
            
            if success:
                await update.message.reply_text(f"✅ **Message Scheduled Successfully!**\n\n📅 **Time:** {schedule_time.strftime('%Y-%m-%d %H:%M')}\n📝 **Message:** {message[:50]}...")
            else:
                await update.message.reply_text("❌ Failed to schedule message.")
            
        except Exception as e:
            logger.error(f"Error in schedule_command: {e}")
            await update.message.reply_text("❌ An error occurred while scheduling message.")
    
    async def custom_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /customcmd command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            # Get command and response from arguments
            args = context.args
            if len(args) < 2:
                await update.message.reply_text("❓ Usage: /customcmd <command> <response>\nExample: /customcmd hello Hi there! How can I help you?")
                return
            
            command = args[0].lower()
            response = " ".join(args[1:])
            
            # Create custom command
            from features import AdvancedFeatures
            advanced_features = AdvancedFeatures(self.database, None)
            success = await advanced_features.create_custom_command(self.bot_id, command, response, user.id)
            
            if success:
                await update.message.reply_text(f"✅ **Custom Command Created!**\n\n🔧 **Command:** /{command}\n💬 **Response:** {response[:50]}...")
            else:
                await update.message.reply_text("❌ Failed to create custom command. Command might already exist.")
            
        except Exception as e:
            logger.error(f"Error in custom_command: {e}")
            await update.message.reply_text("❌ An error occurred while creating custom command.")
    
    async def templates_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /templates command"""
        try:
            user = update.effective_user
            chat = update.effective_chat
            
            # Check if user is admin
            if not await self.is_user_admin(user.id, chat.id):
                await update.message.reply_text("❌ You need admin privileges to use this command.")
                return
            
            text = "📋 **Bot Templates**\n\n"
            text += "🔧 **Available Templates:**\n"
            text += "• **Support Bot** - Customer support template\n"
            text += "• **News Bot** - News broadcasting template\n"
            text += "• **Group Bot** - Group management template\n"
            text += "• **Shop Bot** - E-commerce template\n\n"
            text += "💡 **To use a template:**\n"
            text += "Contact the bot owner to apply a template to your bot.\n\n"
            text += "🎨 **Templates include:**\n"
            text += "• Pre-configured auto-replies\n"
            text += "• Protection settings\n"
            text += "• Custom commands\n"
            text += "• Welcome messages"
            
            await update.message.reply_text(text)
            
        except Exception as e:
            logger.error(f"Error in templates_command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching templates.")
