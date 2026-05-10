from __future__ import annotations
from abc import ABC, abstractmethod


class State(ABC):
    @abstractmethod
    def __init__(self) -> None:
        pass

    @abstractmethod
    def check_self(self, char: str) -> bool:
        """Returns True if this state can accept the given character."""
        pass

    def check_next(self, next_char: str) -> "State":
        """
        Transitions to the next state that accepts next_char.
        Raises NotImplementedError if no transition exists (string rejected).
        """
        for state in self.next_states:
            if state.check_self(next_char):
                return state
        raise NotImplementedError("rejected string")


class StartState(State):
    """Initial state — no characters consumed, only transitions out."""

    def __init__(self):
        self.next_states: list[State] = []

    def check_self(self, char: str) -> bool:
        return False


class TerminationState(State):
    """Accepting (final) state. Reaching it means the string matched."""

    def __init__(self):
        self.next_states: list[State] = []

    def check_self(self, char: str) -> bool:
        return False


class DotState(State):
    """Matches any single character ('.' in regex)."""

    def __init__(self):
        self.next_states: list[State] = []

    def check_self(self, char: str) -> bool:
        return True


class AsciiState(State):
    """Matches exactly one specific ASCII letter or digit."""

    def __init__(self, symbol: str) -> None:
        self.next_states: list[State] = []
        self.curr_sym = symbol

    def check_self(self, curr_char: str) -> bool:
        return curr_char == self.curr_sym


class StarState(State):
    """
    Implements the '*' quantifier (zero or more occurrences).

    check_self returns True if:
      - char matches checking_state  →  we can loop (stay in this state), OR
      - char matches any successor   →  we can skip (zero-occurrence passthrough).

    check_next is non-greedy: it tries to advance first, then loops.
    This prevents '*' from greedily consuming characters that belong to later states.
    """

    def __init__(self, checking_state: State):
        self.next_states: list[State] = []
        self.checking_state = checking_state

    def check_self(self, char: str) -> bool:
        if self.checking_state.check_self(char):
            return True
        return any(s.check_self(char) for s in self.next_states)

    def check_next(self, next_char: str) -> "State":
        for state in self.next_states:
            if state.check_self(next_char):
                return state
        if self.checking_state.check_self(next_char):
            return self
        raise NotImplementedError("rejected string")


class PlusState(State):
    """
    Implements the '+' quantifier (one or more occurrences).

    Unlike StarState, PlusState cannot be entered via a zero-match path —
    the previous state must have already consumed one matching character.

    check_next is non-greedy: advance first, then loop.
    """

    def __init__(self, checking_state: State):
        self.next_states: list[State] = []
        self.checking_state = checking_state

    def check_self(self, char: str) -> bool:
        return self.checking_state.check_self(char)

    def check_next(self, next_char: str) -> "State":
        for state in self.next_states:
            if state.check_self(next_char):
                return state
        if self.checking_state.check_self(next_char):
            return self  # Loop
        raise NotImplementedError("rejected string")


class RegexFSM:
    """
    Compiles a simplified regular expression into a Finite State Machine,
    then uses that machine to check whether strings match.

    Supported syntax:
        a-z, A-Z, 0-9  — literal characters
        .               — any single character
        *               — zero or more of the preceding element
        +               — one or more of the preceding element
    """

    def __init__(self, regex_expr: str) -> None:
        self.start_state = StartState()
        states: list[State] = [self.start_state]

        for char in regex_expr:
            self.__process_token(char, states)

        states[-1].next_states.append(TerminationState())


    def __process_token(self, token: str, states: list[State]) -> None:
        """
        Extends the state chain by one token.

        For literals / dot: create a new state and link it after the tail.
        For * / +:         wrap the current tail in a quantifier state
                           and replace it in the parent's next_states list.
        """
        match token:
            case ".":
                new = DotState()
                states[-1].next_states.append(new)
                states.append(new)

            case "*":
                last = states.pop()
                star = StarState(last)
                states[-1].next_states.remove(last)
                states[-1].next_states.append(star)
                states.append(star)

            case "+":
                last = states.pop()
                plus = PlusState(last)
                states[-1].next_states.remove(last)
                states[-1].next_states.append(plus)
                states.append(plus)

            case _ if token.isascii():
                new = AsciiState(token)
                states[-1].next_states.append(new)
                states.append(new)

            case _:
                raise AttributeError(f"Unsupported token: '{token}'")

    def check_string(self, string: str) -> bool:
        """
        Returns True if the compiled FSM accepts `string`, False otherwise.

        Key subtlety — zero-match entry into Star/PlusState:
        When check_next returns a Star/PlusState but the character does NOT
        match checking_state (i.e. we entered via a successor match / zero
        occurrences), the character must NOT be consumed.  We update the
        current state and re-process the same character from there.
        """
        current: State = self.start_state
        i = 0

        while i < len(string):
            char = string[i]
            try:
                next_state = current.check_next(char)
            except NotImplementedError:
                return False


            if isinstance(next_state, (StarState, PlusState)):
                if not next_state.checking_state.check_self(char):
                    current = next_state
                    continue

            current = next_state
            i += 1

        return self._can_terminate(current)

    def _can_terminate(self, state: State, _visited: set = None) -> bool:
        """
        Returns True if TerminationState is reachable from `state`
        without consuming any more characters.

        Free (epsilon) transitions are allowed only through StarStates
        (zero occurrences).  PlusState requires at least one consumed
        character, so it is NOT a free transition.
        """
        if _visited is None:
            _visited = set()
        if id(state) in _visited:
            return False
        _visited.add(id(state))

        if isinstance(state, TerminationState):
            return True
        for nxt in state.next_states:
            if isinstance(nxt, TerminationState):
                return True
            if isinstance(nxt, StarState) and self._can_terminate(nxt, _visited):
                return True
        return False



