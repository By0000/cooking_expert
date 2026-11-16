"""
btbu_robot_device.py —— 北工商机械臂对象定义（BtbuCookingDeviceAPI）的 Python 实现。

来源：《北工商机械臂对象定义.docx》，2026.07.18 初版。
本文件是对文档"一、抽象定义"中 BtbuCookingDeviceAPI 类的翻译：
    kitchenwares_metadata：厨具/机械臂/导轨/炒锅的运行状态
    ingredients_metadata ：净菜重量表（克）
    recipe_metadata      ：菜谱元数据表
    方法：__init__(复位) / deliver_seasoning(放调料) / deliver_ingredient(放净菜)
          / cooking(烹饪) / plating(装盘) / cleaning(洗锅)

在文档基础上补充的内容：
    RobotArmState.ingredient_lead_time_s / WokState.seasoning_lead_time_s
    —— 指令下发到实际到位之间的固定提前量（秒）。文档"2.1.2 代码"里
    "取鸡丁命令下发15秒后才能放到锅里，提前15秒发指令"
    "指令下发后3秒放油到位" 这类机械臂/炒锅硬件延迟，原文档只是代码注释，
    这里把它们变成显式的设备参数：deliver_ingredient/deliver_seasoning
    缺省即使用这两个参数，调用方（菜谱执行序列）也可以按需临时覆盖。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


# ============================================================
# 一、常量表：厨具可选食材 / 调料，以及净菜重量表
#   对应文档 cabinet.ingredients / wok.ingredients / ingredients_metadata
# ============================================================

# 净菜柜可选食材集合（原文档 cabinet.ingredients）
DEFAULT_CABINET_INGREDIENTS = (
    "鸡肉丝", "猪肉快", "猪肉丝", "鸡丁", "五花肉", "牛腩", "牛里脊",
    "羊肉块", "虾仁", "鱿鱼圈", "鱼块", "花甲", "糖", "鸡精", "味精",
    "盐", "醋", "酱油", "葱段", "油", "辣椒段", "洋葱", "姜片", "蒜瓣",
    "西兰花", "西红柿块", "鸡蛋", "熟花生米", "青椒片", "黄瓜块",
    "土豆丝", "胡萝卜块", "土豆块", "胡萝卜丝", "香菇",
)

# 炒菜锅可直接添加的调料集合（原文档 wok.ingredients）
DEFAULT_WOK_SEASONINGS = ("白沙糖", "鸡精", "味精", "盐", "醋", "酱油", "油")

# 净菜重量表（克），对应文档 ingredients_metadata
DEFAULT_INGREDIENTS_METADATA = {
    "鸡肉丝": 30.0, "猪肉快": 30.0, "猪肉丝": 30.0, "鸡丁": 30.0,
    "五花肉": 30.0, "牛腩": 30.0, "牛里脊": 30.0, "羊肉块": 30.0,
    "虾仁": 30.0, "鱿鱼圈": 30.0, "鱼块": 30.0, "花甲": 30.0,
    "糖": 6.0, "鸡精": 6.0, "味精": 6.0, "盐": 6.0, "醋": 6.0,
    "酱油": 6.0, "葱段": 30.0, "油": 6.0, "辣椒段": 30.0, "洋葱": 10.0,
    "姜片": 10.0, "蒜瓣": 10.0, "西兰花": 30.0, "西红柿块": 30.0,
    "鸡蛋": 30.0, "熟花生米": 30.0, "青椒片": 30.0, "黄瓜块": 30.0,
    "土豆丝": 30.0, "胡萝卜块": 30.0, "土豆块": 30.0, "胡萝卜丝": 30.0,
    "香菇": 30.0,
}


# ============================================================
# 二、净菜柜 cabinet
# ============================================================

@dataclass
class CabinetState:
    """
    对应文档 kitchenwares_metadata.cabinet（净菜柜）。
    ingredients：柜内可供机械臂取用的净菜/调料种类清单。
    """
    ingredients_amount: int = len(DEFAULT_CABINET_INGREDIENTS)
    ingredients: tuple = DEFAULT_CABINET_INGREDIENTS


# ============================================================
# 三、机械臂 robot
# ============================================================

@dataclass
class RobotArmState:
    """
    对应文档 kitchenwares_metadata.robot（机械臂）。

    在文档基础上新增 ingredient_lead_time_s：机械臂"取净菜"这一动作
    从收到指令到食材实际落入炒锅所需的时间（秒）。文档 2.1.2 步骤代码里
    "deliver_ingredient("鸡丁"); #取鸡丁命令下发15秒后才能放到锅里，
    提前15秒"，即这个固定提前量——同一台机械臂对不同食材的取用延迟
    在文档示例中保持一致，因此建模为设备级参数，而不是每次调用单独传入。
    """
    joint_amount: int = 6
    joint_angle: tuple = (0, 0, 0, 0, 0, 0)
    run_status: bool = True
    target: Optional[str] = None
    clampjaw: str = "open"  # "open" | "close"
    ingredient_lead_time_s: float = 15.0


# ============================================================
# 四、导轨 rail
# ============================================================

class RailPosition:
    """导轨三个停靠位，分别对应一口三口锅（原文档注释）"""
    LEFT = "left"
    CENTER = "center"
    RIGHT = "right"


@dataclass
class RailState:
    """对应文档 kitchenwares_metadata.rail（导轨）"""
    run_status: bool = True
    position_amount: int = 3
    position: str = RailPosition.LEFT


# ============================================================
# 五、炒菜锅 wok
# ============================================================

class WokPosition:
    """炒菜锅三个位置：接菜 / 待机 / 出菜（原文档注释）"""
    PICK = "pick"
    STANDBY = "standby"
    PLATE = "plate"


@dataclass
class WokState:
    """
    对应文档 kitchenwares_metadata.wok（炒菜锅）。

    在文档基础上新增 seasoning_lead_time_s：机械臂"放调料"这一动作
    从收到指令到调料实际落入炒锅所需的时间（秒）。文档 2.1.2 步骤代码里
    "deliver_seasoning("油"); #指令下发后3秒放油到位"，即这个固定提前量。
    """
    ingredients_amount: int = len(DEFAULT_WOK_SEASONINGS)
    ingredients: tuple = DEFAULT_WOK_SEASONINGS
    position_amount: int = 3
    position: str = WokPosition.PICK
    rotate: bool = True
    target: Optional[str] = None
    power: float = 0.0  # 功率档位：0/1200/1500/1800 W
    clean: bool = True
    seasoning_lead_time_s: float = 3.0


# ============================================================
# 六、厨具元数据聚合 kitchenwares_metadata
# ============================================================

@dataclass
class KitchenwaresMetadata:
    """
    对应文档 kitchenwares_metadata：设备是否已复位 + 四类厨具的运行状态。
    reset=False 表示设备尚未完成复位，__init__（对应文档 _int_）会据此
    把机械臂/导轨/炒锅拉回初始位。
    """
    reset: bool = False
    cabinet: CabinetState = field(default_factory=CabinetState)
    robot: RobotArmState = field(default_factory=RobotArmState)
    rail: RailState = field(default_factory=RailState)
    wok: WokState = field(default_factory=WokState)


# ============================================================
# 七、菜谱元数据 recipe_metadata
# ============================================================

@dataclass(frozen=True)
class RecipeMetadata:
    """
    对应文档 recipe_metadata 中每一条菜谱记录（如 "KungPaoChicken"）。
    cook_time_minutes：实际炒制时间，随分量/人群等因素调整（文档原注），
    这里作为默认参考值保留，具体一次执行的真实用时以执行序列的
    sleep 累加结果为准，不由这个字段直接决定。
    """
    recipe_name: str
    cuisine_type: str
    difficulty: str
    description: str
    ingredients_amount: int
    cook_time_minutes: float
    servings: str
    recipe_id: str
    tags: tuple = ()


DEFAULT_RECIPE_METADATA = {
    "KungPaoChicken": RecipeMetadata(
        recipe_name="宫保鸡丁", cuisine_type="家常菜", difficulty="简单",
        description="一道简单快手、营养丰富的经典早餐或家常菜肴",
        ingredients_amount=8, cook_time_minutes=3, servings="1-2人份",
        recipe_id="001", tags=("正餐", "快手菜", "中餐", "基础"),
    ),
    "GreenPepperPork": RecipeMetadata(
        recipe_name="青椒肉丝", cuisine_type="家常菜", difficulty="简单",
        description="一道简单快手、营养丰富的经典早餐或家常菜肴",
        ingredients_amount=4, cook_time_minutes=3, servings="1-2人份",
        recipe_id="002", tags=("正餐", "快手菜", "中餐", "基础"),
    ),
    "VinegarShreddedPotatoes": RecipeMetadata(
        recipe_name="酸辣土豆丝", cuisine_type="家常菜", difficulty="简单",
        description="一道简单快手、营养丰富的经典早餐或家常菜肴",
        ingredients_amount=5, cook_time_minutes=3, servings="1-2人份",
        recipe_id="003", tags=("正餐", "快手菜", "中餐", "基础"),
    ),
}


# ============================================================
# 八、动作耗时记录 ActionLog
#   把文档实例代码里穿插的 sleep(毫秒) 显式建模成时间参数，
#   而不是靠代码里散落的魔法数字。
# ============================================================

@dataclass(frozen=True)
class ActionLog:
    """
    一次设备动作的时间记录。
    issued_at_s   ：指令下发时刻（相对本次执行开始的秒数）
    lead_time_s   ：该动作固有的"下发到到位"提前量（取自 RobotArmState /
                     WokState 上的 *_lead_time_s，取用/放调料才有意义，
                     其余动作为 0）
    effective_at_s：食材/调料实际到位、或该动作实际完成的时刻
                     = issued_at_s + lead_time_s
    """
    action: str
    target: Optional[str]
    issued_at_s: float
    lead_time_s: float

    @property
    def effective_at_s(self) -> float:
        return self.issued_at_s + self.lead_time_s


# ============================================================
# 九、BtbuCookingDeviceAPI
#   对应文档"一、抽象定义"中的 class BtbuCookingDeviceAPI
#
#   本类的方法只做符号层面的状态更新和时间记账，不驱动任何真实硬件、
#   不调用 time.sleep 阻塞——文档里的 sleep(45000) 这类调用表达的是
#   "菜谱执行序列在这一步需要等待 45 秒"，这里改为在 self.clock_s 上
#   累加相同的秒数，由 action_log 记录下每一步的下发/到位时刻，
#   供后续分析机械臂时间占用，而不必真的阻塞进程。
# ============================================================

@dataclass
class BtbuCookingDeviceAPI:
    """对应文档 class BtbuCookingDeviceAPI，北工商机械臂设备对象。"""

    kitchenwares_metadata: KitchenwaresMetadata = field(default_factory=KitchenwaresMetadata)
    ingredients_metadata: dict = field(default_factory=lambda: dict(DEFAULT_INGREDIENTS_METADATA))
    recipe_metadata: dict = field(default_factory=lambda: dict(DEFAULT_RECIPE_METADATA))

    clock_s: float = 0.0
    action_log: list = field(default_factory=list)  # list[ActionLog]

    def __init__(self):
        """对应文档 def _int_(self)：复位（初始化）"""
        self.kitchenwares_metadata = KitchenwaresMetadata()
        self.ingredients_metadata = dict(DEFAULT_INGREDIENTS_METADATA)
        self.recipe_metadata = dict(DEFAULT_RECIPE_METADATA)
        self.clock_s = 0.0
        self.action_log = []

        print("初始化北工商机械臂……")
        if self.kitchenwares_metadata.reset is False:
            self.kitchenwares_metadata.robot.joint_angle = (0, 0, 0, 0, 0, 0)
            self.kitchenwares_metadata.robot.clampjaw = "open"
            self.kitchenwares_metadata.robot.run_status = False
            self.kitchenwares_metadata.rail.position = RailPosition.LEFT
            self.kitchenwares_metadata.wok.position = WokPosition.STANDBY
            self.kitchenwares_metadata.reset = True
        print("初始化北工商机械臂完成")

    def _log_action(self, action: str, target: Optional[str], lead_time_s: float) -> ActionLog:
        """记录一次动作的下发时刻与到位时刻，供后续查询机械臂时间占用"""
        entry = ActionLog(action=action, target=target, issued_at_s=self.clock_s, lead_time_s=lead_time_s)
        self.action_log.append(entry)
        return entry

    def deliver_seasoning(self, new_seasoning: str) -> ActionLog:
        """
        对应文档 def deliver_ seasoning(new_seasoning)：放调料。
        指令下发后，调料实际落入炒锅需要 wok.seasoning_lead_time_s 秒
        （文档示例："指令下发后3秒放油到位"）。
        """
        wok = self.kitchenwares_metadata.wok
        wok.target = new_seasoning
        entry = self._log_action("deliver_seasoning", new_seasoning, wok.seasoning_lead_time_s)
        print(f"放调料完成：{new_seasoning}（预计 {wok.seasoning_lead_time_s} 秒后到位）")
        return entry

    def deliver_ingredient(self, new_ingredient: str) -> ActionLog:
        """
        对应文档 def deliver_ingredient(new_ingredient)：放净菜。
        指令下发后，净菜实际落入炒锅需要 robot.ingredient_lead_time_s 秒
        （文档示例："取鸡丁命令下发15秒后才能放到锅里，提前15秒发指令"）。
        """
        robot = self.kitchenwares_metadata.robot
        robot.target = new_ingredient
        entry = self._log_action("deliver_ingredient", new_ingredient, robot.ingredient_lead_time_s)
        print(f"放净菜完成：{new_ingredient}（预计 {robot.ingredient_lead_time_s} 秒后到位）")
        return entry

    def cooking(self, set_power: float, is_rotate: bool) -> ActionLog:
        """对应文档 def cooking(set_power, is_rotate)：烹饪（设定炒锅功率与是否旋转）"""
        wok = self.kitchenwares_metadata.wok
        wok.power = set_power
        wok.rotate = is_rotate
        return self._log_action("cooking", None, 0.0)

    def plating(self) -> ActionLog:
        """对应文档 def plating()：装盘"""
        self.kitchenwares_metadata.wok.position = WokPosition.PLATE
        entry = self._log_action("plating", None, 0.0)
        print("装盘完成")
        return entry

    def cleaning(self) -> ActionLog:
        """对应文档 def cleaning()：洗锅"""
        self.kitchenwares_metadata.wok.clean = True
        entry = self._log_action("cleaning", None, 0.0)
        print("洗锅完成")
        return entry

    def sleep(self, duration_ms: float) -> None:
        """
        对应文档实例代码里的 sleep(毫秒)：让菜谱执行序列的时钟前进，
        不阻塞进程（本类不驱动真实硬件，只做符号层面的时间记账）。
        """
        self.clock_s += duration_ms / 1000.0


# ============================================================
# 十、宫保鸡丁执行序列演示（对应文档 2.1.2 代码）
# ============================================================

if __name__ == "__main__":
    import sys

    if sys.platform == "win32":
        sys.stdout.reconfigure(encoding="utf-8")

    BTBU_robot = BtbuCookingDeviceAPI()

    BTBU_robot.deliver_seasoning("油")
    BTBU_robot.cooking(1800, False)
    BTBU_robot.sleep(45000)
    BTBU_robot.cooking(1800, True)
    BTBU_robot.deliver_ingredient("鸡丁")
    BTBU_robot.sleep(40000)
    BTBU_robot.deliver_ingredient("葱段")
    BTBU_robot.sleep(15000)
    BTBU_robot.deliver_ingredient("黄瓜丁")
    BTBU_robot.sleep(45000)
    BTBU_robot.deliver_seasoning("酱油")
    BTBU_robot.deliver_seasoning("醋")
    BTBU_robot.deliver_seasoning("盐")
    BTBU_robot.sleep(55000)
    BTBU_robot.deliver_ingredient("熟花生米")
    BTBU_robot.sleep(25000)
    BTBU_robot.cooking(0, False)
    BTBU_robot.plating()
    BTBU_robot.sleep(10000)
    BTBU_robot.cleaning()

    print(f"\n总耗时: {BTBU_robot.clock_s:.1f} 秒")
    print("动作时间记录:")
    for log in BTBU_robot.action_log:
        print(
            f"  [{log.issued_at_s:6.1f}s 下发] {log.action:<20}"
            f" target={log.target}"
            f" lead_time={log.lead_time_s:.1f}s"
            f" -> 到位于 {log.effective_at_s:.1f}s"
        )
