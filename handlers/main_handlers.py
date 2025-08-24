"""
Main handlers for the Telegram Bot Factory
Handles commands for the main factory bot that creates and manages sub-bots
"""

import logging
import asyncio
from typing import Dict, List, Optional
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application, CommandHandler, MessageHandler, CallbackQueryHandler,
    ConversationHandler, filters, ContextTypes
)
from database import Database
from bot_factory import BotFactory
from config import Config
from languages import get_text, detect_language
from utils import (
    BotUtils, MessageFormatter, rate_limiter, extract_command_args,
    create_confirmation_keyboard, validate_callback_data, safe_delete_message
)

logger = logging.getLogger(__name__)

# Conversation states
CREATE_BOT_TOKEN, CREATE_BOT_NAME = range(2)

class MainHandlers:
    """Main bot command handlers"""
    
    def __init__(self, bot_factory: BotFactory, database: Database, ai_integration=None, huggingface_ai=None, enhanced_analytics=None, file_manager=None):
        self.bot_factory = bot_factory
        self.database = database
        self.config = Config()
        self.ai_integration = ai_integration
        self.huggingface_ai = huggingface_ai
        self.enhanced_analytics = enhanced_analytics
        self.file_manager = file_manager
        
        # User conversation states
        self.user_states = {}
    
    def setup_handlers(self, application: Application):
        """Setup all command handlers for the main bot"""
        try:
            # Basic commands
            application.add_handler(CommandHandler("start", self.start_command))
            application.add_handler(CommandHandler("help", self.help_command))
            application.add_handler(CommandHandler("profile", self.profile_command))
            application.add_handler(CommandHandler("subscription", self.subscription_command))
            
            # Bot management commands
            application.add_handler(CommandHandler("mybots", self.my_bots_command))
            application.add_handler(CommandHandler("createbot", self.create_bot_start))
            application.add_handler(CommandHandler("startbot", self.start_bot_command))
            application.add_handler(CommandHandler("stopbot", self.stop_bot_command))
            application.add_handler(CommandHandler("deletebot", self.delete_bot_command))
            application.add_handler(CommandHandler("botinfo", self.bot_info_command))
            application.add_handler(CommandHandler("togglebot", self.toggle_bot_command))
            
            # Admin commands
            application.add_handler(CommandHandler("admin", self.admin_panel_command))
            application.add_handler(CommandHandler("stats", self.statistics_command))
            application.add_handler(CommandHandler("broadcast", self.broadcast_command))
            application.add_handler(CommandHandler("users", self.list_users_command))
            
            # Subscription commands
            application.add_handler(CommandHandler("upgrade", self.upgrade_command))
            application.add_handler(CommandHandler("setvip", self.set_vip_command))
            
            # Note: Bot creation is handled via callback buttons and direct message handling
            
            # Add callback query handler for cancel button
            application.add_handler(CallbackQueryHandler(self.handle_cancel_callback, pattern="^cancel_create$"))
            
            # Callback query handlers
            application.add_handler(CallbackQueryHandler(self.button_callback))
            
            # Message handler for non-command messages
            application.add_handler(
                MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message)
            )
            
            logger.info("Main bot handlers setup completed")
            
        except Exception as e:
            logger.error(f"Failed to setup main handlers: {e}")
            raise
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /start command"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            
            # Rate limiting
            if rate_limiter.is_rate_limited(user.id, max_requests=5, window=60):
                await update.message.reply_text(
                    get_text("rate_limited", language)
                )
                return
            
            # Create or update user
            await self.database.create_user(
                telegram_id=user.id,
                username=user.username,
                first_name=user.first_name
            )
            
            # Get user data
            user_data = await self.database.get_user(user.id)
            welcome_text = get_text("factory_welcome", language)
            
            # Create welcome keyboard
            keyboard = [
                [
                    InlineKeyboardButton(
                        get_text("help_button", language),
                        callback_data="help"
                    ),
                    InlineKeyboardButton(
                        "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                        callback_data="my_bots"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    ),
                    InlineKeyboardButton(
                        "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                        callback_data="profile"
                    )
                ]
            ]
            
            # Add VIP upgrade button for free users
            if user_data and user_data.get('subscription_type') == 'FREE':
                keyboard.append([
                    InlineKeyboardButton(
                        "⭐ " + ("Upgrade to VIP" if language == "en" else "ترقية لـ VIP"),
                        callback_data="upgrade"
                    )
                ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            await update.message.reply_text(welcome_text, reply_markup=reply_markup)
            
            logger.info(f"User {user.id} started the main bot")
            
        except Exception as e:
            logger.error(f"Error in start command: {e}")
            await update.message.reply_text("❌ An error occurred. Please try again.")
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /help command"""
        try:
            user = update.effective_user
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for help command")
                return
            
            user_data = await self.database.get_user(user.id)
            is_admin = user.id == self.config.MAIN_ADMIN_ID
            
            help_text = get_text("factory_help", language)
            
            # Add admin commands if user is admin
            if is_admin:
                admin_help = "\n\n🛡️ **Admin Commands:**\n/admin - Admin panel\n/stats - System statistics\n/broadcast <message> - Broadcast message\n/users - List users\n/setvip <user_id> - Set user as VIP"
                if language == "ar":
                    admin_help = "\n\n🛡️ **أوامر المشرف:**\n/admin - لوحة المشرف\n/stats - إحصائيات النظام\n/broadcast <رسالة> - بث رسالة\n/users - قائمة المستخدمين\n/setvip <معرف المستخدم> - جعل المستخدم VIP"
                help_text += admin_help
            
            # Create help keyboard with navigation buttons
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                        callback_data="my_bots"
                    ),
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                        callback_data="profile"
                    ),
                    InlineKeyboardButton(
                        "📊 " + ("Subscription" if language == "en" else "الاشتراك"),
                        callback_data="subscription"
                    )
                ]
            ]
            
            # Add admin buttons if user is admin
            if is_admin:
                keyboard.append([
                    InlineKeyboardButton(
                        "🛡️ " + ("Admin Panel" if language == "en" else "لوحة المشرف"),
                        callback_data="admin_panel"
                    )
                ])
            
            # Add back to menu button
            keyboard.append([
                InlineKeyboardButton(
                    "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                    callback_data="back_to_main"
                )
            ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(help_text, reply_markup=reply_markup)
            else:
                await message_obj.reply_text(help_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in help command: {e}")
            try:
                if update.message:
                    await update.message.reply_text("❌ Error showing help.")
                elif update.callback_query and update.callback_query.message:
                    await update.callback_query.message.reply_text("❌ Error showing help.")
            except Exception as reply_error:
                logger.error(f"Error sending error message: {reply_error}")
    
    async def profile_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /profile command"""
        try:
            user = update.effective_user
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for profile command")
                return
            
            user_data = await self.database.get_user(user.id)
            if not user_data:
                await message_obj.reply_text(
                    "❌ User not found. Please /start first."
                )
                return
            
            user_bots = await self.database.get_user_bots(user.id)
            profile_text = MessageFormatter.format_user_profile(user_data, user_bots, language)
            
            # Add subscription details
            subscription_limits = self.config.get_subscription_limits(user_data['subscription_type'])
            
            if language == "ar":
                profile_text += f"\n📋 **حدود الاشتراك:**\n"
                profile_text += f"• الحد الأقصى للبوتات: {subscription_limits['max_bots']}\n"
                profile_text += f"• البوتات المستخدمة: {len(user_bots)}\n"
                profile_text += f"• البوتات المتبقية: {subscription_limits['max_bots'] - len(user_bots)}"
            else:
                profile_text += f"\n📋 **Subscription Limits:**\n"
                profile_text += f"• Max Bots: {subscription_limits['max_bots']}\n"
                profile_text += f"• Used Bots: {len(user_bots)}\n"
                profile_text += f"• Remaining: {subscription_limits['max_bots'] - len(user_bots)}"
            
            keyboard = []
            if user_data['subscription_type'] == 'FREE':
                keyboard.append([
                    InlineKeyboardButton(
                        "⭐ " + ("Upgrade to VIP" if language == "en" else "ترقية لـ VIP"),
                        callback_data="upgrade"
                    )
                ])
            
            # Add navigation buttons
            keyboard.append([
                InlineKeyboardButton(
                    "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                    callback_data="my_bots"
                ),
                InlineKeyboardButton(
                    "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                    callback_data="create_bot"
                )
            ])
            
            # Add back to menu button
            keyboard.append([
                InlineKeyboardButton(
                    "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                    callback_data="back_to_main"
                )
            ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(profile_text, reply_markup=reply_markup)
            else:
                await message_obj.reply_text(profile_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in profile command: {e}")
            try:
                if update.message:
                    await update.message.reply_text("❌ Error showing profile.")
                elif update.callback_query and update.callback_query.message:
                    await update.callback_query.message.reply_text("❌ Error showing profile.")
            except Exception as reply_error:
                logger.error(f"Error sending error message: {reply_error}")
    
    async def my_bots_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /mybots command"""
        try:
            user = update.effective_user
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for my_bots command")
                return
            
            user_bots = await self.database.get_user_bots(user.id)
            
            if not user_bots:
                no_bots_text = get_text("no_bots", language)
                keyboard = [[
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    )
                ]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await message_obj.reply_text(no_bots_text, reply_markup=reply_markup)
                return
            
            header = get_text("my_bots_header", language).format(count=len(user_bots))
            bots_text = MessageFormatter.format_bot_list(user_bots, language)
            
            # Create bot management keyboard
            keyboard = []
            for bot in user_bots[:5]:  # Show first 5 bots
                status_emoji = "🟢" if bot['is_active'] else "🔴"
                keyboard.append([
                    InlineKeyboardButton(
                        f"{status_emoji} {bot['bot_name'][:20]}",
                        callback_data=f"bot_info_{bot['id']}"
                    )
                ])
            
            # Add navigation buttons
            nav_buttons = [
                InlineKeyboardButton(
                    "➕ " + ("Create" if language == "en" else "إنشاء"),
                    callback_data="create_bot"
                )
            ]
            
            if len(user_bots) > 5:
                nav_buttons.append(
                    InlineKeyboardButton(
                        "📋 " + ("View All" if language == "en" else "عرض الكل"),
                        callback_data="bots_list_1"
                    )
                )
            
            keyboard.append(nav_buttons)
            
            # Add navigation buttons
            keyboard.append([
                InlineKeyboardButton(
                    "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                    callback_data="profile"
                ),
                InlineKeyboardButton(
                    "📊 " + ("Subscription" if language == "en" else "الاشتراك"),
                    callback_data="subscription"
                )
            ])
            
            # Add back to menu button
            keyboard.append([
                InlineKeyboardButton(
                    "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                    callback_data="back_to_main"
                )
            ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(f"{header}\n\n{bots_text}", reply_markup=reply_markup)
            else:
                await message_obj.reply_text(f"{header}\n\n{bots_text}", reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in my_bots command: {e}")
            try:
                if update.message:
                    await update.message.reply_text("❌ Error showing bots.")
                elif update.callback_query and update.callback_query.message:
                    await update.callback_query.message.reply_text("❌ Error showing bots.")
            except Exception as reply_error:
                logger.error(f"Error sending error message: {reply_error}")
    
    async def create_bot_start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Start bot creation process"""
        try:
            user = update.effective_user
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for create_bot_start")
                return
            
            # Check user limits
            user_data = await self.database.get_user(user.id)
            if not user_data:
                await message_obj.reply_text("❌ Please /start first.")
                return
            
            user_bots = await self.database.get_user_bots(user.id)
            subscription_limits = self.config.get_subscription_limits(user_data['subscription_type'])
            
            if len(user_bots) >= subscription_limits['max_bots']:
                limit_text = get_text("bot_limit_reached", language).format(
                    free_limit=self.config.MAX_BOTS_PER_USER,
                    vip_limit=self.config.MAX_BOTS_PER_VIP_USER
                )
                keyboard = [[
                    InlineKeyboardButton(
                        "⭐ " + ("Upgrade" if language == "en" else "ترقية"),
                        callback_data="upgrade"
                    )
                ]]
                reply_markup = InlineKeyboardMarkup(keyboard)
                await message_obj.reply_text(limit_text, reply_markup=reply_markup)
                return
            
            # Start creation process
            create_text = get_text("create_bot_start", language)
            
            # Create keyboard with cancel and back buttons
            keyboard = [
                [
                    InlineKeyboardButton(
                        "❌ " + ("Cancel" if language == "en" else "إلغاء"),
                        callback_data="cancel_create"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(create_text, reply_markup=reply_markup)
            else:
                await message_obj.reply_text(create_text, reply_markup=reply_markup)
            
            # Set conversation state
            self.user_states[user.id] = CREATE_BOT_TOKEN
            
            return CREATE_BOT_TOKEN
            
        except Exception as e:
            logger.error(f"Error starting bot creation: {e}")
            try:
                if update.message:
                    await update.message.reply_text("❌ Error starting bot creation.")
                elif update.callback_query and update.callback_query.message:
                    await update.callback_query.message.reply_text("❌ Error starting bot creation.")
            except Exception as reply_error:
                logger.error(f"Error sending error message: {reply_error}")
    
    async def create_bot_token(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle bot token input"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            token = update.message.text.strip()
            
            # Validate token format
            if not BotUtils.validate_bot_token(token):
                await update.message.reply_text(
                    get_text("invalid_bot_token", language)
                )
                return CREATE_BOT_TOKEN
            
            # Validate token with Telegram API
            bot_info = await self.bot_factory.validate_bot_token(token)
            if not bot_info:
                await update.message.reply_text(
                    get_text("invalid_bot_token", language)
                )
                return CREATE_BOT_TOKEN
            
            # Store token in context
            context.user_data['bot_token'] = token
            context.user_data['bot_info'] = bot_info
            
            # Ask for bot name
            if language == "ar":
                name_prompt = f"✅ تم التحقق من الرمز!\n\n🤖 اسم البوت: @{bot_info['username']}\n\nالآن، يرجى إرسال اسم مخصص لبوتك:"
            else:
                name_prompt = f"✅ Token verified!\n\n🤖 Bot Username: @{bot_info['username']}\n\nNow, please send a custom name for your bot:"
            
            await update.message.reply_text(name_prompt)
            
            self.user_states[user.id] = CREATE_BOT_NAME
            return CREATE_BOT_NAME
            
        except Exception as e:
            logger.error(f"Error processing bot token: {e}")
            await update.message.reply_text("❌ Error processing token.")
            return CREATE_BOT_TOKEN
    
    async def create_bot_name(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle bot name input and complete creation"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            
            bot_name = update.message.text.strip()
            bot_token = context.user_data.get('bot_token')
            bot_info = context.user_data.get('bot_info')
            
            if not bot_token or not bot_info:
                await update.message.reply_text("❌ Session expired. Please start over with /createbot")
                self.user_states.pop(user.id, None)
                return ConversationHandler.END
            
            # Validate and format name
            try:
                formatted_name = BotUtils.format_bot_name(bot_name)
            except Exception as e:
                await update.message.reply_text(f"❌ {str(e)}")
                return CREATE_BOT_NAME
            
            # Create the bot
            bot_id = await self.bot_factory.create_bot(
                owner_id=user.id,
                bot_token=bot_token,
                bot_name=formatted_name
            )
            
            if bot_id:
                success_text = get_text("bot_created_success", language).format(
                    bot_name=formatted_name,
                    bot_id=bot_id,
                    bot_username=bot_info['username']
                )
                
                keyboard = [
                    [
                        InlineKeyboardButton(
                            "▶️ " + ("Start Bot" if language == "en" else "تشغيل البوت"),
                            callback_data=f"start_bot_{bot_id}"
                        ),
                        InlineKeyboardButton(
                            "ℹ️ " + ("Bot Info" if language == "en" else "معلومات البوت"),
                            callback_data=f"bot_info_{bot_id}"
                        )
                    ],
                    [
                        InlineKeyboardButton(
                            "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                            callback_data="my_bots"
                        )
                    ]
                ]
                
                reply_markup = InlineKeyboardMarkup(keyboard)
                await update.message.reply_text(success_text, reply_markup=reply_markup)
                
                logger.info(f"User {user.id} created bot {bot_id}")
            else:
                await update.message.reply_text("❌ Failed to create bot. Please try again.")
            
            # Clear conversation state
            self.user_states.pop(user.id, None)
            context.user_data.clear()
            
            return ConversationHandler.END
            
        except Exception as e:
            logger.error(f"Error creating bot: {e}")
            await update.message.reply_text("❌ Error creating bot.")
            return ConversationHandler.END
    
    async def cancel_create_bot(self, query, language: str):
        """Cancel bot creation"""
        user = query.from_user
        
        self.user_states.pop(user.id, None)
        
        cancel_text = "❌ Bot creation cancelled." if language == "en" else "❌ تم إلغاء إنشاء البوت."
        
        # Create keyboard with back to menu button
        keyboard = [
            [
                InlineKeyboardButton(
                    "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                    callback_data="back_to_main"
                )
            ]
        ]
        
        reply_markup = InlineKeyboardMarkup(keyboard)
        await query.edit_message_text(cancel_text, reply_markup=reply_markup)
        
        return ConversationHandler.END
    
    async def start_bot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /startbot command"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            args = extract_command_args(update)
            
            if not args:
                await update.message.reply_text(
                    "❓ Usage: /startbot <bot_id>" if language == "en" else "❓ الاستخدام: /startbot <معرف_البوت>"
                )
                return
            
            try:
                bot_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid bot ID.")
                return
            
            # Check ownership
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data or (bot_data['owner_id'] != user.id and user.id != self.config.MAIN_ADMIN_ID):
                await update.message.reply_text(get_text("bot_not_found", language))
                return
            
            # Start the bot
            success = await self.bot_factory.start_bot(bot_id)
            
            if success:
                success_text = get_text("bot_started", language).format(bot_id=bot_id)
                await update.message.reply_text(success_text)
            else:
                await update.message.reply_text("❌ Failed to start bot.")
            
        except Exception as e:
            logger.error(f"Error starting bot: {e}")
            await update.message.reply_text("❌ Error starting bot.")
    
    async def stop_bot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /stopbot command"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            args = extract_command_args(update)
            
            if not args:
                await update.message.reply_text(
                    "❓ Usage: /stopbot <bot_id>" if language == "en" else "❓ الاستخدام: /stopbot <معرف_البوت>"
                )
                return
            
            try:
                bot_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid bot ID.")
                return
            
            # Check ownership
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data or (bot_data['owner_id'] != user.id and user.id != self.config.MAIN_ADMIN_ID):
                await update.message.reply_text(get_text("bot_not_found", language))
                return
            
            # Stop the bot
            success = await self.bot_factory.stop_bot(bot_id)
            
            if success:
                success_text = get_text("bot_stopped", language).format(bot_id=bot_id)
                await update.message.reply_text(success_text)
            else:
                await update.message.reply_text("❌ Failed to stop bot.")
            
        except Exception as e:
            logger.error(f"Error stopping bot: {e}")
            await update.message.reply_text("❌ Error stopping bot.")
    
    async def delete_bot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /deletebot command"""
        try:
            user = update.effective_user
            language = detect_language(update.message.text)
            args = extract_command_args(update)
            
            if not args:
                await update.message.reply_text(
                    "❓ Usage: /deletebot <bot_id>" if language == "en" else "❓ الاستخدام: /deletebot <معرف_البوت>"
                )
                return
            
            try:
                bot_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid bot ID.")
                return
            
            # Check ownership
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data or (bot_data['owner_id'] != user.id and user.id != self.config.MAIN_ADMIN_ID):
                await update.message.reply_text(get_text("bot_not_found", language))
                return
            
            # Show confirmation
            if language == "ar":
                confirm_text = f"⚠️ هل أنت متأكد من حذف البوت '{bot_data['bot_name']}'؟\n\nهذا الإجراء لا يمكن التراجع عنه!"
            else:
                confirm_text = f"⚠️ Are you sure you want to delete bot '{bot_data['bot_name']}'?\n\nThis action cannot be undone!"
            
            keyboard = create_confirmation_keyboard("delete", str(bot_id), language)
            
            await update.message.reply_text(confirm_text, reply_markup=keyboard)
            
        except Exception as e:
            logger.error(f"Error in delete bot command: {e}")
            await update.message.reply_text("❌ Error processing delete request.")
    
    async def button_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle inline button callbacks"""
        try:
            query = update.callback_query
            await query.answer()
            
            data = query.data
            user = query.from_user
            # Safely get message text, default to empty string if message is None
            message_text = query.message.text if query.message and hasattr(query.message, 'text') else ""
            language = detect_language(message_text)
            
            # Handle different callback types
            if data == "help":
                await self.help_command(update, context)
            elif data == "my_bots":
                await self.my_bots_command(update, context)
            elif data == "create_bot":
                await self.create_bot_start(update, context)
            elif data == "profile":
                await self.profile_command(update, context)
            elif data == "upgrade":
                await self.upgrade_command(update, context)
            elif data.startswith("bot_info_"):
                bot_id = int(data.split("_")[2])
                await self.show_bot_info(query, bot_id, language)
            elif data.startswith("start_bot_"):
                bot_id = int(data.split("_")[2])
                await self.start_bot_callback(query, bot_id, language)
            elif data.startswith("stop_bot_"):
                bot_id = int(data.split("_")[2])
                await self.stop_bot_callback(query, bot_id, language)
            elif data.startswith("confirm_delete_"):
                bot_id = int(data.split("_")[2])
                await self.confirm_delete_bot(query, bot_id, language)
            elif data.startswith("cancel_delete_"):
                await query.edit_message_text(
                    "❌ Deletion cancelled." if language == "en" else "❌ تم إلغاء الحذف."
                )
            elif data == "cancel_create":
                await self.cancel_create_bot(query, language)
            elif data == "admin_panel":
                await self.admin_panel_command(update, context)
            elif data == "system_stats":
                await self.show_system_stats(query, language)
            elif data == "user_management":
                await self.show_user_management(query, language)
            elif data == "broadcast_panel":
                await self.show_broadcast_panel(query, language)
            elif data.startswith("bot_settings_"):
                bot_id = int(data.split("_")[2])
                await self.show_bot_settings(query, bot_id, language)
            elif data == "back_to_main":
                await self.show_main_menu(query, language)
            elif data == "subscription":
                await self.subscription_command(update, context)
            elif data == "back_to_admin":
                await self.show_admin_panel(query, language)
            # Add more callback handlers as needed
            
        except Exception as e:
            logger.error(f"Error handling button callback: {e}")
            try:
                if update.callback_query:
                    await update.callback_query.answer("❌ Error processing request")
            except Exception as answer_error:
                logger.error(f"Error answering callback query: {answer_error}")
    
    async def show_bot_info(self, query, bot_id: int, language: str):
        """Show detailed bot information"""
        try:
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                await query.edit_message_text(get_text("bot_not_found", language))
                return
            
            # Check ownership
            if bot_data['owner_id'] != query.from_user.id and query.from_user.id != self.config.MAIN_ADMIN_ID:
                await query.edit_message_text(get_text("bot_not_found", language))
                return
            
            status = self.bot_factory.get_bot_status(bot_id)
            status_emoji = "🟢" if status == "running" else "🔴"
            status_text = "Running" if status == "running" else "Stopped"
            if language == "ar":
                status_text = "يعمل" if status == "running" else "متوقف"
            
            if language == "ar":
                info_text = f"""🤖 **معلومات البوت**

📝 **الاسم:** {bot_data['bot_name']}
🆔 **المعرف:** {bot_id}
👤 **اسم المستخدم:** @{bot_data.get('bot_username', 'N/A')}
{status_emoji} **الحالة:** {status_text}
📅 **تم الإنشاء:** {BotUtils.format_datetime(bot_data['created_at'], language) if bot_data.get('created_at') else 'غير معروف'}
🔄 **آخر نشاط:** {BotUtils.format_datetime(bot_data['last_active'], language) if bot_data.get('last_active') else 'غير معروف'}
"""
            else:
                info_text = f"""🤖 **Bot Information**

📝 **Name:** {bot_data['bot_name']}
🆔 **ID:** {bot_id}
👤 **Username:** @{bot_data.get('bot_username', 'N/A')}
{status_emoji} **Status:** {status_text}
📅 **Created:** {BotUtils.format_datetime(bot_data['created_at'], language) if bot_data.get('created_at') else 'Unknown'}
🔄 **Last Active:** {BotUtils.format_datetime(bot_data['last_active'], language) if bot_data.get('last_active') else 'Unknown'}
"""
            
            # Create action buttons
            keyboard = []
            
            if status == "running":
                keyboard.append([
                    InlineKeyboardButton(
                        "⏹️ " + ("Stop" if language == "en" else "إيقاف"),
                        callback_data=f"stop_bot_{bot_id}"
                    )
                ])
            else:
                keyboard.append([
                    InlineKeyboardButton(
                        "▶️ " + ("Start" if language == "en" else "تشغيل"),
                        callback_data=f"start_bot_{bot_id}"
                    )
                ])
            
            keyboard.append([
                InlineKeyboardButton(
                    "🗑️ " + ("Delete" if language == "en" else "حذف"),
                    callback_data=f"delete_bot_{bot_id}"
                ),
                InlineKeyboardButton(
                    "⚙️ " + ("Settings" if language == "en" else "الإعدادات"),
                    callback_data=f"bot_settings_{bot_id}"
                )
            ])
            
            keyboard.append([
                InlineKeyboardButton(
                    "◀️ " + ("Back" if language == "en" else "رجوع"),
                    callback_data="my_bots"
                )
            ])
            
            # Add back to menu button
            keyboard.append([
                InlineKeyboardButton(
                    "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                    callback_data="back_to_main"
                )
            ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(info_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing bot info: {e}")
            await query.edit_message_text("❌ Error loading bot information.")
    
    async def start_bot_callback(self, query, bot_id: int, language: str):
        """Handle start bot callback"""
        try:
            success = await self.bot_factory.start_bot(bot_id)
            
            if success:
                success_text = get_text("bot_started", language).format(bot_id=bot_id)
                await query.answer(success_text)
                # Refresh bot info
                await self.show_bot_info(query, bot_id, language)
            else:
                await query.answer("❌ Failed to start bot")
                
        except Exception as e:
            logger.error(f"Error starting bot via callback: {e}")
            await query.answer("❌ Error starting bot")
    
    async def stop_bot_callback(self, query, bot_id: int, language: str):
        """Handle stop bot callback"""
        try:
            success = await self.bot_factory.stop_bot(bot_id)
            
            if success:
                success_text = get_text("bot_stopped", language).format(bot_id=bot_id)
                await query.answer(success_text)
                # Refresh bot info
                await self.show_bot_info(query, bot_id, language)
            else:
                await query.answer("❌ Failed to stop bot")
                
        except Exception as e:
            logger.error(f"Error stopping bot via callback: {e}")
            await query.answer("❌ Error stopping bot")
    
    async def confirm_delete_bot(self, query, bot_id: int, language: str):
        """Confirm and delete bot"""
        try:
            success = await self.bot_factory.delete_bot(bot_id, query.from_user.id)
            
            if success:
                delete_text = "✅ Bot deleted successfully!" if language == "en" else "✅ تم حذف البوت بنجاح!"
                await query.edit_message_text(delete_text)
                logger.info(f"User {query.from_user.id} deleted bot {bot_id}")
            else:
                await query.edit_message_text("❌ Failed to delete bot.")
                
        except Exception as e:
            logger.error(f"Error deleting bot: {e}")
            await query.edit_message_text("❌ Error deleting bot.")
    
    # Additional handler methods for admin commands, subscription management, etc.
    async def admin_panel_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /admin command"""
        try:
            user = update.effective_user
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for admin panel command")
                return
            
            # Check if user is admin
            if user.id != self.config.MAIN_ADMIN_ID:
                await message_obj.reply_text("❌ This command is only available to administrators.")
                return
            
            # Create admin panel keyboard
            keyboard = [
                [InlineKeyboardButton("📊 System Stats" if language == "en" else "📊 إحصائيات النظام", callback_data="system_stats")],
                [InlineKeyboardButton("👥 User Management" if language == "en" else "👥 إدارة المستخدمين", callback_data="user_management")],
                [InlineKeyboardButton("📢 Broadcast Panel" if language == "en" else "📢 لوحة البث", callback_data="broadcast_panel")],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            if language == "ar":
                text = "🛡️ **لوحة المشرف**\n\nاختر الإجراء المطلوب:"
            else:
                text = "🛡️ **Admin Panel**\n\nSelect an action:"
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
            else:
                await message_obj.reply_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in admin panel command: {e}")
            await update.message.reply_text("❌ Error loading admin panel.")
    
    async def upgrade_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /upgrade command"""
        try:
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for upgrade command")
                return
            
            if language == "ar":
                upgrade_text = """⭐ **ترقية إلى VIP**

🎯 **مميزات VIP:**
• إنشاء حتى 10 بوتات
• ميزات حماية متقدمة
• دعم أولوية
• إحصائيات مفصلة
• ردود تلقائية غير محدودة

💰 **السعر:** 10$ شهرياً

📞 للترقية، تواصل مع المطور: @admin_username
"""
            else:
                upgrade_text = """⭐ **Upgrade to VIP**

🎯 **VIP Features:**
• Create up to 10 bots
• Advanced protection features
• Priority support
• Detailed analytics
• Unlimited auto-replies

💰 **Price:** $10/month

📞 To upgrade, contact the developer: @admin_username
"""
            
            # Create upgrade keyboard with navigation buttons
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                        callback_data="my_bots"
                    ),
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                        callback_data="profile"
                    ),
                    InlineKeyboardButton(
                        "📊 " + ("Subscription" if language == "en" else "الاشتراك"),
                        callback_data="subscription"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(upgrade_text, reply_markup=reply_markup)
            else:
                await message_obj.reply_text(upgrade_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in upgrade command: {e}")
            try:
                if update.message:
                    await update.message.reply_text("❌ Error showing upgrade info.")
                elif update.callback_query and update.callback_query.message:
                    await update.callback_query.message.reply_text("❌ Error showing upgrade info.")
            except Exception as reply_error:
                logger.error(f"Error sending error message: {reply_error}")
    
    async def set_vip_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /setvip command (admin only)"""
        try:
            user = update.effective_user
            
            if user.id != self.config.MAIN_ADMIN_ID:
                await update.message.reply_text("❌ Access denied.")
                return
            
            args = extract_command_args(update)
            if not args:
                await update.message.reply_text("❓ Usage: /setvip <user_id>")
                return
            
            try:
                target_user_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid user ID.")
                return
            
            # Update user subscription
            success = await self.database.update_user_subscription(target_user_id, "VIP")
            
            if success:
                await update.message.reply_text(f"✅ User {target_user_id} upgraded to VIP!")
                logger.info(f"Admin {user.id} set user {target_user_id} as VIP")
            else:
                await update.message.reply_text("❌ Failed to update user subscription.")
                
        except Exception as e:
            logger.error(f"Error in setvip command: {e}")
    
    async def handle_cancel_callback(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle cancel button callback"""
        try:
            query = update.callback_query
            await query.answer()
            
            user = query.from_user
            language = "en"  # Default language
            
            # Clear user state
            if user.id in self.user_states:
                del self.user_states[user.id]
            
            cancel_text = "❌ Bot creation cancelled." if language == "en" else "❌ تم إلغاء إنشاء البوت."
            
            # Create keyboard with back to menu button
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(cancel_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error handling cancel callback: {e}")
            await update.callback_query.answer("❌ Error cancelling bot creation")
    
    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle non-command messages"""
        try:
            user = update.effective_user
            
            # Check if user is in conversation state
            if user.id in self.user_states:
                state = self.user_states[user.id]
                if state == CREATE_BOT_TOKEN:
                    return await self.create_bot_token(update, context)
                elif state == CREATE_BOT_NAME:
                    return await self.create_bot_name(update, context)
            
            # Default response for non-command messages
            language = detect_language(update.message.text)
            help_text = "ℹ️ Use /help to see available commands." if language == "en" else "ℹ️ استخدم /help لرؤية الأوامر المتاحة."
            
            # Create keyboard with navigation buttons
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                        callback_data="my_bots"
                    ),
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                        callback_data="profile"
                    ),
                    InlineKeyboardButton(
                        "📊 " + ("Subscription" if language == "en" else "الاشتراك"),
                        callback_data="subscription"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await update.message.reply_text(help_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error handling message: {e}")
    
    async def subscription_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /subscription command"""
        try:
            user = update.effective_user
            # Handle both regular commands and button callbacks
            if update.message:
                language = detect_language(update.message.text)
                message_obj = update.message
            else:
                # Button callback case
                language = "en"  # Default language
                message_obj = update.callback_query.message if update.callback_query else None
            
            if not message_obj:
                logger.error("No message object available for subscription command")
                return
            
            user_data = await self.database.get_user(user.id)
            
            if not user_data:
                await message_obj.reply_text("❌ User not found.")
                return
            
            subscription_type = user_data.get('subscription_type', 'FREE')
            created_at = user_data.get('created_at', 'Unknown')
            
            if subscription_type == 'VIP':
                text = f"""💎 **VIP Subscription**

✅ **Status:** Active
📅 **Started:** {created_at}
🎯 **Features:**
• Create up to 10 bots
• Advanced protection features
• Priority support
• Detailed analytics
• Unlimited auto-replies

⭐ You're enjoying all premium features!"""
            else:
                text = f"""📋 **Free Subscription**

📅 **Joined:** {created_at}
📊 **Current Limits:**
• Create up to 2 bots
• Basic protection features
• Standard support

⭐ Upgrade to VIP for more features!"""
            
            # Create subscription keyboard with navigation buttons
            keyboard = [
                [
                    InlineKeyboardButton(
                        "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                        callback_data="my_bots"
                    ),
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                        callback_data="profile"
                    )
                ]
            ]
            
            # Add upgrade button for free users
            if subscription_type == 'FREE':
                keyboard.append([
                    InlineKeyboardButton(
                        "⭐ " + ("Upgrade to VIP" if language == "en" else "ترقية لـ VIP"),
                        callback_data="upgrade"
                    )
                ])
            
            # Add back to menu button
            keyboard.append([
                InlineKeyboardButton(
                    "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                    callback_data="back_to_main"
                )
            ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            
            # If it's a callback query, edit the message
            if update.callback_query:
                await update.callback_query.edit_message_text(text, reply_markup=reply_markup)
            else:
                await message_obj.reply_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error in subscription command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching subscription info.")
    
    async def bot_info_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /botinfo command"""
        try:
            user = update.effective_user
            args = extract_command_args(update)
            
            if not args:
                await update.message.reply_text("❓ Usage: /botinfo <bot_id>")
                return
            
            try:
                bot_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid bot ID.")
                return
            
            # Get bot info
            bot = await self.database.get_bot_detailed_info(bot_id)
            if not bot:
                await update.message.reply_text("❌ Bot not found or you don't have access.")
                return
            
            # Check if user owns this bot
            if bot['owner_id'] != user.id and user.id != self.config.MAIN_ADMIN_ID:
                await update.message.reply_text("❌ You can only view info for your own bots.")
                return
            
            stats = bot.get('statistics', {})
            protection = bot.get('protection_settings', {})
            
            text = f"""🤖 **Bot Information**

📝 **Name:** {bot['bot_name']}
🆔 **ID:** {bot['id']}
👤 **Username:** @{bot['bot_username'] or 'N/A'}
📊 **Status:** {'🟢 Active' if bot['is_active'] else '🔴 Inactive'}
📅 **Created:** {bot['created_at']}

📈 **Statistics (Last 7 days):**
• Messages: {stats.get('total_messages', 0)}
• Users joined: {stats.get('total_joins', 0)}
• Users left: {stats.get('total_leaves', 0)}
• Warnings: {stats.get('total_warnings', 0)}

🛡️ **Protection Settings:**
• Anti-links: {'✅' if protection.get('anti_links') else '❌'}
• Anti-spam: {'✅' if protection.get('anti_spam') else '❌'}
• Flood limit: {protection.get('flood_limit', 5)} messages

🤖 **Auto-replies:** {bot.get('auto_replies_count', 0)} configured"""
            
            await update.message.reply_text(text)
            
        except Exception as e:
            logger.error(f"Error in bot_info command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching bot info.")
    
    async def toggle_bot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /togglebot command"""
        try:
            user = update.effective_user
            args = extract_command_args(update)
            
            if not args:
                await update.message.reply_text("❓ Usage: /togglebot <bot_id>")
                return
            
            try:
                bot_id = int(args[0])
            except ValueError:
                await update.message.reply_text("❌ Invalid bot ID.")
                return
            
            # Get bot info
            bot = await self.database.get_bot(bot_id)
            if not bot:
                await update.message.reply_text("❌ Bot not found.")
                return
            
            # Check if user owns this bot
            if bot['owner_id'] != user.id and user.id != self.config.MAIN_ADMIN_ID:
                await update.message.reply_text("❌ You can only toggle your own bots.")
                return
            
            # Toggle bot status
            new_status = not bot['is_active']
            success = await self.database.update_bot_status(bot_id, new_status)
            
            if success:
                status_text = "🟢 activated" if new_status else "🔴 deactivated"
                await update.message.reply_text(f"✅ Bot {bot_id} has been {status_text}!")
                
                # Update bot factory if needed
                if hasattr(self, 'bot_factory'):
                    if new_status:
                        await self.bot_factory.start_bot(bot_id)
                    else:
                        await self.bot_factory.stop_bot(bot_id)
            else:
                await update.message.reply_text("❌ Failed to toggle bot status.")
                
        except Exception as e:
            logger.error(f"Error in toggle_bot command: {e}")
            await update.message.reply_text("❌ An error occurred while toggling bot.")
    
    async def statistics_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /stats command"""
        try:
            user = update.effective_user
            
            # Check if user is admin
            if user.id != self.config.MAIN_ADMIN_ID:
                await update.message.reply_text("❌ This command is only available to administrators.")
                return
            
            # Get system statistics
            total_users = await self.database.get_user_count()
            total_bots = await self.database.get_total_bots_count()
            active_bots = await self.database.get_active_bots_count()
            vip_users = await self.database.get_vip_users()
            
            # Get user's bots if not admin
            user_bots = []
            if user.id != self.config.MAIN_ADMIN_ID:
                user_bots = await self.database.get_user_bots(user.id)
            
            text = f"""📊 **System Statistics**

👥 **Users:**
• Total users: {total_users}
• VIP users: {len(vip_users)}
• Free users: {total_users - len(vip_users)}

🤖 **Bots:**
• Total bots: {total_bots}
• Active bots: {active_bots}
• Inactive bots: {total_bots - active_bots}"""
            
            if user_bots:
                text += f"\n\n📋 **Your Bots:** {len(user_bots)}"
                for bot in user_bots[:5]:  # Show first 5
                    status = "🟢" if bot['is_active'] else "🔴"
                    text += f"\n• {status} {bot['bot_name']} (ID: {bot['id']})"
            
            await update.message.reply_text(text)
            
        except Exception as e:
            logger.error(f"Error in statistics command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching statistics.")
    
    async def broadcast_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /broadcast command"""
        try:
            user = update.effective_user
            
            # Check if user is admin
            if user.id != self.config.MAIN_ADMIN_ID:
                await update.message.reply_text("❌ This command is only available to administrators.")
                return
            
            # Check if message is provided
            if not update.message.reply_to_message and not context.args:
                await update.message.reply_text("❓ Usage: /broadcast <message> or reply to a message with /broadcast")
                return
            
            # Get broadcast message
            if update.message.reply_to_message:
                broadcast_text = update.message.reply_to_message.text or "📢 Broadcast message"
            else:
                broadcast_text = " ".join(context.args)
            
            # Get all users
            users = await self.database.get_all_users(limit=1000)  # Limit to prevent spam
            
            if not users:
                await update.message.reply_text("❌ No users found to broadcast to.")
                return
            
            # Send broadcast
            success_count = 0
            failed_count = 0
            
            await update.message.reply_text(f"📢 Broadcasting to {len(users)} users...")
            
            for user_data in users:
                try:
                    await context.bot.send_message(
                        chat_id=user_data['telegram_id'],
                        text=f"📢 **Broadcast Message**\n\n{broadcast_text}\n\n_From: Bot Factory Admin_"
                    )
                    success_count += 1
                    await asyncio.sleep(0.1)  # Rate limiting
                except Exception as e:
                    failed_count += 1
                    logger.error(f"Failed to send broadcast to user {user_data['telegram_id']}: {e}")
            
            await update.message.reply_text(
                f"✅ Broadcast completed!\n"
                f"✅ Successfully sent: {success_count}\n"
                f"❌ Failed: {failed_count}"
            )
            
        except Exception as e:
            logger.error(f"Error in broadcast command: {e}")
            await update.message.reply_text("❌ An error occurred while broadcasting.")
    
    async def list_users_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handle /users command"""
        try:
            user = update.effective_user
            
            # Check if user is admin
            if user.id != self.config.MAIN_ADMIN_ID:
                await update.message.reply_text("❌ This command is only available to administrators.")
                return
            
            # Get users
            users = await self.database.get_all_users(limit=50)  # Limit for readability
            
            if not users:
                await update.message.reply_text("❌ No users found.")
                return
            
            text = f"👥 **Recent Users ({len(users)}):**\n\n"
            
            for i, user_data in enumerate(users[:20], 1):  # Show first 20
                username = user_data.get('username', 'No username')
                first_name = user_data.get('first_name', 'Unknown')
                subscription = user_data.get('subscription_type', 'FREE')
                last_active = user_data.get('last_active', 'Unknown')
                
                subscription_icon = "💎" if subscription == "VIP" else "📋"
                
                text += f"{i}. {subscription_icon} {first_name} (@{username})\n"
                text += f"   📅 Last active: {last_active}\n\n"
            
            if len(users) > 20:
                text += f"... and {len(users) - 20} more users"
            
            await update.message.reply_text(text)
            
        except Exception as e:
            logger.error(f"Error in list_users command: {e}")
            await update.message.reply_text("❌ An error occurred while fetching user list.")
    
    async def show_admin_panel(self, query, language: str):
        """Show admin panel"""
        try:
            # Check if user is admin
            if query.from_user.id != self.config.MAIN_ADMIN_ID:
                await query.edit_message_text("❌ Access denied. Admin only.")
                return
            
            if language == "ar":
                text = "🛡️ **لوحة المشرف**\n\nاختر الإجراء المطلوب:"
            else:
                text = "🛡️ **Admin Panel**\n\nSelect an action:"
            
            keyboard = [
                [InlineKeyboardButton("📊 System Stats" if language == "en" else "📊 إحصائيات النظام", callback_data="system_stats")],
                [InlineKeyboardButton("👥 User Management" if language == "en" else "👥 إدارة المستخدمين", callback_data="user_management")],
                [InlineKeyboardButton("📢 Broadcast Panel" if language == "en" else "📢 لوحة البث", callback_data="broadcast_panel")]
            ]
            
            if language == "en":
                keyboard.append([InlineKeyboardButton("🔙 Back to Main Menu", callback_data="back_to_main")])
            else:
                keyboard.append([InlineKeyboardButton("🔙 العودة للقائمة الرئيسية", callback_data="back_to_main")])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing admin panel: {e}")
            await query.edit_message_text("❌ Error loading admin panel.")
    
    async def show_system_stats(self, query, language: str):
        """Show system statistics"""
        try:
            # Check if user is admin
            if query.from_user.id != self.config.MAIN_ADMIN_ID:
                await query.edit_message_text("❌ Access denied. Admin only.")
                return
            
            # Get system statistics
            total_users = await self.database.get_user_count()
            total_bots = await self.database.get_total_bots_count()
            active_bots = await self.database.get_active_bots_count()
            vip_users = await self.database.get_vip_users()
            
            if language == "ar":
                text = f"""📊 **إحصائيات النظام**

👥 **المستخدمين:**
• إجمالي المستخدمين: {total_users}
• مستخدمي VIP: {len(vip_users)}
• المستخدمين المجانيين: {total_users - len(vip_users)}

🤖 **البوتات:**
• إجمالي البوتات: {total_bots}
• البوتات النشطة: {active_bots}
• البوتات المتوقفة: {total_bots - active_bots}"""
            else:
                text = f"""📊 **System Statistics**

👥 **Users:**
• Total users: {total_users}
• VIP users: {len(vip_users)}
• Free users: {total_users - len(vip_users)}

🤖 **Bots:**
• Total bots: {total_bots}
• Active bots: {active_bots}
• Inactive bots: {total_bots - active_bots}"""
            
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Admin Panel" if language == "en" else "🔙 العودة للوحة المشرف", callback_data="admin_panel")],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing system stats: {e}")
            await query.edit_message_text("❌ Error loading system statistics.")
    
    async def show_user_management(self, query, language: str):
        """Show user management panel"""
        try:
            # Check if user is admin
            if query.from_user.id != self.config.MAIN_ADMIN_ID:
                await query.edit_message_text("❌ Access denied. Admin only.")
                return
            
            if language == "ar":
                text = """👥 **إدارة المستخدمين**

🔧 **الأوامر المتاحة:**
• `/users` - عرض قائمة المستخدمين
• `/setvip <user_id>` - جعل المستخدم VIP
• `/broadcast <message>` - بث رسالة لجميع المستخدمين

💡 **ملاحظة:** استخدم الأوامر المذكورة أعلاه لإدارة المستخدمين."""
            else:
                text = """👥 **User Management**

🔧 **Available Commands:**
• `/users` - List all users
• `/setvip <user_id>` - Set user as VIP
• `/broadcast <message>` - Broadcast message to all users

💡 **Note:** Use the commands above to manage users."""
            
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Admin Panel" if language == "en" else "🔙 العودة للوحة المشرف", callback_data="admin_panel")],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing user management: {e}")
            await query.edit_message_text("❌ Error loading user management.")
    
    async def show_broadcast_panel(self, query, language: str):
        """Show broadcast panel"""
        try:
            # Check if user is admin
            if query.from_user.id != self.config.MAIN_ADMIN_ID:
                await query.edit_message_text("❌ Access denied. Admin only.")
                return
            
            if language == "ar":
                text = """📢 **لوحة البث**

🔧 **كيفية البث:**
• استخدم `/broadcast <message>` لإرسال رسالة لجميع المستخدمين
• أو رد على رسالة بـ `/broadcast` لبث الرسالة المردود عليها

⚠️ **تحذير:** سيتم إرسال الرسالة لجميع المستخدمين المسجلين."""
            else:
                text = """📢 **Broadcast Panel**

🔧 **How to Broadcast:**
• Use `/broadcast <message>` to send a message to all users
• Or reply to a message with `/broadcast` to broadcast the replied message

⚠️ **Warning:** The message will be sent to all registered users."""
            
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Admin Panel" if language == "en" else "🔙 العودة للوحة المشرف", callback_data="admin_panel")],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing broadcast panel: {e}")
            await query.edit_message_text("❌ Error loading broadcast panel.")
    
    async def show_bot_settings(self, query, bot_id: int, language: str):
        """Show bot settings panel"""
        try:
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                await query.edit_message_text("❌ Bot not found.")
                return
            
            # Check ownership
            if bot_data['owner_id'] != query.from_user.id and query.from_user.id != self.config.MAIN_ADMIN_ID:
                await query.edit_message_text("❌ Access denied.")
                return
            
            if language == "ar":
                text = f"""⚙️ **إعدادات البوت**

🤖 **اسم البوت:** {bot_data['bot_name']}
🆔 **معرف البوت:** {bot_id}

🔧 **الأوامر المتاحة:**
• `/botinfo {bot_id}` - عرض معلومات مفصلة
• `/togglebot {bot_id}` - تشغيل/إيقاف البوت
• `/addreply <trigger> <response>` - إضافة رد تلقائي
• `/delreply <trigger>` - حذف رد تلقائي"""
            else:
                text = f"""⚙️ **Bot Settings**

🤖 **Bot Name:** {bot_data['bot_name']}
🆔 **Bot ID:** {bot_id}

🔧 **Available Commands:**
• `/botinfo {bot_id}` - Show detailed information
• `/togglebot {bot_id}` - Toggle bot on/off
• `/addreply <trigger> <response>` - Add auto-reply
• `/delreply <trigger>` - Delete auto-reply"""
            
            keyboard = [
                [InlineKeyboardButton("🔙 Back to Bot Info" if language == "en" else "🔙 العودة لمعلومات البوت", callback_data=f"bot_info_{bot_id}")],
                [
                    InlineKeyboardButton(
                        "🔙 " + ("Back to Menu" if language == "en" else "العودة للقائمة"),
                        callback_data="back_to_main"
                    )
                ]
            ]
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing bot settings: {e}")
            await query.edit_message_text("❌ Error loading bot settings.")
    
    async def show_main_menu(self, query, language: str):
        """Show main menu"""
        try:
            user = query.from_user
            user_data = await self.database.get_user(user.id)
            
            if language == "ar":
                welcome_text = get_text("factory_welcome", "ar")
            else:
                welcome_text = get_text("factory_welcome", "en")
            
            # Create welcome keyboard
            keyboard = [
                [
                    InlineKeyboardButton(
                        get_text("help_button", language),
                        callback_data="help"
                    ),
                    InlineKeyboardButton(
                        "🤖 " + ("My Bots" if language == "en" else "بوتاتي"),
                        callback_data="my_bots"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "➕ " + ("Create Bot" if language == "en" else "إنشاء بوت"),
                        callback_data="create_bot"
                    ),
                    InlineKeyboardButton(
                        "👤 " + ("Profile" if language == "en" else "الملف الشخصي"),
                        callback_data="profile"
                    )
                ],
                [
                    InlineKeyboardButton(
                        "📊 " + ("Subscription" if language == "en" else "الاشتراك"),
                        callback_data="subscription"
                    )
                ]
            ]
            
            # Add VIP upgrade button for free users
            if user_data and user_data.get('subscription_type') == 'FREE':
                keyboard.append([
                    InlineKeyboardButton(
                        "⭐ " + ("Upgrade to VIP" if language == "en" else "ترقية لـ VIP"),
                        callback_data="upgrade"
                    )
                ])
            
            # Add admin panel button for admin
            if user.id == self.config.MAIN_ADMIN_ID:
                keyboard.append([
                    InlineKeyboardButton(
                        "🛡️ Admin Panel" if language == "en" else "🛡️ لوحة المشرف",
                        callback_data="admin_panel"
                    )
                ])
            
            reply_markup = InlineKeyboardMarkup(keyboard)
            await query.edit_message_text(welcome_text, reply_markup=reply_markup)
            
        except Exception as e:
            logger.error(f"Error showing main menu: {e}")
            await query.edit_message_text("❌ Error loading main menu.")
