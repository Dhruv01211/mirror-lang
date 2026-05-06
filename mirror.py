#!/usr/bin/env python3
"""
mirror.py — Interpreter for the Mirror Programming Language
CS 420 — Programming Languages, SDSU
Author: Dhruv Ramgiri

Usage:
    python3 mirror.py <program.mirror>

Mirror is a bijective programming language where every 'bij' function
is mathematically invertible. The ~ operator runs any bij in reverse.
"""

import sys
import re
from typing import Any, List, Optional

# ══════════════════════════════════════════════════════════════════════════════
# LEXER
# ══════════════════════════════════════════════════════════════════════════════

KEYWORDS = frozenset([
    'bij', 'fn', 'let', 'var', 'if', 'else', 'elif',
    'for', 'in', 'range', 'print', 'return',
    'mod', 'true', 'false', 'and', 'or', 'not'
])

TOKEN_SPEC = [
    ('COMMENT',  r'//[^\n]*'),
    ('STRING',   r'"(?:[^"\\]|\\.)*"'),
    ('FLOAT',    r'\d+\.\d+'),
    ('INT',      r'\d+'),
    ('ARROW',    r'->'),
    ('EQ',       r'=='),
    ('NEQ',      r'!='),
    ('LTE',      r'<='),
    ('GTE',      r'>='),
    ('TILDE',    r'~'),
    ('LPAREN',   r'\('),
    ('RPAREN',   r'\)'),
    ('LBRACE',   r'\{'),
    ('RBRACE',   r'\}'),
    ('COMMA',    r','),
    ('COLON',    r':'),
    ('DOT',      r'\.'),
    ('ASSIGN',   r'='),
    ('PLUS',     r'\+'),
    ('MINUS',    r'-'),
    ('STAR',     r'\*'),
    ('SLASH',    r'/'),
    ('LT',       r'<'),
    ('GT',       r'>'),
    ('IDENT',    r'[a-zA-Z_][a-zA-Z0-9_]*'),
    ('NEWLINE',  r'\n+'),
    ('SKIP',     r'[ \t\r]+'),
    ('MISMATCH', r'.'),
]

TOKEN_RE = re.compile('|'.join(f'(?P<{n}>{p})' for n, p in TOKEN_SPEC))


class Token:
    __slots__ = ('type', 'value', 'line')

    def __init__(self, type_: str, value: Any, line: int = 0):
        self.type  = type_
        self.value = value
        self.line  = line

    def __repr__(self):
        return f'Token({self.type}, {self.value!r})'


def tokenize(source: str) -> List[Token]:
    tokens = []
    line   = 1
    for mo in TOKEN_RE.finditer(source):
        kind  = mo.lastgroup
        value = mo.group()
        if kind in ('COMMENT', 'SKIP'):
            continue
        elif kind == 'NEWLINE':
            line += value.count('\n')
            continue
        elif kind == 'MISMATCH':
            raise SyntaxError(f'[Line {line}] Unexpected character: {value!r}')
        elif kind == 'STRING':
            value = value[1:-1].replace('\\n', '\n').replace('\\"', '"').replace('\\\\', '\\')
        elif kind == 'INT':
            value = int(value)
        elif kind == 'FLOAT':
            value = float(value)
        elif kind == 'IDENT' and value in KEYWORDS:
            kind = 'KW'
        tokens.append(Token(kind, value, line))
    tokens.append(Token('EOF', None, line))
    return tokens


# ══════════════════════════════════════════════════════════════════════════════
# AST NODES
# ══════════════════════════════════════════════════════════════════════════════

class Node:
    pass

# ── Statements ────────────────────────────────────────────────────────────────

class Program(Node):
    def __init__(self, stmts): self.stmts = stmts

class FuncDecl(Node):
    def __init__(self, name, params, body, is_bij=False):
        self.name   = name
        self.params = params
        self.body   = body
        self.is_bij = is_bij

class LetStmt(Node):
    def __init__(self, targets, value, mutable=False):
        self.targets = targets   # list[str] — single name or tuple names
        self.value   = value
        self.mutable = mutable

class AssignStmt(Node):
    def __init__(self, target, value):
        self.target = target
        self.value  = value

class IfStmt(Node):
    def __init__(self, cond, then_body, elif_clauses, else_body):
        self.cond         = cond
        self.then_body    = then_body
        self.elif_clauses = elif_clauses  # list[(cond, body)]
        self.else_body    = else_body

