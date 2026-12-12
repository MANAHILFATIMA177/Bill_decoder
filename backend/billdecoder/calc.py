"""Safe arithmetic evaluator so the LLM can request calculations without arbitrary code execution."""
import ast
import operator as op

_BIN = {ast.Add: op.add, ast.Sub: op.sub, ast.Mult: op.mul, ast.Div: op.truediv,
        ast.FloorDiv: op.floordiv, ast.Mod: op.mod, ast.Pow: op.pow}
_UN = {ast.USub: op.neg, ast.UAdd: op.pos}
_CMP = {ast.Gt: op.gt, ast.GtE: op.ge, ast.Lt: op.lt, ast.LtE: op.le,
        ast.Eq: op.eq, ast.NotEq: op.ne}


def avg(xs):
    xs = list(xs)
    return sum(xs) / len(xs)


def count_if(xs, cmp, threshold):
    f = {">": op.gt, ">=": op.ge, "<": op.lt, "<=": op.le, "==": op.eq}[cmp]
    return sum(1 for x in xs if x is not None and f(x, threshold))


FUNCS = {"sum": sum, "min": min, "max": max, "len": len, "abs": abs, "round": round,
         "sorted": sorted, "avg": avg, "count_if": count_if}


MAX_EXPR_CHARS = 500
MAX_SEQ_LEN = 10_000
MAX_ABS_NUMBER = 1e15


def _check(value):
    """Reject results that could exhaust memory or CPU (e.g. `[0] * 10**9`, huge powers)."""
    if isinstance(value, (list, str)) and len(value) > MAX_SEQ_LEN:
        raise ValueError("result too large")
    if isinstance(value, (int, float)) and not isinstance(value, bool) and abs(value) > MAX_ABS_NUMBER:
        raise ValueError("number too large")
    return value


def safe_eval(expr: str, variables: dict):
    def ev(n, env):
        return _check(_ev(n, env))

    def _ev(n, env):
        if isinstance(n, ast.Expression):
            return ev(n.body, env)
        if isinstance(n, ast.Constant) and isinstance(n.value, (int, float, str)):
            return n.value
        if isinstance(n, ast.Name):
            if n.id in env:
                return env[n.id]
            raise ValueError(f"unknown name {n.id}")
        if isinstance(n, ast.BinOp) and type(n.op) in _BIN:
            if isinstance(n.op, ast.Pow) and abs(ev(n.right, env)) > 10:
                raise ValueError("exponent too large")
            left, right = ev(n.left, env), ev(n.right, env)
            if isinstance(n.op, ast.Mult):  # check sizes BEFORE allocating `[0] * big`
                for seq, k in ((left, right), (right, left)):
                    if isinstance(seq, (list, str)) and isinstance(k, (int, float)) and len(seq) * abs(k) > MAX_SEQ_LEN:
                        raise ValueError("result too large")
            if isinstance(n.op, ast.Add) and isinstance(left, (list, str)) and isinstance(right, (list, str)) \
                    and len(left) + len(right) > MAX_SEQ_LEN:
                raise ValueError("result too large")
            return _BIN[type(n.op)](left, right)
        if isinstance(n, ast.UnaryOp) and type(n.op) in _UN:
            return _UN[type(n.op)](ev(n.operand, env))
        if isinstance(n, ast.Compare) and len(n.ops) == 1 and type(n.ops[0]) in _CMP:
            return _CMP[type(n.ops[0])](ev(n.left, env), ev(n.comparators[0], env))
        if isinstance(n, (ast.List, ast.Tuple)):
            return [ev(e, env) for e in n.elts]
        if isinstance(n, ast.Subscript):
            idx = n.slice
            if isinstance(idx, ast.Slice):
                f = lambda x: None if x is None else ev(x, env)
                return ev(n.value, env)[slice(f(idx.lower), f(idx.upper), f(idx.step))]
            return ev(n.value, env)[ev(idx, env)]
        if isinstance(n, ast.IfExp):
            return ev(n.body, env) if ev(n.test, env) else ev(n.orelse, env)
        if isinstance(n, (ast.ListComp, ast.GeneratorExp)) and len(n.generators) == 1:
            g = n.generators[0]
            if not isinstance(g.target, ast.Name):
                raise ValueError("unsupported comprehension target")
            out = []
            for item in ev(g.iter, env):
                e2 = {**env, g.target.id: item}
                if all(ev(c, e2) for c in g.ifs):
                    out.append(ev(n.elt, e2))
            return out
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name) and n.func.id in FUNCS \
                and not n.keywords:
            return FUNCS[n.func.id](*[ev(a, env) for a in n.args])
        raise ValueError(f"unsupported expression: {ast.dump(n)[:60]}")

    if len(expr) > MAX_EXPR_CHARS:
        raise ValueError("expression too long")
    result = ev(ast.parse(expr.strip(), mode="eval"), dict(variables))
    if isinstance(result, float):
        result = round(result, 4)
    return result
