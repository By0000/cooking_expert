from typing import Dict, Any, Callable, Optional
from .recipe_formatter import RecipeFormatter
from .task_classifier import TaskClassifier
from tasks.task_registry import TaskRegistry
from config.app_config import AppConfig
import logging

logger = logging.getLogger(__name__)


class RecipeProcessor:
    """食谱处理器，整合各个组件完成食谱处理"""

    def __init__(self, model: Any, config: AppConfig = None):
        self.model = model
        self.config = config or AppConfig()

        # 初始化各个组件
        self.formatter = RecipeFormatter(model)
        self.classifier = TaskClassifier(model)
        self.task_registry = TaskRegistry()

    def process_recipe(self, input_recipe: Dict[str, Any]) -> Dict[str, Any]:
        """处理整个菜谱，对每个步骤进行分类和精细化处理"""
        recipe_name = input_recipe.get('name', 'unknown_recipe')

        logger.info(f"🔄 开始处理食谱: {recipe_name}")

        try:
            # 标准化菜谱
            recipe = self.formatter.format_recipe(input_recipe)

            # 如果标准化失败，使用原始输入
            if not recipe:
                recipe = input_recipe

            # 创建新的输出菜谱，保留原始菜谱的信息
            processed_recipe = {
                "name": recipe.get("name", ""),
                "ingredients": recipe.get("ingredients", []),
                "steps": []
            }

            # 处理每个步骤
            for step_index, step in enumerate(recipe.get("steps", [])):
                try:
                    # 对步骤进行分类
                    classification = self.classifier.classify_task(recipe, step)

                    # 如果需要处理
                    if classification["need_processing"]:
                        task_instance = self.task_registry.get_task_instance(
                            classification["task_category"],
                            self.model,
                            shape_list=self.config.shape_list
                        )
                        if task_instance:
                            # 执行预测和精细化处理
                            processed_step = task_instance.predict(recipe, step)
                            processed_recipe["steps"].append(processed_step)
                        else:
                            # 如果没有合适的任务实例，保留原步骤
                            processed_recipe["steps"].append(step)
                    else:
                        # 不需要处理，保留原步骤
                        processed_recipe["steps"].append(step)

                except Exception as e:
                    logger.error(f"处理步骤 {step_index} 时发生错误: {e}")
                    # 出错时保留原步骤
                    processed_recipe["steps"].append(step)

            logger.info(f"✅ 食谱处理完成: {recipe_name}")
            return processed_recipe

        except Exception as e:
            logger.error(f"❌ 食谱处理失败: {recipe_name}, 错误: {e}")
            raise

    def process_recipe_streaming(self, input_recipe: Dict[str, Any],
                                 on_progress: Optional[Callable] = None) -> Dict[str, Any]:
        """流式处理菜谱，通过回调函数实时推送处理进度"""
        recipe_name = input_recipe.get('name', 'unknown_recipe')
        logger.info(f"🔄 开始流式处理食谱: {recipe_name}")

        try:
            # 标准化菜谱
            recipe = self.formatter.format_recipe(input_recipe)

            # 如果标准化失败，使用原始输入
            if not recipe:
                recipe = input_recipe

            if on_progress:
                on_progress("formatting", {
                    "formatted_recipe": recipe,
                })

            # 创建新的输出菜谱
            processed_recipe = {
                "name": recipe.get("name", ""),
                "ingredients": recipe.get("ingredients", []),
                "steps": []
            }

            steps = recipe.get("steps", [])
            total_steps = len(steps)

            # 处理每个步骤
            for step_index, step in enumerate(steps):
                try:
                    # 通知分类开始
                    if on_progress:
                        on_progress("classifying", {
                            "step_index": step_index,
                            "total_steps": total_steps,
                            "step_description": step,
                        })

                    # 对步骤进行分类
                    classification = self.classifier.classify_task(recipe, step)

                    # 如果需要处理
                    if classification["need_processing"]:
                        task_instance = self.task_registry.get_task_instance(
                            classification["task_category"],
                            self.model,
                            shape_list=self.config.shape_list
                        )
                        if task_instance:
                            # 通知预测开始
                            if on_progress:
                                on_progress("predicting", {
                                    "step_index": step_index,
                                    "total_steps": total_steps,
                                    "step_description": step,
                                    "task_category": classification["task_category"],
                                })

                            # 执行预测和精细化处理
                            processed_step = task_instance.predict(recipe, step)
                            processed_recipe["steps"].append(processed_step)
                        else:
                            processed_recipe["steps"].append(step)
                    else:
                        processed_recipe["steps"].append(step)

                    # 通知步骤完成
                    if on_progress:
                        on_progress("step_complete", {
                            "step_index": step_index,
                            "total_steps": total_steps,
                            "completed_step": processed_recipe["steps"][-1],
                            "current_steps": list(processed_recipe["steps"]),
                        })

                except Exception as e:
                    logger.error(f"处理步骤 {step_index} 时发生错误: {e}")
                    processed_recipe["steps"].append(step)
                    # 即使出错也通知步骤完成
                    if on_progress:
                        on_progress("step_complete", {
                            "step_index": step_index,
                            "total_steps": total_steps,
                            "completed_step": step,
                            "current_steps": list(processed_recipe["steps"]),
                        })

            logger.info(f"✅ 食谱流式处理完成: {recipe_name}")
            return processed_recipe

        except Exception as e:
            logger.error(f"❌ 食谱流式处理失败: {recipe_name}, 错误: {e}")
            raise
