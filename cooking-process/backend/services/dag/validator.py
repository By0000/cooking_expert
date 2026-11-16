#!/usr/bin/env python3
"""
DAG图片验证模块
使用Qwen3-VL-Plus模型对生成的DAG图进行逻辑审查和分析
"""

import os
import json
import base64
from openai import OpenAI
from typing import Dict, Any, Optional, List
import logging
from config import Config
from prompt_manager import PromptManager

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class DAGValidator:
    """DAG图片验证器"""

    def __init__(self, api_key: str = None):
        """
        初始化DAG验证器

        Args:
            api_key: DashScope API密钥，如果不提供则从环境变量获取
        """
        self.api_key = api_key or os.getenv("DASHSCOPE_API_KEY")
        if not self.api_key:
            raise ValueError("DASHSCOPE_API_KEY 环境变量未设置")

        # 初始化OpenAI客户端
        self.client = OpenAI(
            api_key=self.api_key,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
        )

        # 初始化提示词管理器
        self.prompt_manager = PromptManager()

    def encode_image_to_base64(self, image_path: str) -> str:
        """
        将图片文件编码为base64字符串

        Args:
            image_path: 图片文件路径

        Returns:
            str: base64编码的图片字符串
        """
        try:
            with open(image_path, "rb") as image_file:
                return base64.b64encode(image_file.read()).decode('utf-8')
        except Exception as e:
            logger.error(f"图片编码失败: {e}")
            raise

    def validate_dag_from_image(self,
                                image_path: str,
                                recipe_json: Optional[Dict[str, Any]] = None,
                                enable_thinking: bool = True,
                                thinking_budget: int = 81920) -> str:
        """
        通过DAG图片进行验证分析

        Args:
            image_path: DAG图片文件路径
            recipe_json: 可选的原始菜谱JSON数据
            enable_thinking: 是否启用思考过程
            thinking_budget: 思考过程的Token预算

        Returns:
            str: 验证分析结果
        """
        try:
            # 构建用户输入内容
            content_parts = [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": f"data:image/png;base64,{self.encode_image_to_base64(image_path)}"
                    }
                },
                {
                    "type": "text",
                    "text": "请分析这个烹饪流程DAG图，按照检查清单进行逻辑审查，识别可能存在的问题并提供修复建议。"
                }
            ]

            # 如果提供了菜谱JSON，添加到输入中
            if recipe_json:
                content_parts.append({
                    "type": "text",
                    "text": f"\n\n原始菜谱数据：\n```json\n{json.dumps(recipe_json, ensure_ascii=False, indent=2)}\n```\n\n请结合原始菜谱数据进行分析。"
                })

            # 获取DAG验证提示词
            dag_validation_template = self.prompt_manager.get_template("dag_validation")
            system_prompt = dag_validation_template.system_prompt if dag_validation_template else "请分析这个烹饪流程DAG图，进行逻辑审查。"

            # 构建消息
            messages = [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": content_parts
                }
            ]

            logger.info(f"开始分析DAG图片: {image_path}")

            # 创建聊天完成请求
            completion = self.client.chat.completions.create(
                model="qwen3-vl-plus",
                messages=messages,
                stream=True,
                extra_body={
                    'enable_thinking': enable_thinking,
                    'thinking_budget': thinking_budget
                }
            )

            # 处理流式响应
            reasoning_content = ""
            answer_content = ""
            is_answering = False

            for chunk in completion:
                if not chunk.choices:
                    # 最后一个chunk返回Token使用量
                    if hasattr(chunk, 'usage'):
                        logger.info(f"Token使用量: {chunk.usage}")
                    continue

                delta = chunk.choices[0].delta

                # 处理思考过程
                if hasattr(delta, 'reasoning_content') and delta.reasoning_content:
                    reasoning_content += delta.reasoning_content
                    if enable_thinking:
                        print(delta.reasoning_content, end='', flush=True)
                else:
                    # 开始回复
                    if delta.content and not is_answering:
                        is_answering = True
                        if enable_thinking and reasoning_content:
                            print("\n" + "=" * 20 + "分析结果" + "=" * 20 + "\n")

                    # 处理回复内容
                    if delta.content:
                        answer_content += delta.content
                        print(delta.content, end='', flush=True)

            if not enable_thinking:
                print("\n" + "=" * 20 + "分析结果" + "=" * 20 + "\n")
                print(answer_content)

            logger.info("DAG图片分析完成")
            return answer_content

        except Exception as e:
            logger.error(f"DAG图片验证失败: {e}")
            raise

    def validate_dag_from_image_url(self,
                                   image_url: str,
                                   recipe_json: Optional[Dict[str, Any]] = None,
                                   enable_thinking: bool = True,
                                   thinking_budget: int = 81920) -> str:
        """
        通过DAG图片URL进行验证分析

        Args:
            image_url: DAG图片URL
            recipe_json: 可选的原始菜谱JSON数据
            enable_thinking: 是否启用思考过程
            thinking_budget: 思考过程的Token预算

        Returns:
            str: 验证分析结果
        """
        try:
            # 构建用户输入内容
            content_parts = [
                {
                    "type": "image_url",
                    "image_url": {
                        "url": image_url
                    }
                },
                {
                    "type": "text",
                    "text": "请分析这个烹饪流程DAG图，按照检查清单进行逻辑审查，识别可能存在的问题并提供修复建议。"
                }
            ]

            # 如果提供了菜谱JSON，添加到输入中
            if recipe_json:
                content_parts.append({
                    "type": "text",
                    "text": f"\n\n原始菜谱数据：\n```json\n{json.dumps(recipe_json, ensure_ascii=False, indent=2)}\n```\n\n请结合原始菜谱数据进行分析。"
                })

            # 获取DAG验证提示词
            dag_validation_template = self.prompt_manager.get_template("dag_validation")
            system_prompt = dag_validation_template.system_prompt if dag_validation_template else "请分析这个烹饪流程DAG图，进行逻辑审查。"

            # 构建消息
            messages = [
                {
                    "role": "system",
                    "content": system_prompt
                },
                {
                    "role": "user",
                    "content": content_parts
                }
            ]

            logger.info(f"开始分析DAG图片URL: {image_url}")

            # 创建聊天完成请求
            completion = self.client.chat.completions.create(
                model="qwen3-vl-plus",
                messages=messages,
                stream=True,
                extra_body={
                    'enable_thinking': enable_thinking,
                    'thinking_budget': thinking_budget
                }
            )

            # 处理流式响应
            reasoning_content = ""
            answer_content = ""
            is_answering = False

            for chunk in completion:
                if not chunk.choices:
                    # 最后一个chunk返回Token使用量
                    if hasattr(chunk, 'usage'):
                        logger.info(f"Token使用量: {chunk.usage}")
                    continue

                delta = chunk.choices[0].delta

                # 处理思考过程
                if hasattr(delta, 'reasoning_content') and delta.reasoning_content:
                    reasoning_content += delta.reasoning_content
                    if enable_thinking:
                        print(delta.reasoning_content, end='', flush=True)
                else:
                    # 开始回复
                    if delta.content and not is_answering:
                        is_answering = True
                        if enable_thinking and reasoning_content:
                            print("\n" + "=" * 20 + "分析结果" + "=" * 20 + "\n")

                    # 处理回复内容
                    if delta.content:
                        answer_content += delta.content
                        print(delta.content, end='', flush=True)

            if not enable_thinking:
                print("\n" + "=" * 20 + "分析结果" + "=" * 20 + "\n")
                print(answer_content)

            logger.info("DAG图片URL分析完成")
            return answer_content

        except Exception as e:
            logger.error(f"DAG图片URL验证失败: {e}")
            raise

    def batch_validate_dags(self,
                           image_dir: str,
                           json_dir: str = None,
                           enable_thinking: bool = True) -> Dict[str, str]:
        """
        批量验证DAG图片

        Args:
            image_dir: DAG图片目录
            json_dir: 对应的JSON文件目录，如果为None则使用image_dir
            enable_thinking: 是否启用思考过程

        Returns:
            Dict[str, str]: 文件名到分析结果的映射
        """
        results = {}

        if json_dir is None:
            json_dir = image_dir

        try:
            # 获取所有PNG图片文件
            image_files = [f for f in os.listdir(image_dir) if f.endswith('.png')]

            logger.info(f"发现 {len(image_files)} 个DAG图片文件")

            for image_file in image_files:
                image_path = os.path.join(image_dir, image_file)

                # 查找对应的JSON文件
                json_file = image_file.replace('.png', '_extraction.json')
                json_path = os.path.join(json_dir, json_file)

                recipe_json = None
                if os.path.exists(json_path):
                    try:
                        with open(json_path, 'r', encoding='utf-8') as f:
                            recipe_json = json.load(f)
                    except Exception as e:
                        logger.warning(f"无法读取JSON文件 {json_path}: {e}")

                print(f"\n{'='*50}")
                print(f"正在分析: {image_file}")
                print(f"{'='*50}")

                try:
                    analysis_result = self.validate_dag_from_image(
                        image_path, recipe_json, enable_thinking
                    )
                    results[image_file] = analysis_result

                except Exception as e:
                    logger.error(f"分析 {image_file} 失败: {e}")
                    results[image_file] = f"分析失败: {str(e)}"

                print(f"\n{'='*50}")
                print(f"完成: {image_file}")
                print(f"{'='*50}\n")

            logger.info(f"批量验证完成，共处理 {len(results)} 个文件")
            return results

        except Exception as e:
            logger.error(f"批量验证失败: {e}")
            raise


