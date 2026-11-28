# ДОКЛАДНІ ПОЯСНЕННЯ ДО КОДУ БОТА. Повна програма з коментарями українською. Спочатку пояснення
# призначення класу або функції, потім сам код. Після класів — підсумок ролі розділу. Виконуваний
# код не змінено: коментарі лише пояснюють його.

"""
Chat_Bot_for_seniors — уся програма в одному файлі.

Зібрано з частин команди (код частин не змінено, крім двох погоджених виправлень):
  1. Консоль / інтерфейс
  2. Контакти (Contact, AddressBook)
  3. Нотатки (NoteRecord, Notes)
  4. Збереження (from_bin / to_bin, pickle) — у класах AddressBook і Notes
  5. Запуск (main)

Запуск: python chat_bot_single.py   (Python 3.11+;
prompt_toolkit — за бажанням: pip install prompt_toolkit)
"""

import calendar
import os
import pickle
import re
import shlex
import shutil
import textwrap
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Self

try:
    from prompt_toolkit import PromptSession
    from prompt_toolkit.completion import Completer, Completion
    from prompt_toolkit.formatted_text import ANSI
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.styles import Style

    HAS_PT = True
except ImportError:  # працюємо і без prompt_toolkit
    HAS_PT = False



# ПІДСУМОК РОЗДІЛУ Contact. Описує одну людину: ім'я, телефони, пошту, адресу, дату народження й
# прізвище. dataclass створює конструктор; методи перевіряють і змінюють поля.
# ======================================================================
# 1. КОНСОЛЬ / ІНТЕРФЕЙС
# ======================================================================

# ─────────────────────────── Кольори та рамки ───────────────────────────

os.system("")  # вмикає ANSI-кольори у консолі Windows

# РОЗДІЛ: ОФОРМЛЕННЯ ТА ВВЕДЕННЯ. Константи кольорів оформлюють текст; функції будують рамки, читають
# відповіді й виконують команди. HAS_PT показує, чи доступна бібліотека prompt_toolkit.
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


# Рахує довжину тексту без кольорових кодів.
# Прибирає керівні послідовності ANSI лише для підрахунку: сам рядок не змінюється. Це потрібно,
# щоб правильно вирівнювати кольоровий текст.
def visible_len(text):
    return len(ANSI_RE.sub("", text))


# Розміщує текст по центру заданої ширини.
# Обчислює вільне місце, ділить його між лівим і правим краєм і повертає рядок із пробілами.
def center(text, width):
    pad = max(width - visible_len(text), 0)
    left = pad // 2
    return " " * left + text + " " * (pad - left)


# Переносить довгі рядки, зберігаючи колір.
# Отримує рядок і ширину. Короткий рядок повертає списком з одного елемента; довгий розбиває
# по словах і додає колір до кожної частини.
def wrap_colored(line, width):
    """Переносить задовгий рядок по словах, зберігаючи його колір."""
    if visible_len(line) <= width:
        return [line]
    plain = ANSI_RE.sub("", line)
    prefix = line.split(plain[:1], 1)[0]
    codes = "".join(ANSI_RE.findall(prefix))
    return [codes + part + RESET for part in textwrap.wrap(plain, width)]


# Збирає рамку для виведення текстових повідомлень.
# Приймає заголовок, вміст, нижній підпис і ширину. Повертає готовий багаторядковий рядок;
# сама нічого не друкує.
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


# Виділяє важливий текст яскраво-блакитним кольором.
# Повертає текст із кодами жирного шрифту й блакитного кольору, потім скидає оформлення.
def key(text):
    return f"{BOLD}{CYAN}{text}{RESET}"


# Оформлює повідомлення про успішне виконання дії.
# Додає зелений колір і галочку. Використовується після зміни даних і під час завершення програми.
def ok(text):
    return f"{GREEN}✓ {text}{RESET}"


# Оформлює повідомлення про помилку червоним кольором.
# Додає червоний колір і знак помилки; повертає рядок для подальшого виведення.
def err(text):
    return f"{RED}✗ {text}{RESET}"


# Оформлює текст попередження жовтим кольором.
# Повертає рядок із жовтим оформленням. Саме попередження програму не зупиняє.
def warn(text):
    return f"{YELLOW}{text}{RESET}"


# Оформлює текст підказки блакитним кольором.
# Повертає рядок із кольором і подальшим скиданням оформлення.
def hint(text):
    return f"{CYAN}{text}{RESET}"


# ─────────────────────────── Опис кроку ───────────────────────────


# КЛАС Step. Описує одне поле покрокового введення. Зберігає назву поля, підпис, підказку, правило
# перевірки та ознаку необов'язковості.
class Step:
    """Одне питання покрокового помічника.

    key      — під яким ключем відповідь потрапить у словник answers;
    label    — що показати користувачу («Ім'я», «Телефон»…);
    hint     — підказка під питанням;
    check    — функція check(value, context, answers), яка кидає ValueError
               з зрозумілим текстом, якщо значення неправильне;
    optional — якщо True, порожній Enter пропускає крок.
    """

    # Зберігає параметри одного кроку введення даних.
    # key — ключ відповіді, label — назва поля, hint_text — підказка, check — перевірка, optional —
    # можливість пропустити поле. Якщо перевірки немає, використовується порожня lambda.
    def __init__(self, key, label, hint_text, check=None, optional=False):
        self.key = key
        self.label = label
        self.hint = hint_text
        self.check = check or (lambda value, context, answers: None)
        self.optional = optional


# ПІДСУМОК РОЗДІЛУ Step. Описує одне поле покрокового введення. Зберігає назву поля, підпис,
# підказку, правило перевірки та ознаку необов'язковості.

# КЛАС Cancelled. Власний виняток скасування. Дозволяє вийти з введення й передати керування
# обробнику, не завершуючи всю програму.
class Cancelled(Exception):
    """Користувач натиснув Esc / ввів «скасувати»."""


# ПІДСУМОК РОЗДІЛУ Cancelled. Власний виняток скасування. Дозволяє вийти з введення й передати
# керування обробнику, не завершуючи всю програму.
CANCEL_WORDS = {"скасувати", "відміна", "cancel", "esc"}
YES_WORDS = {"", "так", "т", "y", "yes", "да"}
NO_WORDS = {"ні", "н", "n", "no", "нет"}


# ─────────────────────────── Введення ───────────────────────────


# КЛАС _Input. Поєднує два способи введення: звичайний input і prompt_toolkit. Забезпечує читання
# команд і відповідей, клавіші скасування та доповнення команд.
class _Input:
    """Читання рядків: з prompt_toolkit (підказки, Tab, Esc) або через input()."""

    # Налаштовує читання команд і відповідей користувача.
    # Без prompt_toolkit залишає звичайний input. Якщо бібліотека є, створює дві сесії: для команд з
    # автодоповненням і для відповідей на запитання.
    def __init__(self, commands):
        self.cancel_key = "Esc" if HAS_PT else "«скасувати»"
        if not HAS_PT:
            return

        # КЛАС CommandCompleter. Формує варіанти назв команд під час введення першого слова. Варіанти
        # створюються через yield Completion.
        class CommandCompleter(Completer):
            # Пропонує варіанти доповнення для поточного введення.
            # Пропонує команди за початком слова, якщо курсор стоїть у кінці першого слова.
            # (Схожий StepCompleter у MenuInput пропонує значення поточного кроку з suggest(ctx).)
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

        # Створює обробники клавіш для сесій введення.
        # Повертає KeyBindings з діями для Tab, Esc і Ctrl+D. Ці прив'язки використовуються в обох сесіях
        # введення.
        def bindings():
            kb = KeyBindings()

            # Перемикає варіанти доповнення клавішею Tab.
            # Якщо список ще не відкритий, запускає доповнення з вибором першого варіанта; інакше переходить
            # до наступного.
            @kb.add("tab")
            def _complete(event):
                buffer = event.current_buffer
                if buffer.complete_state is None:
                    buffer.start_completion(select_first=True)
                else:
                    buffer.complete_next()

            # Перериває поточне введення клавішею Esc.
            # Завершує очікування введення винятком Cancelled; код, що викликав, вирішує: скасувати дію чи
            # повернутися в меню.
            @kb.add("escape", eager=True)
            def _cancel(event):
                event.app.exit(exception=Cancelled())

            # Завершує поточне введення поєднанням клавіш Ctrl+D.
            # Виходить із сесії з винятком EOFError, який обробляє зовнішній цикл.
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

    # Читає чергову команду користувача.
    # Показує запрошення й отримує рядок через PromptSession або input. Розбір команди виконується
    # окремо.
    def command(self):
        prompt = f"{BOLD}{CYAN}> {RESET}"
        if HAS_PT:
            return self.command_session.prompt(ANSI(prompt))
        return input(prompt)

    # Читає відповідь і розпізнає скасування дії.
    # Використовує сесію покрокового введення або input, прибирає крайні пробіли й кидає Cancelled
    # для слів скасування.
    def answer(self, prompt=f"  {CYAN}> {RESET}"):
        if HAS_PT:
            value = self.step_session.prompt(ANSI(prompt))
        else:
            value = input(prompt)
        if value.strip().lower() in CANCEL_WORDS:
            raise Cancelled()
        return value.strip()


# ПІДСУМОК РОЗДІЛУ _Input. Поєднує два способи введення: звичайний input і prompt_toolkit.
# Забезпечує читання команд і відповідей, клавіші скасування та доповнення команд.
# ─────────────────────────── Покроковий помічник ───────────────────────────


