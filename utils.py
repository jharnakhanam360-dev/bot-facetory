"""
Utility functions for Telegram Bot Factory
Common helper functions used across the application
"""

import logging
import re
import json
import hashlib
import time
from typing import Dict, List, Optional, Any, Union
from datetime import datetime, timedelta
import asyncio
from telegram import Update, User, Chat, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes

logger = logging.getLogger(__name__)

class ValidationError(Exception):
    """Custom exception for validation errors"""
    pass

class RateLimiter:
    """Simple rate limiter implementation"""
    
    def __init__(self):
        self.requests = {}
    
    def is_rate_limited(self, user_id: int, max_requests: int = 10, window: int = 60) -> bool:
        """Check if user is rate limited"""
        now = time.time()
        
        if user_id not in self.requests:
            self.requests[user_id] = []
        
        # Clean old requests
        self.requests[user_id] = [
            timestamp for timestamp in self.requests[user_id]
            if now - timestamp < window
        ]
        
        # Check if rate limited
        if len(self.requests[user_id]) >= max_requests:
            return True
        
        # Add current request
        self.requests[user_id].append(now)
        return False

# Global rate limiter instance
rate_limiter = RateLimiter()

class BotUtils:
    """Utility class with static methods for common operations"""
    
    @staticmethod
    def validate_bot_token(token: str) -> bool:
        """Validate Telegram bot token format"""
        if not token or not isinstance(token, str):
            return False
        
        # Telegram bot token format: NUMBER:ALPHANUMERIC_STRING
        pattern = r'^\d+:[A-Za-z0-9_-]{35,}$'
        return bool(re.match(pattern, token))
    
    @staticmethod
    def validate_user_id(user_id: Union[str, int]) -> bool:
        """Validate Telegram user ID"""
        try:
            uid = int(user_id)
            return uid > 0
        except (ValueError, TypeError):
            return False
    
    @staticmethod
    def sanitize_input(text: str, max_length: int = 500) -> str:
        """Sanitize user input"""
        if not text:
            return ""
        
        # Remove potentially dangerous characters
        text = re.sub(r'[<>"\'\`]', '', text)
        
        # Limit length
        if len(text) > max_length:
            text = text[:max_length] + "..."
        
        return text.strip()
    
    @staticmethod
    def format_bot_name(name: str) -> str:
        """Format and validate bot name"""
        if not name:
            raise ValidationError("Bot name cannot be empty")
        
        # Clean the name
        name = re.sub(r'[^\w\s-]', '', name).strip()
        
        if len(name) < 3:
            raise ValidationError("Bot name must be at least 3 characters")
        
        if len(name) > 50:
            raise ValidationError("Bot name cannot exceed 50 characters")
        
        return name
    
    @staticmethod
    def generate_bot_id() -> str:
        """Generate unique bot identifier"""
        timestamp = str(int(time.time()))
        random_str = hashlib.md5(f"{timestamp}{time.time()}".encode()).hexdigest()[:8]
        return f"bot_{timestamp}_{random_str}"
    
    @staticmethod
    def format_user_mention(user: User) -> str:
        """Format user mention for display"""
        if user.username:
            return f"@{user.username}"
        elif user.first_name:
            return user.first_name
        else:
            return f"User {user.id}"
    
    @staticmethod
    def format_datetime(dt: datetime, language: str = "en") -> str:
        """Format datetime for display"""
        try:
            if language == "ar":
                return dt.strftime("%Y/%m/%d %H:%M")
            else:
                return dt.strftime("%Y-%m-%d %H:%M")
        except Exception:
            return str(dt)
    
    @staticmethod
    def calculate_time_ago(dt: datetime, language: str = "en") -> str:
        """Calculate time ago from datetime"""
        try:
            now = datetime.now()
            diff = now - dt
            
            if diff.days > 0:
                unit = "days ago" if language == "en" else "منذ أيام"
                return f"{diff.days} {unit}"
            elif diff.seconds > 3600:
                hours = diff.seconds // 3600
                unit = "hours ago" if language == "en" else "منذ ساعات"
                return f"{hours} {unit}"
            elif diff.seconds > 60:
                minutes = diff.seconds // 60
                unit = "minutes ago" if language == "en" else "منذ دقائق"
                return f"{minutes} {unit}"
            else:
                return "Just now" if language == "en" else "الآن"
                
        except Exception:
            return "Unknown" if language == "en" else "غير معروف"
    
    @staticmethod
    def create_pagination_keyboard(
        current_page: int, 
        total_pages: int, 
        callback_prefix: str
    ) -> InlineKeyboardMarkup:
        """Create pagination keyboard"""
        keyboard = []
        
        if total_pages <= 1:
            return InlineKeyboardMarkup(keyboard)
        
        # Navigation buttons
        nav_buttons = []
        
        if current_page > 1:
            nav_buttons.append(
                InlineKeyboardButton("◀️", callback_data=f"{callback_prefix}:{current_page-1}")
            )
        
        nav_buttons.append(
            InlineKeyboardButton(f"{current_page}/{total_pages}", callback_data="noop")
        )
        
        if current_page < total_pages:
            nav_buttons.append(
                InlineKeyboardButton("▶️", callback_data=f"{callback_prefix}:{current_page+1}")
            )
        
        keyboard.append(nav_buttons)
        
        # Jump to first/last if more than 3 pages
        if total_pages > 3:
            jump_buttons = []
            if current_page > 2:
                jump_buttons.append(
                    InlineKeyboardButton("⏮️ First", callback_data=f"{callback_prefix}:1")
                )
            if current_page < total_pages - 1:
                jump_buttons.append(
                    InlineKeyboardButton("Last ⏭️", callback_data=f"{callback_prefix}:{total_pages}")
                )
            
            if jump_buttons:
                keyboard.append(jump_buttons)
        
        return InlineKeyboardMarkup(keyboard)
    
    @staticmethod
    def chunk_list(lst: List[Any], chunk_size: int) -> List[List[Any]]:
        """Split list into chunks"""
        return [lst[i:i + chunk_size] for i in range(0, len(lst), chunk_size)]
    
    @staticmethod
    def escape_markdown(text: str) -> str:
        """Escape markdown special characters"""
        special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
        for char in special_chars:
            text = text.replace(char, f'\\{char}')
        return text
    
    @staticmethod
    def format_file_size(size_bytes: int) -> str:
        """Format file size in human readable format"""
        if size_bytes == 0:
            return "0 B"
        
        size_names = ["B", "KB", "MB", "GB"]
        import math
        i = int(math.floor(math.log(size_bytes, 1024)))
        p = math.pow(1024, i)
        s = round(size_bytes / p, 2)
        
        return f"{s} {size_names[i]}"

