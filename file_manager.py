"""
File Manager module for BotForge
Handles file uploads, downloads, and media management
"""

import logging
import os
import shutil
import hashlib
import mimetypes
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime
import aiofiles
import aiohttp
from PIL import Image
import io
from database import Database
from config import Config
import json
from datetime import timedelta

logger = logging.getLogger(__name__)

class FileManager:
    """File management for BotForge"""
    
    def __init__(self, database: Database, config: Config):
        self.database = database
        self.config = config
        self.upload_dir = config.UPLOAD_DIR
        self.max_file_size = config.MAX_FILE_SIZE
        
        # Create upload directory if it doesn't exist
        if not os.path.exists(self.upload_dir):
            os.makedirs(self.upload_dir)
        
        # Create subdirectories
        self.dirs = {
            'images': os.path.join(self.upload_dir, 'images'),
            'documents': os.path.join(self.upload_dir, 'documents'),
            'videos': os.path.join(self.upload_dir, 'videos'),
            'audio': os.path.join(self.upload_dir, 'audio'),
            'backups': os.path.join(self.upload_dir, 'backups')
        }
        
        for dir_path in self.dirs.values():
            if not os.path.exists(dir_path):
                os.makedirs(dir_path)
        
        logger.info("File manager initialized")
    
    async def save_file(self, file_data: bytes, filename: str, bot_id: int, 
                       user_id: int, file_type: str = None) -> Dict[str, Any]:
        """Save uploaded file"""
        try:
            # Validate file size
            if len(file_data) > self.max_file_size:
                raise ValueError(f"File size exceeds maximum limit of {self.max_file_size} bytes")
            
            # Generate file hash
            file_hash = hashlib.md5(file_data).hexdigest()
            
            # Determine file type if not provided
            if not file_type:
                file_type = self.detect_file_type(filename, file_data)
            
            # Get appropriate directory
            target_dir = self.get_target_directory(file_type)
            
            # Generate unique filename
            unique_filename = self.generate_unique_filename(filename, file_hash)
            file_path = os.path.join(target_dir, unique_filename)
            
            # Save file
            async with aiofiles.open(file_path, 'wb') as f:
                await f.write(file_data)
            
            # Get file info
            file_info = await self.get_file_info(file_path, file_data)
            
            # Save to database
            file_id = await self.save_file_record(
                bot_id, user_id, filename, unique_filename, file_path,
                file_type, file_info, file_hash
            )
            
            return {
                "file_id": file_id,
                "filename": filename,
                "unique_filename": unique_filename,
                "file_type": file_type,
                "file_size": len(file_data),
                "file_hash": file_hash,
                "file_path": file_path,
                "url": f"/files/{file_id}",
                "uploaded_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error saving file: {e}")
            raise
    
    async def get_file(self, file_id: int) -> Optional[Dict[str, Any]]:
        """Get file information"""
        try:
            cursor = await self.database.connection.execute(
                "SELECT * FROM bot_files WHERE id = ?", (file_id,)
            )
            row = await cursor.fetchone()
            
            if row:
                columns = [description[0] for description in cursor.description]
                file_data = dict(zip(columns, row))
                
                # Check if file exists
                if os.path.exists(file_data['file_path']):
                    return file_data
                else:
                    logger.warning(f"File not found on disk: {file_data['file_path']}")
                    return None
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting file: {e}")
            return None
    
    async def get_bot_files(self, bot_id: int, file_type: str = None) -> List[Dict[str, Any]]:
        """Get all files for a bot"""
        try:
            query = "SELECT * FROM bot_files WHERE bot_id = ?"
            params = [bot_id]
            
            if file_type:
                query += " AND file_type = ?"
                params.append(file_type)
            
            query += " ORDER BY uploaded_at DESC"
            
            cursor = await self.database.connection.execute(query, params)
            rows = await cursor.fetchall()
            
            columns = [description[0] for description in cursor.description]
            files = []
            
            for row in rows:
                file_data = dict(zip(columns, row))
                if os.path.exists(file_data['file_path']):
                    files.append(file_data)
            
            return files
            
        except Exception as e:
            logger.error(f"Error getting bot files: {e}")
            return []
    
    async def delete_file(self, file_id: int, user_id: int) -> bool:
        """Delete file"""
        try:
            # Get file info
            file_data = await self.get_file(file_id)
            if not file_data:
                return False
            
            # Check permissions (only owner or admin can delete)
            if file_data['user_id'] != user_id:
                # Check if user is admin
                user = await self.database.get_user(user_id)
                if not user or user.get('rank') not in ['OWNER', 'ADMIN']:
                    return False
            
            # Delete from disk
            if os.path.exists(file_data['file_path']):
                os.remove(file_data['file_path'])
            
            # Delete from database
            await self.database.connection.execute(
                "DELETE FROM bot_files WHERE id = ?", (file_id,)
            )
            await self.database.connection.commit()
            
            logger.info(f"File {file_id} deleted successfully")
            return True
            
        except Exception as e:
            logger.error(f"Error deleting file: {e}")
            return False
    
    async def download_file(self, file_id: int) -> Optional[Tuple[bytes, str, str]]:
        """Download file content"""
        try:
            file_data = await self.get_file(file_id)
            if not file_data:
                return None
            
            # Read file content
            async with aiofiles.open(file_data['file_path'], 'rb') as f:
                content = await f.read()
            
            return content, file_data['filename'], file_data['mime_type']
            
        except Exception as e:
            logger.error(f"Error downloading file: {e}")
            return None
    
    async def process_image(self, file_path: str, max_size: Tuple[int, int] = (800, 600)) -> bool:
        """Process and optimize image"""
        try:
            with Image.open(file_path) as img:
                # Convert to RGB if necessary
                if img.mode in ('RGBA', 'LA', 'P'):
                    img = img.convert('RGB')
                
                # Resize if larger than max_size
                if img.size[0] > max_size[0] or img.size[1] > max_size[1]:
                    img.thumbnail(max_size, Image.Resampling.LANCZOS)
                
                # Save optimized image
                img.save(file_path, 'JPEG', quality=85, optimize=True)
            
            return True
            
        except Exception as e:
            logger.error(f"Error processing image: {e}")
            return False
    
    async def create_backup(self, bot_id: int, user_id: int) -> Optional[str]:
        """Create bot backup file"""
        try:
            # Get bot data
            bot = await self.database.get_bot(bot_id)
            if not bot:
                return None
            
            # Get auto-replies
            auto_replies = await self.database.get_auto_replies(bot_id)
            
            # Get protection settings
            protection = await self.database.get_protection_settings(bot_id)
            
            # Create backup data
            backup_data = {
                "bot_info": bot,
                "auto_replies": auto_replies,
                "protection_settings": protection,
                "backup_date": datetime.now().isoformat(),
                "version": "1.0"
            }
            
            # Save backup file
            backup_filename = f"backup_bot_{bot_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
            backup_path = os.path.join(self.dirs['backups'], backup_filename)
            
            async with aiofiles.open(backup_path, 'w', encoding='utf-8') as f:
                await f.write(json.dumps(backup_data, indent=2, default=str))
            
            # Save as file record
            with open(backup_path, 'rb') as f:
                file_data = f.read()
            
            file_info = await self.save_file(
                file_data, backup_filename, bot_id, user_id, 'backup'
            )
            
            return file_info['file_id']
            
        except Exception as e:
            logger.error(f"Error creating backup: {e}")
            return None
    
    async def restore_backup(self, file_id: int, bot_id: int, user_id: int) -> bool:
        """Restore bot from backup file"""
        try:
            # Get backup file
            file_data = await self.get_file(file_id)
            if not file_data or file_data['file_type'] != 'backup':
                return False
            
            # Read backup content
            async with aiofiles.open(file_data['file_path'], 'r', encoding='utf-8') as f:
                backup_content = await f.read()
            
            backup_data = json.loads(backup_content)
            
            # Restore auto-replies
            if 'auto_replies' in backup_data:
                # Clear existing auto-replies
                await self.database.connection.execute(
                    "DELETE FROM auto_replies WHERE bot_id = ?", (bot_id,)
                )
                
                # Add backup auto-replies
                for reply in backup_data['auto_replies']:
                    await self.database.add_auto_reply(
                        bot_id, reply['trigger_text'], reply['reply_text'], user_id
                    )
            
            # Restore protection settings
            if 'protection_settings' in backup_data:
                protection = backup_data['protection_settings']
                await self.database.connection.execute(
                    """UPDATE protection_settings SET 
                       anti_links = ?, anti_spam = ?, flood_limit = ?, 
                       flood_time = ?, auto_mute = ? WHERE bot_id = ?""",
                    (protection.get('anti_links', True), protection.get('anti_spam', True),
                     protection.get('flood_limit', 5), protection.get('flood_time', 60),
                     protection.get('auto_mute', True), bot_id)
                )
            
            await self.database.connection.commit()
            logger.info(f"Backup restored successfully for bot {bot_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error restoring backup: {e}")
            return False
    
    def detect_file_type(self, filename: str, file_data: bytes) -> str:
        """Detect file type based on filename and content"""
        try:
            # Check MIME type
            mime_type, _ = mimetypes.guess_type(filename)
            
            if mime_type:
                if mime_type.startswith('image/'):
                    return 'image'
                elif mime_type.startswith('video/'):
                    return 'video'
                elif mime_type.startswith('audio/'):
                    return 'audio'
                elif mime_type.startswith('application/'):
                    return 'document'
            
            # Fallback to extension
            ext = os.path.splitext(filename)[1].lower()
            
            image_exts = {'.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp'}
            video_exts = {'.mp4', '.avi', '.mov', '.wmv', '.flv', '.webm'}
            audio_exts = {'.mp3', '.wav', '.ogg', '.flac', '.aac'}
            doc_exts = {'.pdf', '.doc', '.docx', '.txt', '.rtf', '.odt'}
            
            if ext in image_exts:
                return 'image'
            elif ext in video_exts:
                return 'video'
            elif ext in audio_exts:
                return 'audio'
            elif ext in doc_exts:
                return 'document'
            else:
                return 'other'
                
        except Exception as e:
            logger.error(f"Error detecting file type: {e}")
            return 'other'
    
    def get_target_directory(self, file_type: str) -> str:
        """Get target directory for file type"""
        return self.dirs.get(file_type, self.dirs['documents'])
    
    def generate_unique_filename(self, original_filename: str, file_hash: str) -> str:
        """Generate unique filename"""
        name, ext = os.path.splitext(original_filename)
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        return f"{name}_{file_hash[:8]}_{timestamp}{ext}"
    
    async def get_file_info(self, file_path: str, file_data: bytes) -> Dict[str, Any]:
        """Get file information"""
        try:
            stat = os.stat(file_path)
            
            info = {
                "size": len(file_data),
                "created_at": datetime.fromtimestamp(stat.st_ctime).isoformat(),
                "modified_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                "mime_type": mimetypes.guess_type(file_path)[0] or 'application/octet-stream'
            }
            
            # Get image dimensions if it's an image
            if info['mime_type'].startswith('image/'):
                try:
                    with Image.open(file_path) as img:
                        info['dimensions'] = img.size
                        info['format'] = img.format
                except Exception:
                    pass
            
            return info
            
        except Exception as e:
            logger.error(f"Error getting file info: {e}")
            return {}
    
    async def save_file_record(self, bot_id: int, user_id: int, original_filename: str,
                              unique_filename: str, file_path: str, file_type: str,
                              file_info: Dict[str, Any], file_hash: str) -> int:
        """Save file record to database"""
        try:
            cursor = await self.database.connection.execute(
                """INSERT INTO bot_files 
                   (bot_id, user_id, original_filename, unique_filename, file_path, 
                    file_type, file_size, mime_type, file_hash, metadata, uploaded_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (bot_id, user_id, original_filename, unique_filename, file_path,
                 file_type, file_info.get('size', 0), file_info.get('mime_type', ''),
                 file_hash, json.dumps(file_info), datetime.now())
            )
            await self.database.connection.commit()
            
            return cursor.lastrowid
            
        except Exception as e:
            logger.error(f"Error saving file record: {e}")
            raise
    
    async def cleanup_old_files(self, days: int = 30) -> int:
        """Clean up old files"""
        try:
            cutoff_date = datetime.now() - timedelta(days=days)
            
            # Get old files
            cursor = await self.database.connection.execute(
                "SELECT id, file_path FROM bot_files WHERE uploaded_at < ?", (cutoff_date,)
            )
            rows = await cursor.fetchall()
            
            deleted_count = 0
            
            for row in rows:
                file_id, file_path = row
                
                # Delete from disk
                if os.path.exists(file_path):
                    os.remove(file_path)
                
                # Delete from database
                await self.database.connection.execute(
                    "DELETE FROM bot_files WHERE id = ?", (file_id,)
                )
                
                deleted_count += 1
            
            await self.database.connection.commit()
            logger.info(f"Cleaned up {deleted_count} old files")
            return deleted_count
            
        except Exception as e:
            logger.error(f"Error cleaning up old files: {e}")
            return 0
    
    async def get_storage_stats(self, bot_id: int = None) -> Dict[str, Any]:
        """Get storage statistics"""
        try:
            query = "SELECT file_type, COUNT(*) as count, SUM(file_size) as total_size FROM bot_files"
            params = []
            
            if bot_id:
                query += " WHERE bot_id = ?"
                params.append(bot_id)
            
            query += " GROUP BY file_type"
            
            cursor = await self.database.connection.execute(query, params)
            rows = await cursor.fetchall()
            
            stats = {
                "total_files": 0,
                "total_size": 0,
                "by_type": {}
            }
            
            for row in rows:
                file_type, count, size = row
                stats["total_files"] += count
                stats["total_size"] += size or 0
                stats["by_type"][file_type] = {
                    "count": count,
                    "size": size or 0
                }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting storage stats: {e}")
            return {}