# Послідовно запитує поля команди, яких бракує.
# Показує вже заповнені поля й чергове запитання, викликає перевірку, повторює запитання при ValueError.
# Записує відповіді в переданий словник; за потреби в кінці просить підтвердження.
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


# Перевіряє параметри й виконує вибрану команду.
# Зіставляє аргументи з кроками команди. Якщо даних бракує, викликає wizard, потім запускає
# spec['run']. Повертає текст результату та ознаку успіху.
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


# ─────────────────────────── Головне меню ───────────────────────────


# Розділяє команду й аргументи з урахуванням лапок.
# shlex.split зберігає слова в лапках одним аргументом. Назва команди переводиться в нижній
# регістр; незакрита лапка викликає ValueError.
def parse_input(user_input):
    """Розбиває рядок з урахуванням лапок: add "Анна Марія" 0501234567.
    Кидає ValueError, якщо лапку не закрито."""
    parts = shlex.split(user_input)
    if not parts:
        return "", []
    command, *args = parts
    return command.lower(), args


# Організовує основний цикл текстового консольного інтерфейсу.
# Додає help, hello, exit і close; читає команди, викликає execute і функції збереження. У
# поточному main використовується інший інтерфейс — run_menu.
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
    """Головний цикл консолі.

    commands — словник {назва_команди: опис}, де опис — словник:
        "desc":    короткий опис для підказок і help (обов'язково);
        "run":     функція run(answers, context) -> str (результат для показу);
                   помилки — через raise ValueError("зрозумілий текст");
        "steps":   список Step — параметри команди (за замовчуванням порожній);
        "title":   заголовок рамки помічника (за замовчуванням = desc);
        "confirm": True — у кінці помічника спитати «Зберегти? так/ні»;
        "note":    функція note(answers, context) -> str | None — попередження
                   на кроці підтвердження;
        "changes": True — команда змінює дані (результат зелений з ✓,
                   після неї викликається after_command).
    context       — будь-який об'єкт (наприклад, адресна книга), який
                    передається в run/check/note.
    after_command — функція after_command(context), викликається після
                    кожної команди з "changes": True (наприклад, зберегти файл).
    on_exit       — функція on_exit(context) при виході (наприклад, зберегти).

    Вбудовані команди: help, hello, exit, close.
    """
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

    # Друкує довідку про доступні консольні команди.
    # Збирає описи вбудованих і переданих команд, приклади та правила введення значень із пробілами.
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


# ======================================================================
# 2. КОНТАКТ
# ======================================================================

# КЛАС Contact. Описує одну людину: ім'я, телефони, пошту, адресу, дату народження й прізвище.
# dataclass створює конструктор; методи перевіряють і змінюють поля.
@dataclass
class Contact:
	name: str
	phone_numbers: list[str]
	emails: list[str]
	address: str | None = None
	birthday: date | None = None
	surname: str | None = None

    # Перевіряє поля контакту одразу після створення.
    # dataclass викликає цей метод після присвоєння полів. Перевіряє ім'я, телефони, пошту, адресу й
    # дату; перетворену дату тут полю не присвоює.
	def __post_init__(self):
		self.__validate_name(self.name)
		self.__validate_phone_number(self.phone_numbers)
		self.__validate_email(self.emails)
		self.__validate_address(self.address)
		_ = self.__validate_birthday(self.birthday)
	
    # Перевіряє тип і непорожнє ім'я контакту.
    # Приймає лише рядок, що містить хоча б один непробільний символ. Неправильний тип викликає
    # TypeError, порожнє ім'я — ValueError.
	def __validate_name(self, name: str) -> None:
		if not isinstance(name, str):
			raise TypeError('Name must be a string')
		if name.strip() == '':
			raise ValueError('Name cannot be empty or white space')
		
    # Перевіряє список телефонних номерів одного контакту.
    # Вимагає список рядків, кожен номер — рівно десять цифр. Помилка в одному номері
    # перериває перевірку винятком.
	def __validate_phone_number(self, phone_number: list[str]) -> None:
		if not isinstance(phone_number, list):
			raise TypeError('Phone number must be a list')
		for number in phone_number:
			if not isinstance(number, str):
				raise TypeError('Phone number must be a string')
			if re.match(r'^\d{10}$', number) is None:
				raise ValueError(f'Phone number must be a 10-digit number. Bad value: {number}')

    # Перевіряє список адрес електронної пошти контакту.
    # Вимагає список рядків. Регулярний вираз перевіряє довжину, локальну частину, доменні мітки й
    # закінчення адреси.
	def __validate_email(self, email: list[str]) -> None:
		email_re = re.compile(
			r"^(?=.{1,254}$)"  # overall length limit
			r"(?=.{1,64}@)"  # local part length limit
			r"[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+"  # local part start
			r"(?:\.[A-Za-z0-9!#$%&'*+/=?^_`{|}~-]+)*"  # dot-separated local parts
			r"@"
			r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"  # domain labels
			r"[A-Za-z]{2,63}$"  # top-level domain
		)

		if not isinstance(email, list):
			raise TypeError('Email must be a list')
		for email_address in email:
			if not isinstance(email_address, str):
				raise TypeError('Email must be a string')
			if email_re.fullmatch(email_address) is None:
				raise ValueError(f'Email must be a valid email address. Bad value: {email_address}')

    # Перевіряє допустимий тип адреси контакту.
    # Дозволяє рядок або None. Вміст адреси та її непорожність не перевіряє.
	def __validate_address(self, address: str | None) -> None:
		if address is not None and not isinstance(address, str):
			raise TypeError('Address must be a string or None')

    # Перетворює рядок дня народження на дату.
    # None та об'єкти date повертає як є. Рядок розбирає за форматом ДД.ММ.РРРР і повертає datetime.
    # Для інших типів явної помилки немає.
	def __validate_birthday(self, birthday: str | date | None) -> date | None:
		if birthday is None or isinstance(birthday, date):
			return birthday
		if isinstance(birthday, str):
			try:
				birthday_as_date = datetime.strptime(birthday, '%d.%m.%Y')
				return birthday_as_date
			except ValueError:
				raise ValueError("Invalid date format. Use DD.MM.YYYY")

    # Додає перевірену електронну адресу вибраному контакту.
    # Спочатку забороняє точний дублікат, потім перевіряє адресу й додає її до списку emails.
	def add_email(self, email: str) -> None:
		if email in self.emails:
			raise ValueError(f'Email {email} already exists in contact {self.name}')
		self.__validate_email([email])
		self.emails.append(email)

    # Видаляє наявну електронну адресу вибраного контакту.
    # Перевіряє, чи є адреса в emails. Якщо немає — ValueError; інакше видаляє її зі списку.
	def remove_email(self, email: str) -> None:
		if email not in self.emails:
			raise ValueError(f'Email {email} not found in contact {self.name}')
		self.emails.remove(email)

    # Перевіряє та записує адресу вибраного контакту.
    # Перевіряє тип нового значення, потім замінює self.address.
	def add_address(self, address: str) -> None:
		self.__validate_address(address)
		self.address = address

    # Видаляє збережену адресу вибраного контакту.
    # Присвоює self.address значення None: контакт лишається, видаляється лише адреса.
	def remove_address(self) -> None:
		self.address = None

    # Перевіряє та зберігає день народження контакту.
    # Викликає перевірку й перетворення дати, потім присвоює отримане значення self.birthday.
	def add_birthday(self, birthday: str) -> None:
		validated_birthday = self.__validate_birthday(birthday)
		self.birthday = validated_birthday

    # Видаляє збережену дату народження контакту.
    # Присвоює self.birthday значення None, решта даних контакту зберігається.
	def remove_birthday(self) -> None:
		self.birthday = None

    # Додає перевірений номер телефону вибраному контакту.
    # Забороняє точний дублікат, перевіряє новий номер як список з одного елемента, потім дописує
    # номер у phone_numbers.
	def add_phone_number(self, number: str) -> None:
		if number in self.phone_numbers:
			raise ValueError(f'Phone number {number} already exists in contact {self.name}')
		self.__validate_phone_number([number])
		self.phone_numbers.append(number)

    # Видаляє наявний номер телефону вибраного контакту.
    # Якщо номера немає — ValueError; якщо є — видаляє його з phone_numbers.
	def remove_phone_number(self, number: str) -> None:
		if number not in self.phone_numbers:
			raise ValueError(f'Phone number {number} not found in contact {self.name}')
		self.phone_numbers.remove(number)

    # Видаляє всі телефонні номери вибраного контакту.
    # Замінює список phone_numbers новим порожнім списком. Сам контакт і решта полів зберігаються.
	def purge_phone_numbers(self) -> None:
		self.phone_numbers = []
			


# ======================================================================
# 3. НОТАТКА
# ======================================================================

