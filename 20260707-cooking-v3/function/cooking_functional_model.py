"""
超图驱动的烹饪函数式知识表示模型 —— 数学结构到 Python 类的形式化映射。

整体映射关系：
    H -> {e_i} -> {F_i^template} -> {f_i} -> R
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field, replace
from enum import Enum
from typing import Optional


# ============================================================
# 一、物理状态相关枚举与数据结构
#   S_i^phy 负责表达：形态、几何结构、尺寸
# ============================================================

class Shape(Enum):
    """
    对象的宏观形态（几何切割结果）。
    不使用 "Raw"：Raw 在中文语境里同时暗示"未加工/生鲜/未加热"三种含义，
    会与 ThermalState（热历史）和 ProcessState（工艺阶段）产生语义重叠。
    """
    WHOLE = "whole"      # 整体，未经切割
    STRIP = "strip"       # 条/丝状（如肉丝、青椒丝）
    SLICE = "slice"        # 片状
    DICE = "dice"         # 丁状
    MINCED = "minced"       # 碎/末状（如姜末、肉末）
    MIXTURE = "mixture"      # 由多种形态对象混合而成，不再是单一几何形态


class Structure(Enum):
    """对象当前所处的宏观物态（区别于 Shape 描述的几何切割形态）"""
    SOLID = "solid"        # 固态
    LIQUID = "liquid"       # 液态（如油、汤汁）
    PASTE = "paste"        # 糊状（如淀粉水、酱料）
    MIXTURE = "mixture"      # 固液混合等复合体系
    EMULSION = "emulsion"     # 乳化体系（如油水乳化后的酱汁）


@dataclass(frozen=True)
class Size:
    """
    尺寸信息：描述切割后的几何尺寸。
    三个维度均可缺省（None），因为并非所有形态都需要三维尺寸
    （例如 MIXTURE 形态通常不适用具体的长宽厚）。
    """
    length_mm: Optional[float] = None     # 长度（毫米）
    width_mm: Optional[float] = None      # 宽度（毫米）
    thickness_mm: Optional[float] = None  # 厚度/直径（毫米）


@dataclass(frozen=True)
class PhysicalState:
    """
    S_i^phy：对象的物理状态，由"形态 + 物态结构 + 可选尺寸"共同构成。
    frozen=True：物理状态在某一时刻是一个确定的值对象，
    状态变化通过 StateTransition 生成新的 PhysicalState 实例，而不是就地修改。
    """
    shape: Shape
    structure: Structure
    size: Optional[Size] = None


# ============================================================
# 二、热状态 S_i^thermal
#   只表达热处理历史/热语义状态，不包含具体温度数值
#   （温度数值属于工艺参数 Theta_i，见 ProcessParameters）
# ============================================================

class ThermalState(Enum):
    """
    对象受热作用后所处的热语义阶段，是一个有限的离散集合。
    不与"多少摄氏度"这种连续数值绑定——同样是 160℃ 加热 30 秒，
    对薄肉片可能已经 COOKED，对整块肉可能只是 PARTIALLY_COOKED，
    因此"实际达到的热语义状态"和"执行时设定的温度参数"必须分离表示。
    """
    UNHEATED = "unheated"              # 未经过任何加热
    HEATED = "heated"                 # 已加热但未必熟化（如爆香阶段的油）
    PARTIALLY_COOKED = "partially_cooked"  # 部分熟化
    COOKED = "cooked"                 # 已熟化
    OVERCOOKED = "overcooked"             # 过度受热
    COOLED = "cooled"                 # 熟化后经历了降温


# ============================================================
# 三、化学状态 S_i^chemical
#   表达调味、腌制、发酵、焦化等成分变化
# ============================================================

class ChemicalState(Enum):
    """对象在化学成分层面发生的变化，与物理形态、热历史相互独立"""
    UNSEASONED = "unseasoned"    # 未调味
    SEASONED = "seasoned"      # 已加入调味料并与之融合
    MARINATED = "marinated"     # 腌制入味
    FERMENTED = "fermented"     # 发酵
    CARAMELIZED = "caramelized"   # 焦糖化/褐变


# ============================================================
# 四、工艺状态 S_i^process
#   表达对象在整体烹饪流程中所处的阶段（不是动作）
# ============================================================

class ProcessState(Enum):
    """
    对象在整条工艺流程中的阶段标记，回答"这个对象现在处于流程的哪一步"，
    而不是"刚刚发生了什么动作"。
    例如 Cut() 这个动作执行后，对象进入 PREPARED 阶段——
    "Cut" 本身不是状态值，PREPARED 才是状态值。
    """
    UNPREPARED = "unprepared"          # 尚未进行任何预处理
    PREPARED = "prepared"             # 已完成切配等预处理
    MARINATED_READY = "marinated_ready"     # 已完成腌制，可进入下一步
    PRECOOKED = "precooked"            # 已完成预熟处理（如爆香后的油体系）
    FINISHED = "finished"             # 整道菜/该对象已完成，流程终点


# ============================================================
# 五、四维状态聚合 S_i = (S_phy, S_thermal, S_chemical, S_process)
#   四个维度互相独立，同一语义值不会出现在多个维度中
# ============================================================

@dataclass(frozen=True)
class CookingState:
    """
    S_i = (S_phy, S_thermal, S_chemical, S_process)：对象状态的四维聚合。
    四个维度分别建模为独立的枚举/数据类，任何一维的取值范围都不会
    与另一维重叠（例如 "Cooked" 只出现在 thermal，不会出现在 process）。
    """
    physical: PhysicalState
    thermal: ThermalState
    chemical: ChemicalState
    process: ProcessState


class StateDimension(Enum):
    """
    状态维度标识。StateTransition 用它来说明"这次转换作用于哪一维"，
    从而让同一个 StateTransition 类可以描述四种维度中的任意一种变化。
    """
    PHYSICAL = "physical"
    THERMAL = "thermal"
    CHEMICAL = "chemical"
    PROCESS = "process"


@dataclass(frozen=True)
class StateTransition:
    """
    S_i --A_i--> S_i' 的通用表达：一次动作对某一状态维度造成的取值变化。

    source/target 的取值类型随 dimension 变化：
      dimension=PHYSICAL -> source/target 通常是 Shape（形态变化最常见）
      dimension=THERMAL  -> source/target 是 ThermalState
      dimension=CHEMICAL -> source/target 是 ChemicalState
      dimension=PROCESS  -> source/target 是 ProcessState

    这里 source 字段目前只用于文档/校验目的（记录"预期从什么状态开始"），
    真正驱动状态变化的是 apply() 中使用的 target。
    用一个通用类统一表达四种维度的转换，避免出现大量
    "if action == Cut: shape = STRIP elif action == Heat: thermal = COOKED ..."
    这种按动作类型分支的写法——分支越多，新增一种动作就要改一次这个大 if。
    """
    dimension: StateDimension
    source: object
    target: object

    def apply(self, state: CookingState) -> CookingState:
        """
        将该转换应用到一个具体的 CookingState 上，返回一个新的 CookingState
        （CookingState 是 frozen，因此用 dataclasses.replace 生成新实例，
        不修改传入的 state）。
        """
        if self.dimension is StateDimension.PHYSICAL:
            # target 可能是完整的 PhysicalState，也可能只是 Shape 枚举值；
            # 后者是常见简写：只想改变形态，结构/尺寸保持不变。
            if isinstance(self.target, Shape):
                new_physical = replace(state.physical, shape=self.target)
            else:
                new_physical = self.target
            return replace(state, physical=new_physical)
        if self.dimension is StateDimension.THERMAL:
            return replace(state, thermal=self.target)
        if self.dimension is StateDimension.CHEMICAL:
            return replace(state, chemical=self.target)
        if self.dimension is StateDimension.PROCESS:
            return replace(state, process=self.target)
        raise ValueError(f"未知状态维度: {self.dimension}")


# ============================================================
# 六、烹饪对象 O_i = (M_i, W_i, S_i, A_i^intrinsic)
# ============================================================

@dataclass(frozen=True)
class Material:
    """
    M_i：对象所属类别。
    category 表示大类（如 "Meat"、"Vegetable"），name 表示具体名称
    （如 "Pork"、"GreenPepper"）——分层设计让 ObjectPattern 可以只按
    大类匹配（"任意肉类都可以切"），不必逐一列出具体食材名。
    """
    category: str
    name: str


@dataclass(frozen=True)
class Quantity:
    """W_i：对象数量信息，value 为数值，unit 为计量单位（如 g、ml、份）"""
    value: float
    unit: str


@dataclass(frozen=True)
class IntrinsicAttributes:
    """
    A_i^intrinsic：对象的固有属性，描述"这个对象本身是什么样"，
    不随切割、加热、调味等工艺过程改变（区别于 CookingState 里的动态状态）。
    extra 用于承载未预先枚举的自定义属性，避免为每个新属性都新增字段。
    """
    species: Optional[str] = None      # 品种（如猪种、辣椒品种）
    origin: Optional[str] = None       # 产地
    quality: Optional[str] = None      # 等级/品质
    freshness: Optional[str] = None     # 新鲜度
    extra: dict = field(default_factory=dict)


@dataclass
class CookingObject:
    """
    O_i = (M_i, W_i, S_i, A_i^intrinsic)：一个具体的烹饪对象
    （原始食材、加工中的中间产物，或最终成品）。

    这里不用 frozen=True：CookingObject 具有持续存在的身份（object_id），
    在流程中会经历状态变化，属于"随时间演化的实体"，而不是像
    Material/Quantity 那样"只要字段相同就等价"的值对象。
    """
    object_id: str
    material: Material
    quantity: Quantity
    state: CookingState
    intrinsic_attributes: IntrinsicAttributes

    def with_state(self, new_state: CookingState) -> "CookingObject":
        """
        返回一个状态被替换为 new_state 的新对象。
        不修改 self（保持"执行只是符号层面的转换"这一设计原则），
        调用方需要用返回值替换自己持有的引用。
        """
        return replace(self, state=new_state)


# ============================================================
# 七、动作模型 A = A_p ∪ A_c
# ============================================================

@dataclass(frozen=True)
class Action(ABC):
    """
    A = A_p ∪ A_c 的公共基类。
    继承关系在这里表达的是"是一种动作"（is-a），符合 ABC 的使用场景；
    不要与后面 ProcessHyperedge/FunctionTemplate/FunctionInstance 之间
    的"引用关系"（has-a）混淆——那些用组合而不是继承。
    """
    name: str


@dataclass(frozen=True)
class PrimitiveAction(Action):
    """
    A_p：执行体（人/机器人）可以直接执行、不可再分解的基础动作。
    本身不携带额外字段，只是把 Action 具体化为"叶子动作"这一类型标记。
    """
    pass


@dataclass(frozen=True)
class CompositeAction(Action):
    """
    A_c：复合动作，表达人类烹饪语义（如"炒""煮""腌"）。

    复合动作不是原子动作的数学加法（StirFry ≠ Heat + Stir 的简单求和），
    而是"这个复合动作在执行时会依次调用哪些原子动作"这一组织关系，
    因此用 sub_actions 显式保存一个有序序列，而不是用字符串拼接
    （例如绝不写成 "Heat + Stir" 这种不可编程解析的描述）。
    """
    sub_actions: tuple  # tuple[PrimitiveAction, ...]，保持顺序的调用序列

    def __str__(self) -> str:
        chain = " -> ".join(a.name for a in self.sub_actions)
        return f"{self.name}[{chain}]"


# 常用原子动作实例（属于动作词表本身，不代表任何具体菜谱，
# 仅供后续组合出 CompositeAction 时引用，避免每次都重新构造 PrimitiveAction）
CUT = PrimitiveAction("Cut")
HEAT = PrimitiveAction("Heat")
MOVE = PrimitiveAction("Move")
STIR = PrimitiveAction("Stir")
ROTATE = PrimitiveAction("Rotate")
POUR = PrimitiveAction("Pour")
WAIT = PrimitiveAction("Wait")


# ============================================================
# 八、设备能力 D^cap 与设备实例 D^inst（必须分离）
#   模板只能引用 DeviceCapability；函数实例才能绑定 DeviceInstance
# ============================================================

@dataclass(frozen=True)
class DeviceCapability:
    """
    D_i^cap：函数模板要求的设备能力（如"具备切割能力"），
    只是一个能力标签，不指向任何具体设备——FunctionTemplate 只应该
    引用 DeviceCapability，绝不应该出现某个具体设备的名字或编号。
    """
    name: str


@dataclass
class DeviceInstance:
    """
    D_i^inst：具体设备实例，是某个真实存在、可被占用的设备
    （在函数实例阶段才会出现），携带它实际具备的一组能力。
    """
    device_id: str
    name: str
    capabilities: set  # set[DeviceCapability]

    def supports(self, required: frozenset) -> bool:
        """判断该设备的能力集合是否覆盖 required（模板要求的能力集合）"""
        return required.issubset(self.capabilities)


# ============================================================
# 九、工艺参数 Theta_i（执行时的控制变量，不是对象状态）
# ============================================================

@dataclass(frozen=True)
class ProcessParameters:
    """
    Theta_i：函数执行时下达给设备/执行体的控制变量，
    描述"要怎么做"，不描述"对象现在是什么状态"。

    例如 temperature_c=160 是"这一步要把温度控制在160度"这一指令，
    它和对象事后达到的 ThermalState.COOKED（对象已处于熟化语义状态）
    是完全不同层面的信息——同一个 160℃/30s 的参数，作用在薄片和
    整块食材上可能产生不同的 ThermalState 结果，因此两者不能合并存储。

    温度统一使用摄氏度，时间统一使用秒；custom 用于携带模板未预先
    枚举的自定义参数（对应 ParameterSpecification 中的 required/optional
    字段名可以是 custom 里的 key）。不适用的参数保持为 None。
    """
    temperature_c: Optional[float] = None  # 温度，摄氏度
    duration_s: Optional[float] = None    # 时长，秒
    speed: Optional[float] = None      # 速度（如搅拌/切割速度）
    amount: Optional[float] = None      # 数量类参数（如加料比例）
    custom: dict = field(default_factory=dict)


# ============================================================
# 十、输入模式 X_i 与输出模式 Y_i
#   函数模板不绑定具体对象，只描述"对象应满足什么模式"
# ============================================================

@dataclass(frozen=True)
class ObjectPattern:
    """
    X_i 的组成单元：数学上的 (M_i, S_i) 模式化表达。
    模板阶段并不知道也不需要知道具体是"哪一份猪肉"，只需要描述
    "输入必须是某个类别、处于某种状态的对象"——这正是模式（pattern）
    与具体值（value）的区别。每个字段为 None 表示该维度不作约束。
    """
    material_category: Optional[str] = None
    physical_shape: Optional[Shape] = None
    thermal: Optional[ThermalState] = None
    chemical: Optional[ChemicalState] = None
    process: Optional[ProcessState] = None

    def matches(self, obj: CookingObject) -> bool:
        """
        判断一个具体的 CookingObject 是否落在该模式描述的范围内。
        逐字段检查：只要某个约束字段被设置且与对象实际值不符，立即判定不匹配；
        全部约束字段都通过（或未设置）才返回 True。
        """
        if self.material_category is not None and obj.material.category != self.material_category:
            return False
        if self.physical_shape is not None and obj.state.physical.shape != self.physical_shape:
            return False
        if self.thermal is not None and obj.state.thermal != self.thermal:
            return False
        if self.chemical is not None and obj.state.chemical != self.chemical:
            return False
        if self.process is not None and obj.state.process != self.process:
            return False
        return True


@dataclass(frozen=True)
class OutputPattern:
    """
    Y_i = O_i'：输出对象相对输入对象的变化模式。

    数学上 O_i 已经是 (M_i, W_i, S_i, A_i) 的完整聚合，因此不需要
    再单独定义一套 Y_i=(O_i', S_i') ——那样会让状态被重复表达两次。
    这里改用"变化量"的思路：state_transitions 只描述"相对输入，
    哪些状态维度发生了什么变化"，具体的新对象由 FunctionInstance
    .instantiate_outputs() 在应用这些变化后统一构造出来。
    """
    material_category: Optional[str]        # 输出对象的类别；None 表示与输入相同
    state_transitions: tuple  # tuple[StateTransition, ...]，需要依次应用的状态变化
    preserve_quantity: bool = True             # 是否保留输入对象的数量信息
    preserve_intrinsic_attributes: bool = True  # 是否保留输入对象的固有属性


# ============================================================
# 十一、约束 C_i 与参数规格
# ============================================================

class Constraint(ABC):
    """
    C_i：函数执行的适用条件（抽象基类）。
    用抽象类而不是简单字符串描述约束，是因为约束通常需要"针对具体
    输入/参数做判断"这一行为（is_satisfied），而不只是一句人类可读文本；
    不同的具体约束（如温度范围约束、食材类别约束）各自实现判断逻辑。
    """

    @abstractmethod
    def is_satisfied(self, inputs: tuple, parameters: ProcessParameters) -> bool:
        """给定这次执行的具体输入对象和参数，判断该约束是否被满足"""
        raise NotImplementedError


@dataclass(frozen=True)
class ParameterSpecification:
    """
    Theta_i 的字段规格：约定该函数模板允许/要求使用哪些参数字段，
    而不是直接约束参数的取值范围（取值范围留给 Constraint 处理）。
    required_fields 未全部提供时，视为该次调用的参数不完整。
    """
    required_fields: frozenset
    optional_fields: frozenset = frozenset()

    def validate(self, parameters: ProcessParameters) -> bool:
        """
        检查参数对象是否提供了全部必需字段。
        先收集 ProcessParameters 中非 None 的固定字段名，再并入 custom
        字典的 key，得到"本次实际提供了哪些参数名"的集合，
        最后判断 required_fields 是否是它的子集。
        """
        provided = {
            f for f in ("temperature_c", "duration_s", "speed", "amount")
            if getattr(parameters, f) is not None
        }
        provided |= set(parameters.custom.keys())
        return self.required_fields.issubset(provided)


# ============================================================
# 十二、工艺超边 e_i
#   超边是知识超图中完整的工艺语义单元：多输入 + 一个动作概念 + 多输出
#   （区别于普通二元边，且只表达知识层面的概念，不绑定具体对象/设备/参数）
# ============================================================

@dataclass(frozen=True)
class ProcessHyperedge:
    """
    e_i：知识超图 H 中的一条超边，表达例如
        {Pork} + Cut -> {PorkStrip}
    这样"多个输入概念 + 一个动作概念 -> 多个输出概念"的语义关系。

    与普通图中的二元边不同，超边天然支持多输入、多输出，
    因此 input_concepts/output_concepts 都是元组而非单个字符串。
    这里存放的都是"概念"（字符串标识），是知识层面的抽象描述，
    不涉及具体是哪一份食材、用哪台设备、用了多少参数——
    那些属于 FunctionInstance 阶段才确定的内容。
    """
    edge_id: str
    name: str
    input_concepts: tuple      # tuple[str, ...]，参与该工艺关系的输入概念
    action_concept: str        # 该关系对应的动作概念名称
    output_concepts: tuple     # tuple[str, ...]，产出的输出概念
    device_capability_concepts: tuple = ()  # 涉及的设备能力概念（可选）
    parameter_concepts: tuple = ()      # 涉及的参数概念（可选）
    condition_concepts: tuple = ()      # 涉及的适用条件概念（可选）


# ============================================================
# 十三、函数模板 F_i^template = (A_i, X_i, Y_i, D_i^cap, Theta_i, C_i)
#   表达可复用的抽象知识：不绑定具体输入对象、具体设备、具体参数值。
#   通过 __call__ 实现 F_i^template --instantiate--> f_i 的函数式映射。
# ============================================================

@dataclass(frozen=True)
class FunctionTemplate:
    """
    F_i^template = (A_i, X_i, Y_i, D_i^cap, Theta_i, C_i)：
    可复用的抽象工艺知识，例如"切割"这个模板可以被无数道菜复用。

    数学字段对应：
        A_i       -> action                    动作类型
        X_i       -> input_patterns             输入模式（不是具体对象）
        Y_i       -> output_patterns            输出模式（不是具体对象）
        D_i^cap   -> required_capabilities      所需设备能力（不是具体设备）
        Theta_i   -> parameter_specification    参数规格（不是具体参数值）
        C_i       -> constraints                适用条件

    frozen=True：模板一旦定义就是不可变的知识单元，不会因某次具体
    执行而被修改；同一个模板可以被安全地反复调用（见 __call__）。
    """
    template_id: str
    name: str
    action: Action
    input_patterns: tuple  # tuple[ObjectPattern, ...]
    output_patterns: tuple  # tuple[OutputPattern, ...]
    required_capabilities: frozenset  # frozenset[DeviceCapability]
    parameter_specification: ParameterSpecification
    constraints: tuple = ()  # tuple[Constraint, ...]

    def matches_inputs(self, inputs: tuple) -> bool:
        """
        检查一组具体输入对象是否满足模板的输入模式。
        按位置逐一对应：第 i 个输入对象必须满足第 i 个 ObjectPattern；
        数量不一致直接判定不匹配。
        """
        if len(inputs) != len(self.input_patterns):
            return False
        return all(p.matches(o) for p, o in zip(self.input_patterns, inputs))

    def __call__(
        self,
        source_hyperedge: ProcessHyperedge,
        inputs: tuple,
        devices: tuple,
        parameters: ProcessParameters,
        instance_id: str,
        runtime_constraints: tuple = (),
    ) -> "FunctionInstance":
        """
        F_i^template --instantiate--> f_i：模板到实例的函数式映射。

        模板本身只是"知识定义"，不产生任何具体对象；
        通过 __call__ 把模板当作一个"函数"来调用（传入这一次具体的
        超边来源、输入对象、设备、参数），得到的返回值是一个全新的
        FunctionInstance —— 即数学上的一次具体绑定 f_i。
        绑定完成后立刻计算 outputs（Y_i），因为"输入确定了，输出模式
        也确定了，输出对象自然可以确定"，不需要额外的一步触发。

        注意：FunctionTemplate 和 FunctionInstance 是两个独立的类，
        这里只是"用模板生产实例"，模板本身不会被这次调用改变。
        """
        instance = FunctionInstance(
            instance_id=instance_id,
            source_hyperedge=source_hyperedge,
            template=self,
            inputs=inputs,
            devices=devices,
            parameters=parameters,
            runtime_constraints=runtime_constraints,
        )
        instance.outputs = instance.instantiate_outputs()
        return instance


# ============================================================
# 十四、函数实例 f_i = (e_i, F_i^template, X_i, D_i^inst, Theta_i, C_i, Y_i)
#   模板的一次具体绑定。执行仅表示符号层面的对象转换，
#   不进行真实物理/化学/热力学模拟。
# ============================================================

@dataclass
class FunctionInstance:
    """
    f_i = (e_i, F_i^template, X_i, D_i^inst, Theta_i, C_i, Y_i)：
    模板的一次具体绑定，代表菜谱中实际发生的一步操作。

    数学字段对应：
        e_i               -> source_hyperedge   来源超边，保证与知识超图的映射关系
        F_i^template      -> template            所调用的抽象模板
        X_i               -> inputs              具体输入对象
        D_i^inst          -> devices             具体设备实例
        Theta_i           -> parameters          具体参数取值
        C_i               -> runtime_constraints 该实例特有的运行时约束
        Y_i               -> outputs             具体输出对象

    这里不用 frozen：outputs 在构造完成后由 instantiate_outputs()
    计算并回填（见 FunctionTemplate.__call__），需要可写。

    注意：本类的所有方法只做符号层面的匹配/推导，不进行任何真实的
    物理、化学或热力学计算——例如 instantiate_outputs() 只是按照
    模板里预先定义好的 StateTransition 更新状态枚举值，不会计算
    "实际温度""实际含水率"之类的物理量。
    """
    instance_id: str
    source_hyperedge: ProcessHyperedge
    template: FunctionTemplate
    inputs: tuple  # tuple[CookingObject, ...]
    devices: tuple  # tuple[DeviceInstance, ...]
    parameters: ProcessParameters
    runtime_constraints: tuple = ()  # tuple[Constraint, ...]
    outputs: tuple = ()  # tuple[CookingObject, ...]

    def validate_inputs(self) -> bool:
        """X_i 是否满足模板声明的输入模式（委托给 FunctionTemplate.matches_inputs）"""
        return self.template.matches_inputs(self.inputs)

    def validate_devices(self) -> bool:
        """
        D_i^inst 是否满足模板要求的 D_i^cap。
        先把这次绑定的所有设备的能力取并集（允许多台设备协同满足要求），
        再检查模板要求的能力集合是否是这个并集的子集。
        """
        combined_caps = set()
        for device in self.devices:
            combined_caps |= device.capabilities
        return self.template.required_capabilities.issubset(combined_caps)

    def validate_parameters(self) -> bool:
        """Theta_i 是否满足模板的参数规格（委托给 ParameterSpecification.validate）"""
        return self.template.parameter_specification.validate(self.parameters)

    def validate_constraints(self) -> bool:
        """
        C_i 是否全部满足。
        约束来源有两处：模板本身携带的通用约束（constraints）
        和这次绑定特有的运行时约束（runtime_constraints），
        两者合并后逐一调用 is_satisfied 校验。
        """
        all_constraints = tuple(self.template.constraints) + tuple(self.runtime_constraints)
        return all(c.is_satisfied(self.inputs, self.parameters) for c in all_constraints)

    def instantiate_outputs(self) -> tuple:
        """
        Y_i 的生成过程：把模板的每一个 OutputPattern 应用到对应的输入对象上，
        得到具体的输出对象。

        对每个 output_pattern（按下标 index 与 inputs 对应）：
          1. 取 inputs[index] 作为该输出的"基准对象"（若输出数量多于输入，
             越界时退化为复用 inputs[0]，即多个输出可能共享同一来源对象）；
          2. 依次应用 output_pattern.state_transitions 中的每一步状态变化，
             得到新的 CookingState；
          3. 按 output_pattern 的声明决定类别/数量/固有属性是否沿用输入对象，
             还是替换为输出模式指定的新值；
          4. 用一个新的 object_id（实例 id + 序号）构造出全新的 CookingObject，
             不修改任何输入对象本身。

        这一步只是"把模式套用到具体对象上"的符号推导，
        不代表任何真实的烹饪过程模拟。
        """
        outputs = []
        for index, out_pattern in enumerate(self.template.output_patterns):
            base = self.inputs[index] if index < len(self.inputs) else self.inputs[0]

            # 依次应用该输出模式声明的所有状态变化
            new_state = base.state
            for transition in out_pattern.state_transitions:
                new_state = transition.apply(new_state)

            # 输出对象的类别：若模式指定了新类别就使用新类别，否则沿用输入类别
            new_material = (
                Material(category=out_pattern.material_category, name=out_pattern.material_category)
                if out_pattern.material_category is not None
                else base.material
            )
            # 数量与固有属性是否保留，由 OutputPattern 的两个布尔字段决定
            new_quantity = base.quantity if out_pattern.preserve_quantity else Quantity(0.0, base.quantity.unit)
            new_attrs = (
                base.intrinsic_attributes
                if out_pattern.preserve_intrinsic_attributes
                else IntrinsicAttributes()
            )

            outputs.append(
                CookingObject(
                    object_id=f"{self.instance_id}_out{index}",
                    material=new_material,
                    quantity=new_quantity,
                    state=new_state,
                    intrinsic_attributes=new_attrs,
                )
            )
        return tuple(outputs)


# ============================================================
# 十五、知识超图 H：只表达知识结构，不负责执行
# ============================================================

@dataclass
class CookingHypergraph:
    """
    H：由概念节点和工艺超边构成的烹饪知识超图，是整条映射链
    H -> {e_i} -> {F_i^template} -> {f_i} -> R 的起点。

    这个类只负责存储和检索知识结构（节点、超边），
    刻意不提供任何"执行""调度"相关的方法——执行相关的逻辑属于
    FunctionTemplate/FunctionInstance/RecipeExecutionGraph，
    知识超图本身只是一份静态的知识库。
    """
    nodes: dict = field(default_factory=dict)       # dict[str, object]，概念节点
    hyperedges: dict = field(default_factory=dict)  # dict[str, ProcessHyperedge]

    def add_node(self, node_id: str, node: object) -> None:
        """添加一个知识节点（可以是概念名字符串、Material 等任意知识对象）"""
        self.nodes[node_id] = node

    def add_hyperedge(self, edge: ProcessHyperedge) -> None:
        """添加一条工艺超边 e_i，以其 edge_id 为键存入"""
        self.hyperedges[edge.edge_id] = edge

    def get_hyperedge(self, edge_id: str) -> ProcessHyperedge:
        """按 id 取出一条已注册的超边"""
        return self.hyperedges[edge_id]


# ============================================================
# 十六、菜谱执行图 R = ({f_i}, E_s, E_d, E_r, E_c)
#   四类关系分别用有语义的类表达，而不是无类型的字符串元组
# ============================================================

@dataclass(frozen=True)
class StateFlowEdge:
    """
    E_s：状态/对象传递关系。
    表示 source_function 产生的某些输出对象被 target_function 用作输入，
    transferred_object_ids 记录具体是哪些对象（对应 object_id）被传递，
    这样即便一个函数实例有多个输出，也能精确表达"传递的是哪一个"。
    """
    source_function: str
    target_function: str
    transferred_object_ids: tuple  # tuple[str, ...]


@dataclass(frozen=True)
class DependencyEdge:
    """
    E_d：工艺依赖关系，表示 predecessor 必须先于 successor 执行。
    这类关系通常来自动作层面的先后要求（如"必须先切后腌"），
    独立于 StateFlowEdge——即便两个函数实例之间没有直接的对象传递，
    也可能存在这种先后约束（如共享同一设备必须排队使用）。
    """
    predecessor: str
    successor: str


@dataclass(frozen=True)
class ResourceEdge:
    """
    E_r：(f_i, uses, D_j^inst) 关系，表示某个函数实例占用了某个具体设备实例。
    relation 默认为 "uses"，保留为字段是为了允许未来表达其他资源关系谓词
    （如 "reserves"、"shares"）而不需要新增一个类。
    """
    function_instance: str
    device_instance: str
    relation: str = "uses"


@dataclass(frozen=True)
class ConstraintEdge:
    """
    E_c：约束关系，把一个 Constraint 对象关联到某个具体函数实例上。
    与 FunctionTemplate.constraints（模板级、对所有实例通用的约束）不同，
    这里表达的是"这个执行图里，这一个函数实例额外需要满足什么条件"，
    是执行图层面的信息，因此单独用一类边来承载。
    """
    function_instance: str
    constraint: Constraint


@dataclass
class RecipeExecutionGraph:
    """
    R = ({f_i}, E_s, E_d, E_r, E_c)：菜谱执行图，
    是整条映射链 H -> {e_i} -> {F_i^template} -> {f_i} -> R 的终点，
    把一组函数实例和四类关系汇总成一个完整的、可分析的执行流程。

    四类关系分别用 StateFlowEdge/DependencyEdge/ResourceEdge/ConstraintEdge
    这四个有明确字段结构的类表达，而不是塞进无类型的字符串元组
    （如 ("f1", "uses", "Knife01")），这样后续如果要做校验、可视化
    或分析，能直接访问具体字段，而不必解析字符串。

    本类只负责聚合数据结构，不实现调度器或机器人控制逻辑。
    """
    functions: dict = field(default_factory=dict)  # dict[str, FunctionInstance]
    state_edges: list = field(default_factory=list)       # list[StateFlowEdge]
    dependency_edges: list = field(default_factory=list)  # list[DependencyEdge]
    resource_edges: list = field(default_factory=list)    # list[ResourceEdge]
    constraint_edges: list = field(default_factory=list)  # list[ConstraintEdge]

    def add_function(self, function: FunctionInstance) -> None:
        """将一个函数实例 f_i 加入执行图，以其 instance_id 为键"""
        self.functions[function.instance_id] = function

    def add_state_edge(self, edge: StateFlowEdge) -> None:
        """添加一条状态/对象传递关系 E_s"""
        self.state_edges.append(edge)

    def add_dependency_edge(self, edge: DependencyEdge) -> None:
        """添加一条工艺依赖关系 E_d"""
        self.dependency_edges.append(edge)

    def add_resource_edge(self, edge: ResourceEdge) -> None:
        """添加一条资源关系 E_r"""
        self.resource_edges.append(edge)

    def add_constraint_edge(self, edge: ConstraintEdge) -> None:
        """添加一条约束关系 E_c"""
        self.constraint_edges.append(edge)


# ============================================================
# 十七、通用结构演示
#   仅用于证明各类之间能够正确连接（H -> e_i -> F^template -> f_i -> R），
#   全部使用抽象命名（generic_*），不代表任何具体菜谱案例。
# ============================================================

@dataclass(frozen=True)
class AlwaysSatisfiedConstraint(Constraint):
    """
    占位约束实现：始终返回 True。
    仅用于演示 Constraint 这个抽象类可以被具体子类实例化并接入
    FunctionTemplate/FunctionInstance/ConstraintEdge，
    不代表任何真实的烹饪约束规则。
    """
    description: str = "generic constraint"

    def is_satisfied(self, inputs: tuple, parameters: ProcessParameters) -> bool:
        return True


if __name__ == "__main__":
    # ------------------------------------------------------------
    # 1. H：构建一个知识超图，加入一条超边 e1
    #    （只用抽象概念名 "GenericMaterial"/"GenericAction"，
    #    证明 CookingHypergraph 能正确存储节点和超边）
    # ------------------------------------------------------------
    generic_hypergraph = CookingHypergraph()
    generic_hyperedge = ProcessHyperedge(
        edge_id="e1",
        name="GenericTransformEdge",
        input_concepts=("GenericMaterial",),
        action_concept="GenericAction",
        output_concepts=("GenericTransformedMaterial",),
        device_capability_concepts=("GenericCapability",),
    )
    generic_hypergraph.add_node("GenericMaterial", Material("GenericCategory", "GenericMaterial"))
    generic_hypergraph.add_hyperedge(generic_hyperedge)

    # ------------------------------------------------------------
    # 2. F_i^template：与超边对应的函数模板。
    #    只描述"输入必须是 WHOLE 形态的 GenericCategory 对象"这一模式，
    #    以及"输出应发生 WHOLE->STRIP、UNPREPARED->PREPARED 两个状态变化"，
    #    完全不涉及具体是哪个对象、哪台设备。
    # ------------------------------------------------------------
    generic_action = PrimitiveAction("GenericAction")
    generic_template = FunctionTemplate(
        template_id="T1",
        name="GenericTemplate",
        action=generic_action,
        input_patterns=(ObjectPattern(material_category="GenericCategory", physical_shape=Shape.WHOLE),),
        output_patterns=(
            OutputPattern(
                material_category="GenericCategory",
                state_transitions=(
                    StateTransition(StateDimension.PHYSICAL, Shape.WHOLE, Shape.STRIP),
                    StateTransition(StateDimension.PROCESS, ProcessState.UNPREPARED, ProcessState.PREPARED),
                ),
            ),
        ),
        required_capabilities=frozenset({DeviceCapability("GenericCapability")}),
        parameter_specification=ParameterSpecification(required_fields=frozenset()),
        constraints=(AlwaysSatisfiedConstraint(),),
    )

    # ------------------------------------------------------------
    # 3. X_i / D_i^inst：这次具体执行所用的输入对象和设备实例，
    #    到这一步才第一次出现"具体的"东西（obj1、dev1）。
    # ------------------------------------------------------------
    generic_input = CookingObject(
        object_id="obj1",
        material=Material("GenericCategory", "GenericMaterial"),
        quantity=Quantity(100.0, "g"),
        state=CookingState(
            physical=PhysicalState(shape=Shape.WHOLE, structure=Structure.SOLID),
            thermal=ThermalState.UNHEATED,
            chemical=ChemicalState.UNSEASONED,
            process=ProcessState.UNPREPARED,
        ),
        intrinsic_attributes=IntrinsicAttributes(quality="generic"),
    )

    generic_device = DeviceInstance(
        device_id="dev1",
        name="GenericDevice",
        capabilities={DeviceCapability("GenericCapability")},
    )

    # ------------------------------------------------------------
    # 4. f_i = F_i^template(e_i, X_i, D_i^inst, Theta_i)：
    #    调用模板（函数式映射 __call__）生成本次的函数实例，
    #    outputs 已经在 __call__ 内部通过 instantiate_outputs() 计算好。
    # ------------------------------------------------------------
    generic_function_instance = generic_template(
        source_hyperedge=generic_hyperedge,
        inputs=(generic_input,),
        devices=(generic_device,),
        parameters=ProcessParameters(),
        instance_id="f1",
    )

    # 四项合法性校验分别对应 X_i、D_i^inst、Theta_i、C_i 四个维度
    print("输入合法性 validate_inputs:", generic_function_instance.validate_inputs())
    print("设备合法性 validate_devices:", generic_function_instance.validate_devices())
    print("参数合法性 validate_parameters:", generic_function_instance.validate_parameters())
    print("约束合法性 validate_constraints:", generic_function_instance.validate_constraints())
    # 应可见输出对象的 shape 已变为 STRIP、process 已变为 PREPARED
    print("输出对象 outputs:", generic_function_instance.outputs)

    # ------------------------------------------------------------
    # 5. R：把函数实例和四类关系汇总为菜谱执行图。
    #    这里虚构了一个"f2"仅用于演示 E_s（f1 的输出流向 f2）
    #    和 E_d（f1 必须先于 f2）这两类关系的表达方式，
    #    f2 本身并未真正构造为 FunctionInstance——
    #    重点是展示关系类的字段结构，而不是补全一个完整流程。
    # ------------------------------------------------------------
    generic_graph = RecipeExecutionGraph()
    generic_graph.add_function(generic_function_instance)
    generic_graph.add_resource_edge(ResourceEdge("f1", "dev1"))
    generic_graph.add_constraint_edge(ConstraintEdge("f1", AlwaysSatisfiedConstraint()))
    generic_graph.add_state_edge(
        StateFlowEdge("f1", "f2", tuple(o.object_id for o in generic_function_instance.outputs))
    )
    generic_graph.add_dependency_edge(DependencyEdge("f1", "f2"))

    print("\n菜谱执行图 R:")
    print("  functions        :", list(generic_graph.functions.keys()))
    print("  state_edges  E_s :", generic_graph.state_edges)
    print("  dependency_edges E_d :", generic_graph.dependency_edges)
    print("  resource_edges   E_r :", generic_graph.resource_edges)
    print("  constraint_edges E_c :", generic_graph.constraint_edges)
