# 警戒值公式化 — 设计文档

日期：2026-07-04

## 概述

将警戒值功能从"固定整数阈值"改为"基于固定行总数的计算公式"，支持实时动态计算。

## 现有行为

- 用户输入固定整数（如 `100`）作为警戒阈值
- `get_alert_threshold()` 返回 `int | None`
- `_compute_alert_cols()` 遍历固定行，比较 int(val) > threshold
- 每次录入后调用 `_update_alert_list()` + `_refresh_table()`

## 目标行为

- 用户输入公式后缀（如 `* 1.5 / 47 + 23`），`总数` 自动在前面补齐为 `总数 * 1.5 / 47 + 23`
- 公式计算结果实时跟随录入变化
- 非法公式显示 "公式错误"，不启用警戒

## 新增文件

### `core/formula_engine.py`

AST 安全公式解析器：

```
class FormulaEngine:
    def evaluate(formula: str, total: int) -> float | None
```

- 使用 `ast.parse(expr, mode='eval')` 解析
- 递归遍历 AST，白名单校验节点类型：`Constant`(数字)、`BinOp`(四则运算)、`UnaryOp`(负号)、`Name(id='总数')`
- 括号优先级由 AST 解析器自动处理，无需额外代码
- 将 `Name(id='总数')` 替换为 `Constant(value=total)`
- 编译修改后的 AST 并用 `eval` 求值
- 任何异常（解析失败、非法节点、除零）返回 `None`

## 修改文件

### `ui/input_bar.py`

- `alert_entry` → `formula_entry`，width 6 → 18
- 标签 `警戒值:` → `公式:`
- 新增 `formula_result_label`：公式输入框右侧，显示 `= 120`(蓝色) 或 `公式错误`(红色)
- `get_alert_threshold()` → `get_alert_threshold(total: int) -> float | None`
- 绑定 `<KeyRelease>` 实时计算并显示结果，同时通过 `on_formula_change` 回调刷新警戒
- 非固定行模式下 `formula_entry` 禁用（灰色），切换回固定行时恢复

### `ui/app.py`

- `_compute_alert_cols()` 改为接受 `total` 参数，调用 `self.input_bar.get_alert_threshold(total)`
- `_update_alert_list()` 改为接受 `total` 参数，阈值比较改用浮点 `float(val) > threshold`
- `_on_submit`、`_on_clear_row`、`_undo`、`_on_lock_toggle`、`_on_formula_change` 在现有逻辑末尾调用 `_update_formula_result()`
- 新增 `_on_formula_change()`：刷新警戒列 + 更新公式结果显示
- 新增 `_update_formula_result()`：取固定行合计，调 `get_alert_threshold(total)` 更新公式结果显示
- InputBar 构造新增 `on_formula_change` 回调参数

## 数据流

```
用户录入 → _on_submit → _refresh_table(alert_cols) → _update_alert_list(total)
                ↓
         _update_formula_result(total)
                ↓
         get_alert_threshold(total) → FormulaEngine.evaluate(formula, total)
                ↓
         formula_result_label 显示结果

用户编辑公式 → KeyRelease → _on_formula_change → _refresh_table(alert_cols)
                                              → _update_alert_list(total)
                                              → _update_formula_result(total)
```

## 边界情况

| 情况 | 行为 |
|------|------|
| 公式为空 | 不启用警戒，结果显示为空 |
| 公式语法错误 | 显示红色 `公式错误`，不启用警戒 |
| 非固定行模式 | 公式输入框可见但输入被忽略（或禁用以简化） |
| 合计为 0 | 公式正常求值（如 `0*0.8=0`），警戒不触发（值不 > 0） |
| 除零 | 返回 `None`，显示 `公式错误` |
| 浮点精度 | 使用 Python 原生 float，警戒比较用 `>` 即可 |
