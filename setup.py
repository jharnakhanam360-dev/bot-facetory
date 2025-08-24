#!/usr/bin/env python3
"""
Setup script for BotForge
Installs dependencies and helps with configuration
"""

import subprocess
import sys
import os

def install_dependencies():
    """Install required Python packages"""
    print("📦 Installing dependencies...")
    try:
        subprocess.check_call([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"])
        print("✅ Dependencies installed successfully!")
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Failed to install dependencies: {e}")
        return False

def check_config():
    """Check if configuration is properly set up"""
    print("\n🔧 Checking configuration...")
    
    # Check if config.py has proper values
    try:
        from config import Config
        config = Config()
        print("✅ Configuration loaded successfully!")
        print(f"🤖 Bot Token: {'✅ Set' if config.MAIN_BOT_TOKEN and config.MAIN_BOT_TOKEN != 'YOUR_BOT_TOKEN_HERE' else '❌ Not set'}")
        print(f"👤 Admin ID: {config.MAIN_ADMIN_ID}")
        return True
    except Exception as e:
        print(f"❌ Configuration error: {e}")
        return False

def main():
    """Main setup function"""
    print("🏭 BotForge Setup")
    print("=" * 50)
    
    # Install dependencies
    if not install_dependencies():
        print("\n❌ Setup failed. Please check the error messages above.")
        return
    
    # Check configuration
    if not check_config():
        print("\n⚠️  Configuration issues detected.")
        print("\n📝 To fix configuration:")
        print("1. Get your bot token from @BotFather on Telegram")
        print("2. Get your user ID by messaging @userinfobot")
        print("3. Update the config.py file with your values")
        print("4. Or set environment variables:")
        print("   - MAIN_BOT_TOKEN=your_bot_token")
        print("   - MAIN_ADMIN_ID=your_user_id")
    
    print("\n✅ Setup completed!")
    print("\n🚀 To run the bot:")
    print("   python main.py")

if __name__ == "__main__":
    main()
