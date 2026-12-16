"""
Self explanatory: CLI helper untuk membantu prompt input, output, dan styling
"""

import asyncio
import os
import time
from typing import Any, NamedTuple, cast

from prompt_toolkit import Application
from prompt_toolkit.application import get_app
from prompt_toolkit.buffer import Buffer
from prompt_toolkit.filters import Condition, is_done
from prompt_toolkit.formatted_text import ANSI, to_formatted_text
from prompt_toolkit.key_binding import KeyBindings
from prompt_toolkit.layout import ConditionalContainer, HSplit, Layout, Window
from prompt_toolkit.layout.controls import BufferControl, FormattedTextControl
from prompt_toolkit.layout.processors import Processor, Transformation
from prompt_toolkit.output import create_output

from rich.errors import MarkupError
from rich.live import Live
from rich.markup import escape
from rich.style import Style
from rich.text import Text

from .utils import console

__all__ = ["text", "select", "confirm", "combobox", "spinner", "render_list"]

MARK = "◈ "
PAD = " " * len(MARK)  # everything lines up with the question text
ERROR_SECONDS = 2      # how long an input error replaces the input line
OK, FAIL = "✓", "✘"
SPINNER_FRAMES = ("◐", "◓", "◑", "◒")
SPINNER_INTERVAL = 0.1

ASK, DONE, ERR, DIM = "cyan", "green", "red", "#8a8a93"  # rich styles

_DIM = Style(color=DIM)

if os.name == "nt":
    os.system("")  # enable ANSI in Windows terminals

def _markup(value) -> Text:
    """Markup string or Text -> Text. Broken markup is shown literally."""
    if isinstance(value, Text):
        return value
    try:
        return console.render_str(str(value), highlight=False)
    except MarkupError:
        return Text(str(value))

def _styled(value, style) -> Text:
    return Text.assemble(_markup(value), style=style)

def _frags(value):
    """Rich Text/markup -> prompt_toolkit fragments.

    Rich renders the ANSI, prompt_toolkit's own `ANSI` parser reads it back.
    """
    text = _markup(value).copy()
    text.stylize_before(text.style)  # Text.render only looks at spans, not the base style
    parts = []
    for seg in text.render(console):
        style = seg.style
        if style and style.dim:
            style = _DIM + style  # the ANSI parser ignores "faint": use the gray instead
        parts.append(style.render(seg.text, color_system=cast(Any, console.color_system))
                     if style else seg.text)
    return to_formatted_text(ANSI("".join(parts)))

class _Opt(NamedTuple):
    label: Text  # shown on screen
    value: Any   # what the prompt returns

    @property
    def names(self):  # lowercased label + value, for searching
        return self.label.plain.casefold(), str(self.value).casefold()

def _options(choices):
    """'label' or ('label', value). A plain label returns its text without markup."""
    opts = []
    for choice in choices:
        label, value = choice if isinstance(choice, tuple) else (choice, None)
        label = _markup(label)
        opts.append(_Opt(label, label.plain if value is None else value))
    return opts

def _output():
    """prompt_toolkit output on the console's own stream (None = its default)."""
    try:
        return create_output(stdout=cast(Any, console.file))
    except Exception:
        return None

def _line(content, **kwargs):
    """Dynamic text: `content()` returns a rich Text (or markup). No cursor."""
    return Window(FormattedTextControl(lambda: _frags(content()), show_cursor=False),
                  dont_extend_height=True, wrap_lines=True, **kwargs)

def _when_asking(container, condition=lambda: True):
    """Shown only while the question is unanswered."""
    return ConditionalContainer(container, Condition(condition) & ~is_done)

def _hint(text, show=lambda: True):
    """Sticky instruction line under the list.

    When `show()` is false the line stays blank (its row is kept), so the
    layout never jumps.
    """
    return _when_asking(_line(lambda: Text(PAD + text, DIM) if show() else Text()))

def _bullet(active, picked=False):
    return Text("● " if active or picked else "○ ", DONE if picked else "")

