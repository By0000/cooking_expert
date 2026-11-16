"""
recipe_loader.py —— 将符合 recipe_extraction_schema.json 的抽取结果
（大模型输出的 JSON）转换为 cooking_functional_model.py 中定义的
Python 对象（CookingObject / ProcessHyperedge / FunctionInstance /
RecipeExecutionGraph）。

使用方式：
    大模型按照 recipe_extraction_schema.json 的约束，从菜谱文本中
    抽取出一份 JSON，本文件的 load_recipe() 把这份 JSON 加载为
    可直接使用的 Python 对象图。
"""

from __future__ import annotations

from dataclasses import dataclass

from cooking_functional_model import (
    Action,
    ChemicalState,
    ConstraintEdge,
    Constraint,
    CookingHypergraph,
    CookingObject,
    CookingState,
    DependencyEdge,
    DeviceCapability,
    DeviceInstance,
    FunctionInstance,
    FunctionTemplate,
    IntrinsicAttributes,
    Material,
    ObjectPattern,
    OutputPattern,
    ParameterSpecification,
    PhysicalState,
    PrimitiveAction,
    CompositeAction,
    ProcessHyperedge,
    ProcessParameters,
    ProcessState,
    Quantity,
    RecipeExecutionGraph,
    ResourceEdge,
    Shape,
    Size,
    StateDimension,
    StateFlowEdge,
    StateTransition,
    Structure,
    ThermalState,
)


@dataclass(frozen=True)
class TextConstraint(Constraint):
    """
    抽取阶段的约束通常只是一句自然语言描述（如 "temperature >= 150C"），
    还没有被形式化为可编程判断的具体规则。用这个类把文本包装成
    Constraint 的合法子类，以便接入 ConstraintEdge / FunctionTemplate；
    is_satisfied 恒定返回 True，实际校验逻辑留给后续人工/规则引擎补全。
    """
    description: str

    def is_satisfied(self, inputs: tuple, parameters: ProcessParameters) -> bool:
        return True


def _build_size(data) -> "Size | None":
    """Size 字段可能整体缺失（None），也可能部分维度缺失"""
    if data is None:
        return None
    return Size(
        length_mm=data.get("length_mm"),
        width_mm=data.get("width_mm"),
        thickness_mm=data.get("thickness_mm"),
    )


def _build_physical_state(data: dict) -> PhysicalState:
    return PhysicalState(
        shape=Shape(data["shape"]),
        structure=Structure(data["structure"]),
        size=_build_size(data.get("size")),
    )


def _build_cooking_state(data: dict) -> CookingState:
    return CookingState(
        physical=_build_physical_state(data["physical"]),
        thermal=ThermalState(data["thermal"]),
        chemical=ChemicalState(data["chemical"]),
        process=ProcessState(data["process"]),
    )


def _build_intrinsic_attributes(data: dict) -> IntrinsicAttributes:
    return IntrinsicAttributes(
        species=data.get("species"),
        origin=data.get("origin"),
        quality=data.get("quality"),
        freshness=data.get("freshness"),
        extra=data.get("extra", {}),
    )


def _build_cooking_object(data: dict) -> CookingObject:
    return CookingObject(
        object_id=data["object_id"],
        material=Material(data["material"]["category"], data["material"]["name"]),
        quantity=Quantity(data["quantity"]["value"], data["quantity"]["unit"]),
        state=_build_cooking_state(data["state"]),
        intrinsic_attributes=_build_intrinsic_attributes(data["intrinsic_attributes"]),
    )


def _build_action(data: dict) -> Action:
    if data["kind"] == "composite":
        sub_actions = tuple(PrimitiveAction(name) for name in data.get("sub_actions", []))
        return CompositeAction(data["name"], sub_actions)
    return PrimitiveAction(data["name"])


def _build_device_instance(data: dict) -> DeviceInstance:
    return DeviceInstance(
        device_id=data["device_id"],
        name=data["name"],
        capabilities={DeviceCapability(c["name"]) for c in data["capabilities"]},
    )


def _build_process_parameters(data: dict) -> ProcessParameters:
    return ProcessParameters(
        temperature_c=data.get("temperature_c"),
        duration_s=data.get("duration_s"),
        speed=data.get("speed"),
        amount=data.get("amount"),
        custom=data.get("custom", {}),
    )


def _build_state_transition(data: dict) -> StateTransition:
    """
    JSON 里 source/target 是字符串，需要按 dimension 映射回对应的枚举类型
    （PHYSICAL 维度这里只处理 Shape 这一常见情形，与
    cooking_functional_model.StateTransition.apply 的实现保持一致）。
    """
    dimension = StateDimension(data["dimension"])
    enum_by_dimension = {
        StateDimension.PHYSICAL: Shape,
        StateDimension.THERMAL: ThermalState,
        StateDimension.CHEMICAL: ChemicalState,
        StateDimension.PROCESS: ProcessState,
    }
    enum_cls = enum_by_dimension[dimension]
    return StateTransition(
        dimension=dimension,
        source=enum_cls(data["source"]),
        target=enum_cls(data["target"]),
    )


