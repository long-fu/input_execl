# 警戒值公式化 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 将警戒值从固定整数改为基于固定行合计的计算公式，支持实时动态计算

**Architecture:** 新增 FormulaEngine（AST 安全求值），修改 InputBar（公式输入 + 结果显示），修改 App（公式回调 + 浮点阈值）

**Tech Stack:** Python ast, tkinter

## Global Constraints

- 公式框只需输入后缀（如 `* 0.8`），`总数` 自动前置
- 非法公式显示红色 "公式错误"
- 非固定行模式下公式框禁用

---

### Task 1: 创建 FormulaEngine (core/formula_engine.py)

**Files:**
- Create: `core/formula_engine.py`

**Produces:** `FormulaEngine.evaluate(user_input: str, total: int) -> float | None`

- [ ] **Step 1: 创建文件**

```python
"""AST 安全公式解析器"""
import ast


class FormulaEngine:
    """安全的公式求值引擎 — 只允许四则运算和 总数 变量"""

    @staticmethod
    def evaluate(user_input: str, total: int) -> float | None:
        """求值公式后缀。

        user_input 如 '* 0.8'，自动前置 '总数 ' 构成完整表达式。
        返回计算结果，任何异常返回 None。
        """
        if not user_input.strip():
            return None

        full = f"总数 {user_input.strip()}"

        try:
            tree = ast.parse(full, mode="eval")
        except SyntaxError:
            return None

        if not FormulaEngine._is_safe(tree):
            return None

        try:
            code = compile(tree, "<formula>", "eval")
            return eval(code, {"__builtins__": {}}, {"总数": total})
        except Exception:
            return None

    @staticmethod
    def _is_safe(node) -> bool:
        """递归校验 AST 节点：仅允许数字、四则运算、负号、总数"""
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return True
        if isinstance(node, ast.BinOp):
            return FormulaEngine._is_safe(node.left) and FormulaEngine._is_safe(node.right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return FormulaEngine._is_safe(node.operand)
        if isinstance(node, ast.Name) and node.id == "总数":
            return True
        return False
```

- [ ] **Step 2: Commit**

---

### Task 2: 修改 InputBar — 公式输入 + 结果显示

**Files:**
- Modify: `ui/input_bar.py`

**Consumes:** `FormulaEngine.evaluate`

**Produces:** `get_alert_threshold(total)`, `formula_entry`, `formula_result_label`, `on_formula_change` 回调

- [ ] **Step 1: 修改构造器 — 新增 on_formula_change 参数**

`__init__(self, parent, on_submit, on_cell_change=None, on_lock_toggle=None, on_clear_row=None, on_undo=None, on_formula_change=None)`

改 "警戒值:" → "公式:"，alert_entry → formula_entry(width=18)，新增 result_label

```python
# 公式
tk.Label(self, text="公式:").pack(side=tk.LEFT, padx=(10, 2))
self.formula_entry = tk.Entry(self, width=18)
self.formula_entry.pack(side=tk.LEFT, padx=(0, 5))
self.formula_entry.bind("<KeyRelease>", self._on_formula_key)

# 公式结果
self._formula_result = tk.Label(self, text="", fg="#0066cc")
self._formula_result.pack(side=tk.LEFT, padx=(0, 10))
```

- [ ] **Step 2: 新增 _on_formula_key 和 _update_formula_result**

```python
def _on_formula_key(self, event=None):
    """公式编辑时实时更新结果"""
    if self._on_formula_change:
        self._on_formula_change()

def set_formula_result(self, text: str, is_error: bool = False):
    """设置公式结果显示"""
    self._formula_result.config(
        text=text,
        fg="#cc0000" if is_error else "#0066cc",
    )
```

- [ ] **Step 3: 修改 get_alert_threshold → 接受 total 参数，调用 FormulaEngine**

```python
def get_alert_threshold(self, total: int) -> float | None:
    """返回公式计算结果，失败返回 None"""
    from core.formula_engine import FormulaEngine
    text = self.formula_entry.get().strip()
    return FormulaEngine.evaluate(text, total)
```

- [ ] **Step 4: lock_row/unlock_row 中禁用/启用 formula_entry**

在 `lock_row()` 中：`self.formula_entry.config(state="normal")`
在 `unlock_row()` 中：`self.formula_entry.config(state="disabled")`

- [ ] **Step 5: Commit**

---

### Task 3: 修改 App — 公式回调 + 浮点阈值

**Files:**
- Modify: `ui/app.py`

**Consumes:** `InputBar.on_formula_change`, `InputBar.get_alert_threshold(total)`

- [ ] **Step 1: InputBar 构造传入 on_formula_change**

