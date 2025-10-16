import psycopg2
from psycopg2 import sql
from psycopg2.pool import SimpleConnectionPool
from psycopg2.extras import RealDictCursor, execute_batch
from typing import Optional, List, Dict, Any
import logging
from contextlib import contextmanager

import time
# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class PostgreSQLDB:
    def __init__(self, host: str, port: int, database: str, user: str, password: str):
        """
        初始化PostgreSQL数据库连接配置
        
        Args:
            host: 数据库主机地址
            port: 数据库端口
            database: 数据库名称
            user: 用户名
            password: 密码
        """
        self.host = host
        self.port = port
        self.database = database
        self.user = user
        self.password = password
        self.connection = None
    
    def connect(self):
        """建立数据库连接"""
        try:
            self.connection = psycopg2.connect(
                host=self.host,
                port=self.port,
                database=self.database,
                user=self.user,
                password=self.password
            )
            # 设置会话的search_path，确保优先从模式"T001"查找对象
            with self.connection.cursor() as _cur:
                _cur.execute('SET search_path TO "T001", public')
            logger.info("数据库连接成功")
            return self.connection
        except psycopg2.Error as e:
            logger.error(f"数据库连接失败: {e}")
            raise
    
    def close(self):
        """关闭数据库连接"""
        if self.connection:
            self.connection.close()
            self.connection = None
            logger.info("数据库连接已关闭")
    
    @contextmanager
    def get_cursor(self):
        """获取数据库游标的上下文管理器"""
        if not self.connection or self.connection.closed:
            self.connect()
        
        cursor = None
        try:
            cursor = self.connection.cursor(cursor_factory=RealDictCursor)
            yield cursor
            self.connection.commit()
        except Exception as e:
            if self.connection:
                self.connection.rollback()
            logger.error(f"数据库操作失败: {e}")
            raise
        finally:
            if cursor:
                cursor.close()
                
                
    def get_location_count(self,filters: Optional[Dict[str, Any]] = None):
        """获取mt_location表的行数"""
        
        base_query = "FROM \"T001\".mt_location"
        where_conditions = []
        params = []
        
        # 添加过滤条件
        if filters:
            for key, value in filters.items():
                if value is not None and value != "null":
                    where_conditions.append(f"{key} = %s")
                    params.append(value)
                if key == "alternate_names" and value == "null":
                    where_conditions.append(f"{key} is null")
                    
        
        # 构建WHERE子句
        if where_conditions:
            base_query += " WHERE " + " AND ".join(where_conditions)
        
        query = f"SELECT COUNT(*) as total_rows {base_query}"
        print(query)
        with self.get_cursor() as cursor:
            cursor.execute(query, params)
            return cursor.fetchone()['total_rows']
            
        
    def get_locations_paginated(self, page: int = 1, page_size: int = 10, 
                               filters: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        分页查询mt_location表
        
        Args:
            page: 页码，从1开始
            page_size: 每页大小
            filters: 过滤条件字典，例如 {"name": "北京", "status": "active"}
            
        Returns:
            包含分页信息和数据的字典
        """
        # 构建基础查询
        base_query = "FROM \"T001\".mt_location"
        where_conditions = []
        params = []
        
        # 添加过滤条件
        if filters:
            for key, value in filters.items():
                if value is not None and value != "null":
                    where_conditions.append(f"{key} = %s")
                    params.append(value)
                if key == "alternate_names" and value == "null":
                    where_conditions.append(f"{key} is null")
        # 构建WHERE子句
        if where_conditions:
            base_query += " WHERE " + " AND ".join(where_conditions)
        
        # 计算偏移量
        offset = (page - 1) * page_size
        
        
        # 查询数据
        data_query = f"SELECT * {base_query} ORDER BY id LIMIT %s OFFSET %s"
        data_params = params + [page_size, offset]
        
        try:
            with self.get_cursor() as cursor:

                # 执行数据查询
                cursor.execute(data_query, data_params)
                results = [dict(row) for row in cursor.fetchall()]
                return {
                    "data": results,
                    "pagination": {
                        "page": page,
                        "page_size": page_size
                    }
                }
                
        except Exception as e:
            logger.error(f"分页查询失败: {e}")
            raise

    def update_location_alternate_names(self,update_list: List[Dict[str, Any]]):
        """更新mt_location表的alternate_names字段"""
        with self.get_cursor() as cursor:
            params = [(item['alternate_names'], item['id']) for item in update_list]
            execute_batch(cursor, "UPDATE \"T001\".mt_location SET alternate_names = %s WHERE id = %s", params)
            self.connection.commit()
            
            
            