class MessageFormatter:
    """Helper class for formatting messages"""
    
    @staticmethod
    def format_bot_list(bots: List[Dict], language: str = "en") -> str:
        """Format bot list for display"""
        if not bots:
            return "📭 No bots found" if language == "en" else "📭 لا توجد بوتات"
        
        message = ""
        for i, bot in enumerate(bots, 1):
            status_emoji = "🟢" if bot.get('is_active') else "🔴"
            status_text = "Active" if bot.get('is_active') else "Inactive"
            if language == "ar":
                status_text = "نشط" if bot.get('is_active') else "غير نشط"
            
            message += f"{i}. {status_emoji} **{bot['bot_name']}**\n"
            message += f"   🆔 ID: `{bot['id']}`\n"
            message += f"   📝 @{bot.get('bot_username', 'N/A')}\n"
            message += f"   📊 {status_text}\n\n"
        
        return message
    
    @staticmethod
    def format_user_profile(user: Dict, bots: List[Dict], language: str = "en") -> str:
        """Format user profile information"""
        if language == "ar":
            template = """👤 **الملف الشخصي**

🆔 **المعرف:** {user_id}
📝 **الاسم:** {name}
⭐ **الرتبة:** {rank}
💎 **الاشتراك:** {subscription}
🤖 **البوتات:** {bot_count}
📅 **تاريخ التسجيل:** {join_date}
"""
        else:
            template = """👤 **User Profile**

🆔 **User ID:** {user_id}
📝 **Name:** {name}
⭐ **Rank:** {rank}
💎 **Subscription:** {subscription}
🤖 **Bots:** {bot_count}
📅 **Join Date:** {join_date}
"""
        
        return template.format(
            user_id=user['telegram_id'],
            name=user.get('first_name', 'Unknown'),
            rank=user.get('rank', 'MEMBER'),
            subscription=user.get('subscription_type', 'FREE'),
            bot_count=len(bots),
            join_date=BotUtils.format_datetime(
                datetime.fromisoformat(user['created_at']), language
            ) if user.get('created_at') else 'Unknown'
        )
    
    @staticmethod
    def format_bot_statistics(stats: Dict, language: str = "en") -> str:
        """Format bot statistics"""
        if language == "ar":
            template = """📊 **إحصائيات البوت**

🤖 **إجمالي البوتات:** {total_bots}
🟢 **البوتات النشطة:** {running_bots}
🔴 **البوتات المتوقفة:** {stopped_bots}
👥 **إجمالي المستخدمين:** {total_users}
"""
        else:
            template = """📊 **Bot Statistics**

🤖 **Total Bots:** {total_bots}
🟢 **Running Bots:** {running_bots}
🔴 **Stopped Bots:** {stopped_bots}
👥 **Total Users:** {total_users}
"""
        
        return template.format(**stats)

