"""
Language support module for Telegram Bot Factory
Provides multilingual text support (English and Arabic)
"""

import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)

# Language texts dictionary
TEXTS = {
    "welcome": {
        "en": "👋 Welcome {user_name}!\n\nI'm {bot_name}, your personal bot assistant. I'm here to help manage your group with protection features, auto-replies, and more!\n\nUse /help to see available commands.",
        "ar": "👋 أهلاً {user_name}!\n\nأنا {bot_name}، مساعدك الشخصي. أنا هنا لمساعدتك في إدارة مجموعتك بميزات الحماية والردود التلقائية والمزيد!\n\nاستخدم /help لرؤية الأوامر المتاحة."
    },
    "help_button": {
        "en": "📚 Help",
        "ar": "📚 المساعدة"
    },
    "settings_button": {
        "en": "⚙️ Settings", 
        "ar": "⚙️ الإعدادات"
    },
    "help_text": {
        "en": "📚 **Available Commands:**\n\n🔧 **Basic Commands:**\n/start - Start the bot\n/help - Show this help\n/id - Show your user ID\n/settings - View bot settings\n\n👤 **Your Rank:** {rank}",
        "ar": "📚 **الأوامر المتاحة:**\n\n🔧 **الأوامر الأساسية:**\n/start - تشغيل البوت\n/help - عرض هذه المساعدة\n/id - عرض معرف المستخدم\n/settings - عرض إعدادات البوت\n\n👤 **رتبتك:** {rank}"
    },
    "admin_help": {
        "en": "\n🛡️ **Admin Commands:**\n/admin - Admin panel\n/addreply <trigger> <reply> - Add auto reply\n/delreply <trigger> - Delete auto reply\n/listreplies - List all auto replies\n/warn <user> - Warn a user\n/kick <user> - Kick a user\n/mute <user> - Mute a user\n/ban <user> - Ban a user",
        "ar": "\n🛡️ **أوامر المشرف:**\n/admin - لوحة المشرف\n/addreply <كلمة> <رد> - إضافة رد تلقائي\n/delreply <كلمة> - حذف رد تلقائي\n/listreplies - عرض جميع الردود التلقائية\n/warn <مستخدم> - تحذير مستخدم\n/kick <مستخدم> - طرد مستخدم\n/mute <مستخدم> - كتم مستخدم\n/ban <مستخدم> - حظر مستخدم"
    },
    "id_info": {
        "en": "🆔 **Your Information:**\n\n👤 **User ID:** `{user_id}`\n💬 **Chat ID:** `{chat_id}`\n📝 **Username:** {username}",
        "ar": "🆔 **معلوماتك:**\n\n👤 **معرف المستخدم:** `{user_id}`\n💬 **معرف الدردشة:** `{chat_id}`\n📝 **اسم المستخدم:** {username}"
    },
    "no_permission": {
        "en": "❌ You don't have permission to use this command.",
        "ar": "❌ ليس لديك صلاحية لاستخدام هذا الأمر."
    },
    "admin_panel": {
        "en": "🛡️ **Admin Panel**\n\nChoose an option below:",
        "ar": "🛡️ **لوحة المشرف**\n\nاختر خياراً من الأسفل:"
    },
    "protection_settings": {
        "en": "🛡️ Protection Settings",
        "ar": "🛡️ إعدادات الحماية"
    },
    "auto_replies": {
        "en": "🤖 Auto Replies",
        "ar": "🤖 الردود التلقائية"
    },
    "user_management": {
        "en": "👥 User Management",
        "ar": "👥 إدارة المستخدمين"
    },
    "bot_stats": {
        "en": "📊 Bot Statistics",
        "ar": "📊 إحصائيات البوت"
    },
    "current_settings": {
        "en": "⚙️ **Current Settings:**",
        "ar": "⚙️ **الإعدادات الحالية:**"
    },
    "protection": {
        "en": "Protection",
        "ar": "الحماية"
    },
    "anti_links": {
        "en": "Anti-Links",
        "ar": "منع الروابط"
    },
    "anti_spam": {
        "en": "Anti-Spam",
        "ar": "منع الرسائل المزعجة"
    },
    "flood_limit": {
        "en": "Flood Limit",
        "ar": "حد الإغراق"
    },
    "auto_mute": {
        "en": "Auto Mute",
        "ar": "الكتم التلقائي"
    },
    "edit_settings": {
        "en": "✏️ Edit Settings",
        "ar": "✏️ تعديل الإعدادات"
    },
    "addreply_usage": {
        "en": "❓ **Usage:** `/addreply <trigger> <reply>`\n\n**Example:** `/addreply hello Hi there! How can I help you?`",
        "ar": "❓ **الاستخدام:** `/addreply <كلمة> <رد>`\n\n**مثال:** `/addreply مرحبا أهلاً بك! كيف يمكنني مساعدتك؟`"
    },
    "reply_added": {
        "en": "✅ Auto-reply added successfully!\n\n**Trigger:** {trigger}",
        "ar": "✅ تم إضافة الرد التلقائي بنجاح!\n\n**الكلمة المحفزة:** {trigger}"
    },
    "reply_add_failed": {
        "en": "❌ Failed to add auto-reply. Please try again.",
        "ar": "❌ فشل في إضافة الرد التلقائي. حاول مرة أخرى."
    },
    "no_replies": {
        "en": "📭 No auto-replies configured yet.\n\nUse `/addreply <trigger> <reply>` to add one.",
        "ar": "📭 لا توجد ردود تلقائية مُعدة بعد.\n\nاستخدم `/addreply <كلمة> <رد>` لإضافة واحد."
    },
    "reply_list_header": {
        "en": "🤖 **Auto-Replies List:**",
        "ar": "🤖 **قائمة الردود التلقائية:**"
    },
    "warn_feature": {
        "en": "⚠️ Warning system is now available! Use /warn, /warnings, and /clearwarnings commands.",
        "ar": "⚠️ نظام التحذير متاح الآن! استخدم أوامر /warn و /warnings و /clearwarnings."
    },
    "welcome_new_member": {
        "en": "👋 Welcome to {chat_name}, {user_name}!\n\nPlease read the group rules and enjoy your stay!",
        "ar": "👋 أهلاً بك في {chat_name}، {user_name}!\n\nيرجى قراءة قوانين المجموعة والاستمتاع بوقتك!"
    },
    "protection_settings_panel": {
        "en": "🛡️ **Protection Settings Panel**\n\nCurrent configuration:",
        "ar": "🛡️ **لوحة إعدادات الحماية**\n\nالتكوين الحالي:"
    },
    "auto_replies_panel": {
        "en": "🤖 **Auto-Replies Panel**\n\nManage your auto-replies:",
        "ar": "🤖 **لوحة الردود التلقائية**\n\nإدارة الردود التلقائية:"
    },
    "total_replies": {
        "en": "Total replies",
        "ar": "إجمالي الردود"
    },
    "no_replies_configured": {
        "en": "No auto-replies configured.",
        "ar": "لا توجد ردود تلقائية مُعدة."
    },
    
    # Factory bot specific texts
    "factory_welcome": {
        "en": "🏭 **Welcome to Bot Factory!**\n\nCreate and manage your own Telegram bots with advanced features!\n\n🤖 **Features:**\n• Create unlimited sub-bots (VIP)\n• Advanced protection systems\n• Auto-reply management\n• Rank systems\n• Analytics & statistics\n\nUse /help to get started!",
        "ar": "🏭 **أهلاً بك في مصنع البوتات!**\n\nأنشئ وأدر بوتات التلجرام الخاصة بك بميزات متقدمة!\n\n🤖 **الميزات:**\n• إنشاء بوتات فرعية غير محدودة (VIP)\n• أنظمة حماية متقدمة\n• إدارة الردود التلقائية\n• أنظمة الرتب\n• التحليلات والإحصائيات\n\nاستخدم /help للبدء!"
    },
    "factory_help": {
        "en": "🏭 **Bot Factory Commands:**\n\n🤖 **Bot Management:**\n/createbot - Create a new bot\n/mybots - List your bots\n/startbot <id> - Start a bot\n/stopbot <id> - Stop a bot\n/deletebot <id> - Delete a bot\n\n👤 **Account:**\n/profile - Your profile\n/upgrade - Upgrade to VIP\n/subscription - Subscription info",
        "ar": "🏭 **أوامر مصنع البوتات:**\n\n🤖 **إدارة البوتات:**\n/createbot - إنشاء بوت جديد\n/mybots - عرض بوتاتك\n/startbot <رقم> - تشغيل بوت\n/stopbot <رقم> - إيقاف بوت\n/deletebot <رقم> - حذف بوت\n\n👤 **الحساب:**\n/profile - ملفك الشخصي\n/upgrade - الترقية لـ VIP\n/subscription - معلومات الاشتراك"
    },
    "create_bot_start": {
        "en": "🤖 **Creating New Bot**\n\nPlease send me your bot token.\n\n❓ **How to get bot token:**\n1. Message @BotFather on Telegram\n2. Send /newbot\n3. Follow the instructions\n4. Copy the token and send it here\n\n⚠️ **Important:** Keep your token secure!",
        "ar": "🤖 **إنشاء بوت جديد**\n\nيرجى إرسال رمز البوت (token).\n\n❓ **كيفية الحصول على رمز البوت:**\n1. راسل @BotFather على التلجرام\n2. أرسل /newbot\n3. اتبع التعليمات\n4. انسخ الرمز وأرسله هنا\n\n⚠️ **مهم:** احتفظ برمزك آمناً!"
    },
    "bot_created_success": {
        "en": "✅ **Bot Created Successfully!**\n\n🤖 **Bot Name:** {bot_name}\n🆔 **Bot ID:** {bot_id}\n📝 **Username:** @{bot_username}\n\nYour bot is now ready! Use /startbot {bot_id} to activate it.",
        "ar": "✅ **تم إنشاء البوت بنجاح!**\n\n🤖 **اسم البوت:** {bot_name}\n🆔 **معرف البوت:** {bot_id}\n📝 **اسم المستخدم:** @{bot_username}\n\nبوتك جاهز الآن! استخدم /startbot {bot_id} لتفعيله."
    },
    "bot_limit_reached": {
        "en": "❌ **Bot Limit Reached**\n\nYou have reached your bot creation limit.\n\n📊 **Your Limits:**\n• Free: {free_limit} bots\n• VIP: {vip_limit} bots\n\n⭐ Upgrade to VIP for more bots: /upgrade",
        "ar": "❌ **تم الوصول لحد البوتات**\n\nلقد وصلت لحد إنشاء البوتات.\n\n📊 **حدودك:**\n• مجاني: {free_limit} بوت\n• VIP: {vip_limit} بوت\n\n⭐ ترقى لـ VIP للمزيد من البوتات: /upgrade"
    },
    "my_bots_header": {
        "en": "🤖 **Your Bots ({count}):**",
        "ar": "🤖 **بوتاتك ({count}):**"
    },
    "no_bots": {
        "en": "📭 **No Bots Yet**\n\nYou haven't created any bots yet.\n\nUse /createbot to create your first bot!",
        "ar": "📭 **لا توجد بوتات بعد**\n\nلم تنشئ أي بوتات بعد.\n\nاستخدم /createbot لإنشاء أول بوت!"
    },
    "bot_started": {
        "en": "✅ Bot {bot_id} started successfully!",
        "ar": "✅ تم تشغيل البوت {bot_id} بنجاح!"
    },
    "bot_stopped": {
        "en": "⏹️ Bot {bot_id} stopped successfully!",
        "ar": "⏹️ تم إيقاف البوت {bot_id} بنجاح!"
    },
    "bot_not_found": {
        "en": "❌ Bot not found or you don't own it.",
        "ar": "❌ البوت غير موجود أو أنك لا تملكه."
    },
    "invalid_bot_token": {
        "en": "❌ **Invalid Bot Token**\n\nThe token you provided is invalid. Please check and try again.\n\n💡 Make sure you copied the complete token from @BotFather.",
        "ar": "❌ **رمز البوت غير صحيح**\n\nالرمز الذي قدمته غير صحيح. يرجى التحقق والمحاولة مرة أخرى.\n\n💡 تأكد من نسخ الرمز كاملاً من @BotFather."
    }
}