class ForStmt(Node):
    def __init__(self, var, iterable, body):
        self.var      = var
        self.iterable = iterable
        self.body     = body

class ReturnStmt(Node):
    def __init__(self, value): self.value = value

class PrintStmt(Node):
    def __init__(self, args): self.args = args

class ExprStmt(Node):
    def __init__(self, expr): self.expr = expr

# ── Expressions ───────────────────────────────────────────────────────────────

class BinOp(Node):
    def __init__(self, op, left, right):
        self.op    = op
        self.left  = left
        self.right = right

class UnaryOp(Node):
    def __init__(self, op, operand):
        self.op      = op
        self.operand = operand

class InvertCall(Node):
    """~func(args) — bijective inverse call"""
    def __init__(self, name, args):
        self.name = name
        self.args = args

class Call(Node):
    def __init__(self, name, args):
        self.name = name
        self.args = args

class MethodCall(Node):
    def __init__(self, obj, method, args):
        self.obj    = obj
        self.method = method
        self.args   = args

class Identifier(Node):
    def __init__(self, name): self.name = name

class IntLiteral(Node):
    def __init__(self, value): self.value = value

class FloatLiteral(Node):
    def __init__(self, value): self.value = value

class StrLiteral(Node):
    def __init__(self, value): self.value = value

class BoolLiteral(Node):
    def __init__(self, value): self.value = value

class TupleLiteral(Node):
    def __init__(self, elements): self.elements = elements

class RangeLiteral(Node):
    def __init__(self, start, end):
        self.start = start
        self.end   = end


# ══════════════════════════════════════════════════════════════════════════════
# PARSER  (recursive descent)
# ══════════════════════════════════════════════════════════════════════════════