# КЛАС NoteRecord. Описує одну нотатку: заголовок, текст і теги. dataclass створює конструктор, а
# default_factory=list дає кожній нотатці власний окремий список тегів.
@dataclass
class NoteRecord:
	title: str
	text: str
	tags: list[str] = field(default_factory=list)


    # Перевіряє поля нотатки одразу після створення.
    # dataclass викликає перевірку заголовка, тексту й списку тегів після автоматичного присвоєння
    # полів.
	def __post_init__(self):
		self.__validate_title(self.title)
		self.__validate_text(self.text)
		self.__validate_tags(self.tags)


    # Перевіряє тип і непорожній заголовок нотатки.
    # Дозволяє рядок із непробільним вмістом. Унікальність заголовка цей метод не перевіряє.
	def __validate_title(self, title: str) -> None:
		if not isinstance(title, str):
			raise TypeError('Title must be a string')
		if title.strip() == '':
			raise ValueError('Title cannot be empty or white space')


    # Перевіряє тип і непорожній текст нотатки.
    # Дозволяє лише рядок, який після видалення крайніх пробілів не порожній.
	def __validate_text(self, text: str) -> None:
			if not isinstance(text, str):
				raise TypeError('Text must be a string')
			if text.strip() == '':
				raise ValueError('Text cannot be empty or white space')


    # Перевіряє список і непорожні теги нотатки.
    # Вимагає список непорожніх рядків. Пробіли всередині тегу й повтори цей метод не забороняє.
	def __validate_tags(self, tags: list[str]) -> None:
			if not isinstance(tags, list):
				raise TypeError('Tags must be a list')
			for tag in tags:
				if not isinstance(tag, str):
					raise TypeError('Tags must be a string')
				if tag.strip() == '':
							raise ValueError('Tags cannot be empty or white space')



    # Перевіряє та замінює заголовок наявної нотатки.
    # Перевіряє нове значення й присвоює його self.title. Збігів серед інших нотаток метод не шукає.
	def add_title(self, title: str) -> None:
			self.__validate_title(title)
			self.title = title


    # Перевіряє та замінює текст наявної нотатки.
    # Перевіряє нове значення й присвоює його self.text; заголовок і теги зберігаються.
	def add_text(self, text: str) -> None:
				self.__validate_text(text)
				self.text = text


    # Перевіряє та додає тег вибраній нотатці.
    # Перевіряє тег як список з одного елемента й дописує його в tags. Дублікатів сам метод не
    # відкидає.
	def add_tag(self, tag: str) -> None:
			self.__validate_tags([tag])
			self.tags.append(tag)


    # Видаляє наявний тег з вибраної нотатки.
    # Перевіряє точну наявність тегу; якщо його немає — ValueError, інакше видаляє перший збіг.
	def remove_tag(self, tag: str) -> None:
			if tag not in self.tags:
				raise ValueError(f'tag {tag} not found in tags {self.tags}')
			self.tags.remove(tag)


# ПІДСУМОК РОЗДІЛУ NoteRecord. Описує одну нотатку: заголовок, текст і теги. dataclass створює
# конструктор, а default_factory=list дає кожній нотатці власний окремий список тегів.

# ======================================================================
# 4. АДРЕСНА КНИГА (зі збереженням from_bin / to_bin)
# ======================================================================

# КЛАС AddressBook. Керує колекцією контактів. Додає, шукає й видаляє людей, вибирає
# найближчі дні народження, читає та записує колекцію у файл.
class AddressBook:

    # Зберігає переданий список контактів адресної книги.
    # Записує посилання на список у self.contacts. Копії та додаткової перевірки елементів не робить.
	def __init__(self, contacts: list[Contact]):
		self.contacts = contacts

    # Шукає контакти за точним збігом даних.
    # Повертає список контактів, у яких збіглося ім'я, пошта або телефон. Пошук чутливий до регістру
    # і не враховує прізвище (пошук за прізвищем — у find_contacts меню).
	def find_contact(self, predicate: str) -> list[Contact]:
		result: list[Contact] = []
		for contact in self.contacts:
			if contact.name == predicate or predicate in contact.emails or predicate in contact.phone_numbers:
				result.append(contact)
		return result

    # Створює контакт і додає його до книги.
    # Перевіряє результат find_contact(name), потім створює Contact з телефоном і необов'язковими полями.
    # Перевірки Contact виконуються автоматично.
	def add_contact(
		self, name: str,
		phone: str,
		email: str | None,
		address: str | None,
		birthday: date | None
	) -> None:
		if self.find_contact(name):
			raise ValueError(f'Contact {name} already exists')
		self.contacts.append(
			Contact(
				name = name,
				phone_numbers = [phone],
				emails = [email] if email is not None else [],
				address = address,
				birthday = birthday
			)
		)

    # Видаляє перший контакт із вказаним іменем.
    # Цикл while проходить список за індексами. При збігу видаляє елемент і зупиняється; якщо збігу
    # немає, помилки не буде.
	def remove_contact_by_name(self, name: str) -> None:
		counter: int = 0
		while counter < len(self.contacts):
			if self.contacts[counter].name == name:
				del self.contacts[counter]
				break
			else:
				counter += 1
				
    # Збирає дні народження за заданий період.
    # Формує список словників з іменем і датою привітання. Верхня межа періоду не включається; 29
    # лютого невисокосного року замінюється на 28 лютого. Перехід через Новий рік оброблено з помилкою,
    # описаною в кінці файлу.
	def get_upcoming_birthdays(self, n_days: int) -> list[dict[str, str | date]]:
		result: list[dict[str, str | date]] = []
		now: date = date.today()
		n_days_later: date = date.today() + timedelta(days = n_days)

		for contact in self.contacts:
			if contact.birthday is None:
				continue

			coming_birthday: date = date(
				year = n_days_later.year,
				month = contact.birthday.month,
				day = contact.birthday.day
			) if not (contact.birthday.month == 2 and contact.birthday.day == 29 and not calendar.isleap(n_days_later.year)) else date(
				# leap year case
				year = n_days_later.year,
				month = contact.birthday.month,
				day = contact.birthday.day - 1 if not calendar.isleap(n_days_later.year) else contact.birthday.day
			)

			if now <= coming_birthday < n_days_later:
				result.append(
					{
						'name': contact.name,
						'congratulation_date': coming_birthday,
					}
				)

		return result

    # Завантажує збережену колекцію з двійкового файлу.
    # Метод класу відкриває файл у режимі rb і повертає pickle.load(file). Однаковий для AddressBook
    # і Notes; помилки читання обробляє load_data.
	@classmethod
	def from_bin(cls, bin_path: str) -> Self:
		with open(bin_path, "rb") as file:
			return pickle.load(file)

    # Зберігає поточну колекцію в двійковий файл.
    # Відкриває файл у режимі wb і записує весь об'єкт через pickle.dump. Попередній вміст файлу
    # замінюється.
	def to_bin(self, bin_path: str) -> None:
		with open(bin_path, "wb") as file:
			pickle.dump(self, file)


# ======================================================================
# 5. НОТАТКИ (зі збереженням from_bin / to_bin)
# ======================================================================

# ПІДСУМОК РОЗДІЛУ AddressBook. Керує колекцією контактів. Додає, шукає й видаляє людей, вибирає
# найближчі дні народження, читає та записує колекцію у файл.

# КЛАС Notes. Керує колекцією NoteRecord. Додає, шукає, змінює й видаляє нотатки,
# відбирає та сортує їх за тегами, зберігає й завантажує колекцію.
class Notes:

    # Зберігає переданий список нотаток.
    # Записує посилання на список у self.notes без копіювання й перевірки елементів.
	def __init__(self, notes: list[NoteRecord]):
		self.notes = notes


    # Створює нотатку й додає її до колекції.
    # Створює NoteRecord із заголовка, тексту й одного необов'язкового тегу. Сам метод не забороняє
    # повторний заголовок (це перевіряє команда меню).
	def add_note(
			self, title: str,
			text: str,
			tags: str | None,
		) -> None:
			self.notes.append(
				NoteRecord(
					title = title,
					text = text,
					tags = [tags] if tags is not None else [],
				)
			)

	
    # Повертає поточний список усіх збережених нотаток.
    # Повертає сам self.notes, а не копію. Використовується для виведення, пошуку й збирання тегів.
	def show_notes(self) -> list[NoteRecord]:
		return self.notes


    # Шукає першу нотатку за точним заголовком.
    # Перебирає колекцію й повертає перший об'єкт зі збіглим title. Якщо збігу немає, повертає
    # None.
	def find_note(self, literal: str) -> NoteRecord | None:
			for note in self.notes:
				if note.title == literal:
					return note
			return None


    # Знаходить і видаляє нотатку за заголовком.
    # Викликає find_note; якщо нотатки немає — ValueError, інакше видаляє знайдений об'єкт зі
    # списку.
	def remove_note(self, title: str) -> None:
		note = self.find_note(title)
		if note is None:
			raise ValueError("(Note is not finded")
		self.notes.remove(note)


    # Замінює текст нотатки з указаним заголовком.
    # Знаходить нотатку, перевіряє, що вона є, і передає новий текст у add_text. Заголовок і теги не змінює.
	def edit_note(self, title: str, text: str) -> None:
		note = self.find_note(title)
		if note is None:
			raise ValueError("Note is not found")
		note.add_text(text)


    # Знаходить усі нотатки з указаним тегом.
    # Повертає список об'єктів, у tags яких є точний збіг. Регістр літер ураховується.
	def find_by_tags(self, tag: str) -> list[NoteRecord]:
		result = []
		for note in self.notes:
			if tag in note.tags:
				result.append(note)
		return result


    # Повертає нотатки, відсортовані за списками тегів.
    # sorted створює новий список. Списки tags порівнюються лексикографічно: спершу перші теги, потім
    # наступні; сама колекція зберігає свій порядок.
	def sort_by_tags(self):
		return sorted(self.notes, key=lambda note: note.tags)


    # Завантажує збережену колекцію з двійкового файлу.
    # Метод класу відкриває файл у режимі rb і повертає pickle.load(file). Однаковий для AddressBook
    # і Notes; помилки читання обробляє load_data.
	@classmethod
	def from_bin(cls, bin_path: str) -> Self:
		with open(bin_path, "rb") as file:
			return pickle.load(file)

    # Зберігає поточну колекцію в двійковий файл.
    # Відкриває файл у режимі wb і записує весь об'єкт через pickle.dump. Попередній вміст файлу
    # замінюється.
	def to_bin(self, bin_path: str) -> None:
		with open(bin_path, "wb") as file:
			pickle.dump(self, file)