def get_text(key: str, language: str = "en", **kwargs) -> str:
    """
    Get text in specified language with optional formatting
    
    Args:
        key: Text key to retrieve
        language: Language code (en/ar)
        **kwargs: Format parameters
    
    Returns:
        Formatted text string
    """
    try:
        # Get text for the key and language
        text_dict = TEXTS.get(key, {})
        text = text_dict.get(language, text_dict.get("en", f"Missing text: {key}"))
        
        # Format with provided arguments
        if kwargs:
            text = text.format(**kwargs)
        
        return text
        
    except Exception as e:
        logger.error(f"Error getting text for key '{key}' in language '{language}': {e}")
        return f"Error: {key}"

def get_supported_languages() -> list:
    """Get list of supported language codes"""
    return ["en", "ar"]

def detect_language(text: str) -> str:
    """
    Simple language detection (Arabic vs English)
    
    Args:
        text: Text to analyze
    
    Returns:
        Language code (en/ar)
    """
    try:
        if not text:
            return "en"
        
        # Count Arabic characters
        arabic_chars = sum(1 for char in text if '\u0600' <= char <= '\u06FF')
        total_chars = len([char for char in text if char.isalpha()])
        
        if total_chars == 0:
            return "en"
        
        # If more than 30% Arabic characters, consider it Arabic
        arabic_ratio = arabic_chars / total_chars
        return "ar" if arabic_ratio > 0.3 else "en"
        
    except Exception as e:
        logger.error(f"Error detecting language: {e}")
        return "en"

