# 🏭 BotForge - Telegram Bot Factory

A powerful Telegram bot factory that allows users to create and manage multiple sub-bots with advanced features like protection systems, auto-replies, AI integration, web dashboard, and comprehensive analytics.

## ✨ Features

### 🤖 Bot Management
- Create unlimited sub-bots (VIP users get up to 10, free users get 3)
- Start/stop bots remotely
- Detailed bot information and statistics
- Bot status monitoring
- Web-based bot management interface

### 🛡️ Protection System
- **Anti-spam protection** - Detects and prevents spam messages
- **Anti-links protection** - Blocks unwanted links
- **Flood protection** - Prevents message flooding
- **Warning system** - Issue warnings to users with tracking
- **User moderation** - Kick, mute, ban, and unban users
- **AI-powered spam detection** - Advanced spam detection using machine learning

### 🤖 Auto-Replies
- Create custom auto-replies for specific triggers
- Manage multiple auto-replies per bot
- Enable/disable auto-replies
- Variable substitution in replies
- Multiple reply options with random selection

### 👥 User Management
- **Rank system** - Owner, Admin, VIP, Member, Restricted
- **Subscription management** - Free, VIP, and Enterprise tiers
- **User statistics** - Track user activity and warnings
- **Advanced permissions** - Granular permission system

### 📊 Analytics & Statistics
- **Basic analytics** - Bot performance metrics
- **Enhanced analytics** - Advanced reporting with charts and insights
- **User engagement tracking** - Monitor user activity patterns
- **Growth metrics** - Track bot performance over time
- **Export capabilities** - Export data in JSON and CSV formats
- **Real-time monitoring** - Live performance tracking

### 🌐 Web Dashboard
- **Modern web interface** - Beautiful, responsive dashboard
- **Bot management** - Create, edit, and manage bots through web interface
- **Real-time statistics** - Live bot performance monitoring
- **File management** - Upload and manage bot assets
- **API access** - RESTful API for external integrations
- **JWT authentication** - Secure user authentication

### 🤖 AI Integration
- **OpenAI GPT integration** - Intelligent conversation capabilities
- **Hugging Face integration** - Local and cloud-based AI models
- **Local AI models** - Run AI models locally without internet
- **Sentiment analysis** - Analyze message emotions and toxicity
- **Smart spam detection** - AI-powered content moderation
- **Language translation** - Real-time message translation
- **Conversation summarization** - Automatic chat summarization
- **Context-aware responses** - Maintain conversation context
- **Multi-provider support** - Switch between OpenAI and Hugging Face

### 📁 File Management
- **File upload/download** - Handle documents, images, videos, and audio
- **Media optimization** - Automatic image compression and optimization
- **Backup system** - Create and restore bot configurations
- **Storage management** - Track and manage file storage usage
- **File type detection** - Automatic file type classification
- **Security features** - File hash verification and access control

### 📢 Broadcasting
- Send messages to all users (admin only)
- Broadcast with rate limiting
- Success/failure tracking
- Scheduled messaging capabilities

### 🔧 Advanced Features
- **Multi-language support** - English and Arabic with easy extension
- **Rate limiting** - Prevent abuse and ensure fair usage
- **Error handling** - Comprehensive error tracking and logging
- **Backup and restore** - Complete bot configuration backup
- **Custom commands** - Create personalized bot commands
- **Bot templates** - Pre-configured bot setups

## 🚀 Quick Setup

### 1. Install Dependencies

```bash
# Option 1: Use the setup script
python setup.py

# Option 2: Install manually
pip install -r requirements.txt
```

### 2. Configure the Bot

1. **Get your bot token:**
   - Message @BotFather on Telegram
   - Send `/newbot`
   - Follow the instructions
   - Copy the token

2. **Get your user ID:**
   - Message @userinfobot on Telegram
   - Copy your user ID

3. **Optional: Get OpenAI API key (for AI features):**
   - Visit https://platform.openai.com/
   - Create an account and get your API key

