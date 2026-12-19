from pathlib import Path

import tkinter as tk
from tkinter import ttk, messagebox

from image_io import FORMATS


def entries(folder):
    visible = (
        p for p in folder.iterdir()
        if p.is_dir()
        or (p.is_file() and p.suffix.lower() in FORMATS)
    )

    return sorted(
        visible,
        key=lambda p: (
            not p.is_dir(),
            p.name.casefold()
        )
    )


def choose_image(parent, title, initial_folder):
    return choose_path(
        parent,
        title,
        initial_folder,
        save=False
    )


def save_image(parent, initial_folder):
    return choose_path(
        parent,
        "Сохранить результат",
        initial_folder,
        save=True
    )


def choose_path(parent, title, initial_folder, save):
    dialog = tk.Toplevel(parent)

    dialog.title(
        title + (" — PNG" if save else " — PNG, JPG, JPEG")
    )

    dialog.transient(parent)
    dialog.configure(bg="#35393d")

    sw = dialog.winfo_screenwidth()
    sh = dialog.winfo_screenheight()

    w = min(1200, int(sw * .90))
    h = min(800, int(sh * .83))

    dialog.geometry(
        f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}"
    )

    dialog.minsize(
        min(640, w),
        min(420, h)
    )

    body = tk.Frame(
        dialog,
        bg="#35393d",
        padx=16,
        pady=16
    )

    body.pack(fill="both", expand=True)

    body.columnconfigure(1, weight=1)
    body.rowconfigure(1, weight=1)

    location = tk.StringVar()
    filename = tk.StringVar(value="result.png")

    folder = Path(initial_folder).expanduser()

    if not folder.is_dir():
        folder = Path.home()

    result = None
    paths = {}

    def button(parent, text, command):
        return tk.Button(
            parent,
            text=text,
            command=command,
            bg="#cff0d4",
            fg="#20372a",
            activebackground="#e2f8e6",
            activeforeground="#20372a",
            relief="flat",
            padx=16,
            pady=8,
            cursor="hand2"
        )

    def visit(path):
        nonlocal folder

        try:
            path = path.resolve()
            files = entries(path)

        except (OSError, RuntimeError) as err:
            messagebox.showerror(
                "Не удалось открыть папку",
                str(err),
                parent=dialog
            )

            return

        folder = path
        location.set(str(folder))

        tree.delete(*tree.get_children())
        paths.clear()

        for p in files:
            item = tree.insert(
                "",
                "end",
                text=p.name,
                values=(
                    "Папка"
                    if p.is_dir()
                    else p.suffix[1:].upper(),
                )
            )

            paths[item] = p

    def open_path(path):
        nonlocal result

        if path.is_dir():
            visit(path)

        elif path.is_file() and path.suffix.lower() in FORMATS:
            if save:
                filename.set(
                    path.stem + ".png"
                )
            else:
                result = path
                dialog.destroy()

        else:
            messagebox.showerror(
                "Выбор изображения",
                "Выберите папку или файл PNG, JPG, JPEG.",
                parent=dialog
            )

    def open_selected(event=None):
        selection = tree.selection()

        if selection:
            open_path(
                paths[selection[0]]
            )

    def select_file(event=None):
        selection = tree.selection()

        if save and selection:
            path = paths[selection[0]]

            if path.is_file():
                filename.set(
                    path.stem + ".png"
                )

    def confirm():
        nonlocal result

        if not save:
            open_selected()
            return

        name = filename.get().strip()

        if not name or Path(name).name != name or name in (".", ".."):
            messagebox.showerror(
                "Имя файла",
                "Введите имя файла без пути.",
                parent=dialog
            )

            return

        path = folder / name

        if path.suffix.lower() != ".png":
            path = path.with_suffix(".png")

        if path.is_dir():
            messagebox.showerror(
                "Имя файла",
                "Такое имя уже занято папкой.",
                parent=dialog
            )

            return

        if path.exists() and not messagebox.askyesno(
            "Заменить файл?",
            f"Файл {path.name} уже существует. Заменить его?",
            parent=dialog
        ):
            return

        result = path

        dialog.destroy()

    button(
        body,
        "На уровень выше",
        lambda: visit(folder.parent)
    ).grid(
        row=0,
        column=0
    )

    address = ttk.Entry(
        body,
        textvariable=location
    )

    address.grid(
        row=0,
        column=1,
        columnspan=2,
        sticky="ew",
        padx=(8, 0)
    )

    address.bind(
        "<Return>",
        lambda e: open_path(
            folder / Path(location.get()).expanduser()
        )
    )

    tree = ttk.Treeview(
        body,
        columns=("kind",),
        selectmode="browse"
    )

    tree.heading("#0", text="Имя")
    tree.heading("kind", text="Тип")

    tree.column(
        "kind",
        width=90,
        stretch=False
    )

    tree.grid(
        row=1,
        column=0,
        columnspan=2,
        sticky="nsew",
        pady=12
    )

    scroll = ttk.Scrollbar(
        body,
        command=tree.yview
    )

    scroll.grid(
        row=1,
        column=2,
        sticky="ns",
        pady=12
    )

    tree.configure(
        yscrollcommand=scroll.set
    )

    tree.bind("<Double-1>", open_selected)
    tree.bind("<Return>", open_selected)
    tree.bind("<<TreeviewSelect>>", select_file)

    if save:
        tk.Label(
            body,
            text="Имя файла",
            bg="#35393d",
            fg="#f0f3f1"
        ).grid(
            row=2,
            column=0,
            sticky="w"
        )

        name_entry = ttk.Entry(
            body,
            textvariable=filename
        )

        name_entry.grid(
            row=2,
            column=1,
            columnspan=2,
            sticky="ew",
            pady=(0, 12)
        )

        name_entry.bind(
            "<Return>",
            lambda event: confirm()
        )

    buttons = tk.Frame(
        body,
        bg="#35393d"
    )

    buttons.grid(
        row=3,
        column=0,
        columnspan=3,
        sticky="e"
    )

    button(
        buttons,
        "Отмена",
        dialog.destroy
    ).pack(
        side="left",
        padx=8
    )

    button(
        buttons,
        "Сохранить" if save else "Открыть",
        confirm
    ).pack(side="left")

    dialog.bind(
        "<Escape>",
        lambda e: dialog.destroy()
    )

    visit(folder)

    dialog.wait_visibility()
    dialog.grab_set()
    tree.focus_set()

    parent.wait_window(dialog)

    return result