```python
self.input_bar = InputBar(
    self.root,
    on_submit=self._on_submit,
    on_cell_change=self._on_cell_change,
    on_lock_toggle=self._on_lock_toggle,
    on_clear_row=self._on_clear_row,
    on_undo=self._undo,
    on_formula_change=self._on_formula_change,
)
```

- [ ] **Step 2: 新增 _on_formula_change 和 _update_formula_result**

```python
def _on_formula_change(self):
    """公式编辑回调：刷新警戒显示"""
    self._update_formula_result()
    self._refresh_table()
    self._update_alert_list()

def _update_formula_result(self):
    """更新公式结果显示"""
    if self.navigator.mode != MODE_FIXED_ROW or not self.navigator.fixed_row:
        self.input_bar.set_formula_result("")
        return
    total = self._get_row_total()
    threshold = self.input_bar.get_alert_threshold(total)
    if threshold is None:
        formula_text = self.input_bar.formula_entry.get().strip()
        if formula_text:
            self.input_bar.set_formula_result("公式错误", is_error=True)
        else:
            self.input_bar.set_formula_result("")
    else:
        # 显示为整数或一位小数
        display = str(int(threshold)) if threshold == int(threshold) else f"{threshold:.1f}"
        self.input_bar.set_formula_result(f"= {display}")
```

- [ ] **Step 3: 修改 _compute_alert_cols — 传入 total，使用浮点阈值**

```python
def _compute_alert_cols(self) -> set[int]:
    if self.navigator.mode != MODE_FIXED_ROW or not self.navigator.fixed_row:
        return set()
    total = self._get_row_total()
    threshold = self.input_bar.get_alert_threshold(total)
    if threshold is None:
        return set()
    matrix = self.handler.get_matrix()
    r = self.navigator.fixed_row - 1
    if r < 0 or r >= len(matrix):
        return set()
    alert_cols = set()
    for c_idx, val in enumerate(matrix[r]):
        if val is not None and str(val).strip() != "":
            try:
                if int(val) > threshold:
                    alert_cols.add(c_idx + 1)
            except (ValueError, TypeError):
                pass
    return alert_cols
```

- [ ] **Step 4: 修改 _update_alert_list — 使用浮点阈值**

```python
def _update_alert_list(self):
    self._alert_text.config(state=tk.NORMAL)
    self._alert_text.delete("1.0", tk.END)

    if self.navigator.mode != MODE_FIXED_ROW or not self.navigator.fixed_row:
        self._alert_text.config(state=tk.DISABLED)
        return
    
    total = self._get_row_total()
    threshold = self.input_bar.get_alert_threshold(total)
    if threshold is None:
        self._alert_text.config(state=tk.DISABLED)
        return

    matrix = self.handler.get_matrix()
    r = self.navigator.fixed_row - 1
    if r < 0 or r >= len(matrix):
        self._alert_text.config(state=tk.DISABLED)
        return

    lines = []
    for c_idx, val in enumerate(matrix[r]):
        if val is not None and str(val).strip() != "":
            try:
                if int(val) > threshold:
                    col_num = c_idx + 1
                    lines.append(f"{col_num},{self.navigator.fixed_row}={val}")
            except (ValueError, TypeError):
                pass

    if lines:
        self._alert_text.insert(tk.END, "\n".join(lines))
    self._alert_text.config(state=tk.DISABLED)
```

- [ ] **Step 5: 新增 _get_row_total 辅助方法**

```python
def _get_row_total(self) -> int:
    """计算固定行合计"""
    if not self.navigator.fixed_row:
        return 0
    matrix = self.handler.get_matrix()
    r = self.navigator.fixed_row - 1
    if r < 0 or r >= len(matrix):
        return 0
    total = 0
    for val in matrix[r]:
        if val is not None and str(val).strip() != "":
            try:
                total += int(val)
            except (ValueError, TypeError):
                pass
    return total
```

- [ ] **Step 6: _on_submit、_on_clear_row、_undo、_on_lock_toggle 末尾追加**

每个方法末尾已有 `self._update_row_sum()` 等调用，追加一行 `self._update_formula_result()`

- [ ] **Step 7: Commit**

---

### Task 4: 手动验证

- [ ] 启动应用，打开测试文件，锁定行号
- [ ] 输入公式 `* 0.5`，确认显示 `= N`（N 为合计*0.5）
- [ ] 输入公式 `+ 10`，确认阈值 = 合计 + 10
- [ ] 输入非法公式 `abc`，确认显示红色 "公式错误"
- [ ] 取消锁定行号，确认公式框禁用
- [ ] 重新锁定，确认公式框恢复