4. **Update configuration:**
   - Edit `config.py` and update:
     ```python
     self.MAIN_BOT_TOKEN = "your_bot_token_here"
     self.MAIN_ADMIN_ID = your_user_id_here
     self.OPENAI_API_KEY = "your_openai_api_key_here"  # Optional
     ```
   - Or set environment variables:
     ```bash
     export MAIN_BOT_TOKEN="your_bot_token"
     export MAIN_ADMIN_ID=your_user_id
     export OPENAI_API_KEY="your_openai_api_key"
     export AI_ENABLED="true"
     export WEB_DASHBOARD_ENABLED="true"
     ```

### 3. Run the Bot

```bash
python main.py
```

The web dashboard will be available at `http://localhost:8000`

## 📋 Commands

### Main Bot Commands
- `/start` - Start the bot factory
- `/help` - Show help information
- `/profile` - View your profile
- `/subscription` - View subscription status
- `/createbot` - Create a new sub-bot
- `/mybots` - List your bots
- `/startbot <id>` - Start a bot
- `/stopbot <id>` - Stop a bot
- `/deletebot <id>` - Delete a bot
- `/botinfo <id>` - Get detailed bot information
- `/togglebot <id>` - Toggle bot on/off

### Admin Commands (Main Bot)
- `/admin` - Admin panel
- `/stats` - System statistics
- `/broadcast <message>` - Broadcast to all users
- `/users` - List all users
- `/setvip <user_id>` - Set user as VIP

### Sub-Bot Commands
- `/start` - Start the sub-bot
- `/help` - Show help
- `/id` - Show user and chat IDs
- `/admin` - Admin panel
- `/settings` - View bot settings
- `/addreply <trigger> <reply>` - Add auto-reply
- `/delreply <trigger>` - Delete auto-reply
- `/listreplies` - List all auto-replies

### Admin Commands (Sub-Bots)
- `/warn <user> <reason>` - Warn a user
- `/warnings <user>` - View user warnings
- `/clearwarnings <user>` - Clear user warnings
- `/kick <user>` - Kick a user
- `/mute <user> [hours]` - Mute a user
- `/unmute <user>` - Unmute a user
- `/ban <user>` - Ban a user
- `/unban <user>` - Unban a user

### Advanced Commands (VIP/Enterprise)
- `/analytics` - View detailed analytics
- `/backup` - Create bot backup
- `/restore <backup_id>` - Restore from backup
- `/schedule <time> <message>` - Schedule message
- `/customcmd <command> <response>` - Create custom command
- `/templates` - View bot templates
- `/translate <text> <language>` - Translate text
- `/sentiment <text>` - Analyze text sentiment

## 🔧 Configuration

### Environment Variables
- `MAIN_BOT_TOKEN` - Your main bot token
- `MAIN_ADMIN_ID` - Your Telegram user ID
- `DATABASE_PATH` - Database file path (default: bot_factory.db)
- `MAX_BOTS_PER_USER` - Max bots for free users (default: 1)
- `MAX_BOTS_PER_VIP_USER` - Max bots for VIP users (default: 6)
- `OPENAI_API_KEY` - OpenAI API key for AI features
- `OPENAI_MODEL` - OpenAI model to use (default: gpt-4o-mini)
- `AI_ENABLED` - Enable AI features (default: false)
- `HUGGINGFACE_API_KEY` - Hugging Face API key for AI features
- `HUGGINGFACE_MODEL` - Hugging Face model to use (default: microsoft/DialoGPT-medium)
- `HUGGINGFACE_ENABLED` - Enable Hugging Face AI (default: true)
- `LOCAL_MODELS_ENABLED` - Enable local model loading (default: false)
- `MODEL_CACHE_DIR` - Directory for caching models (default: models)
- `AI_PROVIDER` - Primary AI provider: openai, huggingface, local (default: huggingface)
- `LOCAL_MODEL_PATH` - Path to local model files
- `LOCAL_MODEL_TYPE` - Type of local model: text-generation, text-classification, translation
- `USE_GPU` - Use GPU for local models (default: false)
- `MODEL_DEVICE` - Device for models: auto, cpu, cuda, mps (default: auto)
- `WEB_DASHBOARD_ENABLED` - Enable web dashboard (default: true)
- `WEB_PORT` - Web dashboard port (default: 8000)
- `WEB_HOST` - Web dashboard host (default: 0.0.0.0)
- `SECRET_KEY` - Secret key for web dashboard
- `JWT_SECRET` - JWT secret for authentication
- `UPLOAD_DIR` - File upload directory (default: uploads)
- `MAX_FILE_SIZE` - Maximum file size in bytes (default: 10MB)
- `ANALYTICS_ENABLED` - Enable enhanced analytics (default: true)

