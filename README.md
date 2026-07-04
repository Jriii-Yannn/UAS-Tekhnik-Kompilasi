# Tugas Kompilasi: Simulasi Tahapan Kompiler pada Konstruksi *For-Loop*

## 1. Konstruksi yang Dipilih

Konstruksi yang diimplementasikan adalah **perulangan (looping) `for`**, dengan format umum:

```
for ( init ; condition ; update ) { statements }
```

Contoh input yang digunakan sebagai studi kasus:

```
for ( int i = 0 ; i < 10 ; i++ ) { int sum = sum + i }
```

Konstruksi ini dipilih karena melibatkan tiga komponen sekaligus (inisialisasi,
kondisi, update) yang membuat proses parsing dan pembentukan Three-Address
Code (TAC) lebih menarik untuk dianalisis dibanding konstruksi if-else biasa,
terutama pada bagian pembentukan label lompatan (`goto`) untuk perulangan.

## 2. Pattern / Tata Bahasa (BNF)

Grammar didefinisikan menggunakan pendekatan **Backus-Naur Form (BNF)**:

```
<for_stmt>   ::= "for" "(" <init> ";" <condition> ";" <update> ")"
                 "{" <statements> "}"

<init>       ::= [<type>] <id> "=" <value>
<condition>  ::= <id> <relop> <value>
<update>     ::= <id> ("++" | "--")
               | <id> "=" <id> <op> <value>

<statements> ::= <statement> | <statement> <statements>
<statement>  ::= [<type>] <id> "=" <expr>

<expr>       ::= <id> <op> <id>
               | <id> <op> <value>
               | <value>
               | <id>

<type>       ::= "int" | "float"
<relop>      ::= "==" | "!=" | "<" | ">" | "<=" | ">="
<op>         ::= "+" | "-" | "*" | "/"
```

## 3. Arsitektur Program

Seluruh pipeline diimplementasikan dalam satu file: `src/for_loop_compiler.py`,
dengan Python murni (tanpa library eksternal), dan terbagi menjadi 4 komponen
utama yang berurutan:

### 3.1 Analisis Leksikal (`tokenize`)
Menggunakan satu **regex gabungan** (`MASTER_REGEX`) yang mendefinisikan seluruh
jenis token (`FOR`, `TYPE`, `ID`, `NUMBER`, `RELOP`, `OP_INC`, `ASSIGN`, `OP`,
tanda kurung/kurawal, dan `SEMI`). Fungsi `tokenize()` memindai source code
karakter demi karakter menggunakan `re.finditer`, membuang whitespace, dan
melempar `LexicalError` jika menemukan karakter yang tidak dikenali.

**Output tahap ini:** list objek `Token(kind, value)`.

### 3.2 Analisis Sintaksis (`Parser` → AST)
Parser bertipe **recursive descent**, mengikuti grammar BNF di atas secara
langsung — tiap rule BNF punya satu method (`parse_for`, `parse_assignment`,
`parse_condition`, `parse_update`, `parse_statements`, `parse_expr`).

AST direpresentasikan dengan class sederhana:
- `ForNode` — node akar, menyimpan `init`, `condition`, `update`, `body`
- `AssignNode` — representasi assignment/deklarasi (`tipe`, `id`, `expr`)
- `ConditionNode` — representasi kondisi (`left`, `relop`, `right`)
- `UpdateNode` — representasi update (`++`, `--`, atau assignment biasa)

Jika token yang ditemukan tidak sesuai urutan grammar, parser melempar
`SyntaxAnalysisError`.

### 3.3 Analisis Semantik (`SemanticAnalyzer`)
Melakukan pengecekan dasar menggunakan **symbol table** (dictionary
`{nama_variabel: tipe}`):

1. Variabel harus dideklarasikan (punya `<type>`) sebelum dipakai di
   condition/update/body.
2. Tidak boleh ada **redeklarasi** variabel yang sama.
3. Setiap operand pada suatu ekspresi harus berupa **literal angka** atau
   **variabel yang sudah terdaftar** di symbol table — jika tidak,
   `SemanticError` dilempar (contoh kasus: variabel `undeclared_var` dipakai
   tanpa dideklarasikan lebih dulu).

### 3.4 Generasi Kode Antara / TAC (`TACGenerator`)
Menerjemahkan AST menjadi **Three-Address Code**, dengan aturan:
- Setiap ekspresi biner (`a + b`) dipecah menjadi variabel sementara baru
  (`t1`, `t2`, ...) melalui `new_temp()`.
- Struktur loop dibentuk dengan 3 label: `L_start` (pengecekan kondisi),
  `L_body` (isi loop), dan `L_end` (keluar loop) — mengikuti pola umum
  penerjemahan while/for pada compiler klasik:

```
i = 0
L1:
t1 = i < 10
ifFalse t1 goto L3
goto L2
L2:
t2 = sum + i
sum = t2
t3 = i + 1
i = t3
goto L1
L3:
```

## 4. Cara Menjalankan

```bash
cd src
python3 for_loop_compiler.py
```

Program akan mencetak keempat tahap secara berurutan (token → AST → symbol
table → TAC) untuk source code contoh yang ada di bagian `if __name__ ==
"__main__":`. Untuk mencoba input lain, ubah variabel `source` di bagian
tersebut, atau import fungsi `compile_for_loop(source_code)` dari modul lain.

Contoh mencoba kasus error semantik (variabel belum dideklarasikan):

```python
from for_loop_compiler import compile_for_loop
compile_for_loop("for ( i = 0 ; i < 10 ; i++ ) { x = x + 1 }")
# -> SemanticError: Variabel 'i' dipakai tanpa deklarasi tipe.
```

## 5. Struktur Folder

```
tugas_compiler/
├── README.md
└── src/
    └── for_loop_compiler.py
```

## 6. Batasan / Catatan

- Parser ini dibuat sederhana untuk mendukung satu bentuk ekspresi biner
  saja per statement (belum mendukung operator precedence atau ekspresi
  bersarang seperti `a + b * c`).
- Tidak ada dukungan nested for-loop di dalam body (di luar cakupan tugas).
- Fokus utama adalah menunjukkan **alur data antar tahap kompilasi**
  (token → AST → symbol table → TAC), bukan membangun compiler produksi.