class Parser:
    def __init__(self, tokens: List[Token]):
        self.tokens = tokens
        self.pos    = 0

    # ── helpers ───────────────────────────────────────────────────────────────

    def cur(self) -> Token:
        return self.tokens[self.pos]

    def peek(self, offset: int = 1) -> Token:
        i = self.pos + offset
        return self.tokens[i] if i < len(self.tokens) else Token('EOF', None)

    def advance(self) -> Token:
        tok = self.tokens[self.pos]
        self.pos += 1
        return tok

    def expect(self, type_: str, value=None) -> Token:
        tok = self.advance()
        if tok.type != type_:
            raise SyntaxError(
                f'[Line {tok.line}] Expected {type_!r}'
                + (f' ({value!r})' if value else '')
                + f', got {tok.type!r} ({tok.value!r})'
            )
        if value is not None and tok.value != value:
            raise SyntaxError(f'[Line {tok.line}] Expected {value!r}, got {tok.value!r}')
        return tok

    def match(self, type_: str, value=None) -> bool:
        tok = self.cur()
        if tok.type != type_:
            return False
        return value is None or tok.value == value

    def consume(self, type_: str, value=None) -> Optional[Token]:
        if self.match(type_, value):
            return self.advance()
        return None

    # ── program ───────────────────────────────────────────────────────────────

    def parse_program(self) -> Program:
        stmts = []
        while not self.match('EOF'):
            stmts.append(self.parse_stmt())
        return Program(stmts)

    # ── statements ────────────────────────────────────────────────────────────

    def parse_stmt(self) -> Node:
        tok = self.cur()

        if tok.type == 'KW':
            if tok.value in ('bij', 'fn'):
                return self.parse_func_decl()
            if tok.value == 'let':
                return self.parse_binding(mutable=False)
            if tok.value == 'var':
                return self.parse_binding(mutable=True)
            if tok.value == 'if':
                return self.parse_if()
            if tok.value == 'for':
                return self.parse_for()
            if tok.value == 'return':
                self.advance()
                return ReturnStmt(self.parse_expr())
            if tok.value == 'print':
                return self.parse_print()

        # tuple assignment without let/var: (a, b) = expr
        if tok.type == 'LPAREN' and self._is_tuple_assign():
            return self.parse_tuple_assign()

        return self.parse_assign_or_expr()

    def _is_tuple_assign(self) -> bool:
        """Look-ahead: is this (ident, ident, ...) = ?"""
        saved = self.pos
        try:
            if not self.match('LPAREN'):
                return False
            self.advance()
            while not self.match('RPAREN') and not self.match('EOF'):
                if self.cur().type != 'IDENT':
                    return False
                self.advance()
                if not self.match('COMMA') and not self.match('RPAREN'):
                    return False
                self.consume('COMMA')
            if not self.match('RPAREN'):
                return False
            self.advance()
            result = self.match('ASSIGN')
            return result
        finally:
            self.pos = saved

    def parse_tuple_assign(self) -> LetStmt:
        self.expect('LPAREN')
        targets = []
        while not self.match('RPAREN'):
            targets.append(self.expect('IDENT').value)
            self.consume('COMMA')
        self.expect('RPAREN')
        self.expect('ASSIGN')
        value = self.parse_expr()
        return LetStmt(targets, value, mutable=True)

    def parse_func_decl(self) -> FuncDecl:
        is_bij = self.advance().value == 'bij'
        name   = self.expect('IDENT').value
        self.expect('LPAREN')
        params = []
        while not self.match('RPAREN'):
            pname = self.expect('IDENT').value
            params.append(pname)
            if self.match('COLON'):          # optional type annotation
                self.advance()
                self._skip_type()
            self.consume('COMMA')
        self.expect('RPAREN')
        if self.match('ARROW'):              # optional return type
            self.advance()
            self._skip_type()
        body = self.parse_block()
        return FuncDecl(name, params, body, is_bij)

    def _skip_type(self):
        """Skip a type annotation (possibly a tuple like (Int, Int))."""
        if self.match('LPAREN'):
            self.advance()
            depth = 1
            while depth > 0 and not self.match('EOF'):
                if self.match('LPAREN'):   depth += 1
                elif self.match('RPAREN'): depth -= 1
                self.advance()
        else:
            self.advance()   # single type name

    def parse_binding(self, mutable: bool) -> LetStmt:
        self.advance()  # consume 'let' / 'var'
        if self.match('LPAREN'):
            self.advance()
            targets = []
            while not self.match('RPAREN'):
                targets.append(self.expect('IDENT').value)
                self.consume('COMMA')
            self.expect('RPAREN')
        else:
            targets = [self.expect('IDENT').value]
        self.expect('ASSIGN')
        value = self.parse_expr()
        return LetStmt(targets, value, mutable)

    def parse_if(self) -> IfStmt:
        self.expect('KW', 'if')
        cond         = self.parse_expr()
        then_body    = self.parse_block()
        elif_clauses = []
        else_body    = []
        while self.match('KW', 'else'):
            self.advance()
            if self.match('KW', 'if'):
                self.advance()
                ec = self.parse_expr()
                eb = self.parse_block()
                elif_clauses.append((ec, eb))
            else:
                else_body = self.parse_block()
                break
        return IfStmt(cond, then_body, elif_clauses, else_body)

    def parse_for(self) -> ForStmt:
        self.expect('KW', 'for')
        var = self.expect('IDENT').value
        self.expect('KW', 'in')
        iterable = self.parse_expr()
        # skip optional 'reverses ...' clause (syntactic sugar, execution is symmetric)
        if self.match('KW') and self.cur().value == 'reverses':
            self.advance()
            self.advance()  # skip var
            self.expect('KW', 'in')
            self._skip_range()
        body = self.parse_block()
        return ForStmt(var, iterable, body)

    def _skip_range(self):
        """Skip a range(...) expression."""
        if self.match('KW', 'range'):
            self.advance()
            self.expect('LPAREN')
            depth = 1
            while depth > 0 and not self.match('EOF'):
                if self.match('LPAREN'):   depth += 1
                elif self.match('RPAREN'): depth -= 1
                self.advance()

    def parse_print(self) -> PrintStmt:
        self.expect('KW', 'print')
        self.expect('LPAREN')
        args = []
        if not self.match('RPAREN'):
            args.append(self.parse_expr())
            while self.consume('COMMA'):
                args.append(self.parse_expr())
        self.expect('RPAREN')
        return PrintStmt(args)

    def parse_assign_or_expr(self) -> Node:
        expr = self.parse_expr()
        if self.match('ASSIGN') and isinstance(expr, Identifier):
            self.advance()
            return AssignStmt(expr.name, self.parse_expr())
        return ExprStmt(expr)

    def parse_block(self) -> List[Node]:
        self.expect('LBRACE')
        stmts = []
        while not self.match('RBRACE') and not self.match('EOF'):
            stmts.append(self.parse_stmt())
        self.expect('RBRACE')
        return stmts

    # ── expressions ───────────────────────────────────────────────────────────

    def parse_expr(self) -> Node:
        return self.parse_or()

    def parse_or(self) -> Node:
        left = self.parse_and()
        while self.match('KW', 'or'):
            self.advance()
            left = BinOp('OR', left, self.parse_and())
        return left

    def parse_and(self) -> Node:
        left = self.parse_comparison()
        while self.match('KW', 'and'):
            self.advance()
            left = BinOp('AND', left, self.parse_comparison())
        return left

    def parse_comparison(self) -> Node:
        left = self.parse_additive()
        while self.cur().type in ('EQ', 'NEQ', 'LT', 'GT', 'LTE', 'GTE'):
            op    = self.advance().type
            right = self.parse_additive()
            left  = BinOp(op, left, right)
        return left

    def parse_additive(self) -> Node:
        left = self.parse_multiplicative()
        while self.cur().type in ('PLUS', 'MINUS'):
            op    = self.advance().type
            right = self.parse_multiplicative()
            left  = BinOp(op, left, right)
        return left

    def parse_multiplicative(self) -> Node:
        left = self.parse_unary()
        while (self.cur().type in ('STAR', 'SLASH')
               or self.match('KW', 'mod')):
            tok = self.advance()
            op  = 'MOD' if tok.value == 'mod' else tok.type
            left = BinOp(op, left, self.parse_unary())
        return left

    def parse_unary(self) -> Node:
        # ~func(args) — bijective inversion
        if self.match('TILDE'):
            self.advance()
            name = self.expect('IDENT').value
            self.expect('LPAREN')
            args = self._parse_arg_list()
            self.expect('RPAREN')
            return InvertCall(name, args)
        if self.match('MINUS'):
            self.advance()
            return UnaryOp('NEG', self.parse_unary())
        if self.match('KW', 'not'):
            self.advance()
            return UnaryOp('NOT', self.parse_unary())
        return self.parse_postfix()

    def parse_postfix(self) -> Node:
        node = self.parse_primary()
        while self.match('DOT'):
            self.advance()
            method = self.expect('IDENT').value
            self.expect('LPAREN')
            args = self._parse_arg_list()
            self.expect('RPAREN')
            node = MethodCall(node, method, args)
        return node

    def parse_primary(self) -> Node:
        tok = self.cur()

        # range(start, end) or range(end)
        if self.match('KW', 'range'):
            self.advance()
            self.expect('LPAREN')
            args = self._parse_arg_list()
            self.expect('RPAREN')
            if len(args) == 1:
                return RangeLiteral(IntLiteral(0), args[0])
            return RangeLiteral(args[0], args[1])

        # Literals
        if tok.type == 'INT':
            self.advance(); return IntLiteral(tok.value)
        if tok.type == 'FLOAT':
            self.advance(); return FloatLiteral(tok.value)
        if tok.type == 'STRING':
            self.advance(); return StrLiteral(tok.value)
        if tok.type == 'KW' and tok.value == 'true':
            self.advance(); return BoolLiteral(True)
        if tok.type == 'KW' and tok.value == 'false':
            self.advance(); return BoolLiteral(False)

        # Grouped expression or tuple literal
        if tok.type == 'LPAREN':
            self.advance()
            if self.match('RPAREN'):
                self.advance(); return TupleLiteral([])
            first = self.parse_expr()
            if self.match('COMMA'):
                elems = [first]
                while self.consume('COMMA'):
                    elems.append(self.parse_expr())
                self.expect('RPAREN')
                return TupleLiteral(elems)
            self.expect('RPAREN')
            return first

        # Identifier or function call
        if tok.type == 'IDENT':
            self.advance()
            if self.match('LPAREN'):
                self.advance()
                args = self._parse_arg_list()
                self.expect('RPAREN')
                return Call(tok.value, args)
            return Identifier(tok.value)

        raise SyntaxError(
            f'[Line {tok.line}] Unexpected token: {tok.type!r} ({tok.value!r})'
        )

    def _parse_arg_list(self) -> List[Node]:
        args = []
        if not self.match('RPAREN') and not self.match('EOF'):
            args.append(self.parse_expr())
            while self.consume('COMMA'):
                args.append(self.parse_expr())
        return args


