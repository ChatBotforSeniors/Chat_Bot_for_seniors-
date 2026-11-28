import os
import re
import shlex
import textwrap

try:
    from prompt_toolkit import PromptSession
    from prompt_toolkit.completion import Completer, Completion
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.styles import Style

    HAS_PT = True
except ImportError:  # працюємо і без prompt_toolkit
    HAS_PT = False


#  Кольори та рамки

os.system("")  # вмикає ANSI-кольори у консолі Windows

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
CYAN = "\033[96m"
GREEN = "\033[92m"
RED = "\033[91m"
YELLOW = "\033[93m"
WHITE = "\033[97m"

ANSI_RE = re.compile(r"\033\[[0-9;]*m")
BOX_WIDTH = 52


def visible_len(text):
    return len(ANSI_RE.sub("", text))


def center(text, width):
    pad = max(width - visible_len(text), 0)
    left = pad // 2
    return " " * left + text + " " * (pad - left)


def wrap_colored(line, width):
    """Переносить задовгий рядок по словах, зберігаючи його колір."""
    if visible_len(line) <= width:
        return [line]
    plain = ANSI_RE.sub("", line)
    prefix = line.split(plain[:1], 1)[0]
    codes = "".join(ANSI_RE.findall(prefix))
    return [codes + part + RESET for part in textwrap.wrap(plain, width)]


def box(title_lines, body_lines=None, footer=None, width=BOX_WIDTH):
    """Малює рамку: заголовок, (тіло), (нижній рядок)."""
    inner = width - 2
    out = [CYAN + "┌" + "─" * inner + "┐" + RESET]
    for line in title_lines:
        out.append(CYAN + "│" + RESET + center(line, inner) + CYAN + "│" + RESET)
    if body_lines:
        out.append(CYAN + "├" + "─" * inner + "┤" + RESET)
        for raw in body_lines:
            for line in wrap_colored(raw, inner - 3):
                text = "  " + line
                pad = max(inner - visible_len(text), 0)
                out.append(CYAN + "│" + RESET + text + " " * pad + CYAN + "│" + RESET)
    if footer:
        out.append(CYAN + "├" + "─" * inner + "┤" + RESET)
        out.append(CYAN + "│" + RESET + center(footer, inner) + CYAN + "│" + RESET)
    out.append(CYAN + "└" + "─" * inner + "┘" + RESET)
    return "\n".join(out)


def key(text):
    return f"{BOLD}{CYAN}{text}{RESET}"


def ok(text):
    return f"{GREEN}✓ {text}{RESET}"


def err(text):
    return f"{RED}✗ {text}{RESET}"


def warn(text):
    return f"{YELLOW}{text}{RESET}"


def hint(text):
    return f"{CYAN}{text}{RESET}"


#  Опис кроку


class Step:


    def __init__(self, key, label, hint_text, check=None, optional=False):
        self.key = key
        self.label = label
        self.hint = hint_text
        self.check = check or (lambda value, context, answers: None)
        self.optional = optional


class Cancelled(Exception):
    """Користувач натиснув Esc / ввів «скасувати»."""


CANCEL_WORDS = {"скасувати", "відміна", "cancel", "esc"}
YES_WORDS = {"", "так", "т", "y", "yes", "да"}
NO_WORDS = {"ні", "н", "n", "no", "нет"}


#  Введення


