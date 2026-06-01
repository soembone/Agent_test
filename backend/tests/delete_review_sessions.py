#!/usr/bin/env python3
"""
删除指定审查会话的脚本
使用后端API登录并删除多个审查会话
"""

import requests
import json
from typing import List


class ReviewSessionDeleter:
    def __init__(self, base_url: str = "http://localhost:9000"):
        self.base_url = base_url.rstrip('/')
        self.session = requests.Session()
        self.access_token = None
    
    def login(self, username: str, password: str) -> bool:
        """
        登录获取access token
        """
        login_url = f"{self.base_url}/api/v1/auth/login"
        
        # 使用form-data格式，因为后端使用OAuth2PasswordRequestForm
        login_data = {
            "username": username,
            "password": password
        }
        
        try:
            response = self.session.post(
                login_url,
                data=login_data,
                headers={'Content-Type': 'application/x-www-form-urlencoded'}
            )
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    self.access_token = result['data']['access_token']
                    # 设置后续请求的Authorization header
                    self.session.headers.update({
                        'Authorization': f'Bearer {self.access_token}'
                    })
                    print(f"✓ 登录成功，用户: {username}")
                    return True
                else:
                    print(f"✗ 登录失败: {result.get('msg', '未知错误')}")
                    return False
            else:
                print(f"✗ 登录请求失败，状态码: {response.status_code}")
                print(f"响应内容: {response.text}")
                return False
                
        except Exception as e:
            print(f"✗ 登录过程中发生异常: {str(e)}")
            return False
    
    def delete_review_session(self, session_id: int) -> bool:
        """
        删除指定的审查会话
        """
        if not self.access_token:
            print("✗ 未登录，无法删除审查会话")
            return False
        
        delete_url = f"{self.base_url}/api/v1/review_sessions/{session_id}"
        
        try:
            response = self.session.delete(delete_url)
            
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    print(f"✓ 成功删除审查会话 ID: {session_id}")
                    return True
                else:
                    print(f"✗ 删除审查会话 {session_id} 失败: {result.get('msg', '未知错误')}")
                    return False
            elif response.status_code == 404:
                print(f"⚠ 审查会话 {session_id} 不存在")
                return False
            elif response.status_code == 403:
                print(f"✗ 无权限删除审查会话 {session_id}")
                return False
            else:
                print(f"✗ 删除审查会话 {session_id} 失败，状态码: {response.status_code}")
                print(f"响应内容: {response.text}")
                return False
                
        except Exception as e:
            print(f"✗ 删除审查会话 {session_id} 时发生异常: {str(e)}")
            return False
    
    def batch_delete_review_sessions(self, session_ids: List[int]) -> dict:
        """
        批量删除审查会话
        """
        result = {
            'success': [],
            'failed': [],
            'not_found': []
        }
        
        print(f"开始批量删除 {len(session_ids)} 个审查会话...")
        print(f"要删除的会话ID: {session_ids}")
        print("-" * 50)
        
        for session_id in session_ids:
            success = self.delete_review_session(session_id)
            if success:
                result['success'].append(session_id)
            else:
                result['failed'].append(session_id)
        
        return result


def main():
    """
    主函数
    """
    # 配置信息
    BASE_URL = "http://localhost:9000"  # 根据实际情况修改
    USERNAME = "user001"
    PASSWORD = "P@ssw0rd"
    
    # 要删除的审查会话ID列表
    session_ids_to_delete = [
        100, 105
    ]
    
    # 排序ID列表
    session_ids_to_delete.sort()
    
    print("=" * 60)
    print("审查会话批量删除脚本")
    print("=" * 60)
    print(f"后端API地址: {BASE_URL}")
    print(f"登录用户: {USERNAME}")
    print(f"要删除的会话数量: {len(session_ids_to_delete)}")
    print("=" * 60)
    
    # 创建删除器实例
    deleter = ReviewSessionDeleter(BASE_URL)
    
    # 登录
    if not deleter.login(USERNAME, PASSWORD):
        print("登录失败，脚本终止")
        return
    
    # 批量删除
    result = deleter.batch_delete_review_sessions(session_ids_to_delete)
    
    # 输出结果统计
    print("-" * 50)
    print("删除结果统计:")
    print(f"✓ 成功删除: {len(result['success'])} 个")
    if result['success']:
        print(f"  成功删除的ID: {result['success']}")
    
    print(f"✗ 删除失败: {len(result['failed'])} 个")
    if result['failed']:
        print(f"  失败的ID: {result['failed']}")
    
    print("=" * 60)
    print("脚本执行完成")


if __name__ == "__main__":
    main()
