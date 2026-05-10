# Lab: Regex FSM — Finite State Machine for Regular Expressions

## Description

This lab implements a simplified regex engine using a **Finite State Machine (FSM)** built with the **State design pattern**. The engine compiles a regex string into a chain of state objects and then runs that machine character-by-character to decide whether an input string matches.

---

## Supported syntax

| Symbol | Meaning |
|--------|---------|
| `a`–`z`, `A`–`Z`, `0`–`9` | Literal ASCII character |
| `.` | Any single character |
| `*` | Zero or more of the preceding element |
| `+` | One or more of the preceding element |

---

## How to run

```bash
python regex_fsm.py
```

Python 3.10+ is required (uses structural pattern matching — `match`/`case`).

---

## Implementation explanation

### State classes

Each state implements two core methods:

- **`check_self(char)`** — returns `True` if this state can accept `char`.
- **`check_next(char)`** — scans `next_states` and returns the first state whose `check_self(char)` is `True`; raises `NotImplementedError` if none match (string rejected).

| Class | Role |
|-------|------|
| `StartState` | Entry point; no characters consumed |
| `TerminationState` | Accepting state; string is matched when reached |
| `AsciiState(symbol)` | Accepts exactly `symbol` |
| `DotState` | Accepts any character |
| `StarState(checking_state)` | Implements `*` — zero or more |
| `PlusState(checking_state)` | Implements `+` — one or more |

### `StarState` and `PlusState`

Both wrap a `checking_state` (the state being quantified) and override `check_next` with **non-greedy** logic:

```
check_next(char):
    1. Try to advance to any next_state first (prefer moving forward)
    2. If none match, loop back to self if checking_state accepts char
    3. Otherwise → reject
```

Non-greedy ordering is essential — without it, `.*hi` would consume `h` and `i` itself, leaving nothing for the literal states.

`StarState.check_self` returns `True` for two cases:
- char matches the repeated element (loop scenario), or
- char matches a successor state (zero-occurrence passthrough).

`PlusState.check_self` only returns `True` for the repeated element, meaning it cannot be entered "for free" (at least one character must be consumed to enter it).

### FSM construction (`RegexFSM.__init__`)

The builder maintains a `states` list — an ordered chain of states from `StartState` to the current tail. For each token in the regex:

- **Literal / dot**: create new state, link it after the tail, push onto chain.
- **`*` / `+`**: pop the tail (`last`), create a quantifier state wrapping `last`, replace `last` in the parent's `next_states`, push the quantifier state.

After the loop, a `TerminationState` is appended to the tail.

### `check_string`

The main matching loop runs an index `i` over the input string. At each step it calls `current.check_next(char)`:

- **Normal transition** — consume the character, advance `i`, update `current`.
- **Zero-match entry into Star/Plus** — if the returned state is a quantifier but `char` does NOT match its `checking_state`, the character was matched by a *successor* (we slipped through the quantifier). The character must **not** be consumed; we update `current` and re-run the same `i`.

### `_can_terminate`

At end of string, we check if `TerminationState` is reachable from the current state without consuming anything. `StarState` transitions count as free (zero occurrences); `PlusState` transitions do not.

---

## Example output

```
=== Assignment examples ===
"a*4.+hi" vs "aaaaaa4uhi" → True
"a*4.+hi" vs "4uhi"       → True
"a*4.+hi" vs "meow"       → False

=== Star (zero or more) ===
"a*b" vs "b"    → True
"a*b" vs "ab"   → True
"a*b" vs "aaab" → True
"a*b" vs "c"    → False

=== Plus (one or more) ===
"a+b" vs "b"    → False
"a+b" vs "ab"   → True
"a+b" vs "aaab" → True

=== Dot (any character) ===
"a.b" vs "axb"  → True
"a.b" vs "a1b"  → True
"a.b" vs "ab"   → False

=== Consecutive stars ===
"a*b*c" vs "c"     → True
"a*b*c" vs "aabbc" → True
```

---

## Design decisions and trade-offs

**Non-greedy quantifiers.** A purely greedy `.*` or `.+` would swallow all remaining characters, making it impossible to match anything after the quantifier. Non-greedy ordering (advance first, then loop) solves this without requiring backtracking or full NFA simulation.

**Zero-match passthrough.** When `*` is applied, the string might contain zero occurrences of the repeated element. Handled in `check_string` by detecting when we enter a quantifier state via a successor match and re-processing the character.

**`_can_terminate` with epsilon paths.** At end-of-string, a `StarState` is silently skippable (zero more occurrences), so we recursively follow only `StarState` transitions to find `TerminationState`. `PlusState` is not epsilon-skippable because at least one occurrence is required before we even enter it.