# ══════════════════════════════════════════════════════════════════════════════
# RUNTIME VALUES
# ══════════════════════════════════════════════════════════════════════════════

class MirrorFunction:
    """Represents a defined fn or bij function."""
    def __init__(self, name, params, body, is_bij, closure_env):
        self.name        = name
        self.params      = params
        self.body        = body
        self.is_bij      = is_bij
        self.closure_env = closure_env

    def __repr__(self):
        kind = 'bij' if self.is_bij else 'fn'
        return f'<{kind} {self.name}({", ".join(self.params)})>'


class ReturnSignal(Exception):
    """Used to unwind the call stack on 'return'."""
    def __init__(self, value): self.value = value


# ══════════════════════════════════════════════════════════════════════════════
# ENVIRONMENT  (lexical scoping)
# ══════════════════════════════════════════════════════════════════════════════

class Environment:
    def __init__(self, parent: Optional['Environment'] = None):
        self.vars   = {}
        self.parent = parent

    def get(self, name: str) -> Any:
        if name in self.vars:
            return self.vars[name]
        if self.parent:
            return self.parent.get(name)
        raise NameError(f"Undefined name: '{name}'")

    def define(self, name: str, value: Any) -> None:
        self.vars[name] = value

    def assign(self, name: str, value: Any) -> None:
        """Update an already-defined variable anywhere in the scope chain."""
        if name in self.vars:
            self.vars[name] = value
        elif self.parent:
            self.parent.assign(name, value)
        else:
            # New variable at top level
            self.vars[name] = value


