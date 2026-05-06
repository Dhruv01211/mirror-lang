# Mirror — A Reversible Programming Language

> *Every program has a reflection.*

**CS 420 — Programming Languages | SDSU | Dhruv Ramgiri**

Live site: [https://Dhruv01211.github.io/mirror-lang](https://Dhruv01211.github.io/mirror-lang)

---

## What is Mirror?

Mirror is a programming language built on **bijective computation** — a paradigm where every `bij` function is mathematically required to be invertible. Write `encrypt(x)` once; the `~` operator gives you `decrypt(x)` for free, with provable correctness.

In conventional languages, paired functions (encode/decode, parse/print, do/undo) are written **twice**, drift apart, and cause silent bugs. Mirror makes this class of bug structurally impossible.

---

## Quick Start

Requires Python 3.8+. No dependencies.

```bash
git clone https://github.com/Dhruv01211/mirror-lang.git
cd mirror-lang

# Run any program
python3 mirror.py programs/caesar.mirror
python3 mirror.py programs/hello_world.mirror
python3 mirror.py programs/swap.mirror
python3 mirror.py programs/bank_transfer.mirror
python3 mirror.py programs/fizzbuzz.mirror
```

---

## Language Overview

### The `bij` keyword

```mirror
bij caesar(msg: String, shift: Int) -> String {
    msg.shift(shift)
}

let encrypted = caesar("hello world", 7)   // "olssv dvysk"
let decrypted = ~caesar(encrypted, 7)      // "hello world" — free inverse
```

- `bij` declares a bijective function. The compiler rejects non-invertible ones.
- `~` inverts any `bij` at the call site — no extra code needed.
- `fn` declares a regular (non-bijective) function for I/O, loops, etc.

### Variables

```mirror
let x = 42        // immutable
var y = 0         // reversibly mutable
```

### Tuple destructuring

```mirror
let (a, b) = swap(x, y)
```

---

## Programs

| File | Description |
|------|-------------|
| `programs/hello_world.mirror` | String mirror — self-inverse `bij` |
| `programs/caesar.mirror` | Caesar cipher — encrypt and decrypt from one `bij` |
| `programs/swap.mirror` | Bijective swap — self-inverse tuple function |
| `programs/bank_transfer.mirror` | Reversible banking — 4 transactions, all reversed |
| `programs/fizzbuzz.mirror` | FizzBuzz using `fn` (non-bijective by design) |

---

## Interpreter Architecture

```
mirror.py
├── Lexer      — regex tokenizer, handles strings/ints/keywords/operators
├── Parser     — recursive descent, builds AST
└── Evaluator  — tree-walking interpreter
                 reverse=True flag flips arithmetic (+↔−) for bij inversion
```

The key insight: `~func(args)` re-executes the function body in **reverse mode**, where `+` and `-` are swapped. This gives additive bijections their free inverse — and string `.shift(n)` negates `n` automatically in reverse mode.

---

## Theoretical Foundation

- **Janus** — reversible imperative language (primary inspiration)
- **Bijective lambda calculi** — type-theoretic foundation
- **Landauer's principle** — reversible computation requires zero energy in theory
- **Quantum computing** — quantum gates are unitary = inherently reversible

---

## Author

Dhruv Ramgiri — [SDSU](https://sdsu.edu) · CS 420 Final Project