### Subscription Tiers

#### Free Users
- Create up to 1 bot
- Basic protection features
- Standard support
- Web dashboard access
- Basic analytics

#### VIP Users
- Create up to 6 bots
- Advanced protection features
- Priority support
- Detailed analytics with charts
- AI chatbot integration (OpenAI & Hugging Face)
- File upload capabilities
- Advanced automation
- API access
- Custom commands

#### Enterprise Users
- Create up to 50 bots
- All VIP features
- Multi-platform support
- White-label solutions
- Custom integrations
- Dedicated support
- SLA guarantee

## 🌐 Web Dashboard

The web dashboard provides a modern interface for managing your bots:

### Features
- **Dashboard Overview** - Real-time bot statistics and performance
- **Bot Management** - Create, edit, and manage bots visually
- **Analytics Dashboard** - Interactive charts and insights
- **File Manager** - Upload and manage bot assets
- **User Management** - Manage users and permissions
- **Settings Panel** - Configure bot settings and preferences

### Access
- URL: `http://localhost:8000` (or your configured host/port)
- Login with your Telegram ID and access token
- Secure JWT-based authentication

## 🤖 AI Features

### OpenAI Integration
- **Smart Responses** - AI-powered conversation capabilities
- **Sentiment Analysis** - Analyze message emotions and toxicity
- **Spam Detection** - Advanced AI-based content moderation
- **Translation** - Real-time message translation
- **Summarization** - Automatic conversation summarization

### Hugging Face Integration
- **Local AI Models** - Run AI models locally without internet
- **Cloud-based Models** - Access Hugging Face hosted models
- **Multiple Model Types** - Text generation, classification, translation
- **GPU Acceleration** - Use GPU for faster inference
- **Model Caching** - Automatic model downloading and caching
- **Flexible Provider Switching** - Easy switching between AI providers

### AI Configuration

#### OpenAI Setup
```bash
export OPENAI_API_KEY="your_openai_api_key"
export AI_ENABLED="true"
export OPENAI_MODEL="gpt-4o-mini"
export AI_MAX_TOKENS="150"
```

#### Hugging Face Setup
```bash
export HUGGINGFACE_API_KEY="your_huggingface_api_key"
export HUGGINGFACE_ENABLED="true"
export HUGGINGFACE_MODEL="microsoft/DialoGPT-medium"
export AI_PROVIDER="huggingface"
```

#### Local Models Setup
```bash
export LOCAL_MODELS_ENABLED="true"
export LOCAL_MODEL_PATH="/path/to/your/model"
export LOCAL_MODEL_TYPE="text-generation"
export USE_GPU="true"
export MODEL_DEVICE="cuda"
```

#### AI Provider Selection
The system supports multiple AI providers that can be switched dynamically:
- **OpenAI**: Cloud-based, requires API key
- **Hugging Face**: Cloud-based or local, flexible model selection
- **Local**: Completely offline, requires model files

Set `AI_PROVIDER` to choose the primary provider: `openai`, `huggingface`, or `local`

## 📊 Enhanced Analytics