def main():
    """主函数，用于测试"""
    import argparse

    parser = argparse.ArgumentParser(description='DAG图片验证工具')
    parser.add_argument('--image', type=str, help='DAG图片文件路径')
    parser.add_argument('--image-dir', type=str, help='DAG图片目录路径')
    parser.add_argument('--json', type=str, help='对应的菜谱JSON文件路径')
    parser.add_argument('--json-dir', type=str, help='对应的菜谱JSON目录路径')
    parser.add_argument('--no-thinking', action='store_true', help='禁用思考过程')
    parser.add_argument('--thinking-budget', type=int, default=81920, help='思考过程Token预算')

    args = parser.parse_args()

    try:
        validator = DAGValidator()

        if args.image:
            # 单个图片验证
            recipe_json = None
            if args.json:
                with open(args.json, 'r', encoding='utf-8') as f:
                    recipe_json = json.load(f)

            result = validator.validate_dag_from_image(
                args.image,
                recipe_json,
                enable_thinking=not args.no_thinking,
                thinking_budget=args.thinking_budget
            )

        elif args.image_dir:
            # 批量图片验证
            results = validator.batch_validate_dags(
                args.image_dir,
                args.json_dir,
                enable_thinking=not args.no_thinking
            )

            # 输出汇总结果
            print(f"\n{'='*50}")
            print("批量验证结果汇总")
            print(f"{'='*50}")
            for filename, result in results.items():
                print(f"\n文件: {filename}")
                print(f"结果: {result[:100]}..." if len(result) > 100 else f"结果: {result}")

        else:
            print("请指定 --image 或 --image-dir 参数")
            parser.print_help()

    except Exception as e:
        logger.error(f"验证失败: {e}")
        return 1

    return 0


if __name__ == "__main__":
    exit(main())