# ======================================================================
# ПІДСУМОК РОЗДІЛУ Notes. Керує колекцією NoteRecord. Додає, шукає, змінює й видаляє нотатки,
# відбирає та сортує їх за тегами, зберігає й завантажує колекцію.
# 6. ЗАПУСК
# ======================================================================

DATA_DIR = Path(__file__).resolve().parent / "data"
# РОЗДІЛ: ЗБЕРІГАННЯ ТА КОМАНДИ. DATA_DIR — папка data поруч із програмою; FILES пов'язує файл
# контактів з AddressBook, а файл нотаток — з Notes.
FILES = {"book": (DATA_DIR / "contacts.bin", AddressBook, "контактів"),
         "notes": (DATA_DIR / "notes.bin", Notes, "нотаток")}


# ─────────────────────────── Дані та збереження ───────────────────────────

# КЛАС Context. Спільний об'єкт стану програми. Під час завантаження отримує book, notes і broken;
# last_name зберігає останню вибрану людину для підказок.
class Context:
    """Те, що меню передає в кожну команду: book, notes, last_name (останній обраний контакт)
    і broken — файли, які не вдалося прочитати (їх не можна затирати без резервної копії)."""
    last_name = None


# ПІДСУМОК РОЗДІЛУ Context. Спільний об'єкт стану програми. Під час завантаження отримує book, notes
# і broken; last_name зберігає останню вибрану людину для підказок.

# Завантажує контакти й нотатки під час запуску.
# Створює Context з порожніми колекціями, потім читає наявні файли й перевіряє, що в них саме
# AddressBook / Notes. Пошкоджені файли позначає в broken; повертає контекст і повідомлення про помилки.
def load_data():
    ctx, messages = Context(), []
    ctx.broken = set()
    for attr, (path, cls, what) in FILES.items():
        setattr(ctx, attr, cls([]))
        if path.exists():
            try:
                data = cls.from_bin(str(path))
                if not isinstance(data, cls):  # у файлі не те, що очікували
                    raise TypeError(f"очікувався {cls.__name__}")
                setattr(ctx, attr, data)
            except Exception:
                ctx.broken.add(path)
                messages.append(err(f"Не вдалося прочитати файл {what}. Починаємо з порожнього, "
                                    f"старий файл буде збережено як {path.name}.broken"))
    return ctx, messages


# Зберігає колекції та робить копії пошкоджених файлів.
# Створює папку data. Перед перезаписом файлу з broken робить копію з суфіксом .broken, потім
# записує колекції. Повертає True при успіху; помилку показує користувачу й повертає False.
def save_data(ctx):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        for attr, (path, _, _) in FILES.items():
            if path in ctx.broken:  # нечитаємий файл не затираємо: спершу копія
                shutil.copy2(path, path.with_name(path.name + ".broken"))
                ctx.broken.discard(path)
            getattr(ctx, attr).to_bin(str(path))
        return True
    except Exception as e:
        print(err(f"Не вдалося зберегти дані у файл: {e}"))
        return False


# ─────────────────────────── Допоміжне ───────────────────────────

# Розбирає введену дату народження.
# Повертає date з рядка ДД.ММ.РРРР. При неправильному форматі, неможливій даті або даті з майбутнього
# кидає ValueError із зрозумілим повідомленням.
def parse_birthday(value):
    try:
        result = datetime.strptime(value, "%d.%m.%Y").date()
    except ValueError:
        raise ValueError("Дата має бути у форматі ДД.ММ.РРРР, наприклад 15.03.1950.")
    if result > date.today():
        raise ValueError("Дата народження не може бути в майбутньому.")
    return result


# Повертає контакт із точно вказаним іменем.
# Викликає пошук адресної книги, потім додатково порівнює name. Якщо такого імені немає,
# кидає ValueError.
def get_contact(ctx, name):
    for c in ctx.book.find_contact(name):
        if c.name == name:
            return c
    raise ValueError(f"Контакт «{name}» не знайдено.")


# Повертає нотатку з точно вказаним заголовком.
# Викликає find_note. Перетворює результат None на ValueError із повідомленням для користувача.
def get_note(ctx, title):
    note = ctx.notes.find_note(title)
    if note is None:
        raise ValueError(f"Нотатку «{title}» не знайдено.")
    return note


# Поєднує ім'я та прізвище контакту.
# Якщо прізвище є, повертає ім'я, пробіл і прізвище. Інакше повертає лише ім'я.
def full_name(c):
    return f"{c.name} {c.surname}" if c.surname else c.name


# Готує дані контакту для текстового показу.
# Збирає повне ім'я, телефони, пошту, адресу й дату народження. Порожні поля пропускає; повертає
# кольоровий багаторядковий рядок.
def format_contact(c):
    rows = [("Телефон", ", ".join(c.phone_numbers)), ("Email", ", ".join(c.emails)), ("Адреса", c.address),
            ("День народження", c.birthday.strftime("%d.%m.%Y") if c.birthday else "")]
    return "\n".join([f"{BOLD}{WHITE}{full_name(c)}{RESET}"] + [f"  {CYAN}{k}:{RESET} {v}" for k, v in rows if v])


# Готує дані нотатки для текстового показу.
# Поєднує заголовок, необов'язковий список тегів і текст. Повертає рядок із кольоровим оформленням.
def format_note(n):
    tags = f"  {YELLOW}[{', '.join(n.tags)}]{RESET}" if n.tags else ""
    return f"{BOLD}{WHITE}{n.title}{RESET}{tags}\n  {n.text}"


# Форматує колекцію або повідомляє, що вона порожня.
# Для непорожньої колекції застосовує fmt до кожного елемента й з'єднує рядки. Для порожньої повертає
# попередження empty.
def listing(items, fmt, empty):
    return "\n".join(map(fmt, items)) if items else warn(empty)


# Помилки з класів команди англійською → українською (самі класи не змінюємо).
TRANSLATIONS = [
    (r"Contact (.+) already exists", "Контакт «{0}» вже існує."),
    (r"Phone number must be a 10-digit number\. Bad value: (.*)", "Телефон — це 10 цифр. Невірне значення: {0}"),
    (r"Phone number (\S+) already exists in contact (.+)", "Телефон {0} вже є у контакту «{1}»."),
    (r"Phone number (\S+) not found in contact (.+)", "Телефон {0} не знайдено у контакту «{1}»."),
    (r"Email must be a valid email address\. Bad value: (.*)", "Невірний email: {0}"),
    (r"Email (\S+) already exists in contact (.+)", "Email {0} вже є у контакту «{1}»."),
    (r"Email (\S+) not found in contact (.+)", "Email {0} не знайдено у контакту «{1}»."),
    (r"Name cannot be empty or white space", "Ім'я не може бути порожнім."),
    (r"Invalid date format\. Use DD\.MM\.YYYY", "Дата має бути у форматі ДД.ММ.РРРР."),
    (r"(Title|Text|Tags) cannot be empty or white space", "Поле не може бути порожнім."),
    (r"\(?Note is not f\w+", "Нотатку не знайдено."),
    (r"tag (.+) not found in tags .*", "Тег «{0}» не знайдено у цій нотатці."),
    (r"day is out of range for month", "Помилка в даті дня народження."),
]


# Перекладає відомі повідомлення про помилки українською.
# Послідовно перевіряє повідомлення регулярними виразами з TRANSLATIONS. При збігу підставляє
# групи в переклад; невідоме повідомлення повертає як є.
def translate(message):
    for pattern, text in TRANSLATIONS:
        m = re.fullmatch(pattern, message)
        if m:
            return text.format(*m.groups())
    return message


# Створює обгортку, що перекладає помилки виконання команди.
# Отримує функцію run і повертає wrapper. Завдяки цьому класи команди можуть лишати
# англійські повідомлення про помилки.
def translated(run):
    # Виконує команду й перекладає помилки значень.
    # Повертає результат run(a, ctx); при ValueError кидає новий виняток із перекладеним текстом.
    def wrapper(a, ctx):
        try:
            return run(a, ctx)
        except ValueError as e:
            raise ValueError(translate(str(e)))
    return wrapper


# ─────────────── Кроки з підказками (випадаючий список при введенні) ───────────────