def _build_process_hyperedge(data: dict) -> ProcessHyperedge:
    return ProcessHyperedge(
        edge_id=data["edge_id"],
        name=data["name"],
        input_concepts=tuple(data["input_concepts"]),
        action_concept=data["action_concept"],
        output_concepts=tuple(data["output_concepts"]),
        device_capability_concepts=tuple(data.get("device_capability_concepts", ())),
        parameter_concepts=tuple(data.get("parameter_concepts", ())),
        condition_concepts=tuple(data.get("condition_concepts", ())),
    )


def _build_function_instance(
    data: dict,
    objects_by_id: dict,
    hyperedges_by_id: dict,
    declared_object_ids: frozenset,
) -> FunctionInstance:
    """
    抽取阶段的 JSON 没有单独区分"模板"和"实例"——每个 function 条目
    直接携带 action/输入模式所需的全部信息。这里现场为它临时搭建一个
    FunctionTemplate（input_patterns 按输入对象的当前状态原样生成，
    output_patterns 用 expected_state_transitions 描述变化），
    再调用该模板生成真正的 FunctionInstance，从而复用
    cooking_functional_model.py 里已经实现好的 instantiate_outputs 逻辑，
    不必重复编写一套状态推导代码。
    """
    inputs = tuple(objects_by_id[oid] for oid in data["inputs"])
    devices = tuple(_build_device_instance(d) for d in data["devices"])
    parameters = _build_process_parameters(data["parameters"])
    action = _build_action(data["action"])
    transitions = tuple(_build_state_transition(t) for t in data.get("expected_state_transitions", []))
    constraints = tuple(TextConstraint(c) for c in data.get("constraints", []))

    input_patterns = tuple(
        ObjectPattern(
            material_category=obj.material.category,
            physical_shape=obj.state.physical.shape,
            thermal=obj.state.thermal,
            chemical=obj.state.chemical,
            process=obj.state.process,
        )
        for obj in inputs
    )
    output_ids = data["output_ids"]
    output_patterns = tuple(
        OutputPattern(material_category=None, state_transitions=transitions)
        for _ in output_ids
    )
    device_capabilities = frozenset(
        capability for device in devices for capability in device.capabilities
    )

    template = FunctionTemplate(
        template_id=f"{data['instance_id']}_template",
        name=action.name,
        action=action,
        input_patterns=input_patterns,
        output_patterns=output_patterns,
        required_capabilities=device_capabilities,
        parameter_specification=ParameterSpecification(required_fields=frozenset()),
        constraints=constraints,
    )

    instance = template(
        source_hyperedge=hyperedges_by_id[data["hyperedge_id"]],
        inputs=inputs,
        devices=devices,
        parameters=parameters,
        instance_id=data["instance_id"],
    )
    # output_id 若已在 JSON 的 objects 数组中被完整声明（如多输入合并生成的
    # 成品，material/quantity 无法由单一输入模式推导），则该声明才是权威数据，
    # 直接采用，不用 instantiate_outputs() 自动推导的结果覆盖；
    # 否则（output_id 只是一个新的中间产物 id，未被预先声明）沿用旧逻辑，
    # 用 instantiate_outputs() 推导出的对象重命名后注册。
    renamed_outputs = []
    for output_id, obj in zip(output_ids, instance.outputs):
        if output_id in declared_object_ids:
            renamed = objects_by_id[output_id]
        else:
            renamed = CookingObject(
                object_id=output_id,
                material=obj.material,
                quantity=obj.quantity,
                state=obj.state,
                intrinsic_attributes=obj.intrinsic_attributes,
            )
            objects_by_id[output_id] = renamed
        renamed_outputs.append(renamed)
    instance.outputs = tuple(renamed_outputs)
    return instance


def load_recipe(data: dict) -> RecipeExecutionGraph:
    """
    将符合 recipe_extraction_schema.json 的字典（例如由
    json.loads(大模型输出的 JSON 文本) 得到）转换为一个完整的
    RecipeExecutionGraph，可直接用于后续的校验、分析或展示。
    """
    objects_by_id = {obj["object_id"]: _build_cooking_object(obj) for obj in data["objects"]}
    hyperedges_by_id = {e["edge_id"]: _build_process_hyperedge(e) for e in data["hyperedges"]}
    declared_object_ids = frozenset(objects_by_id.keys())

    graph = RecipeExecutionGraph()
    for func_data in data["functions"]:
        instance = _build_function_instance(func_data, objects_by_id, hyperedges_by_id, declared_object_ids)
        graph.add_function(instance)

    for e in data["state_edges"]:
        graph.add_state_edge(
            StateFlowEdge(e["source_function"], e["target_function"], tuple(e["transferred_object_ids"]))
        )
    for e in data["dependency_edges"]:
        graph.add_dependency_edge(DependencyEdge(e["predecessor"], e["successor"]))
    for e in data["resource_edges"]:
        graph.add_resource_edge(
            ResourceEdge(e["function_instance"], e["device_instance"], e.get("relation", "uses"))
        )
    for e in data["constraint_edges"]:
        graph.add_constraint_edge(
            ConstraintEdge(e["function_instance"], TextConstraint(e["constraint"]))
        )

    return graph
