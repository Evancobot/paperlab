"""统计过程注册表：@procedure 装饰器 + 参数 schema，UI 对话框由 schema 自动生成。

一个过程一个文件，声明参数即可省掉几百行界面代码（计划第 6 节）。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

# 参数类型 -> 对话框控件的映射在 ui/dialogs 完成
PARAM_COLUMN = "column"
PARAM_COLUMNS = "columns"
PARAM_CHOICE = "choice"
PARAM_NUMBER = "number"
PARAM_BOOL = "bool"


@dataclass
class ParamSpec:
    key: str
    label: str
    ptype: str
    required: bool = True
    default: Any = None
    choices: list[str] = field(default_factory=list)
    help_text: str = ""


@dataclass
class ProcedureSpec:
    key: str
    name: str
    params: list[ParamSpec]
    func: Callable
    group: str = "常用"

    def schema(self) -> dict:
        return {
            "key": self.key,
            "name": self.name,
            "group": self.group,
            "params": [
                {
                    "key": p.key, "label": p.label, "type": p.ptype,
                    "required": p.required, "default": p.default,
                    "choices": p.choices, "help": p.help_text,
                }
                for p in self.params
            ],
        }


_REGISTRY: dict[str, ProcedureSpec] = {}


def procedure(key: str, name: str, params: list[ParamSpec], group: str = "常用"):
    def deco(func: Callable) -> Callable:
        if key in _REGISTRY:
            raise ValueError(f"统计过程已注册: {key}")
        _REGISTRY[key] = ProcedureSpec(key=key, name=name, params=params,
                                       func=func, group=group)
        func.spec = _REGISTRY[key]
        return func
    return deco


def get_procedure(key: str) -> ProcedureSpec:
    return _REGISTRY[key]


def all_procedures() -> list[ProcedureSpec]:
    return list(_REGISTRY.values())


def run_procedure(key: str, dataset, arguments: dict):
    spec = _REGISTRY[key]
    return spec.func(dataset, arguments)
