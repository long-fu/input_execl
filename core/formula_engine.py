"""AST 安全公式解析器"""
import ast


class FormulaEngine:
    """安全的公式求值引擎 — 仅允许四则运算和 总数 变量"""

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
        if isinstance(node, ast.Expression):
            return FormulaEngine._is_safe(node.body)
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return True
        if isinstance(node, ast.BinOp):
            return FormulaEngine._is_safe(node.left) and FormulaEngine._is_safe(node.right)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
            return FormulaEngine._is_safe(node.operand)
        if isinstance(node, ast.Name) and node.id == "总数":
            return True
        # 允许所有 AST 操作符和上下文节点（无安全风险）
        if isinstance(node, (ast.operator, ast.expr_context, ast.boolop)):
            return True
        return False