def format_user_mention(user_id: int, username: str = None, first_name: str = None, language: str = "en") -> str:
    """Format user mention based on available information"""
    try:
        if username:
            return f"@{username}"
        elif first_name:
            return first_name
        else:
            return get_text("unknown_user", language).format(user_id=user_id)
            
    except Exception as e:
        logger.error(f"Error formatting user mention: {e}")
        return f"User{user_id}"

def format_time_duration(seconds: int, language: str = "en") -> str:
    """Format time duration in human-readable format"""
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
            
    except Exception as e:
        logger.error(f"Error formatting time duration: {e}")
        return f"{seconds}s"

def get_error_message(error_code: str, language: str = "en") -> str:
    """Get error message by code"""
    error_messages = {
        "en": {
            "bot_not_found": "❌ Bot not found",
            "permission_denied": "❌ Permission denied",
            "invalid_input": "❌ Invalid input",
            "rate_limited": "❌ Too many requests, please wait",
            "internal_error": "❌ Internal error occurred",
            "feature_not_available": "❌ Feature not available"
        },
        "ar": {
            "bot_not_found": "❌ البوت غير موجود",
            "permission_denied": "❌ الصلاحية مرفوضة",
            "invalid_input": "❌ إدخال غير صحيح",
            "rate_limited": "❌ طلبات كثيرة، يرجى الانتظار",
            "internal_error": "❌ حدث خطأ داخلي",
            "feature_not_available": "❌ الميزة غير متاحة"
        }
    }
    
    return error_messages.get(language, error_messages["en"]).get(error_code, error_code)
