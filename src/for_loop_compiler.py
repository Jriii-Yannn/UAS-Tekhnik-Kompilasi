"""
for_loop_compiler.py
=====================
Simulasi tahapan kompilasi untuk konstruksi FOR-LOOP:

    for ( init ; condition ; update ) { statements }

Tahapan yang disimulasikan:
    1. Analisis Leksikal   -> tokenisasi
    2. Analisis Sintaksis  -> pembentukan AST (Abstract Syntax Tree)
    3. Analisis Semantik   -> validasi tipe & keberadaan variabel (symbol table)
    4. Generasi Kode Antara-> Three Address Code (TAC)

Tugas Kompilasi - Konstruksi: For Loop
"""

import re


# =====================================================================
# 1. ANALISIS LEKSIKAL (LEXER)
# =====================================================================

TOKEN_SPEC = [
    ("NUMBER",   r"\d+(\.\d+)?"),
    ("TYPE",     r"\b(int|float)\b"),
    ("FOR",      r"\bfor\b"),
    ("ID",       r"[A-Za-z_][A-Za-z0-9_]*"),
    ("OP_INC",   r"\+\+|--"),
    ("RELOP",    r"==|!=|<=|>=|<|>"),
    ("ASSIGN",   r"="),
    ("OP",       r"[+\-*/]"),
    ("LPAREN",   r"\("),
    ("RPAREN",   r"\)"),
    ("LBRACE",   r"\{"),
    ("RBRACE",   r"\}"),
    ("SEMI",     r";"),
    ("SKIP",     r"[ \t\n]+"),
    ("MISMATCH", r"."),
]

MASTER_REGEX = re.compile("|".join(f"(?P<{name}>{pattern})" for name, pattern in TOKEN_SPEC))


class Token:
    def __init__(self, kind, value):
        self.kind = kind
        self.value = value

    def __repr__(self):
        return f"<{self.kind}:{self.value}>"


class LexicalError(Exception):
    pass


def tokenize(source_code):
    """Mengubah source code menjadi list token."""
    tokens = []
    for match in MASTER_REGEX.finditer(source_code):
        kind = match.lastgroup
        value = match.group()
        if kind == "SKIP":
            continue
        if kind == "MISMATCH":
            raise LexicalError(f"Karakter tidak dikenal: {value!r}")
        tokens.append(Token(kind, value))
    return tokens


# =====================================================================
# 2. ANALISIS SINTAKSIS (PARSER -> AST)
# =====================================================================

class ASTNode:
    """Node dasar AST."""
    pass


class ForNode(ASTNode):
    def __init__(self, init, condition, update, body):
        self.init = init            # AssignNode
        self.condition = condition  # ConditionNode
        self.update = update        # UpdateNode
        self.body = body            # list of AssignNode


class AssignNode(ASTNode):
    def __init__(self, var_type, identifier, expr):
        self.var_type = var_type    # None jika bukan deklarasi baru
        self.identifier = identifier
        self.expr = expr            # tuple/expression string sederhana


class ConditionNode(ASTNode):
    def __init__(self, left, relop, right):
        self.left = left
        self.relop = relop
        self.right = right


class UpdateNode(ASTNode):
    def __init__(self, identifier, op, expr=None):
        self.identifier = identifier
        self.op = op          # '++', '--', atau '='
        self.expr = expr      # dipakai jika op == '='


class SyntaxAnalysisError(Exception):
    pass