### Features
- **Comprehensive Reports** - Detailed bot performance analysis
- **Interactive Charts** - Visual data representation
- **Growth Metrics** - Track performance over time
- **User Engagement** - Monitor user activity patterns
- **Protection Analytics** - Security and moderation insights
- **Export Capabilities** - JSON and CSV export options

### Usage
- Access through `/analytics` command (VIP/Enterprise)
- Web dashboard analytics panel
- API endpoints for external integration

## 📁 File Management

### Supported File Types
- **Images** - JPG, PNG, GIF, BMP, WebP
- **Videos** - MP4, AVI, MOV, WMV, FLV, WebM
- **Audio** - MP3, WAV, OGG, FLAC, AAC
- **Documents** - PDF, DOC, DOCX, TXT, RTF, ODT
- **Backups** - JSON backup files

### Features
- **Automatic Optimization** - Image compression and resizing
- **File Type Detection** - Automatic classification
- **Storage Management** - Track usage and cleanup
- **Security** - Hash verification and access control
- **Backup System** - Create and restore bot configurations

## 🛠️ Development

### Project Structure
```
BotForge/
├── main.py              # Main entry point
├── bot_factory.py       # Bot factory management
├── sub_bot.py          # Individual sub-bot implementation
├── database.py         # Database operations
├── config.py           # Configuration management
├── protection.py       # Protection system
├── auto_replies.py     # Auto-reply system
├── ranks.py            # Rank system
├── languages.py        # Multi-language support
├── utils.py            # Utility functions
├── ai_integration.py   # OpenAI AI integration
├── huggingface_ai.py   # Hugging Face AI integration
├── ai_manager.py       # Unified AI provider management
├── web_dashboard.py    # Web dashboard
├── enhanced_analytics.py # Enhanced analytics
├── file_manager.py     # File management
├── features.py         # Advanced features
├── handlers/           # Command handlers
│   ├── main_handlers.py
│   ├── admin_handlers.py
│   └── sub_bot_handlers.py
├── templates/          # Web dashboard templates
├── static/            # Web dashboard static files
├── uploads/           # File upload directory
├── models/            # AI model cache directory
└── requirements.txt   # Python dependencies
```

### Adding New Features
1. Implement the feature in the appropriate module
2. Add command handlers in the relevant handler file
3. Update the database schema if needed
4. Add language support in `languages.py`
5. Update web dashboard if applicable
6. Test thoroughly

## 🐛 Troubleshooting

### Common Issues

1. **"MAIN_BOT_TOKEN environment variable is required"**
   - Make sure you've set your bot token in `config.py` or as an environment variable

2. **"No module named 'aiosqlite'"**
   - Run `pip install -r requirements.txt` to install dependencies

3. **Bot not responding**
   - Check if the bot token is correct
   - Ensure the bot is not blocked by users
   - Check the logs for errors

4. **Database errors**
   - Delete `bot_factory.db` to reset the database
   - Check file permissions

5. **Web dashboard not accessible**
   - Check if `WEB_DASHBOARD_ENABLED` is set to "true"
   - Verify port is not in use
   - Check firewall settings

6. **AI features not working**
   - Ensure `OPENAI_API_KEY` or `HUGGINGFACE_API_KEY` is set correctly
   - Check if `AI_ENABLED` or `HUGGINGFACE_ENABLED` is set to "true"
   - Verify API quota and billing
   - For local models, ensure model files are in the correct location

7. **Hugging Face models not loading**
   - Check if `HUGGINGFACE_ENABLED` is set to "true"
   - Verify `HUGGINGFACE_API_KEY` is valid
   - For local models, ensure `LOCAL_MODEL_PATH` points to valid model files
   - Check available disk space for model caching

### Logs
The bot creates detailed logs in `bot_factory.log`. Check this file for debugging information.

## 📄 License

This project is open source. Feel free to modify and distribute.

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## 📞 Support

For support and questions:
- Check the logs for error messages
- Review the configuration
- Ensure all dependencies are installed
- Test with a simple bot first
- Visit the web dashboard for visual management

---

**Made with ❤️ for the Telegram community**