# КЛАС Ask. Розширює Step функцією варіантів suggest. Через властивість hint позначає поточний крок,
# щоб автодоповнення знало, які значення пропонувати.
class Ask(Step):
    """Step + suggest(ctx) -> список підказок. Коли помічник показує підказку
    кроку (step.hint), крок запам'ятовується як поточний — для списку підказок."""
    current = None

    # Створює крок введення з варіантами підказок.
    # Передає основні параметри в Step і зберігає suggest — функцію, яка отримує контекст і
    # повертає варіанти.
    def __init__(self, key, label, hint_text, check=None, optional=False, suggest=None):
        super().__init__(key, label, hint_text, check, optional)
        self.suggest = suggest

    # Читання hint: позначає цей крок як поточний (Ask.current) і повертає текст підказки _hint.
    # wizard читає step.hint саме перед запитанням, тому список підказок знає, який крок зараз.
    # (Код консолі для цього змінювати не довелося.)
    @property
    def hint(self):
        Ask.current = self
        return self._hint

    # Запис hint: зберігає новий текст у _hint. Потрібен, бо Step.__init__ присвоює self.hint = ...,
    # а властивість без setter такого присвоєння не дозволила б.
    #
    @hint.setter
    def hint(self, value):
        self._hint = value


# ПІДСУМОК РОЗДІЛУ Ask. Розширює Step функцією варіантів suggest. Через властивість hint позначає
# поточний крок, щоб автодоповнення знало, які значення пропонувати.

# Збирає імена всіх контактів адресної книги.
# Повертає список c.name з ctx.book.contacts. Використовується для підказок під час вибору контакту.
def names(ctx):
    return [c.name for c in ctx.book.contacts]


# Збирає варіанти пошуку людей для підказок.
# До імен додає прізвища та повні імена контактів, у яких указане прізвище.
def people(ctx):
    return names(ctx) + [x for c in ctx.book.contacts if c.surname for x in (c.surname, full_name(c))]


# Створює функцію підказок за полем контакту.
# Отримує назву поля й повертає вкладену suggest, яка читатиме це поле в останнього
# вибраного контакту.
def of_contact(field):
    # Повертає значення поля останнього вибраного контакту.
    # Бере ctx.last_name, знаходить контакт і читає поле через getattr. При ValueError або TypeError
    # повертає порожній список.
    def suggest(ctx):
        try:
            return getattr(get_contact(ctx, ctx.last_name), field)
        except (ValueError, TypeError):
            return []
    return suggest


# Збирає заголовки всіх нотаток для підказок.
# Повертає список title з усіх нотаток, отриманих через show_notes.
def titles(ctx):
    return [n.title for n in ctx.notes.show_notes()]


# Збирає унікальні теги й сортує список.
# Множина прибирає точні повтори, sorted повертає впорядкований список. Регістр під час відбору
# унікальних ураховується.
def all_tag_names(ctx):
    return sorted({t for n in ctx.notes.show_notes() for t in n.tags})


# ─────────────── Перевірки (порожнє значення = пропуск необов'язкового кроку) ───────────────

# Створює перевірку значення за переданим правилом.
# Повертає checker(value, ctx, answers). Правило отримує значення й контекст, а повідомлення
# використовується, коли результат хибний.
def check(rule, message=""):
    """rule(value, ctx) -> True, якщо все добре (або сам кидає ValueError)."""
    # Застосовує правило до непорожнього значення.
    # Якщо значення непорожнє, а правило хибне, кидає ValueError. Порожні обов'язкові поля окремо
    # перевіряє wizard.
    def checker(value, ctx, answers):
        if value and not rule(value, ctx):
            raise ValueError(message.format(value=value))
    return checker


# Перевіряє email засобами класу Contact.
# Пробує створити тимчасовий Contact із цим email. При успіху повертає True, при ValueError —
# False. Так правило перевірки email одне на весь проєкт.
def valid_email(value, ctx):
    try:
        Contact(name="check", phone_numbers=[], emails=[value])  # перевірка з класу Contact
        return True
    except ValueError:
        return False


# Створює перевірку, що вибраний контакт має таке значення.
# Приймає назву поля й слово для повідомлення. Повертає перевірку, яка читає контакт за answers['name'].
def has_value(field, what):
    """Перевірка, що у контакту (з кроку «Ім'я») вже є такий телефон / email."""
    # Перевіряє, що введене значення є в контакту.
    # Отримує список поля; якщо непорожнього введеного значення в ньому немає, кидає ValueError і
    # перелічує наявні варіанти.
    def checker(value, ctx, answers):
        values = getattr(get_contact(ctx, answers["name"]), field)
        if value and value not in values:
            raise ValueError(f"У контакту немає {what} {value}. Є: {', '.join(values) or 'жодного'}.")
    return checker


# Перевіряє контакт і запам'ятовує вибране ім'я.
# Спершу переконується, що get_contact знаходить контакт; потім записує ім'я в ctx.last_name і
# повертає True для перевірки (ім'я потрібне підказкам телефонів і email).
def remember_name(value, ctx):
    get_contact(ctx, value)
    ctx.last_name = value
    return True


new_name = check(lambda v, c: not any(x.name == v for x in c.book.find_contact(v)), "Контакт «{value}» вже існує.")
old_name = check(remember_name)
phone = check(lambda v, c: re.match(r"^\d{10}$", v), "Телефон — це 10 цифр, наприклад 0501234567.")
email = check(valid_email, "Невірний email, приклад: anna@gmail.com.")
birthday = check(lambda v, c: parse_birthday(v))
days = check(lambda v, c: v.isdigit() and int(v) > 0, "Введіть кількість днів цілим числом, наприклад 7.")
new_title = check(lambda v, c: c.notes.find_note(v) is None, "Нотатка «{value}» вже існує.")
old_title = check(lambda v, c: get_note(c, v))
tag = check(lambda v, c: " " not in v, "Тег — одне слово без пробілів, наприклад: лікар.")

NAME = Ask("name", "Ім'я", "Ім'я контакту (↑↓ — вибрати зі списку)", old_name, suggest=names)
TITLE = Ask("title", "Назва нотатки", "Назва нотатки (↑↓ — вибрати зі списку)", old_title, suggest=titles)
PHONE_HINT, EMAIL_HINT, ADDR_HINT = "10 цифр, наприклад 0501234567", "Наприклад anna@gmail.com", "Наприклад: Київ, вул. Садова 5"
SKIP = " (Enter — пропустити)"


# Збирає опис команди, яка змінює дані.
# Повертає словник з описом, кроками, прапорцями confirm і changes та функцією run. Такий словник
# розуміють execute і меню.
def action(desc, do, message, steps, confirm=False):
    """Команда, що змінює дані: do(answers, ctx), потім показати message."""
    # Виконує зміну й формує повідомлення про результат.
    # Викликає передану дію do(a, ctx), потім підставляє відповіді в шаблон message через
    # format(**a).
    def run(a, ctx):
        do(a, ctx)
        return message.format(**a)
    return {"desc": desc, "steps": steps, "confirm": confirm, "changes": True, "run": run}


# Створює команду, що викликає метод вибраного контакту.
# Будує lambda, яка знаходить контакт і викликає метод через getattr. Обгортає дію в action
# з обов'язковим кроком вибору імені.
def contact_cmd(desc, method, field, message, step=None, confirm=False):
    """Команда «ім'я (+ значення) → метод Contact»."""
    do = lambda a, c: getattr(get_contact(c, a["name"]), method)(*([a[field]] if field else []))
    return action(desc, do, message, [NAME] + ([step] if step else []), confirm)


# Створює дію запису значення в поле контакту.
# Повертає lambda, яка присвоює полю значення з відповідей або None для порожнього рядка.
# Використовується для прізвища.
def setter(field):
    """Записати значення прямо в поле контакту (для імені та прізвища немає методу в Contact)."""
    return lambda a, c: setattr(get_contact(c, a["name"]), field, a[field] or None)


# ═══════════════════════════ 1. КОНТАКТИ ═══════════════════════════

# Передає введені дані в адресну книгу.
# Перетворює порожні необов'язкові поля на None, рядок дати — на date, створює контакт і окремо
# записує прізвище (AddressBook.add_contact прізвища не приймає).
def add_contact(a, ctx):
    ctx.book.add_contact(name=a["name"], phone=a["phone"], email=a["email"] or None, address=a["address"] or None,
                         birthday=parse_birthday(a["birthday"]) if a["birthday"] else None)
    get_contact(ctx, a["name"]).surname = a["surname"] or None


# Шукає контакти за частиною введених даних.
# Зводить запит і дані до нижнього регістру; шукає в повному імені, телефонах і пошті. Повертає
# оформлені результати або повідомлення, що нічого не знайдено.
def find_contacts(a, ctx):
    """Пошук без урахування регістру: за частиною імені, прізвища, телефону чи email."""
    q = a["query"].lower()
    found = [c for c in ctx.book.contacts
             if any(q in v.lower() for v in [full_name(c), *c.phone_numbers, *c.emails])]
    return listing(found, format_contact, "Нічого не знайдено.")


# Створює дію заміни телефону або email.
# Отримує назви методів додавання й видалення, а також ключі старого й нового значення. Повертає
# вкладену функцію do.
def replace_value(add, remove, old, new):
    """Замінити телефон / email: спочатку додати новий, потім прибрати старий."""
    # Додає нове значення й видаляє старе.
    # Знаходить контакт, додає новий телефон або email, потім, якщо вказано старе значення, видаляє його.
    # Якщо видалення завершиться помилкою, нове значення вже додано.
    def do(a, ctx):
        c = get_contact(ctx, a["name"])
        getattr(c, add)(a[new])
        if a[old]:
            getattr(c, remove)(a[old])
    return do