class RateLimiter:
    """Rate limiting utility"""
    
    def __init__(self):
        self.user_requests = {}
        self.cleanup_interval = 300  # 5 minutes
        self.last_cleanup = time.time()
    
    def is_rate_limited(self, user_id: int, max_requests: int = 10, window: int = 60) -> bool:
        """Check if user is rate limited"""
        current_time = time.time()
        
        # Cleanup old entries
        if current_time - self.last_cleanup > self.cleanup_interval:
            self.cleanup_old_entries()
            self.last_cleanup = current_time
        
        # Initialize user tracking
        if user_id not in self.user_requests:
            self.user_requests[user_id] = []
        
        # Clean old requests for this user
        user_requests = self.user_requests[user_id]
        user_requests = [req_time for req_time in user_requests 
                        if current_time - req_time < window]
        
        # Check limit
        if len(user_requests) >= max_requests:
            return True
        
        # Add current request
        user_requests.append(current_time)
        self.user_requests[user_id] = user_requests
        
        return False
    
    def cleanup_old_entries(self):
        """Clean up old rate limiting entries"""
        current_time = time.time()
        for user_id in list(self.user_requests.keys()):
            # Remove entries older than 1 hour
            self.user_requests[user_id] = [
                req_time for req_time in self.user_requests[user_id]
                if current_time - req_time < 3600
            ]
            
            # Remove empty entries
            if not self.user_requests[user_id]:
                del self.user_requests[user_id]