class _Input:

    def __init__(self, commands):
        self.cancel_key = "Esc" if HAS_PT else "«скасувати»"
        if not HAS_PT:
            return

        class CommandCompleter(Completer):
            def get_completions(self, document, complete_event):
                text = document.text_before_cursor
                if document.text_after_cursor or any(c.isspace() for c in text):
                    return
                for name, spec in commands.items():
                    if name.startswith(text.lower()):
                        yield Completion(
                            name, start_position=-len(text), display_meta=spec["desc"]
                        )

        style = Style.from_dict(
            {
                "completion-menu.completion": "bg:#0b1a2e #e6edf3",
                "completion-menu.completion.current": "bg:#1f6feb #ffffff bold",
                "completion-menu.meta.completion": "bg:#0b1a2e #9fb3c8",
                "completion-menu.meta.completion.current": "bg:#1f6feb #ffffff",
            }
        )

        def bindings():
            kb = KeyBindings()

            @kb.add("tab")
            def _complete(event):
                buffer = event.current_buffer
                if buffer.complete_state is None:
                    buffer.start_completion(select_first=True)
                else:
                    buffer.complete_next()

            @kb.add("escape", eager=True)
            def _cancel(event):
                event.app.exit(exception=Cancelled())

            @kb.add("c-d")
            def _finish(event):
                event.app.exit(exception=EOFError())

            return kb

        self.command_session = PromptSession(
            completer=CommandCompleter(),
            complete_while_typing=True,
            style=style,
            key_bindings=bindings(),
            bottom_toolbar=ANSI(
                f" {key('↑↓')} вибір   {key('Tab')} доповнити   {key('Enter')} виконати"
            ),
        )
        self.step_session = PromptSession(key_bindings=bindings())

    def command(self):
        prompt = f"{BOLD}{CYAN}> {RESET}"
        if HAS_PT:
            return self.command_session.prompt(ANSI(prompt))
        return input(prompt)

    def answer(self, prompt=f"  {CYAN}> {RESET}"):
        if HAS_PT:
            value = self.step_session.prompt(ANSI(prompt))
        else:
            value = input(prompt)
        if value.strip().lower() in CANCEL_WORDS:
            raise Cancelled()
        return value.strip()


#  Покроковий помічник


def wizard(spec, context, answers, reader):
    """Запитує відсутні поля по одному, з перевіркою після кожного."""
    steps = spec["steps"]
    title = spec.get("title", spec["desc"])
    total = len(steps) + (1 if spec.get("confirm") else 0)
    footer = f"{key('Enter')} далі    {key(reader.cancel_key)} скасувати"

    for number, step in enumerate(steps, start=1):
        if step.key in answers:
            continue
        error = None
        while True:
            done = [
                ok(f"{s.label}: {answers[s.key]}")
                for s in steps
                if answers.get(s.key)
            ]
            body = done + [f"{BOLD}{WHITE}{step.label}:{RESET}", hint(step.hint)]
            if error:
                body.append(err(error))
            print()
            print(box([f"{BOLD}{title} · Крок {number} з {total}{RESET}"], body, footer))

            value = reader.answer()
            if not value and step.optional:
                answers[step.key] = ""
                break
            try:
                if not value:
                    raise ValueError("Поле не може бути порожнім.")
                step.check(value, context, answers)
            except ValueError as e:
                error = str(e)
                continue
            answers[step.key] = value
            break

    if spec.get("confirm"):
        summary = [
            f"{s.label}: {BOLD}{answers[s.key]}{RESET}" for s in steps if answers.get(s.key)
        ]
        note = spec.get("note", lambda a, c: None)(answers, context)
        if note:
            summary += ["", warn(note)]
        error = None
        while True:
            body = ["Перевірте дані:"] + summary + ["", hint("Зберегти? Введіть так / ні")]
            if error:
                body.append(err(error))
            print()
            print(
                box(
                    [f"{BOLD}{title} · Крок {total} з {total}{RESET}"],
                    body,
                    f"{key('Enter')} = так    {key(reader.cancel_key)} скасувати",
                )
            )
            answer = reader.answer().lower()
            if answer in YES_WORDS:
                return
            if answer in NO_WORDS:
                raise Cancelled()
            error = "Введіть «так» або «ні»."