# ══════════════════════════════════════════════════════════════════════════════
# EVALUATOR
# ══════════════════════════════════════════════════════════════════════════════

class Evaluator:
    def __init__(self):
        self.global_env = Environment()

    # ── top-level ─────────────────────────────────────────────────────────────

    def run(self, program: Program) -> None:
        for stmt in program.stmts:
            self._exec(stmt, self.global_env)

    # ── statement execution ───────────────────────────────────────────────────

    def _exec(self, node: Node, env: Environment, reverse: bool = False) -> None:
        """Execute a statement node."""

        if isinstance(node, FuncDecl):
            fn = MirrorFunction(node.name, node.params, node.body,
                                node.is_bij, env)
            env.define(node.name, fn)

        elif isinstance(node, LetStmt):
            val = self._eval(node.value, env, reverse)
            if len(node.targets) == 1:
                env.define(node.targets[0], val)
            else:
                self._unpack(node.targets, val, env)

        elif isinstance(node, AssignStmt):
            val = self._eval(node.value, env, reverse)
            env.assign(node.target, val)

        elif isinstance(node, IfStmt):
            if self._eval(node.cond, env, reverse):
                self._exec_block(node.then_body, env, reverse)
            else:
                done = False
                for (ec, eb) in node.elif_clauses:
                    if self._eval(ec, env, reverse):
                        self._exec_block(eb, env, reverse)
                        done = True
                        break
                if not done:
                    self._exec_block(node.else_body, env, reverse)

        elif isinstance(node, ForStmt):
            iterable = self._eval(node.iterable, env, reverse)
            for item in iterable:
                loop_env = Environment(env)
                loop_env.define(node.var, item)
                self._exec_block(node.body, loop_env, reverse)

        elif isinstance(node, ReturnStmt):
            raise ReturnSignal(self._eval(node.value, env, reverse))

        elif isinstance(node, PrintStmt):
            parts = [self._to_str(self._eval(a, env, reverse)) for a in node.args]
            print(' '.join(parts))

        elif isinstance(node, ExprStmt):
            self._eval(node.expr, env, reverse)

        else:
            raise RuntimeError(f'Unknown statement: {type(node).__name__}')

    def _exec_block(self, stmts: List[Node], parent: Environment,
                    reverse: bool = False) -> None:
        scope = Environment(parent)
        for stmt in stmts:
            self._exec(stmt, scope, reverse)

    def _unpack(self, targets: List[str], value: Any, env: Environment) -> None:
        if not isinstance(value, tuple) or len(value) != len(targets):
            raise RuntimeError(
                f'Tuple unpack mismatch: need {len(targets)} values, '
                f'got {len(value) if isinstance(value, tuple) else 1}'
            )
        for name, val in zip(targets, value):
            env.define(name, val)

    # ── expression evaluation ─────────────────────────────────────────────────

    def _eval(self, node: Node, env: Environment, reverse: bool = False) -> Any:
        """Evaluate an expression node.

        reverse=True flips arithmetic operators (+↔-) and negates shift
        amounts — this is what gives bij functions their free inverse.
        """

        if isinstance(node, IntLiteral):    return node.value
        if isinstance(node, FloatLiteral):  return node.value
        if isinstance(node, StrLiteral):    return node.value
        if isinstance(node, BoolLiteral):   return node.value

        if isinstance(node, Identifier):
            return env.get(node.name)

        if isinstance(node, TupleLiteral):
            return tuple(self._eval(e, env, reverse) for e in node.elements)

        if isinstance(node, RangeLiteral):
            s = self._eval(node.start, env, reverse)
            e = self._eval(node.end,   env, reverse)
            return range(s, e)

        if isinstance(node, UnaryOp):
            if node.op == 'NEG':
                return -self._eval(node.operand, env, reverse)
            if node.op == 'NOT':
                return not self._eval(node.operand, env, reverse)

        if isinstance(node, BinOp):
            return self._eval_binop(node, env, reverse)

        if isinstance(node, Call):
            return self._eval_call(node.name, node.args, env, reverse)

        if isinstance(node, InvertCall):
            return self._eval_invert(node.name, node.args, env)

        if isinstance(node, MethodCall):
            return self._eval_method(node, env, reverse)

        raise RuntimeError(f'Unknown expression: {type(node).__name__}')

    # ── binary operators ──────────────────────────────────────────────────────

    def _eval_binop(self, node: BinOp, env: Environment, reverse: bool) -> Any:
        L = self._eval(node.left,  env, reverse)
        R = self._eval(node.right, env, reverse)
        op = node.op

        # Core of bijection inversion: flip + ↔ - and * ↔ /
        if reverse:
            if op == 'PLUS':   op = 'MINUS'
            elif op == 'MINUS': op = 'PLUS'
            elif op == 'STAR':  op = 'SLASH'
            elif op == 'SLASH': op = 'STAR'

        if op == 'PLUS':   return L + R
        if op == 'MINUS':  return L - R
        if op == 'STAR':   return L * R
        if op == 'SLASH':
            if R == 0: raise ZeroDivisionError('Division by zero in Mirror')
            return L // R if isinstance(L, int) else L / R
        if op == 'MOD':    return L % R
        if op == 'EQ':     return L == R
        if op == 'NEQ':    return L != R
        if op == 'LT':     return L < R
        if op == 'GT':     return L > R
        if op == 'LTE':    return L <= R
        if op == 'GTE':    return L >= R
        if op == 'AND':    return L and R
        if op == 'OR':     return L or R

        raise RuntimeError(f'Unknown operator: {op!r}')

    # ── function calls ────────────────────────────────────────────────────────

    def _eval_call(self, name: str, arg_nodes: List[Node],
                   env: Environment, reverse: bool = False) -> Any:
        # ── built-ins ──────────────────────────────────────────────────────────
        if name == 'str':
            return self._to_str(self._eval(arg_nodes[0], env, reverse))
        if name == 'int':
            return int(self._eval(arg_nodes[0], env, reverse))
        if name == 'len':
            return len(self._eval(arg_nodes[0], env, reverse))
        if name == 'abs':
            return abs(self._eval(arg_nodes[0], env, reverse))
        if name == 'print':
            parts = [self._to_str(self._eval(a, env, reverse)) for a in arg_nodes]
            print(' '.join(parts))
            return None

        args = [self._eval(a, env, reverse) for a in arg_nodes]
        fn   = env.get(name)
        if not isinstance(fn, MirrorFunction):
            raise RuntimeError(f'{name!r} is not a function')
        return self._call(fn, args, reverse=False)   # nested calls don't inherit reverse

    def _eval_invert(self, name: str, arg_nodes: List[Node],
                     env: Environment) -> Any:
        """Handle ~func(args) — executes the bij body in reverse mode."""
        args = [self._eval(a, env) for a in arg_nodes]
        fn   = env.get(name)
        if not isinstance(fn, MirrorFunction):
            raise RuntimeError(f'{name!r} is not a function')
        if not fn.is_bij:
            raise RuntimeError(
                f"Cannot invert '{name}': not declared as bij")
        return self._call(fn, args, reverse=True)

    def _call(self, fn: MirrorFunction, args: List[Any],
              reverse: bool = False) -> Any:
        """Invoke a MirrorFunction with given args, optionally in reverse mode."""
        call_env = Environment(fn.closure_env)
        for param, arg in zip(fn.params, args):
            call_env.define(param, arg)

        stmts = fn.body
        try:
            for i, stmt in enumerate(stmts):
                # Implicit return: last expression statement is the return value
                if i == len(stmts) - 1 and isinstance(stmt, ExprStmt):
                    return self._eval(stmt.expr, call_env, reverse)
                self._exec(stmt, call_env, reverse)
        except ReturnSignal as sig:
            return sig.value
        return None

    # ── method calls ──────────────────────────────────────────────────────────

    def _eval_method(self, node: MethodCall, env: Environment,
                     reverse: bool = False) -> Any:
        obj    = self._eval(node.obj, env, reverse)
        method = node.method
        args   = [self._eval(a, env, reverse) for a in node.args]

        # ── string methods ────────────────────────────────────────────────────
        if isinstance(obj, str):
            if method == 'reverse':
                return obj[::-1]
            if method == 'upper':
                return obj.upper()
            if method == 'lower':
                return obj.lower()
            if method == 'len':
                return len(obj)
            if method == 'split':
                sep = args[0] if args else None
                return obj.split(sep) if sep is not None else list(obj)
            if method == 'contains':
                return args[0] in obj
            if method == 'replace':
                return obj.replace(args[0], args[1])

            # shift(n): the core of Caesar-style ciphers.
            # In reverse mode the shift is negated → automatic inverse.
            if method == 'shift':
                n = args[0] if args else 0
                if reverse:
                    n = -n
                result = []
                for c in obj:
                    if c.isalpha():
                        base = ord('a') if c.islower() else ord('A')
                        result.append(chr((ord(c) - base + n) % 26 + base))
                    else:
                        result.append(c)
                return ''.join(result)

        # ── list methods ──────────────────────────────────────────────────────
        if isinstance(obj, list):
            if method == 'reverse':
                return list(reversed(obj))
            if method == 'len':
                return len(obj)
            if method == 'join':
                sep = args[0] if args else ''
                return sep.join(self._to_str(x) for x in obj)
            if method == 'append':
                return obj + [args[0]]

        # ── integer methods ───────────────────────────────────────────────────
        if isinstance(obj, int):
            if method == 'abs':
                return abs(obj)

        raise RuntimeError(
            f"No method '{method}' on {type(obj).__name__} value {obj!r}"
        )

    # ── utilities ─────────────────────────────────────────────────────────────

    def _to_str(self, value: Any) -> str:
        if isinstance(value, bool):
            return 'true' if value else 'false'
        if isinstance(value, tuple):
            return '(' + ', '.join(self._to_str(v) for v in value) + ')'
        if isinstance(value, list):
            return '[' + ', '.join(self._to_str(v) for v in value) + ']'
        return str(value)


