#!/usr/bin/env python3
"""
烹饪流程DAG验证和修正主程序
运行完整的抽取->DAG生成->验证->修正->重新生成流程
"""

import os
import sys
import json
import argparse
import logging
from pathlib import Path
from dotenv import load_dotenv

# 添加backend目录到Python路径
sys.path.append(os.path.dirname(__file__))

from workflow_manager import WorkflowManager
from config import Config

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler('recipe_validation_workflow.log', encoding='utf-8')
    ]
)
logger = logging.getLogger(__name__)

# 加载环境变量
load_dotenv()


def load_recipe_from_json(file_path: str) -> dict:
    """
    从JSON文件加载食谱数据

    Args:
        file_path: JSON文件路径

    Returns:
        dict: 食谱数据
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            recipe_data = json.load(f)

        # 处理数组格式（如 [{"id": 1, ...}]）和对象格式（如 {"id": 1, ...}）
        if isinstance(recipe_data, list):
            if len(recipe_data) == 0:
                raise ValueError("JSON文件为空数组")
            recipe_data = recipe_data[0]  # 取第一个菜谱对象
            logger.info(f"检测到数组格式，使用第一个菜谱对象")
        elif not isinstance(recipe_data, dict):
            raise ValueError("JSON文件格式不正确，应为对象或对象数组")

        logger.info(f"成功加载食谱文件: {file_path}")
        return recipe_data
    except Exception as e:
        logger.error(f"加载食谱文件失败: {e}")
        raise


def load_recipe_from_extraction(file_path: str) -> dict:
    """
    从抽取结果文件加载食谱数据

    Args:
        file_path: 抽取结果文件路径

    Returns:
        dict: 原始食谱数据
    """
    try:
        with open(file_path, 'r', encoding='utf-8') as f:
            extraction_data = json.load(f)

        if "original_recipe" in extraction_data:
            recipe_data = extraction_data["original_recipe"]
            logger.info(f"成功从抽取文件加载原始食谱: {file_path}")
            return recipe_data
        else:
            raise ValueError("抽取文件中未找到original_recipe字段")
    except Exception as e:
        logger.error(f"从抽取文件加载食谱失败: {e}")
        raise


def validate_configuration():
    """验证配置是否完整"""
    errors = []
    warnings = []

    # 检查OpenAI配置
    if not Config.OPENAI_API_KEY:
        errors.append("OPENAI_API_KEY 未配置")
    if not Config.LLM_PROVIDER:
        errors.append("LLM_PROVIDER 未配置")

    # 检查DashScope配置
    dashscope_key = os.getenv("DASHSCOPE_API_KEY")
    if not dashscope_key:
        warnings.append("DASHSCOPE_API_KEY 未配置，验证功能将无法使用")

    return errors, warnings


def main():
    """主函数"""
    parser = argparse.ArgumentParser(
        description='烹饪流程DAG验证和修正工作流',
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用示例:
  # 处理单个食谱文件
  python recipe_validation_workflow.py --recipe data/recipe.json

  # 处理抽取结果文件
  python recipe_validation_workflow.py --extraction output/extraction.json

  # 批量处理目录中的所有食谱文件
  python recipe_validation_workflow.py --input-dir data/

  # 自定义输出目录
  python recipe_validation_workflow.py --recipe data/recipe.json --output-dir my_output/

  # 指定API密钥
  python recipe_validation_workflow.py --recipe data/recipe.json --openai-key YOUR_KEY --dashscope-key YOUR_KEY
        """
    )

    # 输入参数
    input_group = parser.add_mutually_exclusive_group(required=True)
    input_group.add_argument('--recipe', type=str, help='单个食谱JSON文件路径')
    input_group.add_argument('--extraction', type=str, help='单个抽取结果JSON文件路径')
    input_group.add_argument('--input-dir', type=str, help='输入目录路径（批量处理）')

    # 配置参数
    parser.add_argument('--output-dir', type=str, default='output', help='输出目录路径')
    parser.add_argument('--openai-key', type=str, help='OpenAI API密钥')
    parser.add_argument('--dashscope-key', type=str, help='DashScope API密钥')
    parser.add_argument('--dry-run', action='store_true', help='试运行模式，只检查配置不执行处理')
    parser.add_argument('--verbose', '-v', action='store_true', help='详细日志输出')

    args = parser.parse_args()

    # 设置日志级别
    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    logger.info("烹饪流程DAG验证和修正工作流启动")

    try:
        # 验证配置
        errors, warnings = validate_configuration()

        if errors:
            logger.error("配置错误:")
            for error in errors:
                logger.error(f"  - {error}")
            logger.error("请检查环境变量配置或使用命令行参数指定API密钥")
            return 1

        if warnings:
            logger.warning("配置警告:")
            for warning in warnings:
                logger.warning(f"  - {warning}")

        # 获取API密钥
        openai_key = args.openai_key or Config.OPENAI_API_KEY
        dashscope_key = args.dashscope_key or os.getenv("DASHSCOPE_API_KEY")

        if not dashscope_key:
            logger.warning("DashScope API密钥未配置，验证步骤将被跳过")

        # 试运行模式
        if args.dry_run:
            logger.info("试运行模式 - 配置验证完成，退出")
            return 0

        # 初始化工作流管理器
        logger.info("初始化工作流管理器...")
        workflow_manager = WorkflowManager(
            api_key=openai_key,
            dashscope_api_key=dashscope_key
        )

        # 创建输出目录
        os.makedirs(args.output_dir, exist_ok=True)

        processed_files = 0
        failed_files = 0

        # 处理单个文件
        if args.recipe:
            logger.info(f"处理单个食谱文件: {args.recipe}")

            try:
                recipe_data = load_recipe_from_json(args.recipe)
                result = workflow_manager.run_complete_workflow(recipe_data, args.output_dir)

                logger.info(f"✅ 食谱处理完成: {result['recipe_name']}")
                logger.info(f"工作空间: {result['workspace']['workspace']}")

                processed_files += 1

            except Exception as e:
                logger.error(f"❌ 食谱处理失败: {e}")
                failed_files += 1

        elif args.extraction:
            logger.info(f"处理抽取结果文件: {args.extraction}")

            try:
                recipe_data = load_recipe_from_extraction(args.extraction)
                result = workflow_manager.run_complete_workflow(recipe_data, args.output_dir)

                logger.info(f"✅ 食谱处理完成: {result['recipe_name']}")
                logger.info(f"工作空间: {result['workspace']['workspace']}")

                processed_files += 1

            except Exception as e:
                logger.error(f"❌ 食谱处理失败: {e}")
                failed_files += 1

        # 批量处理目录
        elif args.input_dir:
            logger.info(f"批量处理目录: {args.input_dir}")

            input_path = Path(args.input_dir)

            # 查找所有JSON文件
            json_files = list(input_path.glob("*.json"))

            if not json_files:
                logger.warning(f"目录中未找到JSON文件: {args.input_dir}")
                return 0

            logger.info(f"发现 {len(json_files)} 个JSON文件")

            for json_file in json_files:
                try:
                    logger.info(f"处理文件: {json_file}")

                    # 尝试加载为食谱文件
                    try:
                        recipe_data = load_recipe_from_json(str(json_file))
                    except:
                        # 如果失败，尝试加载为抽取结果文件
                        recipe_data = load_recipe_from_extraction(str(json_file))

                    result = workflow_manager.run_complete_workflow(recipe_data, args.output_dir)

                    logger.info(f"✅ 文件处理完成: {json_file.name}")
                    logger.info(f"工作空间: {result['workspace']['workspace']}")

                    processed_files += 1

                except Exception as e:
                    logger.error(f"❌ 文件处理失败 {json_file.name}: {e}")
                    failed_files += 1
                    continue

        # 输出处理结果统计
        logger.info("=" * 60)
        logger.info("处理结果统计:")
        logger.info(f"  成功处理: {processed_files} 个文件")
        logger.info(f"  处理失败: {failed_files} 个文件")
        logger.info(f"  输出目录: {args.output_dir}")

        if processed_files > 0:
            logger.info("=" * 60)
            logger.info("使用方法:")
            logger.info("1. 查看输出目录中的工作空间文件夹")
            logger.info("2. original/ 目录包含原始处理结果")
            logger.info("3. corrected/ 目录包含修正后的处理结果")
            logger.info("4. workflow_result.json 包含完整的处理记录")
            logger.info("=" * 60)

        return 0 if failed_files == 0 else 1

    except KeyboardInterrupt:
        logger.info("用户中断处理")
        return 130
    except Exception as e:
        logger.error(f"程序执行失败: {e}")
        if args.verbose:
            import traceback
            logger.error(traceback.format_exc())
        return 1


if __name__ == "__main__":
    exit_code = main()
    sys.exit(exit_code)