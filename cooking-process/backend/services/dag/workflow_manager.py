#!/usr/bin/env python3
"""
烹饪流程DAG验证和修正工作流管理器
实现完整的抽取->DAG生成->验证->修正->重新生成流程
"""

import os
import json
import re
import logging
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
from datetime import datetime

from recipe_parser import RecipeParser
from dag_builder import DAGBuilder
from validator import DAGValidator
from prompt_manager import PromptManager

# 配置日志
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class WorkflowManager:
    """烹饪流程验证和修正工作流管理器"""

    def __init__(self, api_key: str = None, dashscope_api_key: str = None):
        """
        初始化工作流管理器

        Args:
            api_key: OpenAI API密钥
            dashscope_api_key: DashScope API密钥
        """
        self.api_key = api_key
        self.dashscope_api_key = dashscope_api_key

        # 初始化各个组件
        self.parser = RecipeParser(api_key)
        self.dag_builder = DAGBuilder()
        self.validator = DAGValidator(dashscope_api_key)
        self.prompt_manager = PromptManager()

        # 工作流状态
        self.current_step = 0
        self.max_iterations = 3  # 最大修正迭代次数

    def create_workspace(self, recipe_name: str, base_output_dir: str = "output") -> Dict[str, str]:
        """
        创建工作空间目录结构

        Args:
            recipe_name: 菜谱名称
            base_output_dir: 基础输出目录

        Returns:
            Dict[str, str]: 目录路径映射
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        workspace_name = f"{recipe_name}_{timestamp}"

        workspace_dir = os.path.join(base_output_dir, workspace_name)
        original_dir = os.path.join(workspace_dir, "original")
        corrected_dir = os.path.join(workspace_dir, "corrected")

        # 创建目录结构
        for directory in [workspace_dir, original_dir, corrected_dir]:
            os.makedirs(directory, exist_ok=True)

        return {
            "workspace": workspace_dir,
            "original": original_dir,
            "corrected": corrected_dir
        }

    def step1_extract_recipe(self, recipe_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        第一步：按照规则抽取食谱

        Args:
            recipe_data: 原始食谱数据

        Returns:
            Dict[str, Any]: 抽取结果
        """
        logger.info("开始第一步：抽取食谱实体和关系")

        # 格式化食谱文本
        recipe_text = self._format_recipe_text(recipe_data)

        # 使用解析器抽取实体和关系
        entities, relationships = self.parser.parse_recipe(recipe_text)

        # 构建抽取结果
        extraction_result = {
            "recipe_id": recipe_data.get("id", 1),
            "recipe_name": recipe_data.get("name", "未知菜谱"),
            "original_recipe": recipe_data,
            "entities": entities,
            "relationships": relationships,
            "statistics": self._calculate_statistics(entities, relationships),
            "extraction_time": datetime.now().isoformat(),
            "step": 1,
            "iteration": 1
        }

        logger.info(f"第一步完成：抽取了 {len(entities)} 个实体，{len(relationships)} 个关系")
        return extraction_result

    def step2_generate_dag(self, extraction_result: Dict[str, Any], output_path: str) -> str:
        """
        第二步：将抽取的食谱转化为DAG流程图

        Args:
            extraction_result: 抽取结果
            output_path: 输出目录

        Returns:
            str: 生成的DAG图片路径
        """
        logger.info("开始第二步：生成DAG流程图")

        # 生成DAG图片，参考batch_recipe_to_dag.py的方式
        clean_name = f"{extraction_result['recipe_id']}_{extraction_result['recipe_name']}".replace("/", "_").replace("\\", "_")
        output_filename = os.path.join(output_path, clean_name)

        dag_path = self.dag_builder.visualize_and_save_dag(
            extraction_result["entities"],
            extraction_result["relationships"],
            output_path=output_filename,
            engine="dot"
        )

        logger.info(f"第二步完成：DAG流程图已生成 - {dag_path}")
        return dag_path

    def step3_validate_dag(self,
                          recipe_data: Dict[str, Any],
                          dag_path: str,
                          extraction_result: Dict[str, Any]) -> str:
        """
        第三步：验证DAG并给出修改意见

        Args:
            recipe_data: 原始食谱数据
            dag_path: DAG图片路径
            extraction_result: 抽取结果

        Returns:
            str: 验证结果和修改意见
        """
        logger.info("开始第三步：验证DAG流程图")

        # 使用验证器分析DAG
        validation_result = self.validator.validate_dag_from_image(
            dag_path,
            recipe_data,
            enable_thinking=True,
            thinking_budget=40960
        )

        logger.info("第三步完成：DAG验证完成")
        return validation_result

    def step4_correct_extraction(self,
                                recipe_data: Dict[str, Any],
                                extraction_result: Dict[str, Any],
                                validation_result: str) -> Dict[str, Any]:
        """
        第四步：根据验证意见修正抽取结果

        Args:
            recipe_data: 原始食谱数据
            extraction_result: 原始抽取结果
            validation_result: 验证结果和修改意见

        Returns:
            Dict[str, Any]: 修正后的抽取结果
        """
        logger.info("开始第四步：根据验证意见修正抽取结果")

        # 构建修正提示词
        correction_prompt = self._build_correction_prompt(
            recipe_data, extraction_result, validation_result
        )

        # 使用LLM进行修正
        corrected_result = self._correct_with_llm(correction_prompt)

        # 解析修正结果
        try:
            # 使用新的JSON提取函数
            corrected_json = self._extract_json_from_llm_response(corrected_result)
            corrected_data = json.loads(corrected_json)

            # 构建修正后的抽取结果
            corrected_extraction = {
                "recipe_id": extraction_result["recipe_id"],
                "recipe_name": extraction_result["recipe_name"],
                "original_recipe": extraction_result["original_recipe"],
                "entities": corrected_data.get("entities", []),
                "relationships": corrected_data.get("relationships", []),
                "statistics": self._calculate_statistics(
                    corrected_data.get("entities", []),
                    corrected_data.get("relationships", [])
                ),
                "extraction_time": datetime.now().isoformat(),
                "step": 4,
                "iteration": extraction_result.get("iteration", 1) + 1,
                "previous_extraction": extraction_result,
                "validation_feedback": validation_result
            }

            logger.info("第四步完成：抽取结果修正完成")
            return corrected_extraction

        except json.JSONDecodeError as e:
            logger.error(f"修正结果JSON解析失败: {e}")
            raise Exception(f"修正结果格式错误: {e}")

    def step5_regenerate_dag(self, corrected_extraction: Dict[str, Any], output_path: str) -> str:
        """
        第五步：根据修正后的抽取结果重新生成DAG

        Args:
            corrected_extraction: 修正后的抽取结果
            output_path: 输出目录

        Returns:
            str: 重新生成的DAG图片路径
        """
        logger.info("开始第五步：重新生成DAG流程图")

        # 生成修正后的DAG，参考batch_recipe_to_dag.py的方式
        clean_name = f"{corrected_extraction['recipe_id']}_{corrected_extraction['recipe_name']}_corrected".replace("/", "_").replace("\\", "_")
        output_filename = os.path.join(output_path, clean_name)

        corrected_dag_path = self.dag_builder.visualize_and_save_dag(
            corrected_extraction["entities"],
            corrected_extraction["relationships"],
            output_path=output_filename,
            engine="dot"
        )

        logger.info(f"第五步完成：修正后的DAG流程图已生成 - {corrected_dag_path}")
        return corrected_dag_path

    def run_complete_workflow(self,
                             recipe_data: Dict[str, Any],
                             base_output_dir: str = "output") -> Dict[str, Any]:
        """
        运行完整的工作流程

        Args:
            recipe_data: 原始食谱数据
            base_output_dir: 基础输出目录

        Returns:
            Dict[str, Any]: 完整的工作流结果
        """
        recipe_name = recipe_data.get("name", "未知菜谱")
        logger.info(f"开始完整工作流程：{recipe_name}")

        # 创建工作空间
        workspace = self.create_workspace(recipe_name, base_output_dir)

        # 保存原始食谱数据
        original_recipe_path = os.path.join(workspace["original"], "recipe.json")
        with open(original_recipe_path, 'w', encoding='utf-8') as f:
            json.dump(recipe_data, f, ensure_ascii=False, indent=2)

        workflow_result = {
            "recipe_name": recipe_name,
            "workspace": workspace,
            "steps": {},
            "final_status": "running"
        }

        try:
            # 第一步：抽取食谱
            extraction_result = self.step1_extract_recipe(recipe_data)

            # 保存原始抽取结果
            original_extraction_path = os.path.join(workspace["original"], "extraction.json")
            with open(original_extraction_path, 'w', encoding='utf-8') as f:
                json.dump(extraction_result, f, ensure_ascii=False, indent=2)

            workflow_result["steps"]["extraction"] = {
                "status": "completed",
                "result_path": original_extraction_path,
                "data": extraction_result
            }

            # 第二步：生成DAG
            original_dag_path = self.step2_generate_dag(extraction_result, workspace["original"])
            workflow_result["steps"]["original_dag"] = {
                "status": "completed",
                "image_path": original_dag_path
            }

            # 第三步：验证DAG
            validation_result = self.step3_validate_dag(recipe_data, original_dag_path, extraction_result)

            # 保存验证结果
            validation_path = os.path.join(workspace["original"], "validation.txt")
            with open(validation_path, 'w', encoding='utf-8') as f:
                f.write(validation_result)

            workflow_result["steps"]["validation"] = {
                "status": "completed",
                "result_path": validation_path,
                "feedback": validation_result
            }

            # 第四步：修正抽取结果
            corrected_extraction = self.step4_correct_extraction(recipe_data, extraction_result, validation_result)

            # 保存修正后的抽取结果
            corrected_extraction_path = os.path.join(workspace["corrected"], "extraction.json")
            with open(corrected_extraction_path, 'w', encoding='utf-8') as f:
                json.dump(corrected_extraction, f, ensure_ascii=False, indent=2)

            workflow_result["steps"]["correction"] = {
                "status": "completed",
                "result_path": corrected_extraction_path,
                "data": corrected_extraction
            }

            # 第五步：重新生成DAG
            corrected_dag_path = self.step5_regenerate_dag(corrected_extraction, workspace["corrected"])
            workflow_result["steps"]["corrected_dag"] = {
                "status": "completed",
                "image_path": corrected_dag_path
            }

            # 保存完整工作流结果
            workflow_result["final_status"] = "completed"
            workflow_result_path = os.path.join(workspace["workspace"], "workflow_result.json")
            with open(workflow_result_path, 'w', encoding='utf-8') as f:
                json.dump(workflow_result, f, ensure_ascii=False, indent=2)

            logger.info(f"完整工作流程完成：{recipe_name}")
            return workflow_result

        except Exception as e:
            logger.error(f"工作流程执行失败: {e}")
            workflow_result["final_status"] = "failed"
            workflow_result["error"] = str(e)

            # 保存错误结果
            workflow_result_path = os.path.join(workspace["workspace"], "workflow_result.json")
            with open(workflow_result_path, 'w', encoding='utf-8') as f:
                json.dump(workflow_result, f, ensure_ascii=False, indent=2)

            raise

    def _format_recipe_text(self, recipe_data: Dict[str, Any]) -> str:
        """格式化食谱文本"""
        formatted_text = f"菜名：{recipe_data.get('name', '未知菜谱')}\n\n"

        # 添加食材信息
        if 'recipeIngredient' in recipe_data and recipe_data['recipeIngredient']:
            formatted_text += "食材：\n"
            for ingredient in recipe_data['recipeIngredient']:
                formatted_text += f"- {ingredient}\n"
            formatted_text += "\n"

        # 添加制作步骤
        if 'recipeInstructions' in recipe_data and recipe_data['recipeInstructions']:
            formatted_text += "制作步骤：\n"
            for i, instruction in enumerate(recipe_data['recipeInstructions'], 1):
                formatted_text += f"{i}. {instruction}\n"

        return formatted_text

    def _calculate_statistics(self, entities: List[Dict], relationships: List[Dict]) -> Dict[str, Any]:
        """计算统计信息"""
        entity_types = list(set(entity.get("type", "Unknown") for entity in entities))
        relationship_types = list(set(rel.get("type", "Unknown") for rel in relationships))

        return {
            "entity_count": len(entities),
            "relationship_count": len(relationships),
            "entity_types": entity_types,
            "relationship_types": relationship_types,
            "dag_nodes": len(entities),
            "dag_edges": len(relationships)
        }

    def _build_correction_prompt(self,
                                recipe_data: Dict[str, Any],
                                extraction_result: Dict[str, Any],
                                validation_result: str) -> str:
        """构建修正提示词"""

        # 获取实体类型和关系类型定义
        entity_types_info = self.prompt_manager.get_entity_types_info()
        relationship_types_info = self.prompt_manager.get_relationship_types_info()
        recipe_text = self._format_recipe_text(recipe_data)

        # 构建当前抽取结果的JSON字符串
        current_extraction = json.dumps({
            "entities": extraction_result["entities"],
            "relationships": extraction_result["relationships"]
        }, ensure_ascii=False, indent=2)

        # 使用提示词管理器格式化修正提示词
        correction_prompt = self.prompt_manager.format_prompt(
            "extraction_correction",
            entity_types=entity_types_info,
            relationship_types=relationship_types_info,
            recipe_text=recipe_text,
            current_extraction=current_extraction,
            validation_result=validation_result
        )

        return correction_prompt

    def _correct_with_llm(self, correction_prompt: str) -> str:
        """使用LLM进行修正"""
        try:
            # 获取修正模板的系统提示词
            correction_template = self.prompt_manager.get_template("extraction_correction")
            system_prompt = correction_template.system_prompt if correction_template else "你是一个专业的菜谱抽取修正专家，请根据反馈意见修正菜谱抽取结果。"

            # 确保max_tokens在DashScope限制范围内
            max_tokens = min(self.parser.config.OPENAI_MAX_TOKENS, 60000)  # DashScope限制为65536

            response = self.parser.client.chat.completions.create(
                model=self.parser.config.OPENAI_MODEL,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": correction_prompt}
                ],
                temperature=self.parser.config.OPENAI_TEMPERATURE,
                max_tokens=max_tokens
            )

            return response.choices[0].message.content

        except Exception as e:
            logger.error(f"LLM修正失败: {e}")
            raise

    def _extract_json_from_llm_response(self, llm_response: str) -> str:
        """
        从LLM响应中提取JSON内容

        Args:
            llm_response: LLM的原始响应文本

        Returns:
            str: 提取出的JSON字符串
        """
        try:
            # 首先尝试直接解析整个响应
            json.loads(llm_response.strip())
            return llm_response.strip()
        except json.JSONDecodeError:
            pass

        # 尝试使用正则表达式提取JSON
        json_match = re.search(r'\{[\s\S]*\}', llm_response)
        if json_match:
            json_str = json_match.group()
            try:
                # 验证提取的JSON是否有效
                json.loads(json_str)
                return json_str
            except json.JSONDecodeError:
                pass

        # 尝试提取代码块中的JSON
        code_block_match = re.search(r'```(?:json)?\s*(\{[\s\S]*?\})\s*```', llm_response)
        if code_block_match:
            json_str = code_block_match.group(1)
            try:
                json.loads(json_str)
                return json_str
            except json.JSONDecodeError:
                pass

        # 如果都失败了，记录错误并抛出异常
        logger.error("无法从LLM响应中提取有效的JSON")
        logger.error(f"原始响应: {llm_response[:500]}...")  # 只记录前500个字符
        raise ValueError("无法从LLM响应中提取有效的JSON格式")