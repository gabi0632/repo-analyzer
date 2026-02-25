# Tree-Sitter Integration Analysis

## What is Tree-Sitter?

Tree-sitter is a parser generator library that builds fast, incremental, error-tolerant parsers for programming languages. It produces concrete syntax trees (CSTs) that can be traversed and queried with a pattern-matching language.

**Python package:** `tree-sitter` (v0.25.2, MIT license, Python >= 3.10)
Each language grammar is a separate package (e.g., `tree-sitter-python`, `tree-sitter-javascript`).

### Quick API Example

```python
import tree_sitter_python as tspython
from tree_sitter import Language, Parser, Query, QueryCursor

PY_LANGUAGE = Language(tspython.language())
parser = Parser(PY_LANGUAGE)
tree = parser.parse(b"def foo():\n    pass")

# Traverse
cursor = tree.walk()
cursor.goto_first_child()

# Query
query = Query(PY_LANGUAGE, '(function_definition name: (identifier) @func)')
qcursor = QueryCursor(query)
captures = qcursor.captures(tree.root_node)
# captures["func"] -> [<Node "foo">]
```

---

## Current Parsing Approach vs. Tree-Sitter

### 1. Python Parser (`python_parser.py`)

**Current:** Uses Python's built-in `ast` module. This is the most complete parser -- extracts imports, functions, classes, methods, call sites, docstrings, and `__init__` properties with type annotations.

**Tree-sitter alternative:**
```python
# Current (ast)
syntax_tree = ast.parse(content)
for node in ast.iter_child_nodes(syntax_tree):
    if isinstance(node, ast.FunctionDef):
        ...

# Tree-sitter equivalent
query = Query(PY_LANGUAGE, '(function_definition name: (identifier) @name)')
cursor = QueryCursor(query)
for name, nodes in cursor.captures(tree.root_node).items():
    ...
```

**Verdict: NO CHANGE RECOMMENDED**

The built-in `ast` module is:
- Zero-dependency (already in stdlib)
- Perfectly accurate for Python (it IS the Python parser)
- Provides `ast.unparse()` for type annotations -- tree-sitter doesn't have an equivalent
- Provides `ast.get_docstring()` -- would need manual extraction with tree-sitter
- Gives you `ast.walk()` for recursive call extraction -- simpler than tree-sitter cursor traversal

Switching to tree-sitter here would add a dependency and code complexity for no accuracy gain. The only edge case where tree-sitter wins is parsing syntactically invalid Python (tree-sitter is error-tolerant, `ast.parse` raises `SyntaxError`), but the current code already handles that with the `try/except` returning an empty `FileAnalysis`.

---

### 2. JavaScript/TypeScript Parser (`js_parser.py`)

**Current:** 100% regex-based. 4 function patterns, 1 class pattern, 1 method pattern, brace-counting for class bodies.

**Current limitations:**
- **No call extraction** -- `FunctionInfo.calls` is always empty for JS files
- **No docstring extraction**
- Brace-counting for class bodies is fragile (breaks on braces inside strings/template literals)
- Regex patterns miss edge cases (destructured exports, computed method names, decorators)
- No TypeScript-specific features (interfaces, type aliases, generics, enums)

**Tree-sitter alternative:**
```python
import tree_sitter_javascript as tsjs
from tree_sitter import Language, Parser, Query, QueryCursor

JS_LANGUAGE = Language(tsjs.language())
parser = Parser(JS_LANGUAGE)

# Extract ALL function declarations, arrow functions, and methods in one query
FUNC_QUERY = Query(JS_LANGUAGE, '''
  (function_declaration name: (identifier) @name) @func
  (variable_declarator
    name: (identifier) @name
    value: [(arrow_function) (function_expression)]) @func
  (method_definition name: (property_identifier) @name) @func
''')

# Extract call expressions (CURRENTLY IMPOSSIBLE with regex)
CALL_QUERY = Query(JS_LANGUAGE, '''
  (call_expression
    function: [(identifier) @call
               (member_expression property: (property_identifier) @call)])
''')

# Extract ES6 imports
IMPORT_QUERY = Query(JS_LANGUAGE, '''
  (import_statement source: (string) @source)
''')

# Extract classes with inheritance
CLASS_QUERY = Query(JS_LANGUAGE, '''
  (class_declaration
    name: (identifier) @name
    (class_heritage (identifier) @base)?) @class
''')
```