def execute(name, args, spec, context, reader):
    """Швидке введення (усі параметри в рядку) або покроковий помічник.
    Повертає (текст_для_показу, чи_успішно)."""
    steps = spec.get("steps", [])

    if not steps and args:
        return err(f"Команда «{name}» не потребує параметрів. Введіть просто: {name}"), False
    if len(args) > len(steps):
        return err(
            "Забагато слів у команді. Значення з пробілами беріть у лапки: "
            f'{name} "Анна Марія" ...'
        ), False

    answers = {}
    quick = steps and len(args) >= len([s for s in steps if not s.optional])

    for step, value in zip(steps, args):
        try:
            step.check(value, context, answers)
        except ValueError as e:
            if quick:
                return err(f"{step.label}: {e}"), False
            break
        answers[step.key] = value

    if quick:
        for step in steps:
            answers.setdefault(step.key, "")
    elif steps:
        try:
            wizard(spec, context, answers, reader)
        except Cancelled:
            return warn("Скасовано. Нічого не змінено."), False

    try:
        result = spec["run"](answers, context)
    except ValueError as e:
        return err(str(e)), False
    return (ok(result) if spec.get("changes") else result), True


#  Головне меню


def parse_input(user_input):
    """Розбиває рядок з урахуванням лапок: add "Анна Марія" 0501234567.
    Кидає ValueError, якщо лапку не закрито."""
    parts = shlex.split(user_input)
    if not parts:
        return "", []
    command, *args = parts
    return command.lower(), args


def run_console(
    commands,
    context=None,
    title="Особистий помічник",
    subtitle="",
    tips=(),
    examples=(),
    after_command=None,
    on_exit=None,
):
    #Головний цикл консолі


    builtin = {
        "help": {"desc": "Список команд"},
        "hello": {"desc": "Привітання"},
        "exit": {"desc": "Вийти"},
        "close": {"desc": "Вийти"},
    }
    all_commands = {**commands, **builtin}
    reader = _Input(all_commands)

    header = [f"{BOLD}{WHITE}{title}{RESET}"] + ([subtitle] if subtitle else [])
    print(box(header))
    if tips:
        print(DIM + "-" * BOX_WIDTH + RESET)
        for line in tips:
            print(line)
    print(f"Список команд: {key('help')}")

    def show_help():
        rows = [f"  {key(n.ljust(14))} {s['desc']}" for n, s in all_commands.items()]
        lines = ["Доступні команди:"] + rows
        if examples:
            lines += ["", "Приклади:"] + [f"  {key(e)}" for e in examples]
        lines += [
            "",
            "Значення з пробілами — у лапках. Команду без параметрів",
            "можна ввести окремо — помічник запитає все по черзі.",
        ]
        print("\n".join(lines))

    try:
        while True:
            print()
            try:
                try:
                    name, args = parse_input(reader.command())
                except ValueError:
                    print(err("Перевірте лапки: кожна відкрита лапка має бути закрита."))
                    continue

                if not name:
                    continue
                if name in ("exit", "close"):
                    if args:
                        print(err(f"Команда «{name}» не потребує параметрів."))
                        continue
                    break
                if name == "help":
                    show_help()
                    continue
                if name == "hello":
                    print(f"Чим можу допомогти? Список команд: {key('help')}")
                    continue
                if name not in commands:
                    similar = [c for c in all_commands if c.startswith(name[:2])]
                    tip = f" Можливо, ви мали на увазі: {', '.join(similar)}?" if similar else ""
                    print(err(f"Невідома команда «{name}».{tip}")
                          + f"\nВведіть {key('help')} або натисніть {key('Tab')}.")
                    continue

                spec = commands[name]
                text, success = execute(name, args, spec, context, reader)
                print(text)
                if success and spec.get("changes") and after_command:
                    after_command(context)
            except Cancelled:
                print(warn("Дію скасовано. Введіть наступну команду."))
            except KeyboardInterrupt:
                # Ctrl+C не вбиває програму — щоб випадково не втратити роботу.
                print("\n" + warn("Для виходу введіть exit. Esc — скасувати поточну дію."))
    except EOFError:  # Ctrl+D
        pass

    if on_exit:
        on_exit(context)
    print(ok("До побачення!"))
