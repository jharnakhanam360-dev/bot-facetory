"""
Rank management module for Telegram sub-bots
Handles user ranks, permissions, and role-based access control
"""

import logging
from typing import Dict, List, Optional
from database import Database
from config import Config

logger = logging.getLogger(__name__)

class RankManager:
    """Manages user ranks and permissions for a sub-bot"""
    
    def __init__(self, bot_id: int, database: Database, owner_id: int):
        self.bot_id = bot_id
        self.database = database
        self.owner_id = owner_id
        self.config = Config()
        
        # Rank hierarchy (higher number = higher rank)
        self.rank_levels = {
            "OWNER": 100,
            "ADMIN": 80,
            "VIP": 60,
            "MEMBER": 20,
            "RESTRICTED": 0
        }
        
        # Permission sets for each rank
        self.rank_permissions = {
            "OWNER": [
                "all",  # Owner has all permissions
            ],
            "ADMIN": [
                "kick_users", "ban_users", "mute_users", "warn_users",
                "manage_auto_replies", "view_settings", "delete_messages",
                "manage_members", "view_logs", "pin_messages"
            ],
            "VIP": [
                "use_vip_features", "bypass_flood", "bypass_links",
                "view_settings", "pin_messages"
            ],
            "MEMBER": [
                "send_messages", "use_basic_commands"
            ],
            "RESTRICTED": []
        }
    
    async def get_user_rank(self, user_id: int) -> str:
        """Get user's rank in this bot"""
        try:
            # Owner always has OWNER rank
            if user_id == self.owner_id:
                return "OWNER"
            
            # Main admin has ADMIN rank in all bots
            if user_id == self.config.MAIN_ADMIN_ID:
                return "ADMIN"
            
            # Check bot-specific admin rank
            cursor = await self.database.connection.execute(
                "SELECT rank FROM bot_admins WHERE bot_id = ? AND user_id = ?",
                (self.bot_id, user_id)
            )
            row = await cursor.fetchone()
            
            if row:
                return row[0]
            
            # Check global user rank
            user = await self.database.get_user(user_id)
            if user:
                return user.get('rank', 'MEMBER')
            
            return "MEMBER"  # Default rank
            
        except Exception as e:
            logger.error(f"Error getting user rank: {e}")
            return "MEMBER"
    
    async def set_user_rank(self, user_id: int, rank: str, set_by: int) -> bool:
        """Set user's rank in this bot"""
        try:
            # Validate rank
            if rank not in self.rank_levels:
                logger.error(f"Invalid rank: {rank}")
                return False
            
            # Check if setter has permission
            setter_rank = await self.get_user_rank(set_by)
            if not await self.has_permission(set_by, "manage_ranks"):
                logger.warning(f"User {set_by} doesn't have permission to set ranks")
                return False
            
            # Can't set rank higher than or equal to setter's rank (except owner)
            if (self.rank_levels[rank] >= self.rank_levels[setter_rank] and 
                setter_rank != "OWNER"):
                logger.warning(f"User {set_by} tried to set rank {rank} higher than their own")
                return False
            
            # Can't change owner rank
            if user_id == self.owner_id:
                logger.warning(f"Attempted to change owner rank")
                return False
            
            # Update or insert bot admin record
            await self.database.connection.execute(
                """INSERT OR REPLACE INTO bot_admins 
                   (bot_id, user_id, rank, added_by) 
                   VALUES (?, ?, ?, ?)""",
                (self.bot_id, user_id, rank, set_by)
            )
            await self.database.connection.commit()
            
            logger.info(f"User {user_id} rank set to {rank} by {set_by} in bot {self.bot_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error setting user rank: {e}")
            return False
    
    async def remove_user_rank(self, user_id: int, removed_by: int) -> bool:
        """Remove user's special rank (revert to MEMBER)"""
        try:
            # Check permissions
            if not await self.has_permission(removed_by, "manage_ranks"):
                return False
            
            # Can't remove owner
            if user_id == self.owner_id:
                return False
            
            await self.database.connection.execute(
                "DELETE FROM bot_admins WHERE bot_id = ? AND user_id = ?",
                (self.bot_id, user_id)
            )
            await self.database.connection.commit()
            
            logger.info(f"User {user_id} rank removed by {removed_by} in bot {self.bot_id}")
            return True
            
        except Exception as e:
            logger.error(f"Error removing user rank: {e}")
            return False
    
    async def has_permission(self, user_id: int, permission: str) -> bool:
        """Check if user has specific permission"""
        try:
            user_rank = await self.get_user_rank(user_id)
            
            # Owner has all permissions
            if user_rank == "OWNER":
                return True
            
            # Check if permission is in rank's permission set
            rank_perms = self.rank_permissions.get(user_rank, [])
            
            return permission in rank_perms or "all" in rank_perms
            
        except Exception as e:
            logger.error(f"Error checking permission: {e}")
            return False
    
    async def has_rank_level(self, user_id: int, required_rank: str) -> bool:
        """Check if user has at least the required rank level"""
        try:
            user_rank = await self.get_user_rank(user_id)
            user_level = self.rank_levels.get(user_rank, 0)
            required_level = self.rank_levels.get(required_rank, 0)
            
            return user_level >= required_level
            
        except Exception as e:
            logger.error(f"Error checking rank level: {e}")
            return False
    
    async def get_bot_admins(self) -> List[Dict]:
        """Get all admins for this bot"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT ba.*, u.username, u.first_name 
                   FROM bot_admins ba
                   LEFT JOIN users u ON ba.user_id = u.telegram_id
                   WHERE ba.bot_id = ?
                   ORDER BY ba.added_at DESC""",
                (self.bot_id,)
            )
            rows = await cursor.fetchall()
            columns = [description[0] for description in cursor.description]
            
            admins = [dict(zip(columns, row)) for row in rows]
            
            # Add owner info
            owner_info = await self.database.get_user(self.owner_id)
            if owner_info:
                admins.insert(0, {
                    'user_id': self.owner_id,
                    'rank': 'OWNER',
                    'username': owner_info.get('username'),
                    'first_name': owner_info.get('first_name'),
                    'added_by': None,
                    'added_at': None
                })
            
            return admins
            
        except Exception as e:
            logger.error(f"Error getting bot admins: {e}")
            return []
    
    async def get_user_info(self, user_id: int) -> Dict:
        """Get comprehensive user info including rank and permissions"""
        try:
            user = await self.database.get_user(user_id)
            rank = await self.get_user_rank(user_id)
            
            return {
                'user_id': user_id,
                'username': user.get('username') if user else None,
                'first_name': user.get('first_name') if user else None,
                'rank': rank,
                'rank_level': self.rank_levels.get(rank, 0),
                'permissions': self.rank_permissions.get(rank, []),
                'is_owner': user_id == self.owner_id,
                'is_admin': rank in ['OWNER', 'ADMIN'],
                'subscription_type': user.get('subscription_type', 'FREE') if user else 'FREE'
            }
            
        except Exception as e:
            logger.error(f"Error getting user info: {e}")
            return {}
    
    async def promote_user(self, user_id: int, promoted_by: int) -> bool:
        """Promote user to next rank level"""
        try:
            current_rank = await self.get_user_rank(user_id)
            
            # Define promotion path
            promotion_path = {
                "RESTRICTED": "MEMBER",
                "MEMBER": "VIP",
                "VIP": "ADMIN"
            }
            
            new_rank = promotion_path.get(current_rank)
            if not new_rank:
                return False  # Can't promote further
            
            return await self.set_user_rank(user_id, new_rank, promoted_by)
            
        except Exception as e:
            logger.error(f"Error promoting user: {e}")
            return False
    
    async def demote_user(self, user_id: int, demoted_by: int) -> bool:
        """Demote user to lower rank level"""
        try:
            current_rank = await self.get_user_rank(user_id)
            
            # Define demotion path
            demotion_path = {
                "ADMIN": "VIP",
                "VIP": "MEMBER",
                "MEMBER": "RESTRICTED"
            }
            
            new_rank = demotion_path.get(current_rank)
            if not new_rank:
                return False  # Can't demote further
            
            return await self.set_user_rank(user_id, new_rank, demoted_by)
            
        except Exception as e:
            logger.error(f"Error demoting user: {e}")
            return False
    
    async def get_rank_statistics(self) -> Dict:
        """Get statistics about ranks in this bot"""
        try:
            cursor = await self.database.connection.execute(
                """SELECT rank, COUNT(*) as count 
                   FROM bot_admins 
                   WHERE bot_id = ? 
                   GROUP BY rank""",
                (self.bot_id,)
            )
            rows = await cursor.fetchall()
            
            stats = dict(rows)
            stats['OWNER'] = 1  # Always one owner
            
            return {
                'total_admins': sum(stats.values()),
                'rank_distribution': stats,
                'owner_count': 1,
                'admin_count': stats.get('ADMIN', 0),
                'vip_count': stats.get('VIP', 0),
                'member_count': stats.get('MEMBER', 0)
            }
            
        except Exception as e:
            logger.error(f"Error getting rank statistics: {e}")
            return {}
    
    def get_rank_display_name(self, rank: str, language: str = "en") -> str:
        """Get display name for rank in specified language"""
        rank_names = {
            "en": {
                "OWNER": "👑 Owner",
                "ADMIN": "🛡️ Admin", 
                "VIP": "⭐ VIP",
                "MEMBER": "👤 Member",
                "RESTRICTED": "🚫 Restricted"
            },
            "ar": {
                "OWNER": "👑 المالك",
                "ADMIN": "🛡️ مشرف",
                "VIP": "⭐ مميز", 
                "MEMBER": "👤 عضو",
                "RESTRICTED": "🚫 محظور"
            }
        }
        
        return rank_names.get(language, rank_names["en"]).get(rank, rank)
    
    def get_available_ranks(self, user_rank: str) -> List[str]:
        """Get list of ranks that a user can assign"""
        try:
            user_level = self.rank_levels.get(user_rank, 0)
            
            # Users can only assign ranks lower than their own (except owner)
            if user_rank == "OWNER":
                return list(self.rank_levels.keys())
            
            available = []
            for rank, level in self.rank_levels.items():
                if level < user_level:
                    available.append(rank)
            
            return available
            
        except Exception as e:
            logger.error(f"Error getting available ranks: {e}")
            return []