def _bind_arrows(keys, move):
    for key, step in (("up", -1), ("c-p", -1), ("down", 1), ("c-n", 1)):
        keys.add(key)(lambda event, step=step: move(step))

def _ask(message, state, body, keys):
    """'◈ question' header + body; cyan while asking, red on error, green once answered."""

    @keys.add("c-c")
    def cancel(event):
        event.app.exit(exception=KeyboardInterrupt())

    def mark():
        return DONE if state["done"] else ERR if state.get("error") else ASK

    title = _styled(message, "bold")
    header = _line(lambda: Text.assemble((MARK, mark()), title))
    spacer = _when_asking(Window(height=1))  # keeps the prompt off the terminal's last line
    value = Application(layout=Layout(HSplit([header, *body, spacer])),
                        key_bindings=keys, output=_output()).run()
    console.print()
    return value

def _finish(event, state, value):
    state["done"] = True
    event.app.exit(result=value)

def _rows(items, index, state, size, marker):
    """Scrollable list. `marker(i, item)` -> Text shown after the indent.

    Hidden rows are counted on the right edge: '▴ N more' on the first
    row, '▾ N more' on the last row. Long rows are cut with '…'.
    """
    total = len(items)
    top = state["top"]
    if index >= 0:  # index -1 = focus is elsewhere (the input), keep the view
        top = index if index < top else max(top, index - size + 1)
    top = state["top"] = max(0, min(top, total - size))
    shown = items[top:top + size]
    above, below = top, total - top - len(shown)
    width = get_app().output.get_size().columns - 2  # 2 columns of right padding

    rows = []
    for n, item in enumerate(shown):
        row = Text.assemble(PAD, marker(top + n, item))
        note = (f"▾ {below} more" if n == len(shown) - 1 and below
                else f"▴ {above} more" if n == 0 and above else "")
        if note:
            row.truncate(width - len(note) - 1, overflow="ellipsis", pad=True)
            row.append(f" {note}", DIM)
        else:
            row.truncate(width, overflow="ellipsis")
        rows.append(row)
    return Text("\n").join(rows)

def select(message, choices, hints=None, default=None, multi=False, max_rows=5) -> Any:
    """Pick with ↑/↓ and Enter.

    choices: 'label' (markup ok, returns the label without markup)
             or ('label', value) (returns value).
    hints:   {value: 'note'} shown on the active row (markup ok).
    default: a value.
    multi=True: Space toggles (green ●), Enter returns a list of values.
    """
    opts = _options(choices)
    values = [o.value for o in opts]
    notes = {value: _styled(Text.assemble(" (", _markup(note), ")"), DIM)
             for value, note in (hints or {}).items()}
    size = min(len(opts), max_rows)  # reserve only what is needed
    state: dict[str, Any] = {"done": False, "top": 0, "picked": set(), "result": Text(),
                             "index": values.index(default) if default in values else 0}
    keys = KeyBindings()

    def move(step):
        state["index"] = (state["index"] + step) % len(opts)

    _bind_arrows(keys, move)

    if multi:
        @keys.add("space")
        def toggle(event):
            state["picked"] ^= {state["index"]}

    @keys.add("enter")
    def submit(event):
        if multi:
            picked = [o for i, o in enumerate(opts) if i in state["picked"]]
            value = [o.value for o in picked]
            state["result"] = Text(", ").join([o.label for o in picked]) or Text("(none)")
        else:
            opt = opts[state["index"]]
            value, state["result"] = opt.value, opt.label
        _finish(event, state, value)

    def marker(i, opt):
        active = i == state["index"]
        return Text.assemble(_bullet(active, multi and i in state["picked"]),
                             _styled(opt.label, "bold" if active else ""),
                             notes.get(opt.value, "") if active else "")

    body = [
        _when_asking(_line(lambda: _rows(opts, state["index"], state, size, marker),
                           height=size)),
        _hint("[↑/↓] move  [space] toggle  [enter] confirm" if multi
              else "[↑/↓] move  [enter] select"),
        ConditionalContainer(
            _line(lambda: _styled(Text.assemble(PAD, state["result"]), DIM)),
            Condition(lambda: state["done"])),
    ]
    return _ask(message, state, body, keys)

