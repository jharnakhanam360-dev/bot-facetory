"""
Enhanced Analytics module for BotForge
Provides advanced analytics, reporting, and visualization capabilities
"""

import logging
import json
import asyncio
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import pandas as pd
import matplotlib.pyplot as plt
import seaborn as sns
import plotly.graph_objects as go
import plotly.express as px
from plotly.subplots import make_subplots
import io
import base64
from database import Database
from config import Config
import numpy as np

logger = logging.getLogger(__name__)

class EnhancedAnalytics:
    """Enhanced analytics for BotForge"""
    
    def __init__(self, database: Database, config: Config):
        self.database = database
        self.config = config
        self.cache = {}
        self.cache_duration = 300  # 5 minutes
        
        # Set matplotlib style
        plt.style.use('seaborn-v0_8')
        sns.set_palette("husl")
    
    async def get_comprehensive_analytics(self, bot_id: int, days: int = 30) -> Dict[str, Any]:
        """Get comprehensive analytics for a bot"""
        try:
            # Get basic statistics
            basic_stats = await self.database.get_bot_statistics(bot_id, days)
            
            # Get user engagement metrics
            engagement_metrics = await self.get_user_engagement_metrics(bot_id, days)
            
            # Get activity trends
            activity_trends = await self.get_activity_trends(bot_id, days)
            
            # Get performance metrics
            performance_metrics = await self.get_performance_metrics(bot_id, days)
            
            # Get protection analytics
            protection_analytics = await self.get_protection_analytics(bot_id, days)
            
            # Calculate growth metrics
            growth_metrics = await self.calculate_growth_metrics(bot_id, days)
            
            return {
                "basic_stats": basic_stats,
                "engagement_metrics": engagement_metrics,
                "activity_trends": activity_trends,
                "performance_metrics": performance_metrics,
                "protection_analytics": protection_analytics,
                "growth_metrics": growth_metrics,
                "period_days": days,
                "generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting comprehensive analytics: {e}")
            return {}
    
    async def get_user_engagement_metrics(self, bot_id: int, days: int) -> Dict[str, Any]:
        """Get user engagement metrics"""
        try:
            # Get user activity data
            cursor = await self.database.connection.execute(
                """SELECT 
                    COUNT(DISTINCT user_id) as unique_users,
                    COUNT(*) as total_activities,
                    COUNT(DISTINCT DATE(warned_at)) as active_days
                   FROM user_warnings 
                   WHERE bot_id = ? AND warned_at >= date('now', '-{} days')""".format(days),
                (bot_id,)
            )
            row = await cursor.fetchone()
            
            if row:
                unique_users = row[0]
                total_activities = row[1]
                active_days = row[2]
                
                # Calculate engagement metrics
                avg_activities_per_user = total_activities / unique_users if unique_users > 0 else 0
                engagement_rate = (active_days / days) * 100 if days > 0 else 0
                
                return {
                    "unique_users": unique_users,
                    "total_activities": total_activities,
                    "active_days": active_days,
                    "avg_activities_per_user": round(avg_activities_per_user, 2),
                    "engagement_rate": round(engagement_rate, 2),
                    "activity_frequency": round(total_activities / days, 2) if days > 0 else 0
                }
            
            return {
                "unique_users": 0,
                "total_activities": 0,
                "active_days": 0,
                "avg_activities_per_user": 0,
                "engagement_rate": 0,
                "activity_frequency": 0
            }
            
        except Exception as e:
            logger.error(f"Error getting user engagement metrics: {e}")
            return {}
    
    async def get_activity_trends(self, bot_id: int, days: int) -> Dict[str, Any]:
        """Get activity trends over time"""
        try:
            # Get daily activity data
            cursor = await self.database.connection.execute(
                """SELECT 
                    stat_date,
                    messages_processed,
                    users_joined,
                    users_left,
                    warnings_issued
                   FROM bot_statistics 
                   WHERE bot_id = ? AND stat_date >= date('now', '-{} days')
                   ORDER BY stat_date""".format(days),
                (bot_id,)
            )
            rows = await cursor.fetchall()
            
            if rows:
                dates = [row[0] for row in rows]
                messages = [row[1] for row in rows]
                joins = [row[2] for row in rows]
                leaves = [row[3] for row in rows]
                warnings = [row[4] for row in rows]
                
                # Calculate trends
                message_trend = self.calculate_trend(messages)
                join_trend = self.calculate_trend(joins)
                warning_trend = self.calculate_trend(warnings)
                
                return {
                    "dates": dates,
                    "messages": messages,
                    "joins": joins,
                    "leaves": leaves,
                    "warnings": warnings,
                    "trends": {
                        "messages": message_trend,
                        "joins": join_trend,
                        "warnings": warning_trend
                    }
                }
            
            return {
                "dates": [],
                "messages": [],
                "joins": [],
                "leaves": [],
                "warnings": [],
                "trends": {}
            }
            
        except Exception as e:
            logger.error(f"Error getting activity trends: {e}")
            return {}
    
    async def get_performance_metrics(self, bot_id: int, days: int) -> Dict[str, Any]:
        """Get performance metrics"""
        try:
            # Get auto-replies performance
            replies = await self.database.get_auto_replies(bot_id)
            
            # Get protection settings
            protection = await self.database.get_protection_settings(bot_id)
            
            # Calculate performance scores
            auto_reply_score = min(len(replies) * 10, 100)  # Score based on number of auto-replies
            protection_score = 0
            if protection:
                protection_score = sum([
                    protection.get('anti_links', False),
                    protection.get('anti_spam', False),
                    protection.get('auto_mute', False)
                ]) * 33.33
            
            return {
                "auto_replies_count": len(replies),
                "auto_reply_score": round(auto_reply_score, 2),
                "protection_score": round(protection_score, 2),
                "overall_score": round((auto_reply_score + protection_score) / 2, 2),
                "features_enabled": {
                    "auto_replies": len(replies) > 0,
                    "anti_links": protection.get('anti_links', False) if protection else False,
                    "anti_spam": protection.get('anti_spam', False) if protection else False,
                    "flood_protection": protection.get('flood_limit', 0) > 0 if protection else False,
                    "auto_mute": protection.get('auto_mute', False) if protection else False
                }
            }
            
        except Exception as e:
            logger.error(f"Error getting performance metrics: {e}")
            return {}
    
    async def get_protection_analytics(self, bot_id: int, days: int) -> Dict[str, Any]:
        """Get protection analytics"""
        try:
            # Get warning statistics
            cursor = await self.database.connection.execute(
                """SELECT 
                    warning_type,
                    COUNT(*) as count
                   FROM user_warnings 
                   WHERE bot_id = ? AND warned_at >= date('now', '-{} days')
                   GROUP BY warning_type""".format(days),
                (bot_id,)
            )
            rows = await cursor.fetchall()
            
            warning_types = {}
            total_warnings = 0
            
            for row in rows:
                warning_type = row[0]
                count = row[1]
                warning_types[warning_type] = count
                total_warnings += count
            
            # Calculate protection effectiveness
            protection_effectiveness = 100 - (total_warnings / max(days, 1)) * 10  # Simple formula
            protection_effectiveness = max(0, min(100, protection_effectiveness))
            
            return {
                "total_warnings": total_warnings,
                "warning_types": warning_types,
                "protection_effectiveness": round(protection_effectiveness, 2),
                "avg_warnings_per_day": round(total_warnings / days, 2) if days > 0 else 0,
                "most_common_violation": max(warning_types.items(), key=lambda x: x[1])[0] if warning_types else "None"
            }
            
        except Exception as e:
            logger.error(f"Error getting protection analytics: {e}")
            return {}
    
    async def calculate_growth_metrics(self, bot_id: int, days: int) -> Dict[str, Any]:
        """Calculate growth metrics"""
        try:
            # Get current and previous period stats
            current_stats = await self.database.get_bot_statistics(bot_id, days)
            previous_stats = await self.database.get_bot_statistics(bot_id, days * 2)
            
            # Calculate growth rates
            message_growth = self.calculate_growth_rate(
                previous_stats.get('total_messages', 0),
                current_stats.get('total_messages', 0)
            )
            
            warning_growth = self.calculate_growth_rate(
                previous_stats.get('total_warnings', 0),
                current_stats.get('total_warnings', 0)
            )
            
            return {
                "message_growth_rate": message_growth,
                "warning_growth_rate": warning_growth,
                "growth_trend": "positive" if message_growth > 0 else "negative",
                "period_comparison": {
                    "current_period": current_stats,
                    "previous_period": previous_stats
                }
            }
            
        except Exception as e:
            logger.error(f"Error calculating growth metrics: {e}")
            return {}
    
    def calculate_trend(self, values: List[int]) -> str:
        """Calculate trend direction from values"""
        if len(values) < 2:
            return "stable"
        
        # Simple trend calculation
        first_half = sum(values[:len(values)//2])
        second_half = sum(values[len(values)//2:])
        
        if second_half > first_half * 1.1:
            return "increasing"
        elif second_half < first_half * 0.9:
            return "decreasing"
        else:
            return "stable"
    
    def calculate_growth_rate(self, previous: int, current: int) -> float:
        """Calculate growth rate percentage"""
        if previous == 0:
            return 100.0 if current > 0 else 0.0
        
        return ((current - previous) / previous) * 100
    
    async def generate_analytics_report(self, bot_id: int, days: int = 30) -> Dict[str, Any]:
        """Generate comprehensive analytics report"""
        try:
            analytics = await self.get_comprehensive_analytics(bot_id, days)
            
            # Generate charts
            charts = await self.generate_charts(analytics)
            
            # Generate insights
            insights = await self.generate_insights(analytics)
            
            # Generate recommendations
            recommendations = await self.generate_recommendations(analytics)
            
            return {
                "analytics": analytics,
                "charts": charts,
                "insights": insights,
                "recommendations": recommendations,
                "report_generated_at": datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error generating analytics report: {e}")
            return {}
    
    async def generate_charts(self, analytics: Dict[str, Any]) -> Dict[str, str]:
        """Generate chart images as base64 strings"""
        try:
            charts = {}
            
            # Activity trends chart
            if analytics.get("activity_trends", {}).get("dates"):
                activity_chart = await self.create_activity_chart(analytics["activity_trends"])
                charts["activity_trends"] = activity_chart
            
            # Performance metrics chart
            performance_chart = await self.create_performance_chart(analytics["performance_metrics"])
            charts["performance"] = performance_chart
            
            # Protection analytics chart
            protection_chart = await self.create_protection_chart(analytics["protection_analytics"])
            charts["protection"] = protection_chart
            
            return charts
            
        except Exception as e:
            logger.error(f"Error generating charts: {e}")
            return {}
    
    async def create_activity_chart(self, activity_data: Dict[str, Any]) -> str:
        """Create activity trends chart"""
        try:
            dates = activity_data.get("dates", [])
            messages = activity_data.get("messages", [])
            warnings = activity_data.get("warnings", [])
            
            if not dates:
                return ""
            
            fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(12, 8))
            
            # Messages chart
            ax1.plot(dates, messages, marker='o', linewidth=2, markersize=4)
            ax1.set_title('Message Activity Over Time', fontsize=14, fontweight='bold')
            ax1.set_ylabel('Messages Processed')
            ax1.grid(True, alpha=0.3)
            
            # Warnings chart
            ax2.plot(dates, warnings, marker='s', linewidth=2, markersize=4, color='red')
            ax2.set_title('Warning Activity Over Time', fontsize=14, fontweight='bold')
            ax2.set_ylabel('Warnings Issued')
            ax2.set_xlabel('Date')
            ax2.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            # Convert to base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=300, bbox_inches='tight')
            buffer.seek(0)
            chart_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return chart_base64
            
        except Exception as e:
            logger.error(f"Error creating activity chart: {e}")
            return ""
    
    async def create_performance_chart(self, performance_data: Dict[str, Any]) -> str:
        """Create performance metrics chart"""
        try:
            fig, ax = plt.subplots(figsize=(10, 6))
            
            metrics = ['Auto Reply Score', 'Protection Score', 'Overall Score']
            scores = [
                performance_data.get('auto_reply_score', 0),
                performance_data.get('protection_score', 0),
                performance_data.get('overall_score', 0)
            ]
            
            colors = ['#2E86AB', '#A23B72', '#F18F01']
            bars = ax.bar(metrics, scores, color=colors, alpha=0.8)
            
            # Add value labels on bars
            for bar, score in zip(bars, scores):
                height = bar.get_height()
                ax.text(bar.get_x() + bar.get_width()/2., height + 1,
                       f'{score:.1f}%', ha='center', va='bottom', fontweight='bold')
            
            ax.set_title('Bot Performance Metrics', fontsize=16, fontweight='bold')
            ax.set_ylabel('Score (%)')
            ax.set_ylim(0, 110)
            ax.grid(True, alpha=0.3)
            
            plt.tight_layout()
            
            # Convert to base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=300, bbox_inches='tight')
            buffer.seek(0)
            chart_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return chart_base64
            
        except Exception as e:
            logger.error(f"Error creating performance chart: {e}")
            return ""
    
    async def create_protection_chart(self, protection_data: Dict[str, Any]) -> str:
        """Create protection analytics chart"""
        try:
            warning_types = protection_data.get('warning_types', {})
            
            if not warning_types:
                return ""
            
            fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 6))
            
            # Pie chart for warning types
            labels = list(warning_types.keys())
            sizes = list(warning_types.values())
            colors = plt.cm.Set3(np.linspace(0, 1, len(labels)))
            
            ax1.pie(sizes, labels=labels, colors=colors, autopct='%1.1f%%', startangle=90)
            ax1.set_title('Warning Types Distribution', fontweight='bold')
            
            # Bar chart for warning counts
            ax2.bar(labels, sizes, color=colors, alpha=0.8)
            ax2.set_title('Warning Counts by Type', fontweight='bold')
            ax2.set_ylabel('Count')
            ax2.tick_params(axis='x', rotation=45)
            
            plt.tight_layout()
            
            # Convert to base64
            buffer = io.BytesIO()
            plt.savefig(buffer, format='png', dpi=300, bbox_inches='tight')
            buffer.seek(0)
            chart_base64 = base64.b64encode(buffer.getvalue()).decode()
            plt.close()
            
            return chart_base64
            
        except Exception as e:
            logger.error(f"Error creating protection chart: {e}")
            return ""
    
    async def generate_insights(self, analytics: Dict[str, Any]) -> List[str]:
        """Generate insights from analytics data"""
        try:
            insights = []
            
            basic_stats = analytics.get("basic_stats", {})
            engagement = analytics.get("engagement_metrics", {})
            performance = analytics.get("performance_metrics", {})
            protection = analytics.get("protection_analytics", {})
            growth = analytics.get("growth_metrics", {})
            
            # Engagement insights
            if engagement.get("engagement_rate", 0) > 70:
                insights.append("High user engagement rate indicates active community")
            elif engagement.get("engagement_rate", 0) < 30:
                insights.append("Low engagement rate - consider improving bot interactions")
            
            # Performance insights
            if performance.get("overall_score", 0) > 80:
                insights.append("Excellent bot performance with high feature utilization")
            elif performance.get("overall_score", 0) < 50:
                insights.append("Bot performance can be improved by enabling more features")
            
            # Protection insights
            if protection.get("total_warnings", 0) > 100:
                insights.append("High warning count - consider reviewing protection settings")
            
            # Growth insights
            if growth.get("message_growth_rate", 0) > 20:
                insights.append("Strong message growth indicates increasing bot usage")
            
            return insights
            
        except Exception as e:
            logger.error(f"Error generating insights: {e}")
            return []
    
    async def generate_recommendations(self, analytics: Dict[str, Any]) -> List[str]:
        """Generate recommendations based on analytics"""
        try:
            recommendations = []
            
            performance = analytics.get("performance_metrics", {})
            protection = analytics.get("protection_analytics", {})
            engagement = analytics.get("engagement_metrics", {})
            
            # Performance recommendations
            if performance.get("auto_reply_score", 0) < 50:
                recommendations.append("Add more auto-replies to improve user experience")
            
            if performance.get("protection_score", 0) < 50:
                recommendations.append("Enable more protection features for better security")
            
            # Engagement recommendations
            if engagement.get("engagement_rate", 0) < 50:
                recommendations.append("Implement more interactive features to increase engagement")
            
            # Protection recommendations
            if protection.get("total_warnings", 0) > 50:
                recommendations.append("Review and adjust protection settings to reduce false positives")
            
            return recommendations
            
        except Exception as e:
            logger.error(f"Error generating recommendations: {e}")
            return []
    
    async def export_analytics(self, bot_id: int, days: int = 30, format: str = "json") -> str:
        """Export analytics data in specified format"""
        try:
            analytics = await self.get_comprehensive_analytics(bot_id, days)
            
            if format.lower() == "json":
                return json.dumps(analytics, indent=2, default=str)
            elif format.lower() == "csv":
                # Convert to CSV format
                df = pd.json_normalize(analytics)
                return df.to_csv(index=False)
            else:
                raise ValueError(f"Unsupported format: {format}")
                
        except Exception as e:
            logger.error(f"Error exporting analytics: {e}")
            return ""