class ConfigManager:
    """Configuration management utility"""
    
    @staticmethod
    def load_json_config(file_path: str, default: Dict = None) -> Dict:
        """Load JSON configuration file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except (FileNotFoundError, json.JSONDecodeError) as e:
            logger.warning(f"Could not load config from {file_path}: {e}")
            return default or {}
    
    @staticmethod
    def save_json_config(file_path: str, config: Dict) -> bool:
        """Save configuration to JSON file"""
        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(config, f, indent=2, ensure_ascii=False)
            return True
        except Exception as e:
            logger.error(f"Could not save config to {file_path}: {e}")
            return False
    
    @staticmethod
    def merge_configs(base: Dict, override: Dict) -> Dict:
        """Merge two configuration dictionaries"""
        result = base.copy()
        for key, value in override.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = ConfigManager.merge_configs(result[key], value)
            else:
                result[key] = value
        return result

class AsyncLock:
    """Async lock utility for preventing concurrent operations"""
    
    def __init__(self):
        self.locks = {}
    
    def get_lock(self, key: str) -> asyncio.Lock:
        """Get or create lock for key"""
        if key not in self.locks:
            self.locks[key] = asyncio.Lock()
        return self.locks[key]
    
    async def acquire(self, key: str) -> asyncio.Lock:
        """Acquire lock for key"""
        lock = self.get_lock(key)
        await lock.acquire()
        return lock
    
    def release(self, key: str):
        """Release lock for key"""
        if key in self.locks:
            try:
                self.locks[key].release()
            except RuntimeError:
                pass  # Lock was not acquired

# Global instances
rate_limiter = RateLimiter()
async_lock = AsyncLock()

# Utility functions
def is_command_context(update: Update) -> bool:
    """Check if update is a command context"""
    return (update.message and 
            update.message.text and 
            update.message.text.startswith('/'))

def extract_command_args(update: Update) -> List[str]:
    """Extract arguments from command"""
    if not is_command_context(update):
        return []
    
    text = update.message.text
    parts = text.split()[1:]  # Skip command itself
    return parts

def get_chat_type_emoji(chat_type: str) -> str:
    """Get emoji for chat type"""
    emojis = {
        'private': '👤',
        'group': '👥',
        'supergroup': '🏢',
        'channel': '📢'
    }
    return emojis.get(chat_type, '💬')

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

async def safe_delete_message(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int, delay: int = 0):
    """Safely delete a message with optional delay"""
    try:
        if delay > 0:
            await asyncio.sleep(delay)
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
    except Exception as e:
        logger.debug(f"Could not delete message {message_id}: {e}")

async def safe_edit_message(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int, text: str, **kwargs):
    """Safely edit a message"""
    try:
        await context.bot.edit_message_text(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            **kwargs
        )
        return True
    except Exception as e:
        logger.debug(f"Could not edit message {message_id}: {e}")
        return False

def create_confirmation_keyboard(action: str, item_id: str, language: str = "en") -> InlineKeyboardMarkup:
    """Create confirmation keyboard for destructive actions"""
    if language == "ar":
        confirm_text = "✅ تأكيد"
        cancel_text = "❌ إلغاء"
    else:
        confirm_text = "✅ Confirm"
        cancel_text = "❌ Cancel"
    
    keyboard = [
        [
            InlineKeyboardButton(confirm_text, callback_data=f"confirm_{action}_{item_id}"),
            InlineKeyboardButton(cancel_text, callback_data=f"cancel_{action}_{item_id}")
        ]
    ]
    
    return InlineKeyboardMarkup(keyboard)

def validate_callback_data(data: str, expected_prefix: str) -> Optional[List[str]]:
    """Validate and parse callback data"""
    try:
        if not data.startswith(expected_prefix):
            return None
        
        parts = data.split('_')
        if len(parts) < 2:
            return None
        
        return parts[1:]  # Return parts after prefix
    except Exception:
        return None

async def safe_delete_message(context: ContextTypes.DEFAULT_TYPE, chat_id: int, message_id: int, delay: float = 0):
    """Safely delete a message with optional delay"""
    try:
        if delay > 0:
            await asyncio.sleep(delay)
        await context.bot.delete_message(chat_id=chat_id, message_id=message_id)
        return True
    except Exception as e:
        logger.debug(f"Could not delete message {message_id}: {e}")
        return False

def extract_command_args(text: str) -> List[str]:
    """Extract arguments from command text"""
    try:
        if not text:
            return []
        
        # Split by spaces and filter out empty strings
        parts = text.strip().split()
        
        # Remove the command part (first element) if it starts with /
        if parts and parts[0].startswith('/'):
            parts = parts[1:]
        
        return [arg.strip() for arg in parts if arg.strip()]
    except Exception:
        return []

# Exception handling utilities
def log_error_with_context(error: Exception, context: str, **kwargs):
    """Log error with additional context"""
    logger.error(f"Error in {context}: {error}")
    if kwargs:
        logger.error(f"Additional context: {kwargs}")

async def handle_telegram_error(update: Update, context: ContextTypes.DEFAULT_TYPE, error: Exception):
    """Handle common Telegram API errors"""
    error_msg = str(error).lower()
    
    if "message is not modified" in error_msg:
        # Ignore message not modified errors
        return
    elif "message to delete not found" in error_msg:
        # Ignore delete errors for non-existent messages
        return
    elif "bad request" in error_msg:
        logger.warning(f"Telegram bad request: {error}")
    elif "forbidden" in error_msg:
        logger.warning(f"Telegram forbidden error: {error}")
    else:
        logger.error(f"Telegram API error: {error}")

# Performance monitoring
class PerformanceMonitor:
    """Simple performance monitoring utility"""
    
    def __init__(self):
        self.metrics = {}
    
    def start_timer(self, operation: str):
        """Start timing an operation"""
        self.metrics[operation] = {'start_time': time.time()}
    
    def end_timer(self, operation: str):
        """End timing an operation"""
        if operation in self.metrics:
            end_time = time.time()
            duration = end_time - self.metrics[operation]['start_time']
            self.metrics[operation]['duration'] = duration
            return duration
        return None
    
    def get_metrics(self) -> Dict:
        """Get performance metrics"""
        return self.metrics.copy()
    
    def clear_metrics(self):
        """Clear all metrics"""
        self.metrics.clear()

# Global performance monitor
performance_monitor = PerformanceMonitor()