class Parser:
    """
    Grammar (BNF) yang diimplementasikan:

    <for_stmt>  ::= "for" "(" <init> ";" <condition> ";" <update> ")"
                    "{" <statements> "}"
    <init>      ::= [<type>] <id> "=" <value>
    <condition> ::= <id> <relop> <value>
    <update>    ::= <id> ("++" | "--")
                  | <id> "=" <id> <op> <value>
    <statements>::= <statement> | <statement> <statements>
    <statement> ::= [<type>] <id> "=" <expr>
    <expr>      ::= <id> <op> <id>
                  | <id> <op> <value>
                  | <value>
                  | <id>
    """

    def __init__(self, tokens):
        self.tokens = tokens
        self.pos = 0

    def peek(self):
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def advance(self):
        tok = self.peek()
        self.pos += 1
        return tok

    def expect(self, kind):
        tok = self.peek()
        if tok is None or tok.kind != kind:
            raise SyntaxAnalysisError(
                f"Diharapkan token '{kind}', tapi ditemukan {tok}"
            )
        return self.advance()

    # ---- Grammar rules ----

    def parse_for(self):
        self.expect("FOR")
        self.expect("LPAREN")
        init = self.parse_assignment(is_init=True)
        self.expect("SEMI")
        condition = self.parse_condition()
        self.expect("SEMI")
        update = self.parse_update()
        self.expect("RPAREN")
        self.expect("LBRACE")
        body = self.parse_statements()
        self.expect("RBRACE")
        return ForNode(init, condition, update, body)

    def parse_assignment(self, is_init=False):
        var_type = None
        if self.peek() and self.peek().kind == "TYPE":
            var_type = self.advance().value
        identifier = self.expect("ID").value
        self.expect("ASSIGN")
        expr = self.parse_expr()
        return AssignNode(var_type, identifier, expr)

    def parse_condition(self):
        left = self.expect("ID").value
        relop = self.expect("RELOP").value
        right_tok = self.advance()
        right = right_tok.value
        return ConditionNode(left, relop, right)

    def parse_update(self):
        identifier = self.expect("ID").value
        tok = self.peek()
        if tok and tok.kind == "OP_INC":
            op = self.advance().value
            return UpdateNode(identifier, op)
        elif tok and tok.kind == "ASSIGN":
            self.advance()
            expr = self.parse_expr()
            return UpdateNode(identifier, "=", expr)
        else:
            raise SyntaxAnalysisError(f"Update tidak valid dekat {tok}")

    def parse_statements(self):
        statements = []
        while self.peek() and self.peek().kind != "RBRACE":
            statements.append(self.parse_assignment())
        return statements

    def parse_expr(self):
        """Expr sederhana: value | id | id OP id | id OP value"""
        left_tok = self.advance()
        left = left_tok.value
        if self.peek() and self.peek().kind == "OP":
            op = self.advance().value
            right_tok = self.advance()
            right = right_tok.value
            return (left, op, right)
        return (left, None, None)


# =====================================================================
# 3. ANALISIS SEMANTIK
# =====================================================================

class SemanticError(Exception):
    pass


class SemanticAnalyzer:
    """
    Melakukan pengecekan dasar:
    - Variabel harus dideklarasikan (punya tipe) sebelum dipakai.
    - Tidak boleh redeklarasi tipe yang bentrok (mis. int lalu float ulang).
    - Operand pada expr harus berupa identifier yang sudah terdaftar
      atau berupa literal angka.
    """

    def __init__(self):
        self.symbol_table = {}  # nama_var -> tipe

    def _is_number(self, value):
        return re.fullmatch(r"\d+(\.\d+)?", value) is not None

    def _check_operand(self, operand):
        if operand is None:
            return
        if self._is_number(operand):
            return
        if operand not in self.symbol_table:
            raise SemanticError(f"Variabel '{operand}' belum dideklarasikan.")

    def analyze(self, for_node: ForNode):
        # --- init ---
        init = for_node.init
        if init.var_type:
            if init.identifier in self.symbol_table:
                raise SemanticError(f"Redeklarasi variabel '{init.identifier}'.")
            self.symbol_table[init.identifier] = init.var_type
        else:
            if init.identifier not in self.symbol_table:
                raise SemanticError(
                    f"Variabel '{init.identifier}' dipakai tanpa deklarasi tipe."
                )
        left, op, right = init.expr
        self._check_operand(left)
        self._check_operand(right)

        # --- condition ---
        cond = for_node.condition
        if cond.left not in self.symbol_table:
            raise SemanticError(f"Variabel '{cond.left}' belum dideklarasikan.")
        self._check_operand(cond.right)

        # --- update ---
        upd = for_node.update
        if upd.identifier not in self.symbol_table:
            raise SemanticError(f"Variabel '{upd.identifier}' belum dideklarasikan.")
        if upd.op == "=":
            left, op, right = upd.expr
            self._check_operand(left)
            self._check_operand(right)

        # --- body ---
        for stmt in for_node.body:
            if stmt.var_type:
                if stmt.identifier in self.symbol_table:
                    raise SemanticError(f"Redeklarasi variabel '{stmt.identifier}'.")
                self.symbol_table[stmt.identifier] = stmt.var_type
            else:
                if stmt.identifier not in self.symbol_table:
                    raise SemanticError(
                        f"Variabel '{stmt.identifier}' dipakai tanpa deklarasi tipe."
                    )
            left, op, right = stmt.expr
            self._check_operand(left)
            self._check_operand(right)

        return self.symbol_table


