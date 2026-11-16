from typing import List


class AppConfig:
    """应用配置类，管理各种配置参数"""
    
    def __init__(self):
        # 形状列表配置
        self.shape_list: List[str] = [
            "块状", "片状", "丁状", "条状", "末状", "丝状", "段状", "粒状", "泥状"
        ]
        
        # 模型配置
        self.default_model_type: str = "tongyi"
        self.default_model_name: str = "qwen-max"
        self.default_temperature: float = 0.7
        
        # 任务优先级配置
        self.task_priority: List[str] = [
            "shape", "temperature", "time", "ingredient_amount"
        ]
    
    def get_shape_list(self) -> List[str]:
        """获取形状列表"""
        return self.shape_list.copy()
    
    def update_shape_list(self, new_shapes: List[str]) -> None:
        """更新形状列表"""
        self.shape_list = new_shapes.copy()
    
    def add_shape(self, shape: str) -> None:
        """添加新形状"""
        if shape not in self.shape_list:
            self.shape_list.append(shape)
    
    def remove_shape(self, shape: str) -> None:
        """移除形状"""
        if shape in self.shape_list:
            self.shape_list.remove(shape) 