if __name__ == "__main__":
    print("=== Assignment examples ===")
    regex_pattern = "a*4.+hi"
    regex_compiled = RegexFSM(regex_pattern)
    print(f'"{regex_pattern}" vs "aaaaaa4uhi" →', regex_compiled.check_string("aaaaaa4uhi"))  # True
    print(f'"{regex_pattern}" vs "4uhi"       →', regex_compiled.check_string("4uhi"))        # True
    print(f'"{regex_pattern}" vs "meow"       →', regex_compiled.check_string("meow"))        # False

    print("\n=== Literal matching ===")
    r = RegexFSM("abc")
    print(f'"abc" vs "abc"  →', r.check_string("abc"))   # True
    print(f'"abc" vs "ab"   →', r.check_string("ab"))    # False
    print(f'"abc" vs "abcd" →', r.check_string("abcd"))  # False

    print("\n=== Star (zero or more) ===")
    r = RegexFSM("a*b")
    print(f'"a*b" vs "b"    →', r.check_string("b"))     # True  (zero a's)
    print(f'"a*b" vs "ab"   →', r.check_string("ab"))    # True
    print(f'"a*b" vs "aaab" →', r.check_string("aaab"))  # True
    print(f'"a*b" vs "c"    →', r.check_string("c"))     # False

    print("\n=== Plus (one or more) ===")
    r = RegexFSM("a+b")
    print(f'"a+b" vs "b"    →', r.check_string("b"))     # False (zero a's not allowed)
    print(f'"a+b" vs "ab"   →', r.check_string("ab"))    # True
    print(f'"a+b" vs "aaab" →', r.check_string("aaab"))  # True

    print("\n=== Dot (any character) ===")
    r = RegexFSM("a.b")
    print(f'"a.b" vs "axb"  →', r.check_string("axb"))  # True
    print(f'"a.b" vs "a1b"  →', r.check_string("a1b"))  # True
    print(f'"a.b" vs "ab"   →', r.check_string("ab"))   # False

    print("\n=== Digits ===")
    r = RegexFSM("1*2")
    print(f'"1*2" vs "2"    →', r.check_string("2"))     # True
    print(f'"1*2" vs "112"  →', r.check_string("112"))   # True
    print(f'"1*2" vs "1113" →', r.check_string("1113"))  # False

    print("\n=== Upper-case letters ===")
    r = RegexFSM("A+B")
    print(f'"A+B" vs "AB"   →', r.check_string("AB"))   # True
    print(f'"A+B" vs "AAB"  →', r.check_string("AAB"))  # True
    print(f'"A+B" vs "B"    →', r.check_string("B"))    # False

    print("\n=== Consecutive stars ===")
    r = RegexFSM("a*b*c")
    print(f'"a*b*c" vs "c"     →', r.check_string("c"))      # True
    print(f'"a*b*c" vs "abc"   →', r.check_string("abc"))    # True
    print(f'"a*b*c" vs "aabc"  →', r.check_string("aabc"))   # True
    print(f'"a*b*c" vs "bbbc"  →', r.check_string("bbbc"))   # True
    print(f'"a*b*c" vs "aabbc" →', r.check_string("aabbc"))  # True