# Видаляє вибраний контакт з книги повністю.
# get_contact перевіряє точне ім'я, потім remove_contact_by_name видаляє контакт за збереженим ім'ям.
def delete_contact(a, ctx):
    ctx.book.remove_contact_by_name(get_contact(ctx, a["name"]).name)


PHONES, EMAILS = of_contact("phone_numbers"), of_contact("emails")

# КРОКИ ДОДАВАННЯ КОНТАКТУ. Кожен Step задає поле й перевірку. Порядок у помічнику: ім'я, прізвище,
# телефон...; у швидкому введенні одним рядком (quick_steps): ім'я, телефон, прізвище...
ADD_STEPS = {
    "name": Step("name", "Ім'я", "Ім'я контакту, наприклад: Анна", new_name),
    "surname": Step("surname", "Прізвище", "Наприклад: Коваленко" + SKIP, optional=True),
    "phone": Step("phone", "Телефон", PHONE_HINT, phone),
    "email": Step("email", "Email", EMAIL_HINT + SKIP, email, optional=True),
    "address": Step("address", "Адреса", ADDR_HINT + SKIP, optional=True),
    "birthday": Step("birthday", "День народження", "ДД.ММ.РРРР" + SKIP, birthday, optional=True),
}

# КОМАНДИ КОНТАКТІВ. Словник пов'язує текстові команди з діями: створення, перегляд, пошук,
# зміна й видалення полів або всього контакту.
CONTACT_COMMANDS = {
    "add": {**action("Додати контакт", add_contact, "Контакт «{name}» додано.", [
        ADD_STEPS["name"], ADD_STEPS["surname"], ADD_STEPS["phone"],
        ADD_STEPS["email"], ADD_STEPS["address"], ADD_STEPS["birthday"],
    ], confirm=True), "title": "Новий контакт",
        # у швидкому введенні фамілія не займає друге місце: add Анна 0501234567 [Прізвище] ...
        "quick_steps": [ADD_STEPS[k] for k in ("name", "phone", "surname", "email", "address", "birthday")]},
    "all": {"desc": "Усі контакти",
            "run": lambda a, c: listing(c.book.contacts, format_contact, "Контактів поки немає.")},
    "find": {"desc": "Знайти й показати контакт", "run": find_contacts,
             "steps": [Ask("query", "Що шукаємо", "Ім'я, прізвище, телефон або email", suggest=people)]},
    # Змінити дані
    "edit-name": action("Змінити ім'я", lambda a, c: setattr(get_contact(c, a["name"]), "name", a["new_name"]),
                        "Ім'я змінено: «{name}» → «{new_name}».",
                        [NAME, Step("new_name", "Нове ім'я", "Наприклад: Ганна", new_name)]),
    "edit-surname": action("Змінити прізвище", setter("surname"), "Прізвище для «{name}» збережено.",
                           [NAME, Step("surname", "Прізвище", "Наприклад: Коваленко")]),
    "edit-phone": action("Змінити телефон", replace_value("add_phone_number", "remove_phone_number", "old", "phone"),
                         "Телефон для «{name}» збережено.", [
        NAME, Step("phone", "Новий номер", PHONE_HINT, phone),
        Ask("old", "Старий номер", "Який номер замінити (Enter — просто додати новий)",
            has_value("phone_numbers", "номера"), optional=True, suggest=PHONES)]),
    "edit-email": action("Змінити email", replace_value("add_email", "remove_email", "old", "email"),
                         "Email для «{name}» збережено.", [
        NAME, Step("email", "Новий email", EMAIL_HINT, email),
        Ask("old", "Старий email", "Який email замінити (Enter — просто додати новий)",
            has_value("emails", "email"), optional=True, suggest=EMAILS)]),
    "set-address": contact_cmd("Змінити адресу", "add_address", "address",
                               "Адресу для «{name}» збережено.", Step("address", "Адреса", ADDR_HINT)),
    "add-phone": contact_cmd("Додати ще телефон", "add_phone_number", "phone",
                             "Телефон {phone} додано до «{name}».", Step("phone", "Телефон", PHONE_HINT, phone)),
    "add-email": contact_cmd("Додати ще email", "add_email", "email",
                             "Email {email} додано до «{name}».", Step("email", "Email", EMAIL_HINT, email)),
    # Видалити дані
    "remove-phone": contact_cmd("Видалити телефон", "remove_phone_number", "phone", "Телефон {phone} видалено у «{name}».",
                                Ask("phone", "Телефон", "Який номер видалити", has_value("phone_numbers", "номера"),
                                    suggest=PHONES)),
    "remove-email": contact_cmd("Видалити email", "remove_email", "email", "Email {email} видалено у «{name}».",
                                Ask("email", "Email", "Який email видалити", has_value("emails", "email"),
                                    suggest=EMAILS)),
    "remove-surname": action("Видалити прізвище", lambda a, c: setattr(get_contact(c, a["name"]), "surname", None),
                             "Прізвище у «{name}» видалено.", [NAME]),
    "remove-address": contact_cmd("Видалити адресу", "remove_address", None, "Адресу у «{name}» видалено."),
    "remove-birthday": contact_cmd("Видалити день народження", "remove_birthday", None,
                                   "День народження у «{name}» видалено."),
    "delete": action("Видалити контакт повністю", delete_contact, "Контакт «{name}» видалено.", [NAME], confirm=True),
}


# ═══════════════════════════ 2. ДНІ НАРОДЖЕННЯ ═══════════════════════════

# Показує збережений день народження вибраного контакту.
# Знаходить контакт, повідомляє про відсутню дату або повертає повне ім'я та дату у форматі
# ДД.ММ.РРРР.
def show_birthday(a, ctx):
    c = get_contact(ctx, a["name"])
    if not c.birthday:
        return warn(f"У «{full_name(c)}» день народження не вказано.")
    return f"{BOLD}{full_name(c)}{RESET}: {CYAN}{c.birthday.strftime('%d.%m.%Y')}{RESET}"


# Показує найближчі дні народження з книги.
# Бере кількість днів із відповідей (за замовчуванням сім), викликає метод адресної книги й форматує
# список привітань.
def upcoming_birthdays(a, ctx):
    n = int(a["days"] or 7)
    items = ctx.book.get_upcoming_birthdays(n)
    return listing(items, lambda i: f"{BOLD}{i['name']}{RESET}: {CYAN}{i['congratulation_date'].strftime('%d.%m.%Y')}{RESET}",
                   f"Найближчі {n} дн. днів народження немає.")


# КОМАНДИ ДНІВ НАРОДЖЕННЯ. Користувач може записати дату, подивитися її та запитати найближчі дні
# народження за вибрану кількість днів.
BIRTHDAY_COMMANDS = {
    "set-birthday": contact_cmd("Встановити день народження", "add_birthday", "birthday",
                                "День народження для «{name}» збережено.",
                                Step("birthday", "День народження", "ДД.ММ.РРРР, наприклад 15.03.1950", birthday)),
    "show-birthday": {"desc": "Показати день народження", "steps": [NAME], "run": show_birthday},
    "upcoming": {"desc": "Найближчі дні народження",
                 "steps": [Step("days", "На скільки днів", "Enter — на 7 днів, або введіть число", days, optional=True)],
                 "run": upcoming_birthdays},
}


# ═══════════════════════════ 3. НОТАТКИ ═══════════════════════════

# Шукає нотатки за частиною введеного заголовка.
# Порівнює запит і title у нижньому регістрі. Повертає оформлені знайдені нотатки або повідомлення,
# що нічого не знайдено.
def find_notes(a, ctx):
    q = a["title"].lower()
    found = [n for n in ctx.notes.show_notes() if q in n.title.lower()]
    return listing(found, format_note, "Нотаток з такою назвою немає.")


# КОМАНДИ НОТАТОК. Користувач може створити нотатку, переглянути всі, знайти за частиною
# назви, змінити текст або видалити нотатку.
NOTE_COMMANDS = {
    "add-note": {**action("Додати нотатку", lambda a, c: c.notes.add_note(a["title"], a["text"], a["tag"] or None),
                          "Нотатку «{title}» додано.", [
        Step("title", "Назва нотатки", "Наприклад: Ліки", new_title),
        Step("text", "Текст", "Що записати"),
        Ask("tag", "Тег", "Одне слово, наприклад: лікар" + SKIP, tag, optional=True, suggest=all_tag_names),
    ], confirm=True), "title": "Нова нотатка"},
    "all-notes": {"desc": "Усі нотатки",
                  "run": lambda a, c: listing(c.notes.show_notes(), format_note, "Нотаток поки немає.")},
    "find-note": {"desc": "Знайти нотатку", "run": find_notes,
                  "steps": [Ask("title", "Назва нотатки", "Назва або її частина (↑↓ — вибрати)", suggest=titles)]},
    "edit-note": action("Змінити текст нотатки", lambda a, c: c.notes.edit_note(a["title"], a["text"]),
                        "Нотатку «{title}» змінено.",
                        [TITLE, Step("text", "Новий текст", "Що записати замість старого")], confirm=True),
    "delete-note": action("Видалити нотатку", lambda a, c: c.notes.remove_note(a["title"]),
                          "Нотатку «{title}» видалено.", [TITLE], confirm=True),
}


# ═══════════════════════════ 4. ТЕГИ ═══════════════════════════

