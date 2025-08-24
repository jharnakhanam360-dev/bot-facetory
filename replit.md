# Overview

The Telegram Bot Factory is a Python-based system that creates and manages multiple Telegram sub-bots with advanced features like protection mechanisms, auto-replies, and rank-based access control. The main bot serves as a factory that allows users to create their own personalized Telegram bots with customizable functionality including anti-spam protection, automatic message replies, user ranking systems, and administrative controls.

# User Preferences

Preferred communication style: Simple, everyday language.

# System Architecture

## Core Application Structure

The system follows a factory pattern design where a main bot creates and manages multiple sub-bot instances. Each sub-bot operates independently with its own token and configuration while sharing common functionality through modular components.

**Main Components:**
- **TelegramBotFactory**: Central application controller that orchestrates the entire system
- **BotFactory**: Factory class responsible for creating, validating, and managing sub-bot instances
- **SubBot**: Individual bot instances with their own handlers and managers
- **Database**: SQLite-based data persistence layer with async operations

## Module Architecture

The system is organized into specialized modules for different functionalities:

**Protection System**: Implements anti-spam, anti-link, flood protection, and user moderation features. Uses pattern matching and rate limiting to detect and prevent malicious activities.

**Auto-Reply System**: Manages automatic responses to specific triggers/keywords with caching for performance optimization.

**Rank Management**: Implements hierarchical user permissions (Owner, Admin, VIP, Member, Restricted) with role-based access control for commands and features.

**Handler System**: Separates administrative handlers for the main bot from sub-bot handlers, allowing for different permission levels and functionalities.

## Data Management

The database schema includes tables for users, bots, ranks, auto-replies, protection settings, and logs. The system uses aiosqlite for asynchronous database operations to prevent blocking the event loop.

**Caching Strategy**: Implements time-based caching for frequently accessed data like auto-replies and user permissions to improve performance.

## Language Support

Multi-language support system with English and Arabic translations, using a centralized language management module that detects user language preferences.

## Configuration Management

Environment-based configuration system that handles bot tokens, database paths, subscription limits, and protection settings. Includes validation for critical configuration parameters.

# External Dependencies

## Core Framework
- **python-telegram-bot**: Primary framework for Telegram bot functionality and webhook handling
- **aiosqlite**: Asynchronous SQLite database adapter for non-blocking database operations

## System Dependencies
- **asyncio**: Python's built-in asynchronous programming framework for handling concurrent operations
- **logging**: Built-in Python logging for system monitoring and debugging
- **re**: Regular expressions for pattern matching in protection and validation systems
- **json**: JSON handling for configuration and data serialization
- **datetime/time**: Time-based operations for flood protection and caching mechanisms

## Database
- **SQLite**: Embedded database for storing user data, bot configurations, and system logs

## Telegram Bot API
- Integration with Telegram's Bot API for bot creation, message handling, and administrative functions
- Bot token validation through Telegram's getMe endpoint

## File System
- Local file storage for logs and database persistence
- Environment variable configuration for sensitive data like bot tokens