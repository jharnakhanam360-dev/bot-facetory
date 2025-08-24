"""
Web Dashboard module for BotForge
Provides a modern web interface for bot management
"""

import logging
import asyncio
from typing import Dict, List, Optional, Any
from fastapi import FastAPI, HTTPException, Depends, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
import jwt
import json
from datetime import datetime, timedelta
from database import Database
from config import Config
import aiofiles
import os

logger = logging.getLogger(__name__)

# Pydantic models for API
class UserLogin(BaseModel):
    telegram_id: int
    token: str

class BotCreate(BaseModel):
    bot_token: str
    bot_name: str

class BotUpdate(BaseModel):
    bot_name: Optional[str] = None
    is_active: Optional[bool] = None

class AutoReplyCreate(BaseModel):
    trigger: str
    reply: str

class ProtectionSettings(BaseModel):
    anti_links: Optional[bool] = None
    anti_spam: Optional[bool] = None
    flood_limit: Optional[int] = None
    flood_time: Optional[int] = None
    auto_mute: Optional[bool] = None

class WebDashboard:
    """Web dashboard for BotForge"""
    
    def __init__(self, database: Database, config: Config):
        self.database = database
        self.config = config
        self.app = FastAPI(title="BotForge Dashboard", version="1.0.0")
        self.security = HTTPBearer()
        self.templates = Jinja2Templates(directory="templates")
        
        # Create templates directory if it doesn't exist
        if not os.path.exists("templates"):
            os.makedirs("templates")
        
        # Create static directory if it doesn't exist
        if not os.path.exists("static"):
            os.makedirs("static")
        
        # Mount static files
        self.app.mount("/static", StaticFiles(directory="static"), name="static")
        
        # Setup routes
        self.setup_routes()
        
        logger.info("Web dashboard initialized")
    
    def setup_routes(self):
        """Setup all web routes"""
        
        # Authentication routes
        @self.app.post("/api/auth/login")
        async def login(user_data: UserLogin):
            """Login with Telegram ID and token"""
            try:
                # Verify user exists
                user = await self.database.get_user(user_data.telegram_id)
                if not user:
                    raise HTTPException(status_code=401, detail="Invalid credentials")
                
                # Generate JWT token
                token = self.create_jwt_token(user_data.telegram_id)
                return {"access_token": token, "token_type": "bearer", "user": user}
                
            except Exception as e:
                logger.error(f"Login error: {e}")
                raise HTTPException(status_code=500, detail="Login failed")
        
        # Dashboard pages
        @self.app.get("/", response_class=HTMLResponse)
        async def dashboard_home(request: Request):
            """Main dashboard page"""
            return self.templates.TemplateResponse("dashboard.html", {"request": request})
        
        @self.app.get("/login", response_class=HTMLResponse)
        async def login_page(request: Request):
            """Login page"""
            return self.templates.TemplateResponse("login.html", {"request": request})
        
        # API routes
        @self.app.get("/api/user/profile")
        async def get_user_profile(credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get user profile"""
            user_id = self.verify_jwt_token(credentials.credentials)
            user = await self.database.get_user(user_id)
            if not user:
                raise HTTPException(status_code=404, detail="User not found")
            return user
        
        @self.app.get("/api/user/bots")
        async def get_user_bots(credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get user's bots"""
            user_id = self.verify_jwt_token(credentials.credentials)
            bots = await self.database.get_user_bots(user_id)
            return {"bots": bots}
        
        @self.app.post("/api/bots")
        async def create_bot(bot_data: BotCreate, 
                           credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Create a new bot"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            # Check user's bot limit
            user = await self.database.get_user(user_id)
            user_bots = await self.database.get_user_bots(user_id)
            subscription_limits = self.config.get_subscription_limits(user['subscription_type'])
            
            if len(user_bots) >= subscription_limits['max_bots']:
                raise HTTPException(status_code=400, detail="Bot limit reached")
            
            # Create bot
            bot_id = await self.database.create_bot(
                owner_id=user_id,
                bot_token=bot_data.bot_token,
                bot_name=bot_data.bot_name
            )
            
            if not bot_id:
                raise HTTPException(status_code=500, detail="Failed to create bot")
            
            return {"bot_id": bot_id, "message": "Bot created successfully"}
        
        @self.app.get("/api/bots/{bot_id}")
        async def get_bot(bot_id: int, 
                         credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get bot details"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            # Check ownership
            if bot['owner_id'] != user_id:
                raise HTTPException(status_code=403, detail="Access denied")
            
            # Get detailed info
            detailed_bot = await self.database.get_bot_detailed_info(bot_id)
            return detailed_bot
        
        @self.app.put("/api/bots/{bot_id}")
        async def update_bot(bot_id: int, bot_data: BotUpdate,
                           credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Update bot settings"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            # Update bot
            success = await self.database.update_bot_status(bot_id, bot_data.is_active)
            if not success:
                raise HTTPException(status_code=500, detail="Failed to update bot")
            
            return {"message": "Bot updated successfully"}
        
        @self.app.delete("/api/bots/{bot_id}")
        async def delete_bot(bot_id: int,
                           credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Delete bot"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            success = await self.database.delete_bot(bot_id)
            if not success:
                raise HTTPException(status_code=500, detail="Failed to delete bot")
            
            return {"message": "Bot deleted successfully"}
        
        # Auto-replies API
        @self.app.get("/api/bots/{bot_id}/auto-replies")
        async def get_auto_replies(bot_id: int,
                                 credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get bot auto-replies"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            replies = await self.database.get_auto_replies(bot_id)
            return {"auto_replies": replies}
        
        @self.app.post("/api/bots/{bot_id}/auto-replies")
        async def create_auto_reply(bot_id: int, reply_data: AutoReplyCreate,
                                  credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Create auto-reply"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            success = await self.database.add_auto_reply(
                bot_id, reply_data.trigger, reply_data.reply, user_id
            )
            
            if not success:
                raise HTTPException(status_code=500, detail="Failed to create auto-reply")
            
            return {"message": "Auto-reply created successfully"}
        
        # Protection settings API
        @self.app.get("/api/bots/{bot_id}/protection")
        async def get_protection_settings(bot_id: int,
                                        credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get protection settings"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            settings = await self.database.get_protection_settings(bot_id)
            return settings
        
        @self.app.put("/api/bots/{bot_id}/protection")
        async def update_protection_settings(bot_id: int, settings: ProtectionSettings,
                                           credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Update protection settings"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            # Update settings
            current_settings = await self.database.get_protection_settings(bot_id)
            if not current_settings:
                await self.database.create_protection_settings(bot_id)
                current_settings = await self.database.get_protection_settings(bot_id)
            
            # Update specific settings
            updates = []
            values = []
            if settings.anti_links is not None:
                updates.append("anti_links = ?")
                values.append(settings.anti_links)
            if settings.anti_spam is not None:
                updates.append("anti_spam = ?")
                values.append(settings.anti_spam)
            if settings.flood_limit is not None:
                updates.append("flood_limit = ?")
                values.append(settings.flood_limit)
            if settings.flood_time is not None:
                updates.append("flood_time = ?")
                values.append(settings.flood_time)
            if settings.auto_mute is not None:
                updates.append("auto_mute = ?")
                values.append(settings.auto_mute)
            
            if updates:
                values.append(bot_id)
                query = f"UPDATE protection_settings SET {', '.join(updates)} WHERE bot_id = ?"
                await self.database.connection.execute(query, values)
                await self.database.connection.commit()
            
            return {"message": "Protection settings updated successfully"}
        
        # Analytics API
        @self.app.get("/api/bots/{bot_id}/analytics")
        async def get_bot_analytics(bot_id: int, days: int = 7,
                                  credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get bot analytics"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            bot = await self.database.get_bot(bot_id)
            if not bot or bot['owner_id'] != user_id:
                raise HTTPException(status_code=404, detail="Bot not found")
            
            stats = await self.database.get_bot_statistics(bot_id, days)
            return {"analytics": stats, "period_days": days}
        
        # Admin routes
        @self.app.get("/api/admin/stats")
        async def get_admin_stats(credentials: HTTPAuthorizationCredentials = Depends(self.security)):
            """Get admin statistics"""
            user_id = self.verify_jwt_token(credentials.credentials)
            
            if user_id != self.config.MAIN_ADMIN_ID:
                raise HTTPException(status_code=403, detail="Admin access required")
            
            total_users = await self.database.get_user_count()
            total_bots = await self.database.get_total_bots_count()
            active_bots = await self.database.get_active_bots_count()
            vip_users = await self.database.get_vip_users()
            
            return {
                "total_users": total_users,
                "total_bots": total_bots,
                "active_bots": active_bots,
                "vip_users_count": len(vip_users),
                "vip_users": vip_users
            }
    
    def create_jwt_token(self, user_id: int) -> str:
        """Create JWT token for user"""
        payload = {
            "user_id": user_id,
            "exp": datetime.utcnow() + timedelta(hours=self.config.JWT_EXPIRY_HOURS),
            "iat": datetime.utcnow()
        }
        return jwt.encode(payload, self.config.JWT_SECRET, algorithm=self.config.JWT_ALGORITHM)
    
    def verify_jwt_token(self, token: str) -> int:
        """Verify JWT token and return user ID"""
        try:
            payload = jwt.decode(token, self.config.JWT_SECRET, algorithms=[self.config.JWT_ALGORITHM])
            return payload["user_id"]
        except jwt.ExpiredSignatureError:
            raise HTTPException(status_code=401, detail="Token expired")
        except jwt.InvalidTokenError:
            raise HTTPException(status_code=401, detail="Invalid token")
    
    async def create_default_templates(self):
        """Create default HTML templates"""
        templates = {
            "login.html": """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BotForge - Login</title>
    <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
</head>
<body class="bg-gray-100 min-h-screen flex items-center justify-center">
    <div class="bg-white p-8 rounded-lg shadow-md w-96">
        <h1 class="text-2xl font-bold text-center mb-6">🏭 BotForge</h1>
        <form id="loginForm" class="space-y-4">
            <div>
                <label class="block text-sm font-medium text-gray-700">Telegram ID</label>
                <input type="number" id="telegramId" required class="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md">
            </div>
            <div>
                <label class="block text-sm font-medium text-gray-700">Access Token</label>
                <input type="text" id="token" required class="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md">
            </div>
            <button type="submit" class="w-full bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700">
                Login
            </button>
        </form>
    </div>
    <script>
        document.getElementById('loginForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const response = await fetch('/api/auth/login', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    telegram_id: parseInt(document.getElementById('telegramId').value),
                    token: document.getElementById('token').value
                })
            });
            if (response.ok) {
                const data = await response.json();
                localStorage.setItem('token', data.access_token);
                window.location.href = '/';
            } else {
                alert('Login failed');
            }
        });
    </script>
</body>
</html>
            """,
            
            "dashboard.html": """
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>BotForge - Dashboard</title>
    <link href="https://cdn.jsdelivr.net/npm/tailwindcss@2.2.19/dist/tailwind.min.css" rel="stylesheet">
</head>
<body class="bg-gray-100">
    <nav class="bg-white shadow-sm">
        <div class="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
            <div class="flex justify-between h-16">
                <div class="flex items-center">
                    <h1 class="text-xl font-semibold">🏭 BotForge Dashboard</h1>
                </div>
                <div class="flex items-center space-x-4">
                    <span id="userInfo" class="text-sm text-gray-700"></span>
                    <button onclick="logout()" class="text-sm text-red-600 hover:text-red-800">Logout</button>
                </div>
            </div>
        </div>
    </nav>
    
    <div class="max-w-7xl mx-auto py-6 sm:px-6 lg:px-8">
        <div class="px-4 py-6 sm:px-0">
            <div class="flex justify-between items-center mb-6">
                <h2 class="text-2xl font-bold text-gray-900">My Bots</h2>
                <button onclick="showCreateBotModal()" class="bg-blue-600 text-white px-4 py-2 rounded-md hover:bg-blue-700">
                    Create New Bot
                </button>
            </div>
            
            <div id="botsList" class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-6">
                <!-- Bots will be loaded here -->
            </div>
        </div>
    </div>
    
    <!-- Create Bot Modal -->
    <div id="createBotModal" class="hidden fixed inset-0 bg-gray-600 bg-opacity-50 overflow-y-auto h-full w-full">
        <div class="relative top-20 mx-auto p-5 border w-96 shadow-lg rounded-md bg-white">
            <div class="mt-3">
                <h3 class="text-lg font-medium text-gray-900 mb-4">Create New Bot</h3>
                <form id="createBotForm" class="space-y-4">
                    <div>
                        <label class="block text-sm font-medium text-gray-700">Bot Token</label>
                        <input type="text" id="botToken" required class="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md">
                    </div>
                    <div>
                        <label class="block text-sm font-medium text-gray-700">Bot Name</label>
                        <input type="text" id="botName" required class="mt-1 block w-full px-3 py-2 border border-gray-300 rounded-md">
                    </div>
                    <div class="flex space-x-3">
                        <button type="submit" class="flex-1 bg-blue-600 text-white py-2 px-4 rounded-md hover:bg-blue-700">
                            Create
                        </button>
                        <button type="button" onclick="hideCreateBotModal()" class="flex-1 bg-gray-300 text-gray-700 py-2 px-4 rounded-md hover:bg-gray-400">
                            Cancel
                        </button>
                    </div>
                </form>
            </div>
        </div>
    </div>
    
    <script>
        // Load user data and bots on page load
        document.addEventListener('DOMContentLoaded', function() {
            loadUserProfile();
            loadBots();
        });
        
        async function loadUserProfile() {
            const token = localStorage.getItem('token');
            if (!token) {
                window.location.href = '/login';
                return;
            }
            
            try {
                const response = await fetch('/api/user/profile', {
                    headers: {'Authorization': `Bearer ${token}`}
                });
                if (response.ok) {
                    const user = await response.json();
                    document.getElementById('userInfo').textContent = `Welcome, ${user.first_name || user.username}`;
                } else {
                    localStorage.removeItem('token');
                    window.location.href = '/login';
                }
            } catch (error) {
                console.error('Error loading profile:', error);
            }
        }
        
        async function loadBots() {
            const token = localStorage.getItem('token');
            try {
                const response = await fetch('/api/user/bots', {
                    headers: {'Authorization': `Bearer ${token}`}
                });
                if (response.ok) {
                    const data = await response.json();
                    displayBots(data.bots);
                }
            } catch (error) {
                console.error('Error loading bots:', error);
            }
        }
        
        function displayBots(bots) {
            const container = document.getElementById('botsList');
            container.innerHTML = bots.map(bot => `
                <div class="bg-white overflow-hidden shadow rounded-lg">
                    <div class="px-4 py-5 sm:p-6">
                        <div class="flex items-center justify-between">
                            <h3 class="text-lg font-medium text-gray-900">${bot.bot_name}</h3>
                            <span class="px-2 py-1 text-xs font-semibold rounded-full ${bot.is_active ? 'bg-green-100 text-green-800' : 'bg-red-100 text-red-800'}">
                                ${bot.is_active ? 'Active' : 'Inactive'}
                            </span>
                        </div>
                        <p class="mt-1 text-sm text-gray-500">@${bot.bot_username || 'Unknown'}</p>
                        <div class="mt-4 flex space-x-2">
                            <button onclick="viewBot(${bot.id})" class="text-sm bg-blue-600 text-white px-3 py-1 rounded hover:bg-blue-700">
                                View
                            </button>
                            <button onclick="toggleBot(${bot.id}, ${bot.is_active})" class="text-sm ${bot.is_active ? 'bg-red-600' : 'bg-green-600'} text-white px-3 py-1 rounded hover:opacity-80">
                                ${bot.is_active ? 'Stop' : 'Start'}
                            </button>
                        </div>
                    </div>
                </div>
            `).join('');
        }
        
        function showCreateBotModal() {
            document.getElementById('createBotModal').classList.remove('hidden');
        }
        
        function hideCreateBotModal() {
            document.getElementById('createBotModal').classList.add('hidden');
        }
        
        document.getElementById('createBotForm').addEventListener('submit', async (e) => {
            e.preventDefault();
            const token = localStorage.getItem('token');
            const response = await fetch('/api/bots', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json',
                    'Authorization': `Bearer ${token}`
                },
                body: JSON.stringify({
                    bot_token: document.getElementById('botToken').value,
                    bot_name: document.getElementById('botName').value
                })
            });
            
            if (response.ok) {
                hideCreateBotModal();
                loadBots();
                document.getElementById('createBotForm').reset();
            } else {
                alert('Failed to create bot');
            }
        });
        
        function logout() {
            localStorage.removeItem('token');
            window.location.href = '/login';
        }
    </script>
</body>
</html>
            """
        }
        
        for filename, content in templates.items():
            filepath = os.path.join("templates", filename)
            if not os.path.exists(filepath):
                async with aiofiles.open(filepath, 'w', encoding='utf-8') as f:
                    await f.write(content)
                logger.info(f"Created template: {filename}")
    
    async def start(self):
        """Start the web dashboard"""
        try:
            # Create default templates
            await self.create_default_templates()
            
            # Start the server using the existing event loop
            import uvicorn
            config = uvicorn.Config(
                self.app,
                host=self.config.WEB_HOST,
                port=self.config.WEB_PORT,
                log_level="info"
            )
            server = uvicorn.Server(config)
            await server.serve()
        except Exception as e:
            logger.error(f"Failed to start web dashboard: {e}")
            raise