# Показує теги та назви нотаток, у яких вони є.
# Збирає словник тег → список заголовків, сортує пари за тегами й форматує результат.
def all_tags(a, ctx):
    tags = {}
    for n in ctx.notes.show_notes():
        for t in n.tags:
            tags.setdefault(t, []).append(n.title)
    return listing(sorted(tags.items()), lambda t: f"{YELLOW}{t[0]}{RESET}: {', '.join(t[1])}", "Тегів поки немає.")


# Знаходить у списку тег, що збігається з tag без урахування регістру.
# Повертає тег у тому написанні, як він збережений (Лікар = лікар), або None, якщо такого немає.
def same_tag(tags, tag):
    """Тег із списку, що збігається з tag без урахування регістру (Лікар = лікар), або None."""
    return next((t for t in tags if t.lower() == tag.lower()), None)


# Додає новий тег до вибраної нотатки.
# Знаходить нотатку, забороняє повтор тегу без урахування регістру (Лікар = лікар) і викликає
# NoteRecord.add_tag. Перевірка тут суворіша, ніж у самому методі класу.
def add_tag(a, ctx):
    note = get_note(ctx, a["title"])
    if same_tag(note.tags, a["tag"]):
        raise ValueError(f"Тег «{a['tag']}» вже є у цій нотатці.")
    note.add_tag(a["tag"])


# Видаляє тег з вибраної нотатки без урахування регістру.
# Через same_tag знаходить збережене написання тегу й передає його в NoteRecord.remove_tag, який
# сам порівнює точно: так «remove-tag Ліки ЛІКАР» видалить тег «лікар».
def remove_tag(a, ctx):
    note = get_note(ctx, a["title"])
    note.remove_tag(same_tag(note.tags, a["tag"]) or a["tag"])


TAG = Ask("tag", "Тег", "Наприклад: лікар (↑↓ — вибрати зі списку)", tag, suggest=all_tag_names)

# КОМАНДИ ТЕГІВ. Теги пов'язують нотатки з темами. Команди показують теги, додають і видаляють їх
# та шукають нотатки за тегом.
TAG_COMMANDS = {
    "all-tags": {"desc": "Усі теги", "run": all_tags},
    "add-tag": action("Додати тег", add_tag, "Тег «{tag}» додано до «{title}».", [TITLE, TAG]),
    "find-tag": {"desc": "Знайти нотатки за тегом", "steps": [TAG],
                 "run": lambda a, c: listing([n for n in c.notes.show_notes()
                                              if a["tag"].lower() in (t.lower() for t in n.tags)],
                                             format_note, "Нотаток з таким тегом немає.")},
    "remove-tag": action("Видалити тег", remove_tag,
                         "Тег «{tag}» видалено з «{title}».", [TITLE, TAG]),
}

# ЗАГАЛЬНИЙ РЕЄСТР КОМАНД. COMMANDS об'єднує чотири тематичні словники. Цикл обгортає дії
# перекладачем помилок ValueError; це підготовка команд, а не робота меню.
COMMANDS = {**CONTACT_COMMANDS, **BIRTHDAY_COMMANDS, **NOTE_COMMANDS, **TAG_COMMANDS}
for _spec in COMMANDS.values():
    _spec["run"] = translated(_spec["run"])


# ═══════════════════════════ МЕНЮ ═══════════════════════════
# Пункт меню: (команда, назва, підменю або None). Пункт можна обрати цифрою або командою.

# Збирає пункти меню за назвами команд.
# Для кожної назви бере опис із COMMANDS і повертає кортеж із None замість підменю.
def items(*names):
    return [(n, COMMANDS[n]["desc"], None) for n in names]


REMOVE_MENU = ("Видалити дані", items("remove-phone", "remove-email", "remove-surname", "remove-address",
                                      "remove-birthday", "delete"))
# СТРУКТУРА МЕНЮ. Пункт зберігається як (команда, підпис, підменю). MAIN_MENU — корінь; MENU_COMMANDS
# дозволяє відкрити розділ текстовою командою.
EDIT_MENU = ("Змінити дані", items("edit-name", "edit-surname", "edit-phone", "add-phone", "edit-email",
                                    "add-email", "set-address")
             + [("remove", "Видалити дані", REMOVE_MENU)])
CONTACTS_MENU = ("Контакти", items("add", "all", "find") + [("edit", "Змінити дані", EDIT_MENU)])
BIRTHDAYS_MENU = ("Дні народження", items("set-birthday", "show-birthday", "upcoming"))
NOTES_MENU = ("Нотатки", items("add-note", "all-notes", "find-note", "edit-note", "delete-note"))
TAGS_MENU = ("Теги", items("all-tags", "add-tag", "find-tag", "remove-tag"))
MAIN_MENU = ("Головне меню", [("contacts", "Контакти", CONTACTS_MENU), ("birthdays", "Дні народження", BIRTHDAYS_MENU),
                              ("notes", "Нотатки", NOTES_MENU), ("tags", "Теги", TAGS_MENU)])
MENU_COMMANDS = {"contacts": CONTACTS_MENU, "birthdays": BIRTHDAYS_MENU, "notes": NOTES_MENU, "tags": TAGS_MENU,
                 "edit": EDIT_MENU, "remove": REMOVE_MENU}


# Друкує згруповану довідку за командами помічника.
# Показує розділи меню, контакти, дні народження, нотатки й теги, потім навігацію та приклади
# швидкого введення.
def show_help():
    groups = [("Розділи меню", {n: {"desc": m[0]} for n, m in MENU_COMMANDS.items()}),
              ("Контакти", CONTACT_COMMANDS), ("Дні народження", BIRTHDAY_COMMANDS),
              ("Нотатки", NOTE_COMMANDS), ("Теги", TAG_COMMANDS)]
    lines = []
    for title, cmds in groups:
        lines += [f"{BOLD}{WHITE}{title}{RESET}"] + [f"  {key(n.ljust(16))} {s['desc']}" for n, s in cmds.items()]
    lines += ["", f"  {key('0 / Esc'.ljust(16))} Назад (у головному меню — завершити сесію)",
              f"  {key('help'.ljust(16))} Список команд", "",
              hint('Команду можна ввести з усіма даними: add Анна 0501234567'),
              hint("або без них — помічник запитає все по черзі.")]
    print("\n".join(lines))


# КЛАС MenuInput. Розширює _Input підказками значень полів і паузою після результату. Меню
# використовує цей клас для спілкування з людиною.
class MenuInput(_Input):
    """Введення з консолі + випадаючий список підказок на кроках помічника."""

    # Налаштовує введення меню та підказки кроків.
    # Викликає налаштування _Input, задає напис «Esc / 0». Якщо є prompt_toolkit, замінює сесію
    # відповідей сесією зі StepCompleter.
    def __init__(self, commands, ctx):
        super().__init__(commands)
        self.cancel_key = "Esc / 0"
        if not HAS_PT:
            return

        # КЛАС StepCompleter. Пропонує значення поточного кроку Ask з даних контексту. Прибирає точні
        # дублікати й шукає збіг за частиною введеного рядка.
        class StepCompleter(Completer):
            # Пропонує варіанти доповнення для поточного введення.
            # Бере поточний крок Ask.current і пропонує ті значення з suggest(ctx), що містять введений текст
            # (без урахування регістру).
            def get_completions(self, document, complete_event):
                step = Ask.current
                if not isinstance(step, Ask) or not step.suggest:
                    return
                text = document.text_before_cursor.lower()
                for value in dict.fromkeys(step.suggest(ctx)):
                    if value and text in value.lower():
                        yield Completion(value, start_position=-len(document.text_before_cursor))

        self.step_session = PromptSession(completer=StepCompleter(), complete_while_typing=True,
                                          style=self.command_session.style,
                                          key_bindings=self.step_session.key_bindings)

    # Чекає Enter після показу результату команди.
    # Скидає поточний крок підказок і чекає відповідь. Скасування, кінець введення й Ctrl+C тут ігнорує.
    def pause(self):
        Ask.current = None
        try:
            self.answer(f"  {DIM}Enter — продовжити{RESET} ")
        except (Cancelled, EOFError, KeyboardInterrupt):
            pass


# ПІДСУМОК РОЗДІЛУ MenuInput. Розширює _Input підказками значень полів і паузою після результату.
# Меню використовує цей клас для спілкування з людиною.

# Створює запит підтвердження для швидкого введення.
# Повертає функцію run, яка показує вже введені дані й питає «так / ні» перед
# викликом початкової дії (у швидкому режимі wizard сам не питає).
def confirm_quick(spec, reader):
    """Підтвердження «так / ні», коли всі дані введено одним рядком (wizard тоді не питає)."""
    # Просить підтвердження перед виконанням готової команди.
    # Показує поля, читає відповіді в циклі. При згоді запускає початковий spec['run'], при відмові
    # кидає Cancelled, на неправильну відповідь просить повторити.
    def run(a, ctx):
        rows = [f"{s.label}: {BOLD}{a[s.key]}{RESET}" for s in spec["steps"] if a.get(s.key)]
        print()
        print(box([f"{BOLD}{spec.get('title', spec['desc'])}{RESET}"],
                  ["Перевірте дані:"] + rows + ["", hint("Зберегти? Введіть так / ні")],
                  f"{key('Enter')} = так    {key(reader.cancel_key)} скасувати"))
        while True:
            answer = reader.answer().lower()
            if answer in YES_WORDS:
                return spec["run"](a, ctx)
            if answer in NO_WORDS:
                raise Cancelled()
            print(err("Введіть «так» або «ні»."))
    return run