def confirm(message, default=True) -> bool:
    return select(message, [("Yes", True), ("No", False)], default=default)

class _InputLine(Processor):
    """Indents the input, draws the placeholder while empty, shows errors in place."""

    def __init__(self, placeholder, state):
        self.placeholder, self.state = placeholder, state

    def apply_transformation(self, transformation_input):
        if self.state["error"]:
            return Transformation([("", PAD), *_frags(_styled(self.state["error"], ERR))],
                                  source_to_display=lambda i: len(PAD),
                                  display_to_source=lambda i: 0)
        fragments = [("", PAD)] + transformation_input.fragments
        if not transformation_input.document.text and not self.state["done"]:
            fragments += self.placeholder
        return Transformation(fragments,
                              source_to_display=lambda i: i + len(PAD),
                              display_to_source=lambda i: max(0, i - len(PAD)))

def _search(opts, query):
    """Prefix matches first, then substring matches (on label and value)."""
    q = query.strip().casefold()

    def rank(opt):
        return (0 if any(n.startswith(q) for n in opt.names)
                else 1 if any(q in n for n in opt.names) else 2)

    return [o for o in sorted(opts, key=rank) if rank(o) < 2] if q else []

def _input(message, placeholder, resolve, opts=(), max_rows=4, not_found="(not found)"):
    """Single-line input with an optional suggestion list.

    resolve(typed, picked_opt_or_None) -> (value, error_or_None)
    An error replaces the input line for ERROR_SECONDS, or until the next
    edit/arrow key.
    """
    state: dict[str, Any] = {"done": False, "matches": [], "index": -1, "error": None, "top": 0, "token": 0}
    placeholder = _frags(_styled(placeholder, DIM))
    not_found = _styled(not_found, DIM) if not_found else None

    def clear_error():
        state["error"] = None
        state["token"] += 1  # invalidates any pending expiry timer

    def on_change(buf):
        # text changed -> search again, focus returns to the input
        clear_error()
        state.update(matches=_search(opts, buf.text), index=-1, top=0)

    buffer = Buffer(multiline=False, on_text_changed=on_change)
    keys = KeyBindings()

    def move(step):
        clear_error()
        total = len(state["matches"])
        if total:  # index -1 = the input itself
            state["index"] = (state["index"] + 1 + step) % (total + 1) - 1

    _bind_arrows(keys, move)

    @keys.add("enter")
    def submit(event):
        index = state["index"]
        picked = state["matches"][index] if index >= 0 else None
        value, error = resolve(buffer.text.strip(), picked)
        if error:
            clear_error()
            state["error"] = _markup(error)
            token, app = state["token"], event.app

            def expire():
                if state["token"] == token:
                    clear_error()
                    app.invalidate()

            asyncio.get_running_loop().call_later(ERROR_SECONDS, expire)
            return
        buffer.text = str(value)
        _finish(event, state, value)

    def marker(i, opt):
        return Text.assemble(_bullet(i == state["index"]), opt.label)

    def suggestions():
        if state["matches"]:
            return _rows(state["matches"], state["index"], state, max_rows, marker)
        if not_found and buffer.text.strip():
            return Text.assemble(PAD, not_found)
        return Text()

    body = [
        Window(BufferControl(buffer, input_processors=[_InputLine(placeholder, state)]),
               height=1, style=lambda: f"fg:{DIM}" if state["done"] else ""),
    ]
    if opts:  # fixed height: the space is reserved up front, nothing jumps
        body += [
            _when_asking(_line(suggestions, height=max_rows)),
            # instruction only while a list is actually shown
            _hint("[↑/↓] choose  [enter] submit", show=lambda: bool(state["matches"])),
        ]
    return _ask(message, state, body, keys)

def _checker(validate):
    """Wrap validate(value) -> True | False | 'error message' into an error-or-None."""

    def check(value):
        verdict = validate(value) if validate else True
        return None if verdict is True else (verdict or "Invalid input")

    return check