# ══════════════════════════════════════════════════════════════════════════════
# ENTRY POINT
# ══════════════════════════════════════════════════════════════════════════════

BANNER = """
┌─────────────────────────────────────────┐
│  Mirror Language Interpreter  v1.0      │
│  Every program has a reflection.        │
└─────────────────────────────────────────┘
"""

def run_file(path: str) -> None:
    try:
        with open(path, 'r') as fh:
            source = fh.read()
    except FileNotFoundError:
        print(f'Error: file not found: {path}', file=sys.stderr)
        sys.exit(1)

    print(BANNER)
    print(f'Running: {path}')
    print('─' * 45)

    try:
        tokens  = tokenize(source)
        parser  = Parser(tokens)
        program = parser.parse_program()
        ev      = Evaluator()
        ev.run(program)
    except SyntaxError as e:
        print(f'\nSyntax Error: {e}', file=sys.stderr)
        sys.exit(1)
    except (NameError, RuntimeError, ZeroDivisionError) as e:
        print(f'\nRuntime Error: {e}', file=sys.stderr)
        sys.exit(1)

    print('─' * 45)
    print('Done.')


if __name__ == '__main__':
    if len(sys.argv) != 2:
        print('Usage: python3 mirror.py <program.mirror>')
        print('Example: python3 mirror.py programs/caesar.mirror')
        sys.exit(1)
    run_file(sys.argv[1])