# Запускає команду з обробкою будь-яких винятків.
# Викликає _run_command; скасування й Ctrl+C показує як скасування, інші Exception — перекладеним
# повідомленням. Програма через помилку команди не закривається.
def run_command(name, args, ctx, reader):
    """Запускає команду; будь-яка помилка показується повідомленням, програма не падає."""
    try:
        _run_command(name, args, ctx, reader)
    except (Cancelled, KeyboardInterrupt):
        print(warn("Скасовано. Нічого не змінено."))
    except Exception as e:
        print(err(f"Сталася помилка: {translate(str(e))}"))


# Готує команду й зберігає успішні зміни.
# Вибирає порядок quick_steps при швидкому введенні, додає підтвердження, обробляє команди лише з
# необов'язковими кроками. Викликає execute; повідомлення про успіх показує лише після вдалого збереження.
def _run_command(name, args, ctx, reader):
    spec = COMMANDS[name]
    required = lambda st: len([s for s in st if not s.optional])
    if args and "quick_steps" in spec and len(args) >= required(spec["quick_steps"]):
        spec = {**spec, "steps": spec["quick_steps"]}  # усі дані одним рядком
    steps = spec.get("steps", [])
    Ask.current = None
    if args and spec.get("confirm") and len(args) >= required(steps):
        spec = {**spec, "run": confirm_quick(spec, reader)}
    if not args and steps and all(s.optional for s in steps):
        # execute() не питає, коли всі кроки необов'язкові, тому запускаємо помічника самі
        answers = {}
        wizard(spec, ctx, answers, reader)
        print(spec["run"](answers, ctx))
        return
    if spec.get("confirm"):
        spec["note"] = lambda a, c: setattr(Ask, "current", None)  # на кроці «так / ні» підказки не потрібні
    text, success = execute(name, args, spec, ctx, reader)
    if success and spec.get("changes") and not save_data(ctx):
        # повідомлення про успіх показуємо лише після вдалого збереження
        print(warn("Зміну зроблено, але НЕ збережено у файл. Перевірте диск і спробуйте ще раз."))
        return
    print(text)


# Розбиває введений у меню рядок на команду й аргументи.
# Як parse_input, але лапками вважаються лише подвійні "...": апостроф в іменах (Мар'яна) — звичайна
# літера, і «find Мар'яна» працює без лапок. Назва команди переводиться в нижній регістр.
def split_command(text):
    """Як parse_input, але лапки — лише подвійні: апостроф (Мар'яна) — звичайна літера."""
    lexer = shlex.shlex(text, posix=True)
    lexer.whitespace_split = True
    lexer.quotes = '"'
    parts = list(lexer)
    return (parts[0].lower(), parts[1:]) if parts else ("", [])


# Друкує пункти поточного рівня меню.
# Нумерує пункти, позначає підменю й додає нульовий пункт: «Назад» або «Завершити сесію» в
# головному меню.
def show_menu(menu, depth):
    title, entries = menu
    rows = [f"{key(str(i).rjust(2))}  {YELLOW}{cmd.ljust(15)}{RESET} {label}" + (f" {CYAN}›{RESET}" if sub else "")
            for i, (cmd, label, sub) in enumerate(entries, 1)]
    rows.append(f"{key(' 0')}  {YELLOW}{'Esc'.ljust(15)}{RESET} " + ("Завершити сесію" if depth == 1 else "Назад"))
    print()
    print(box([f"{BOLD}{title}{RESET}"], rows, f"Цифра або команда    {key('help')} — усі команди"))


# Керує переходами по меню та виконанням команд.
# Зберігає шлях по меню в stack, приймає номери або текст команд, запускає вибрані дії й
# робить паузу. Esc / 0 — назад, у головному меню — вихід. При виході зберігає дані.
def run_menu(ctx):
    CANCEL_WORDS.update({"0", "\x1b"})  # «0» (і Esc без prompt_toolkit) — скасувати / назад
    all_names = {**COMMANDS, **{n: {"desc": m[0]} for n, m in MENU_COMMANDS.items()},
                 "help": {"desc": "Список команд"}, "exit": {"desc": "Завершити сесію"}}
    reader = MenuInput(all_names, ctx)
    print(box([f"{BOLD}{WHITE}Особистий помічник{RESET}", "Контакти · Дні народження · Нотатки · Теги"]))
    stack = [MAIN_MENU]
    while stack:
        title, entries = stack[-1]
        show_menu(stack[-1], len(stack))
        try:
            choice = reader.command().strip()
        except Cancelled:  # Esc: назад, а в головному меню — завершити сесію
            choice = "0"
        except KeyboardInterrupt:
            print(warn("Для виходу оберіть 0 у головному меню."))
            continue
        except EOFError:
            break
        if not choice:
            continue
        if choice.lower() in CANCEL_WORDS:
            stack.pop()
            continue
        if choice.isdigit() and 0 < int(choice) <= len(entries):
            choice = entries[int(choice) - 1][0]
        if choice.lower() in MENU_COMMANDS:
            stack.append(MENU_COMMANDS[choice.lower()])
            continue
        try:
            name, args = split_command(choice)
        except ValueError:
            print(err("Перевірте лапки: кожна відкрита лапка має бути закрита."))
            continue
        if name in ("exit", "close"):
            break
        if name == "help":
            show_help()
        elif name in COMMANDS:
            run_command(name, args, ctx, reader)
        else:
            print(err(f"Немає такого пункту. Введіть цифру від 0 до {len(entries)} або команду (help)."))
            continue
        reader.pause()
    save_data(ctx)
    print(ok("До побачення!"))


# Завантажує дані й запускає меню помічника.
# Отримує Context і повідомлення з load_data, друкує повідомлення й передає контекст у run_menu.
def main():
    ctx, messages = load_data()
    for message in messages:
        print(message)
    run_menu(ctx)


# ТОЧКА ВХОДУ. Перевірка __name__ запускає main лише тоді, коли файл запущено напряму. Під час
# імпорту main автоматично не викликається.
if __name__ == '__main__':
    main()

# ПІДСУМОК ПРОГРАМИ. Contact зберігає одну людину, AddressBook — людей; NoteRecord зберігає одну нотатку,
# Notes — нотатки. Context об'єднує дані, команди описують дії, меню дає до них доступ,
# функції збереження записують результат у файли.

# ЯК ПРАЦЮЄ ПРОГРАМА
# Консольний особистий помічник для контактів, днів народження, нотаток і тегів.
# Шлях виконання: main → load_data → run_menu → run_command → _run_command → execute → дія команди.
# wizard вмикається, якщо даних для команди не вистачає. Після успішних змін save_data записує
# колекції у файли; під час виходу запис повторюється.
#
# Відомі обмеження (у коді частин команди свідомо не виправлялися):
# 1. Contact.__post_init__ не використовує результат __validate_birthday. Якщо створити Contact
#    напряму з датою-рядком, поле лишиться рядком, і strftime дасть помилку. Команди меню завжди
#    передають готову date, тому в боті це не проявляється.
# 2. Contact.__validate_birthday для непідтримуваного типу мовчки повертає None; add_birthday у такому
#    разі може очистити дату замість повідомлення про помилку.
# 3. get_upcoming_birthdays бере рік кінця періоду для всіх дат. Наприклад, період з 28 грудня по
#    4 січня пропустить день народження 30 грудня: для нього буде побудовано 30 грудня наступного року.
# 4. Contact дозволяє порожній список телефонів, а purge_phone_numbers його створює. Якщо телефон
#    має бути обов'язковим, на рівні класу це не забезпечено (команди меню телефон вимагають).
# 5. У replace_value.do нове значення додається раніше, ніж видаляється старе. Якщо видалення
#    не вдасться, зміна застосується частково. Кроки команди заздалегідь перевіряють, що старе
#    значення є, тому на практиці цього не трапляється.
# 6. У run_command скасування показує «Нічого не змінено» без перевірки стану. Якщо перервати дію
#    вже після початку зміни даних, ця обіцянка не гарантується.
# 7. run_console лишився у файлі (частина консолі), але main запускає run_menu. Вкладена
#    run_console.show_help і зовнішня show_help обслуговують різні інтерфейси.
# Виправлено в поточній версії: теги без урахування регістру (Лікар = лікар) для додавання,
# видалення й пошуку; дата народження з майбутнього не приймається; повідомлення про успіх
# з'являється лише після вдалого збереження; файл не того типу зберігається як .broken.
#
# Пояснення до стислих конструкцій:
# • lambda — коротка функція: тут часто пов'язує команду з методом колекції.
# • @dataclass — автоматично створює конструктор та інші стандартні методи.
# • @classmethod — отримує cls, тобто сам клас, замість конкретного екземпляра self.
# • @property і @hint.setter — дозволяють читати й записувати hint як звичайний атрибут.
# • yield — видає варіанти доповнення по одному, зберігаючи стан перебору.
# • getattr / setattr — читають і записують атрибут за його назвою в рядку.
# • **a — передає словник іменованих значень; у format заповнює шаблон повідомлення.
# • stack — список відкритих меню: append відкриває підменю, pop повертає назад.
# • with open — закриває файл після читання чи запису, навіть якщо стався виняток.
# • pickle зберігає об'єкти Python; завантажувати ним слід лише власні файли програми.
#
# Перевірено: синтаксис файлу та повний збіг виконуваного коду з chat_bot_single.py.
