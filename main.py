#!/usr/bin/env python3
"""
Telegram Bot Factory - Main Entry Point
Creates and manages multiple Telegram sub-bots with protection and rank systems
"""

import os
import logging
import asyncio
from telegram.ext import Application
from config import Config
from database import Database
from bot_factory import BotFactory
from handlers.main_handlers import MainHandlers
from ai_integration import AIIntegration
from huggingface_ai import HuggingFaceAI
from web_dashboard import WebDashboard
from enhanced_analytics import EnhancedAnalytics
from file_manager import FileManager
import signal
import sys

# Configure logging
logging.basicConfig(
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    level=logging.INFO,
    handlers=[
        logging.FileHandler('bot_factory.log'),
        logging.StreamHandler(sys.stdout)
    ]
)
logger = logging.getLogger(__name__)

class TelegramBotFactory:
    """Main Bot Factory Application"""
    
    def __init__(self):
        self.config = Config()
        self.database = Database()
        self.bot_factory = None
        self.main_application = None
        self.running_bots = {}
        
        # Initialize new features
        self.ai_integration = None
        self.huggingface_ai = None
        self.web_dashboard = None
        self.enhanced_analytics = None
        self.file_manager = None
        
    async def initialize(self):
        """Initialize the bot factory system"""
        try:
            # Initialize database
            await self.database.initialize()
            logger.info("Database initialized successfully")
            
            # Initialize bot factory
            self.bot_factory = BotFactory(self.database)
            logger.info("Bot factory initialized successfully")
            
            # Initialize AI integration
            if self.config.AI_ENABLED:
                self.ai_integration = AIIntegration(self.database, self.config)
                logger.info("OpenAI AI integration initialized successfully")
            
            # Initialize Hugging Face AI integration
            if self.config.HUGGINGFACE_ENABLED:
                self.huggingface_ai = HuggingFaceAI(self.database, self.config)
                logger.info("Hugging Face AI integration initialized successfully")
            
            # Initialize enhanced analytics
            if self.config.ANALYTICS_ENABLED:
                self.enhanced_analytics = EnhancedAnalytics(self.database, self.config)
                logger.info("Enhanced analytics initialized successfully")
            
            # Initialize file manager
            self.file_manager = FileManager(self.database, self.config)
            logger.info("File manager initialized successfully")
            
            # Initialize web dashboard
            if self.config.WEB_DASHBOARD_ENABLED:
                self.web_dashboard = WebDashboard(self.database, self.config)
                logger.info("Web dashboard initialized successfully")
            
            # Create main bot application
            self.main_application = Application.builder().token(self.config.MAIN_BOT_TOKEN).build()
            
            # Initialize main bot handlers with new features
            main_handlers = MainHandlers(
                self.bot_factory, 
                self.database, 
                ai_integration=self.ai_integration,
                huggingface_ai=self.huggingface_ai,
                enhanced_analytics=self.enhanced_analytics,
                file_manager=self.file_manager
            )
            main_handlers.setup_handlers(self.main_application)
            
            logger.info("Main bot factory initialized successfully")
            
        except Exception as e:
            logger.error(f"Failed to initialize bot factory: {e}")
            raise
    
    async def start_main_bot(self):
        """Start the main factory bot"""
        try:
            logger.info("Starting main factory bot...")
            await self.main_application.initialize()
            await self.main_application.start()
            await self.main_application.updater.start_polling()
            logger.info("Main factory bot started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start main bot: {e}")
            raise
    
    async def start_web_dashboard(self):
        """Start the web dashboard"""
        try:
            if self.web_dashboard:
                logger.info("Starting web dashboard...")
                # Start web dashboard in a separate task
                asyncio.create_task(self.web_dashboard.start())
                logger.info("Web dashboard started successfully")
            
        except Exception as e:
            logger.error(f"Failed to start web dashboard: {e}")
    
    async def start_sub_bot(self, bot_id):
        """Start a specific sub-bot"""
        try:
            bot_data = await self.database.get_bot(bot_id)
            if not bot_data:
                logger.error(f"Bot {bot_id} not found in database")
                return False
                
            if bot_id in self.running_bots:
                logger.warning(f"Bot {bot_id} is already running")
                return True
                
            sub_bot = await self.bot_factory.create_sub_bot_instance(
                bot_data, 
                ai_integration=self.ai_integration,
                huggingface_ai=self.huggingface_ai,
                enhanced_analytics=self.enhanced_analytics,
                file_manager=self.file_manager
            )
            if sub_bot:
                self.running_bots[bot_id] = sub_bot
                await sub_bot.start()
                logger.info(f"Sub-bot {bot_id} started successfully")
                return True
            else:
                logger.error(f"Failed to create sub-bot instance for {bot_id}")
                return False
                
        except Exception as e:
            logger.error(f"Failed to start sub-bot {bot_id}: {e}")
            return False
    
    async def stop_sub_bot(self, bot_id):
        """Stop a specific sub-bot"""
        try:
            if bot_id in self.running_bots:
                await self.running_bots[bot_id].stop()
                del self.running_bots[bot_id]
                logger.info(f"Sub-bot {bot_id} stopped successfully")
                return True
            else:
                logger.warning(f"Bot {bot_id} is not running")
                return False
                
        except Exception as e:
            logger.error(f"Failed to stop sub-bot {bot_id}: {e}")
            return False
    
    async def start_all_active_bots(self):
        """Start all active sub-bots from database"""
        try:
            active_bots = await self.database.get_active_bots()
            logger.info(f"Found {len(active_bots)} active bots to start")
            
            for bot_data in active_bots:
                await self.start_sub_bot(bot_data['id'])
                # Small delay to avoid rate limiting
                await asyncio.sleep(1)
                
        except Exception as e:
            logger.error(f"Failed to start active bots: {e}")
    
    async def run_periodic_tasks(self):
        """Run periodic maintenance tasks"""
        try:
            while True:
                # Clean up old files
                if self.file_manager:
                    deleted_count = await self.file_manager.cleanup_old_files(days=30)
                    if deleted_count > 0:
                        logger.info(f"Cleaned up {deleted_count} old files")
                
                # Wait for 24 hours before next cleanup
                await asyncio.sleep(24 * 60 * 60)
                
        except Exception as e:
            logger.error(f"Error in periodic tasks: {e}")
    
    async def shutdown(self):
        """Gracefully shutdown all bots"""
        logger.info("Shutting down bot factory...")
        
        # Stop all sub-bots
        for bot_id in list(self.running_bots.keys()):
            await self.stop_sub_bot(bot_id)
        
        # Stop main bot
        if self.main_application:
            await self.main_application.updater.stop()
            await self.main_application.stop()
            await self.main_application.shutdown()
        
        # Close database connection
        await self.database.close()
        
        logger.info("Bot factory shutdown complete")
    
    async def run(self):
        """Main run method"""
        try:
            await self.initialize()
            await self.start_main_bot()
            await self.start_web_dashboard()
            await self.start_all_active_bots()
            
            # Start periodic tasks
            asyncio.create_task(self.run_periodic_tasks())
            
            logger.info("Bot factory is running. Press Ctrl+C to stop.")
            logger.info(f"Web dashboard available at: http://{self.config.WEB_HOST}:{self.config.WEB_PORT}")
            
            # Keep the application running
            while True:
                await asyncio.sleep(1)
                
        except KeyboardInterrupt:
            logger.info("Received shutdown signal")
        except Exception as e:
            logger.error(f"Unexpected error: {e}")
        finally:
            await self.shutdown()

def signal_handler(signum, frame):
    """Handle shutdown signals"""
    logger.info(f"Received signal {signum}")
    # Set a flag or use asyncio to handle shutdown
    sys.exit(0)

async def main():
    """Main entry point"""
    # Set up signal handlers
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    # Create and run bot factory
    factory = TelegramBotFactory()
    await factory.run()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        logger.info("Application stopped by user")
    except Exception as e:
        logger.error(f"Application crashed: {e}")
        sys.exit(1)
