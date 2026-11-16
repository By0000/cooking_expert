"""
大模型管理模块
封装与大模型的交互逻辑
"""

import json
import time
import logging
from typing import Dict, List, Optional, Any, Union  
from dataclasses import dataclass
from enum import Enum
from openai import OpenAI
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from config import Config
from prompt_manager import PromptManager, PromptTemplate

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class LLMProvider(Enum):
    """LLM提供商枚举"""
    OPENAI = "openai"
    AZURE_OPENAI = "azure_openai"
    ANTHROPIC = "anthropic"
    LOCAL = "local"

@dataclass
class LLMRequest:
    """LLM请求数据类"""
    prompt: str
    system_prompt: Optional[str] = None
    temperature: float = 0.1
    max_tokens: int = 2000
    model: Optional[str] = None
    top_p: float = 1.0
    frequency_penalty: float = 0.0
    presence_penalty: float = 0.0
    stop: Optional[List[str]] = None

@dataclass
class LLMResponse:
    """LLM响应数据类"""
    content: str
    model: str
    usage: Dict[str, int]
    response_time: float
    success: bool
    error: Optional[str] = None
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

class LLMManager:
    """大模型管理器"""

    def __init__(self, config: Config = None, prompt_manager: PromptManager = None):
        """
        初始化大模型管理器

        Args:
            config: 配置对象
            prompt_manager: 提示词管理器
        """
        self.config = config or Config()
        self.prompt_manager = prompt_manager or PromptManager()
        self.provider = LLMProvider.OPENAI
        self.default_model = self.config.OPENAI_MODEL
        self.default_temperature = self.config.OPENAI_TEMPERATURE
        self.default_max_tokens = self.config.OPENAI_MAX_TOKENS

        # 初始化OpenAI客户端
        if self.config.OPENAI_API_KEY:
            # 使用新的OpenAI客户端
            client_config = {
                "api_key": self.config.OPENAI_API_KEY,
                "timeout": self.config.REQUEST_TIMEOUT  # 使用配置中的超时时间
            }

            # 设置自定义API端点（如果配置了base_url）
            if self.config.OPENAI_BASE_URL:
                client_config["base_url"] = self.config.OPENAI_BASE_URL
                self.client = OpenAI(**client_config)
                logger.info(f"[成功] OpenAI 客户端已配置，使用自定义端点: {self.config.OPENAI_BASE_URL}")
                logger.info(f"[时间] 超时设置: {self.config.REQUEST_TIMEOUT}秒")
            else:
                self.client = OpenAI(**client_config)
                logger.info("[成功] OpenAI 客户端已配置，使用默认端点")
                logger.info(f"[时间] 超时设置: {self.config.REQUEST_TIMEOUT}秒")

            # 设置Organization（如果配置了）
            if self.config.OPENAI_ORGANIZATION:
                logger.info(f"[成功] OpenAI Organization 已配置: {self.config.OPENAI_ORGANIZATION}")
        else:
            self.client = None
            logger.warning("[警告] 未配置 OpenAI API Key")

        # 统计信息
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "total_tokens": 0,
            "total_response_time": 0.0
        }

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=4, max=10),
        retry=retry_if_exception_type((Exception,))
    )
    def _call_openai_api(self, request: LLMRequest) -> LLMResponse:
        """调用OpenAI API"""
        start_time = time.time()

        try:
            if not self.client:
                raise Exception("OpenAI 客户端未初始化")

            # 构建消息
            messages = []
            if request.system_prompt:
                messages.append({"role": "system", "content": request.system_prompt})
            messages.append({"role": "user", "content": request.prompt})

            # 调用API - 使用新的客户端语法
            response = self.client.chat.completions.create(
                model=request.model or self.default_model,
                messages=messages,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                top_p=request.top_p,
                frequency_penalty=request.frequency_penalty,
                presence_penalty=request.presence_penalty,
                stop=request.stop
            )

            # 解析响应
            content = response.choices[0].message.content
            usage = response.usage
            response_time = time.time() - start_time

            return LLMResponse(
                content=content,
                model=response.model,
                usage={
                    "prompt_tokens": usage.prompt_tokens if usage else 0,
                    "completion_tokens": usage.completion_tokens if usage else 0,
                    "total_tokens": usage.total_tokens if usage else 0
                },
                response_time=response_time,
                success=True,
                prompt_tokens=usage.prompt_tokens if usage else 0,
                completion_tokens=usage.completion_tokens if usage else 0,
                total_tokens=usage.total_tokens if usage else 0
            )

        except Exception as e:
            error_msg = str(e)
            if "rate" in error_msg.lower() or "limit" in error_msg.lower():
                logger.error(f"[错误] API 速率限制: {e}")
                error_type = "速率限制"
            elif "timeout" in error_msg.lower():
                logger.error(f"[错误] API 请求超时: {e}")
                error_type = "请求超时"
            elif "connection" in error_msg.lower():
                logger.error(f"[错误] API 连接错误: {e}")
                error_type = "连接错误"
            else:
                logger.error(f"[错误] API 调用失败: {e}")
                error_type = "API错误"

            return LLMResponse(
                content="",
                model=request.model or self.default_model,
                usage={},
                response_time=time.time() - start_time,
                success=False,
                error=f"{error_type}: {error_msg}"
            )

    def generate_response(self, request: LLMRequest) -> LLMResponse:
        """
        生成LLM响应

        Args:
            request: LLM请求对象

        Returns:
            LLM响应对象
        """
        self.stats["total_requests"] += 1

        logger.info(f"[AI] 调用LLM模型: {request.model or self.default_model}")
        logger.debug(f"[文本] 提示词长度: {len(request.prompt)} 字符")

        # 根据提供商调用不同的API
        if self.provider == LLMProvider.OPENAI:
            response = self._call_openai_api(request)
        else:
            response = LLMResponse(
                content="",
                model=request.model or self.default_model,
                usage={},
                response_time=0.0,
                success=False,
                error=f"不支持的提供商: {self.provider}"
            )

        # 更新统计信息
        if response.success:
            self.stats["successful_requests"] += 1
            self.stats["total_tokens"] += response.total_tokens
            logger.info(f"[成功] LLM响应成功，耗时: {response.response_time:.2f}s，使用tokens: {response.total_tokens}")
        else:
            self.stats["failed_requests"] += 1
            logger.error(f"[错误] LLM响应失败: {response.error}")

        self.stats["total_response_time"] += response.response_time

        return response

    def generate_with_template(self, template_name: str, **kwargs) -> LLMResponse:
        """
        使用模板生成响应

        Args:
            template_name: 模板名称
            **kwargs: 模板参数

        Returns:
            LLM响应对象
        """
        # 获取模板
        template = self.prompt_manager.get_template(template_name)
        if not template:
            return LLMResponse(
                content="",
                model=self.default_model,
                usage={},
                response_time=0.0,
                success=False,
                error=f"未找到模板: {template_name}"
            )

        # 格式化提示词
        formatted_prompt = self.prompt_manager.format_prompt(template_name, **kwargs)
        if not formatted_prompt:
            return LLMResponse(
                content="",
                model=self.default_model,
                usage={},
                response_time=0.0,
                success=False,
                error=f"格式化模板失败: {template_name}"
            )

        # 构建请求
        request = LLMRequest(
            prompt=formatted_prompt,
            system_prompt=template.system_prompt,
            temperature=self.default_temperature,
            max_tokens=self.default_max_tokens,
            model=self.default_model
        )

        return self.generate_response(request)

    def extract_json_from_response(self, response: LLMResponse) -> Optional[Dict]:
        """
        从响应中提取JSON数据

        Args:
            response: LLM响应对象

        Returns:
            解析后的JSON数据
        """
        if not response.success:
            logger.error(f"[错误] 响应失败，无法提取JSON: {response.error}")
            return None

        try:
            import re
            # 尝试提取JSON块
            json_match = re.search(r'```json\s*([\s\S]*?)\s*```', response.content)
            if json_match:
                json_str = json_match.group(1)
            else:
                # 尝试提取大括号内容
                json_match = re.search(r'\{[\s\S]*\}', response.content)
                if json_match:
                    json_str = json_match.group(0)  # 使用group(0)而不是group(1)
                else:
                    # 如果没有找到JSON格式，尝试直接解析整个响应
                    json_str = response.content

            return json.loads(json_str)

        except json.JSONDecodeError as e:
            logger.error(f"[错误] JSON解析失败: {e}")
            logger.debug(f"[文档] 响应内容: {response.content}")
            return None
        except Exception as e:
            logger.error(f"[错误] 提取JSON失败: {e}")
            return None

    def batch_generate(self, requests: List[LLMRequest]) -> List[LLMResponse]:
        """
        批量生成响应

        Args:
            requests: LLM请求列表

        Returns:
            LLM响应列表
        """
        responses = []
        for i, request in enumerate(requests):
            logger.info(f"[处理中] 处理批量请求 {i+1}/{len(requests)}")
            response = self.generate_response(request)
            responses.append(response)

            # 添加延迟以避免速率限制
            if i < len(requests) - 1:
                time.sleep(1)

        return responses

    def validate_response(self, response: LLMResponse, validator: callable = None) -> bool:
        """
        验证响应质量

        Args:
            response: LLM响应对象
            validator: 自定义验证函数

        Returns:
            验证结果
        """
        if not response.success:
            return False

        # 基本验证
        if not response.content.strip():
            logger.warning("[警告] 响应内容为空")
            return False

        # 自定义验证
        if validator:
            try:
                return validator(response.content)
            except Exception as e:
                logger.error(f"[错误] 自定义验证失败: {e}")
                return False

        return True

    def get_stats(self) -> Dict[str, Any]:
        """获取统计信息"""
        stats = self.stats.copy()
        if stats["total_requests"] > 0:
            stats["success_rate"] = stats["successful_requests"] / stats["total_requests"]
            stats["avg_response_time"] = stats["total_response_time"] / stats["total_requests"]
            stats["avg_tokens_per_request"] = stats["total_tokens"] / stats["total_requests"]
        else:
            stats["success_rate"] = 0.0
            stats["avg_response_time"] = 0.0
            stats["avg_tokens_per_request"] = 0.0

        return stats

    def reset_stats(self):
        """重置统计信息"""
        self.stats = {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "total_tokens": 0,
            "total_response_time": 0.0
        }
        logger.info("[统计] 统计信息已重置")

    def set_provider(self, provider: LLMProvider):
        """设置LLM提供商"""
        self.provider = provider
        logger.info(f"[处理中] LLM提供商已设置为: {provider}")

    def set_model(self, model: str):
        """设置默认模型"""
        self.default_model = model
        logger.info(f"[AI] 默认模型已设置为: {model}")

    def test_connection(self) -> bool:
        """测试连接"""
        try:
            logger.info(f"[搜索] 测试LLM连接...")
            logger.info(f"📡 API端点: {self.config.OPENAI_BASE_URL or 'https://api.openai.com'}")
            logger.info(f"[AI] 模型: {self.default_model}")

            request = LLMRequest(
                prompt="请回答：1+1等于几？",
                max_tokens=10,
                temperature=0.1
            )
            response = self.generate_response(request)

            if response.success:
                logger.info("[成功] LLM连接测试成功")
            else:
                logger.error(f"[错误] LLM连接测试失败: {response.error}")

            return response.success
        except Exception as e:
            logger.error(f"[错误] 连接测试失败: {e}")
            return False

    def estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        """
        估算API调用成本

        Args:
            prompt_tokens: 提示词tokens数量
            completion_tokens: 完成tokens数量

        Returns:
            估算成本（美元）
        """
        # OpenAI GPT-3.5-turbo 定价（2024年价格）
        pricing = {
            "gpt-3.5-turbo": {
                "input": 0.001,  # 每1K tokens
                "output": 0.002  # 每1K tokens
            },
            "gpt-4": {
                "input": 0.03,
                "output": 0.06
            }
        }

        model_pricing = pricing.get(self.default_model, pricing["gpt-3.5-turbo"])
        input_cost = (prompt_tokens / 1000) * model_pricing["input"]
        output_cost = (completion_tokens / 1000) * model_pricing["output"]

        return input_cost + output_cost

    def get_total_cost(self) -> float:
        """获取总成本估算"""
        # 这里简化处理，实际应该根据每次调用记录
        avg_tokens_per_request = self.stats.get("avg_tokens_per_request", 0)
        total_requests = self.stats.get("total_requests", 0)
        total_tokens = self.stats.get("total_tokens", 0)

        if total_tokens > 0:
            # 假设70%是输入tokens，30%是输出tokens
            input_tokens = int(total_tokens * 0.7)
            output_tokens = int(total_tokens * 0.3)
            return self.estimate_cost(input_tokens, output_tokens)

        return 0.0

    def extract_entities(self, recipe_text: str, entity_types: Dict[str, str], relationship_types: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """
        从食谱文本中抽取实体

        Args:
            recipe_text: 食谱文本
            entity_types: 实体类型定义
            relationship_types: 关系类型定义

        Returns:
            包含实体的字典，失败返回None
        """
        try:
            # 使用prompt_manager中的模板抽取实体
            response = self.generate_with_template(
                "recipe_extraction",
                entity_types="\n".join([f"- {k}: {v}" for k, v in entity_types.items()]),
                relationship_types="\n".join([f"- {k}: {v}" for k, v in relationship_types.items()]),
                recipe_text=recipe_text
            )

            if not response.success:
                logger.error(f"[错误] 实体抽取失败: {response.error}")
                return None

            # 尝试从响应中提取JSON
            result = self.extract_json_from_response(response)

            if result and 'entities' in result:
                logger.info(f"[成功] 抽取到 {len(result['entities'])} 个实体")
                return result
            else:
                logger.error("[错误] 响应中未找到有效的实体数据")
                return None

        except Exception as e:
            logger.error(f"[错误] 实体抽取过程中出错: {e}")
            return None

    def extract_and_validate_relationships(self, recipe_text: str, entities: List[Dict], relationship_types: Dict[str, str]) -> Optional[Dict[str, Any]]:
        """
        从食谱文本中抽取并验证关系

        Args:
            recipe_text: 食谱文本
            entities: 已抽取的实体列表
            relationship_types: 关系类型定义

        Returns:
            包含关系的字典，失败返回None
        """
        try:
            # 使用prompt_manager中的专门关系抽取模板
            relationship_descriptions = "\n".join([f"- {k}: {v}" for k, v in relationship_types.items()])
            entities_text = "\n".join([f"- ID {e['id']}: {e['text']} (类型: {e['type']})" for e in entities])

            response = self.generate_with_template(
                "relationship_extraction",
                relationship_types=relationship_descriptions,
                entities_text=entities_text,
                recipe_text=recipe_text
            )

            if not response.success:
                logger.error(f"[错误] 关系抽取失败: {response.error}")
                return None

            # 尝试从响应中提取JSON
            result = self.extract_json_from_response(response)

            if result and 'relationships' in result:
                logger.info(f"[成功] 抽取到 {len(result['relationships'])} 个关系")
                return result
            else:
                logger.error("[错误] 响应中未找到有效的关系数据")
                return None

        except Exception as e:
            logger.error(f"[错误] 关系抽取过程中出错: {e}")
            return None