def text(message, default="", placeholder=None, validate=None) -> str:
    """Text input. Empty = `default`.

    validate(value) returns True, False, or an error message (markup ok).
    """
    check = _checker(validate)

    def resolve(typed, _):
        value = typed or default
        return value, check(value)

    return _input(message, placeholder or escape(default) or "(type here)", resolve)

def combobox(message, choices, placeholder="(type here)", validate=None,
             required=True, max_rows=4, not_found="(not found)") -> str:
    """Type to search, ↑/↓ to pick a suggestion (optional), Enter to submit.

    choices: 'label' (markup ok, returns the label without markup)
             or ('label', value) (value must be a str).
    Custom text is allowed: suggestions never block input. Rules go in
    validate(value) -> True | False | 'error message', checked after Enter
    on whatever was picked or typed. `not_found` is shown when nothing
    matches the typed text (None/"" to hide it).
    """
    opts = _options(choices)
    check = _checker(validate)

    def resolve(typed, picked):
        if picked is not None:
            value = picked.value
        else:  # typed text equal to a label/value -> use that option's value
            q = typed.casefold()
            value = next((o.value for o in opts if q in o.names), typed)
        if value == "":
            return value, "Required" if required else None
        return value, check(value)

    return _input(message, placeholder, resolve, opts, max_rows, not_found)

class spinner:
    """One-line spinner, powered by rich.live (messages accept markup).

        with spinner("Cloning [bold]templates[/]") as sp:
            clone()
            sp.update("Installing")           # animated dots added automatically
            install()
            sp.succeed("Templates ready!")

    Without succeed()/fail(): normal exit = OK, exception = FAIL (still re-raised).
    console.print() / print() inside the block appear above the spinner.
    """

    def __init__(self, message, ellipsis=True):
        self.message, self.ellipsis = message, ellipsis
        self._live = None
        self._finished = False

    def update(self, message, ellipsis=True):
        self.message, self.ellipsis = message, ellipsis

    def _frame(self):
        tick = int(time.monotonic() / SPINNER_INTERVAL)
        dots = "." * (tick // 4 % 3 + 1) if self.ellipsis else ""
        return Text.assemble((SPINNER_FRAMES[tick % len(SPINNER_FRAMES)] + " ", DIM),
                             _markup(self.message), dots,
                             no_wrap=True, overflow="ellipsis", end="")

    def __enter__(self):
        self._live = Live(get_renderable=self._frame, console=console,
                          refresh_per_second=1 / SPINNER_INTERVAL, transient=True)
        self._live.start(refresh=True)
        return self

    def _close(self, mark, style, message):
        if self._finished:
            return
        self._finished = True
        if self._live:
            self._live.stop()  # transient: the spinner line is erased
        console.print(Text.assemble((f"{mark} ", style), _markup(message)))

    def succeed(self, message=None):
        self._close(OK, DONE, message or self.message)

    def fail(self, message=None):
        self._close(FAIL, ERR, message or "Something went wrong.")

    def __exit__(self, exc_type, exc, tb):
        if exc_type is None:
            self.succeed()
        elif issubclass(exc_type, KeyboardInterrupt):
            self.fail("Cancelled.")
        else:
            self.fail(escape(str(exc)))
        return False


def render_list(columns, values) -> None:
    """Plain aligned table: setiap kolom selebar cell terpanjang + 2.

        render_list(["ID", "Nama Course"], [["IF", "Information System"]])

    Cell apapun yang str-able. Baris tidak ada spasi di ujung (rstrip);
    values kosong -> tidak mencetak apa-apa.
    """
    if not values:
        return
    rows = [[str(cell) for cell in row] for row in values]
    widths = [max([len(col)] + [len(row[i]) for row in rows]) + 2
              for i, col in enumerate(columns)]
    header = " " + "".join(col.ljust(w) for col, w in zip(columns, widths)).rstrip()
    sep = "\u2014" * (sum(widths) + 1)
    body = [" " + "".join(cell.ljust(w) for cell, w in zip(row, widths)).rstrip()
            for row in rows]
    console.print("")
    console.print(Text(header, style="dim"))
    console.print(Text(sep, style="dim"))
    for line in body:
        console.print(Text(line))
    console.print("")