# =====================================================================
# 4. GENERASI KODE ANTARA (THREE ADDRESS CODE)
# =====================================================================

class TACGenerator:
    def __init__(self):
        self.temp_counter = 1
        self.label_counter = 1
        self.code = []

    def new_temp(self):
        t = f"t{self.temp_counter}"
        self.temp_counter += 1
        return t

    def new_label(self):
        l = f"L{self.label_counter}"
        self.label_counter += 1
        return l

    def emit(self, instr):
        self.code.append(instr)

    def gen_expr(self, expr):
        """expr = (left, op, right) -> mengembalikan nama variabel/temp hasil"""
        left, op, right = expr
        if op is None:
            return left
        temp = self.new_temp()
        self.emit(f"{temp} = {left} {op} {right}")
        return temp

    def generate(self, for_node: ForNode):
        # init
        init = for_node.init
        result = self.gen_expr(init.expr)
        self.emit(f"{init.identifier} = {result}")

        label_start = self.new_label()
        label_body = self.new_label()
        label_end = self.new_label()

        self.emit(f"{label_start}:")
        cond = for_node.condition
        temp_cond = self.new_temp()
        self.emit(f"{temp_cond} = {cond.left} {cond.relop} {cond.right}")
        self.emit(f"ifFalse {temp_cond} goto {label_end}")
        self.emit(f"goto {label_body}")
        self.emit(f"{label_body}:")

        # body
        for stmt in for_node.body:
            result = self.gen_expr(stmt.expr)
            self.emit(f"{stmt.identifier} = {result}")

        # update
        upd = for_node.update
        if upd.op in ("++", "--"):
            arith = "+" if upd.op == "++" else "-"
            temp = self.new_temp()
            self.emit(f"{temp} = {upd.identifier} {arith} 1")
            self.emit(f"{upd.identifier} = {temp}")
        else:
            result = self.gen_expr(upd.expr)
            self.emit(f"{upd.identifier} = {result}")

        self.emit(f"goto {label_start}")
        self.emit(f"{label_end}:")

        return "\n".join(self.code)


# =====================================================================
# PIPELINE UTAMA
# =====================================================================

def compile_for_loop(source_code, verbose=True):
    if verbose:
        print(f"Source code:\n  {source_code}\n")

    # 1. Leksikal
    tokens = tokenize(source_code)
    if verbose:
        print("=== 1. Analisis Leksikal (Token) ===")
        print(tokens, "\n")

    # 2. Sintaksis
    parser = Parser(tokens)
    ast = parser.parse_for()
    if verbose:
        print("=== 2. Analisis Sintaksis (AST terbentuk) ===")
        print("ForNode(")
        print(f"  init      = {ast.init.var_type} {ast.init.identifier} = {ast.init.expr}")
        print(f"  condition = {ast.condition.left} {ast.condition.relop} {ast.condition.right}")
        print(f"  update    = {ast.update.identifier} {ast.update.op} {ast.update.expr}")
        print(f"  body      = {[(s.var_type, s.identifier, s.expr) for s in ast.body]}")
        print(")\n")

    # 3. Semantik
    analyzer = SemanticAnalyzer()
    symbol_table = analyzer.analyze(ast)
    if verbose:
        print("=== 3. Analisis Semantik (Symbol Table) ===")
        print(symbol_table, "\n")

    # 4. TAC
    generator = TACGenerator()
    tac = generator.generate(ast)
    if verbose:
        print("=== 4. Generasi Three-Address Code (TAC) ===")
        print(tac)

    return tokens, ast, symbol_table, tac


if __name__ == "__main__":
    source = "for ( int i = 0 ; i < 10 ; i++ ) { int sum = sum + i }"
    compile_for_loop(source)
