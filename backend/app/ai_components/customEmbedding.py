import json
import requests
import asyncio
import aiohttp
from typing import List, Optional
from langchain_core.embeddings import Embeddings

import sys
import os
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir)) 
sys.path.insert(0, project_root)
from app.core.config import settings, get_logger

logger = get_logger(__name__)

class SiliconFlowEmbedding(Embeddings):
    """SiliconFlow嵌入模型"""
    def __init__(
        self, 
        model_name,
        encoding_format: str = "float" #  "float" 或 "base64" 
    ):
        self.model_name = model_name or settings.EMBEDDING_MODEL_NAME
        self.api_key = settings.SILICONFLOW_API_KEY
        self.encoding_format = encoding_format
        self.base_url = "https://api.siliconflow.cn/v1/embeddings"
        
        if not self.api_key:
            logger.error("未设置SiliconFlow API密钥。")
            raise ValueError("SiliconFlow API key is not set.")
    
    def _get_headers(self) -> dict:
        """获取请求头"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    def _make_request(self, texts: List[str]) -> List[List[float]]:
        """
        发送请求到SiliconFlow API
        
        Args:
            texts: 要嵌入的文本列表
            
        Returns:
            嵌入向量列表
        """
        payload = {
            "model": self.model_name,
            "input": texts,
            "encoding_format": self.encoding_format
        }
        
        try:
            response = requests.post(
                url=self.base_url,
                headers=self._get_headers(),
                json=payload
            )
            response.raise_for_status()
            
            response_data = response.json()
            
            # 提取嵌入向量
            embeddings = []
            data = response_data.get("data", [])
            
            # 按索引排序
            data.sort(key=lambda x: x.get("index", 0))
            
            for item in data:
                embedding = item.get("embedding", [])
                embeddings.append(embedding)
            
            # 记录使用情况
            usage = response_data.get("usage", {})
            if usage:
                logger.info(f"嵌入完成，使用token: {usage.get('total_tokens', 0)}")
            
            return embeddings
            
        except requests.exceptions.RequestException as e:
            logger.error(f"SiliconFlow嵌入API请求错误: {str(e)}")
            raise Exception(f"SiliconFlow嵌入API请求失败: {str(e)}")
        except Exception as e:
            logger.error(f"SiliconFlow嵌入处理错误: {str(e)}")
            raise Exception(f"SiliconFlow嵌入处理失败: {str(e)}")
    async def _make_async_request(self, texts: List[str]) -> List[List[float]]:
        """
        异步发送请求到SiliconFlow API
        
        Args:
            texts: 要嵌入的文本列表
            
        Returns:
            嵌入向量列表
        """
        payload = {
            "model": self.model_name,
            "input": texts,
            "encoding_format": self.encoding_format
        }
        
        timeout = aiohttp.ClientTimeout(total=300)  # 5分钟超时
        
        try:
            async with aiohttp.ClientSession(timeout=timeout) as session:
                async with session.post(
                    url=self.base_url,
                    headers=self._get_headers(),
                    json=payload
                ) as response:
                    
                    if response.status != 200:
                        error_text = await response.text()
                        logger.error(f"SiliconFlow API返回错误状态 {response.status}: {error_text}")
                        raise Exception(f"API请求失败，状态码: {response.status}")
                    
                    response_data = await response.json()
                    
                    # 提取嵌入向量
                    embeddings = []
                    data = response_data.get("data", [])
                    
                    if not data:
                        logger.error("API响应中没有嵌入数据")
                        raise Exception("API响应中没有嵌入数据")
                    
                    # 按索引排序
                    data.sort(key=lambda x: x.get("index", 0))
                    
                    for item in data:
                        embedding = item.get("embedding", [])
                        if not embedding:
                            logger.error(f"嵌入数据为空: {item}")
                            raise Exception("嵌入数据为空")
                        embeddings.append(embedding)
                    
                    # 记录使用情况
                    usage = response_data.get("usage", {})
                    if usage:
                        logger.info(f"异步嵌入完成，使用token: {usage.get('total_tokens', 0)}")
                    
                    return embeddings
                    
        except aiohttp.ClientError as e:
            logger.error(f"SiliconFlow异步嵌入API网络错误: {str(e)}")
            raise Exception(f"SiliconFlow异步嵌入API网络错误: {str(e)}")
        except asyncio.TimeoutError as e:
            logger.error(f"SiliconFlow异步嵌入API超时: {str(e)}")
            raise Exception(f"SiliconFlow异步嵌入API超时: {str(e)}")
        except Exception as e:
            logger.error(f"SiliconFlow异步嵌入处理错误: {str(e)}")
            raise Exception(f"SiliconFlow异步嵌入处理失败: {str(e)}")
    
    def embed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        嵌入多个片段
        """
        if not texts:
            return []
        
        logger.info(f"开始嵌入 {len(texts)} 个片段")
        
        # SiliconFlow API支持批量处理，但为了稳定性可能需要分批
        batch_size = 100  # 根据API限制调整
        all_embeddings = []
        
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            logger.debug(f"处理批次 {i//batch_size + 1}: {len(batch_texts)} 个片段")
            
            batch_embeddings = self._make_request(batch_texts)
            all_embeddings.extend(batch_embeddings)
        
        logger.info(f"片段嵌入完成，共 {len(all_embeddings)} 个向量")
        return all_embeddings
    
    def embed_query(self, text: str) -> List[float]:
        """
        嵌入单个查询文本
        """
        logger.debug(f"开始嵌入查询文本: {text[:50]}...")
        
        embeddings = self._make_request([text])
        
        if not embeddings:
            raise Exception("查询文本嵌入失败")
        
        logger.debug("查询文本嵌入完成")
        return embeddings[0]
    
    async def aembed_documents(self, texts: List[str]) -> List[List[float]]:
        """
        异步嵌入多个片段
        """
        if not texts:
            return []
        
        logger.info(f"开始异步嵌入 {len(texts)} 个片段")
        
        # 分批处理以避免超时和提高性能
        batch_size = 50  # 异步情况下可以适当减小批次大小
        all_embeddings = []
        
        # 创建批次任务
        tasks = []
        for i in range(0, len(texts), batch_size):
            batch_texts = texts[i:i + batch_size]
            logger.debug(f"创建异步批次 {i//batch_size + 1}: {len(batch_texts)} 个片段")
            task = self._make_async_request(batch_texts)
            tasks.append(task)
        
        # 并发执行所有批次
        try:
            batch_results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # 处理结果
            for i, result in enumerate(batch_results):
                if isinstance(result, Exception):
                    logger.error(f"批次 {i+1} 异步嵌入失败: {result}")
                    raise result
                else:
                    all_embeddings.extend(result)
            
            logger.info(f"异步文档嵌入完成，共 {len(all_embeddings)} 个片段")
            return all_embeddings
            
        except Exception as e:
            logger.error(f"异步批量嵌入错误: {str(e)}")
            raise Exception(f"异步批量嵌入失败: {str(e)}")
    
    async def aembed_query(self, text: str) -> List[float]:
        """
        异步嵌入单个查询文本
        """
        logger.debug(f"开始异步嵌入查询文本: {text[:50]}...")
        
        try:
            embeddings = await self._make_async_request([text])
            
            if not embeddings:
                raise Exception("异步查询文本嵌入失败")
            
            logger.debug("异步查询文本嵌入完成")
            return embeddings[0]
            
        except Exception as e:
            logger.error(f"异步查询嵌入错误: {str(e)}")
            raise Exception(f"异步查询嵌入失败: {str(e)}")