**Verdict: STRONG CANDIDATE FOR CHANGE**

This is where tree-sitter adds the most value:

| Feature | Current (regex) | Tree-sitter |
|---------|----------------|-------------|
| Function extraction | Partial (4 patterns, misses edge cases) | Complete |
| Class extraction | Basic (no nested classes) | Complete |
| Method extraction | Brace-counting (fragile) | Accurate |
| **Call extraction** | **Not implemented** | **Fully supported** |
| Import extraction | ES6 + require only | All forms |
| TypeScript support | Same regex (no TS features) | Separate grammar, full support |
| Template literals | Breaks brace-counting | Handled correctly |
| Error recovery | Fails silently | Partial results |
| Decorators | Not supported | Supported |

**Biggest win: Enables JS/TS call graphs.** Currently `call_graph.py` produces empty graphs for JS projects because `js_parser.py` never populates `FunctionInfo.calls`. With tree-sitter, you'd get call extraction for free.

**New dependencies:**
```
tree-sitter>=0.25
tree-sitter-javascript>=0.23
tree-sitter-typescript>=0.23  # optional, for .ts/.tsx
```

---

### 3. Generic Parser (`generic_parser.py`)

**Current:** Regex-based, supports Go, Rust, Java, C, C++, C#, Ruby, PHP via pattern lists.

**Current limitations (from README):**
- Won't catch Go interface methods
- Won't catch Rust `impl` blocks
- Won't catch Java annotations
- No call extraction for any language
- No docstring extraction
- No class inheritance extraction
- Line-by-line matching misses multi-line declarations

**Tree-sitter alternative:** Replace per-language regex patterns with per-language tree-sitter grammars:

```python
LANGUAGE_GRAMMARS = {
    ".go": ("tree-sitter-go", GO_QUERIES),
    ".rs": ("tree-sitter-rust", RUST_QUERIES),
    ".java": ("tree-sitter-java", JAVA_QUERIES),
    ".c": ("tree-sitter-c", C_QUERIES),
    ".rb": ("tree-sitter-ruby", RUBY_QUERIES),
    # ...
}

# Example: Go queries
GO_QUERIES = {
    "functions": '(function_declaration name: (identifier) @name) @func',
    "methods": '(method_declaration name: (field_identifier) @name) @method',
    "imports": '(import_spec path: (interpreted_string_literal) @path)',
    "structs": '(type_declaration (type_spec name: (type_identifier) @name)) @type',
    "interfaces": '(type_declaration (type_spec name: (type_identifier) @name type: (interface_type))) @iface',
    "calls": '(call_expression function: [(identifier) @call (selector_expression field: (field_identifier) @call)])',
}
```

**Verdict: GOOD CANDIDATE, BUT INCREMENTAL**

Adding tree-sitter for every language at once is a big lift. Recommended approach:

1. **Phase 1:** Add tree-sitter for JS/TS only (biggest impact, enables call graphs)
2. **Phase 2:** Add Go and Rust grammars (most common after Python/JS)
3. **Phase 3:** Add remaining languages as needed
4. **Keep regex fallback** for languages without a tree-sitter grammar installed

Each language grammar is a separate pip package (~1-5 MB each), so you can add them incrementally.

---

## Concrete Implementation Plan

### What to change

#### A. New file: `code_analyzer/ts_parser.py` (tree-sitter based JS/TS parser)

Replaces `js_parser.py` for JS/TS files. Structure:

```python
from tree_sitter import Language, Parser, Query, QueryCursor

# Lazy-load grammars (only import if installed)
_JS_PARSER = None
_TS_PARSER = None

def _get_js_parser():
    global _JS_PARSER
    if _JS_PARSER is None:
        import tree_sitter_javascript as tsjs
        lang = Language(tsjs.language())
        _JS_PARSER = (Parser(lang), _build_queries(lang))
    return _JS_PARSER

def parse_js_ts_file(path: str, content: str) -> FileAnalysis:
    parser, queries = _get_js_parser()  # or _get_ts_parser() for .ts
    tree = parser.parse(content.encode("utf-8"))

    imports = _run_import_query(queries["imports"], tree.root_node, content)
    functions = _run_function_query(queries["functions"], tree.root_node, path, content)
    classes = _run_class_query(queries["classes"], tree.root_node, path, content)

    # NEW: extract calls per function (currently missing)
    for func in functions:
        func.calls = _extract_calls_in_range(
            queries["calls"], tree.root_node, func.start_byte, func.end_byte, content
        )

    return FileAnalysis(path=path, imports=imports, functions=functions, classes=classes)
```

#### B. Modify `code_analyzer/__init__.py`

```python
# Change the JS/TS branch:
if file_extension in _JS_EXTENSIONS:
    try:
        from .ts_parser import parse_js_ts_file
        analysis = parse_js_ts_file(filepath, content)
    except ImportError:
        # Fallback if tree-sitter not installed
        analysis = parse_js_file(filepath, content)
```

#### C. Update `requirements.txt`

```
tree-sitter>=0.25,<1
tree-sitter-javascript>=0.23,<1
```

Optional (for TypeScript):
```
tree-sitter-typescript>=0.23,<1
```

#### D. Keep `js_parser.py` as fallback

Don't delete it. If tree-sitter isn't installed (e.g., in a minimal deployment), the regex parser still works. This gives you graceful degradation.

#### E. No changes to `python_parser.py`

The `ast` module is already optimal here.

#### F. No changes to `call_graph.py`

The call graph builder already works with `FunctionInfo.calls` -- once JS files populate that field via tree-sitter, call graphs will work automatically for JS/TS projects with zero changes to `call_graph.py`.

#### G. No changes to `models.py`

The existing `FunctionInfo`, `ClassInfo`, `FileAnalysis` models already have all the fields needed. Tree-sitter just fills in what regex couldn't.

---

## What You Gain

| Improvement | Impact |
|-------------|--------|
| JS/TS call graphs | Currently empty, would be fully populated |
| JS/TS parsing accuracy | No more brace-counting bugs, handles template literals |
| TypeScript support | Interfaces, enums, type aliases, generics |
| Decorator extraction | Currently missed for JS/TS |
| Error-tolerant parsing | Partial results from broken JS/TS files |
| Foundation for more languages | Easy to add Go, Rust, Java later |

## What You Pay

| Cost | Details |
|------|---------|
| New dependencies | `tree-sitter` (1.5 MB) + `tree-sitter-javascript` (0.5 MB) |
| Learning curve | Tree-sitter query syntax (S-expressions) |
| Code to write | ~150-200 lines for `ts_parser.py` |
| No change to Python parsing | `ast` module stays, no disruption |

## Risks

- **tree-sitter query syntax is a learning curve** -- S-expressions aren't intuitive at first, but queries are very composable once you learn them
- **Grammar packages need periodic updates** -- language grammars are community-maintained; JavaScript and TypeScript grammars are very actively maintained
- **Node type names differ per language** -- each grammar has its own node types (e.g., `function_declaration` in JS vs `function_definition` in Python). You can discover them by printing `tree.root_node.sexp()` for a sample file

## Recommendation

**Start with JS/TS only.** It's the highest-impact, lowest-risk change:
- Unlocks call graphs for the second most common language in repos
- Fixes real parsing bugs (brace-counting)
- Doesn't touch the working Python parser
- Adds only 2 small dependencies
- ~150 lines of new code
- Old regex parser stays as fallback