def get_embedding_instance(
    model_name: str = "Pro/BAAI/bge-m3",
    encoding_format: str = "float"
) -> SiliconFlowEmbedding:
    """
    获取SiliconFlow嵌入模型实例
    """
    return SiliconFlowEmbedding(
        model_name=model_name,
        encoding_format=encoding_format
    )


if __name__ == "__main__":
    def test_siliconflow_embedding():
        """
        测试SiliconFlow嵌入模型功能
        """
        print("初始化SiliconFlow嵌入模型...")
        
        try:
            embedding_model = get_embedding_instance()
            print(f"使用模型: {embedding_model.model_name}")
            
            if not embedding_model.api_key:
                print("错误: SiliconFlow API密钥未配置")
                return
                
        except Exception as e:
            print(f"嵌入模型初始化错误: {e}")
            return
        
        # 测试单个查询嵌入
        print("\n--- 测试单个查询嵌入 ---")
        test_query = "什么是人工智能？"
        print(f"查询文本: {test_query}")
        
        try:
            query_embedding = embedding_model.embed_query(test_query)
            print(f"嵌入维度: {len(query_embedding)}")
            print(f"前5个值: {query_embedding[:5]}")
            print("单个查询嵌入测试完成")
        except Exception as e:
            print(f"单个查询嵌入测试错误: {e}")
        
        # 测试批量文档嵌入
        print("\n--- 测试批量文档嵌入 ---")
        test_documents = [
            "人工智能是计算机科学的一个分支。",
            "机器学习是人工智能的核心技术之一。",
            "深度学习基于神经网络模型。",
            "自然语言处理用于理解和生成人类语言。"
        ]
        
        print(f"文档数量: {len(test_documents)}")
        for i, doc in enumerate(test_documents):
            print(f"  {i+1}. {doc}")
        
        try:
            doc_embeddings = embedding_model.embed_documents(test_documents)
            print(f"\n生成嵌入数量: {len(doc_embeddings)}")
            
            if doc_embeddings:
                print(f"每个嵌入维度: {len(doc_embeddings[0])}")
                print(f"第一个文档嵌入前5个值: {doc_embeddings[0][:5]}")
            
            print("批量文档嵌入测试完成")
        except Exception as e:
            print(f"批量文档嵌入测试错误: {e}")
        
        print("\n--- 嵌入模型测试完成 ---")
    
    async def test_async_embedding():
        """
        测试异步嵌入功能
        """
        print("\n=== 异步嵌入测试 ===")
        
        try:
            embedding_model = get_embedding_instance()
            print(f"使用模型: {embedding_model.model_name}")
            
            if not embedding_model.api_key:
                print("错误: SiliconFlow API密钥未配置")
                return
                
        except Exception as e:
            print(f"嵌入模型初始化错误: {e}")
            return
        
        # 测试异步单个查询嵌入
        print("\n--- 测试异步单个查询嵌入 ---")
        test_query = "什么是深度学习？"
        print(f"查询文本: {test_query}")
        
        try:
            import time
            start_time = time.time()
            query_embedding = await embedding_model.aembed_query(test_query)
            end_time = time.time()
            
            print(f"嵌入维度: {len(query_embedding)}")
            print(f"前5个值: {query_embedding[:5]}")
            print(f"耗时: {end_time - start_time:.2f}秒")
            print("异步单个查询嵌入测试完成")
        except Exception as e:
            print(f"异步单个查询嵌入测试错误: {e}")
        
        # 测试异步批量文档嵌入
        print("\n--- 测试异步批量文档嵌入 ---")
        test_documents = [
            "人工智能正在改变世界。",
            "机器学习算法不断进步。",
            "深度学习模型变得更加强大。",
            "自然语言处理技术日益成熟。",
            "计算机视觉应用广泛。",
            "强化学习在游戏中表现出色。"
        ]
        
        print(f"文档数量: {len(test_documents)}")
        for i, doc in enumerate(test_documents):
            print(f"  {i+1}. {doc}")
        
        try:
            start_time = time.time()
            doc_embeddings = await embedding_model.aembed_documents(test_documents)
            end_time = time.time()
            
            print(f"\n生成嵌入数量: {len(doc_embeddings)}")
            
            if doc_embeddings:
                print(f"每个嵌入维度: {len(doc_embeddings[0])}")
                print(f"第一个文档嵌入前5个值: {doc_embeddings[0][:5]}")
            
            print(f"异步批量嵌入耗时: {end_time - start_time:.2f}秒")
            print("异步批量文档嵌入测试完成")
        except Exception as e:
            print(f"异步批量文档嵌入测试错误: {e}")
        
        print("\n--- 异步嵌入模型测试完成 ---")
    
    # 运行同步测试
    test_siliconflow_embedding()
    
    # 运行异步测试
    print("\n" + "="*50)
    asyncio.run(test_async_embedding())