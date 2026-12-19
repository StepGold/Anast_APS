from pathlib import Path
import tkinter as tk
from queue import Empty, Queue
from threading import Thread
from processing import replace_background
from image_io import validate_image
from picker import choose_image, save_image
from tkinter import messagebox

from PIL import Image, ImageOps, ImageTk


ASSETS = Path(__file__).resolve().parent / "assets"
BG = "#35393d"
SURFACE = "#41464a"
BORDER = "#626a6b"
GLOW = "#95c39f"
TEXT = "#f4f4f5"
MUTED = "#d1d7d4"
LIGHT = "#cff0d4"
HOVER = "#e7f9e9"
INK = "#20372a"


def load_background():
    path = ASSETS / "background.png"

    if path.is_file():
        with Image.open(path) as image:
            return image.convert("RGB")

    return Image.new("RGB", (1920, 1080), BG)


class RoundArrow(tk.Canvas):
    def __init__(self, parent, command):
        super().__init__(
            parent,
            width=76,
            height=76,
            bg=SURFACE,
            highlightthickness=0,
            takefocus=True,
            cursor="hand2"
        )

        self.command = command

        self.bind("<Button-1>", self.activate)
        self.bind("<Return>", self.activate)
        self.bind("<space>", self.activate)

        self.bind("<FocusIn>", lambda event: self.draw(True))
        self.bind("<FocusOut>", lambda event: self.draw(False))
        self.bind("<Enter>", lambda event: self.draw(True))

        self.bind(
            "<Leave>",
            lambda event: self.draw(self.focus_get() == self)
        )

        self.draw()

    def draw(self, highlighted=False):
        self.delete("all")

        self.create_oval(
            2, 2, 74, 74,
            outline=GLOW,
            width=1
        )

        self.create_oval(
            5, 5, 71, 71,
            fill=HOVER if highlighted else LIGHT,
            outline=HOVER if highlighted else BORDER,
            width=2
        )

        self.create_line(
            24, 38, 51, 38,
            fill=INK,
            width=3
        )

        self.create_line(
            40, 27, 51, 38, 40, 49,
            fill=INK,
            width=3,
            joinstyle=tk.ROUND
        )

    def activate(self, event=None):
        self.command()
        return "break"


class PhotoApp(tk.Tk):
    def __init__(self):
        super().__init__()

        self.title("ANAST_APS")
        self.last_folder = Path.home()

        self.geometry("1200x760")
        self.minsize(800, 600)
        self.configure(bg=BG)

        self.option_add("*Font", ("DejaVu Sans", 12))

        self.paths = {
            "source": None,
            "background": None
        }

        self.screen = "menu"
        self.busy = False

        self.background = load_background()
        self.background_size = None

        self.canvas = tk.Canvas(
            self,
            highlightthickness=0,
            bg=BG
        )

        self.canvas.pack(fill="both", expand=True)

        self.background_item = self.canvas.create_image(
            0, 0,
            anchor="nw"
        )

        self.resize_job = None

        self.canvas.bind(
            "<Configure>",
            self.schedule_layout
        )

        self.bind(
            "<Escape>",
            lambda event: self.attributes("-fullscreen", False)
        )

        self.bind("<F11>", self.toggle_fullscreen)
        self.attributes("-fullscreen", True)

        self.widgets = []
        self.show_menu()

    def toggle_fullscreen(self, event=None):
        self.attributes(
            "-fullscreen",
            not self.attributes("-fullscreen")
        )

        return "break"

    def schedule_layout(self, event=None):
        if self.resize_job is not None:
            self.after_cancel(self.resize_job)

        self.resize_job = self.after(60, self.layout)

    def clear_screen(self):
        for widget in self.widgets:
            widget.destroy()

        self.widgets.clear()
        self.canvas.delete("content")

    def button(self, parent, text, command, **options):
        return tk.Button(
            parent,
            text=text,
            command=command,
            font=("DejaVu Sans", 13),
            bg=LIGHT,
            fg=INK,
            activebackground=HOVER,
            activeforeground=INK,
            relief="flat",
            bd=0,
            highlightthickness=2,
            highlightbackground=GLOW,
            highlightcolor=HOVER,
            cursor="hand2",
            padx=22,
            pady=14,
            **options
        )

    def show_menu(self):
        self.clear_screen()
        self.screen = "menu"

        self.start_button = self.button(
            self.canvas,
            "Начать работу",
            self.show_upload
        )

        self.widgets.append(self.start_button)
        self.layout()
        self.start_button.focus_set()

    def show_upload(self):
        self.clear_screen()
        self.screen = "upload"

        self.panel = tk.Frame(
            self.canvas,
            bg=SURFACE,
            padx=22,
            pady=24,
            highlightthickness=1,
            highlightbackground=BORDER
        )

        self.widgets.append(self.panel)
        self.cards = {}

        for index, (key, title) in enumerate([
            ("source", "Загрузить исходное фото"),
            ("background", "Загрузить новый фон"),
        ]):
            frame = tk.Frame(
                self.panel,
                bg=SURFACE
            )

            frame.grid(
                row=0,
                column=index,
                padx=(0, 18) if index == 0 else (0, 0),
                sticky="nsew"
            )

            self.panel.columnconfigure(
                index,
                weight=1,
                uniform="cards"
            )

            button = self.button(
                frame,
                title,
                lambda k=key: self.select_file(k),
                height=3
            )

            button.configure(wraplength=180)
            button.pack(fill="x")

            filename = tk.Label(
                frame,
                bg=SURFACE,
                fg=MUTED,
                font=("DejaVu Sans", 10),
                height=2,
                wraplength=250
            )

            filename.pack(
                fill="x",
                pady=(10, 0)
            )

            remove = tk.Button(
                frame,
                text="Удалить",
                command=lambda k=key: self.remove_file(k),
                bg=SURFACE,
                fg=MUTED,
                activebackground=SURFACE,
                activeforeground=TEXT,
                relief="flat",
                cursor="hand2",
                font=("DejaVu Sans", 10),
                takefocus=True
            )

            remove.pack(pady=(4, 0))

            self.cards[key] = (
                button,
                filename,
                remove,
                title
            )

        self.arrow = RoundArrow(
            self.panel,
            self.on_continue
        )

        self.arrow.grid(
            row=0,
            column=2,
            padx=(24, 0),
            sticky="n",
            pady=12
        )

        self.update_selection()
        self.layout()
        self.cards["source"][0].focus_set()

    def select_file(self, key):
        if self.busy:
            return

        title = (
            "Выберите исходное фото"
            if key == "source"
            else "Выберите новый фон"
        )

        path = choose_image(
            self,
            title,
            self.last_folder
        )

        if not path:
            return

        try:
            selected = validate_image(path)

        except ValueError as error:
            messagebox.showerror(
                "Не удалось загрузить файл",
                str(error),
                parent=self
            )
            return

        self.last_folder = selected.parent
        self.paths[key] = selected

        self.update_selection()

    def remove_file(self, key):
        if self.busy:
            return

        self.paths[key] = None

        self.update_selection()
        self.cards[key][0].focus_set()

    def update_selection(self):
        for key, (button, filename, remove, title) in self.cards.items():
            path = self.paths[key]

            button.configure(
                text="✓" if path else title,
                font=("DejaVu Sans", 30 if path else 13),
                bg="#e7f9e9" if path else LIGHT,
                fg=INK,
                activebackground=HOVER
            )

            button.configure(
                height=1 if path else 3
            )

            filename.configure(
                text=path.name if path else "PNG / JPG / JPEG"
            )

            if path:
                remove.pack(pady=(4, 0))
            else:
                remove.pack_forget()

        if all(self.paths.values()):
            self.arrow.grid()
        else:
            self.arrow.grid_remove()

    def on_continue(self):
        if self.busy or not all(self.paths.values()):
            return

        self.busy = True
        self.configure(cursor="watch")
        self.layout()

        source = self.paths["source"]
        background = self.paths["background"]

        self.processing_queue = Queue()

        def run():
            try:
                result = replace_background(
                    source,
                    background
                )

                self.processing_queue.put(
                    (result, None)
                )

            except Exception as error:
                self.processing_queue.put(
                    (None, str(error))
                )

        Thread(
            target=run,
            daemon=True
        ).start()

        self.after(100, self.check_processing)

    def check_processing(self):
        try:
            result, error = self.processing_queue.get_nowait()

        except Empty:
            self.after(100, self.check_processing)
            return

        self.busy = False
        self.configure(cursor="")

        if error is not None:
            self.layout()

            messagebox.showerror(
                "Ошибка обработки",
                error,
                parent=self
            )
            return

        self.result = result

        self.clear_screen()
        self.screen = "result"

        self.save_button = self.button(
            self.canvas,
            "Скачать",
            self.save_result
        )

        self.back_button = self.button(
            self.canvas,
            "Назад",
            self.show_upload
        )

        self.widgets.extend([
            self.save_button,
            self.back_button
        ])

        self.layout()

    def save_result(self):
        path = save_image(
            self,
            self.last_folder
        )

        if path:
            try:
                self.result.save(
                    path,
                    format="PNG"
                )

                self.last_folder = path.parent

            except OSError as error:
                messagebox.showerror(
                    "Ошибка сохранения",
                    str(error),
                    parent=self
                )

    def layout(self):
        self.resize_job = None

        width = max(self.canvas.winfo_width(), 800)
        height = max(self.canvas.winfo_height(), 600)

        if self.background_size != (width, height):
            image = ImageOps.pad(
                self.background,
                (width, height),
                method=Image.Resampling.LANCZOS,
                color=BG
            )

            self.background_photo = ImageTk.PhotoImage(image)

            self.canvas.itemconfigure(
                self.background_item,
                image=self.background_photo
            )

            self.background_size = (width, height)

        self.canvas.delete("content")

        center = width / 2

        if self.screen == "menu":
            self.canvas.create_text(
                center,
                height * .28,
                text="Замена фона",
                fill=TEXT,
                font=("DejaVu Sans", 38, "bold"),
                tags="content"
            )

            self.canvas.create_text(
                center,
                height * .37,
                text="Выберите фотографию и новый фон",
                fill=MUTED,
                font=("DejaVu Sans", 13),
                tags="content"
            )

            self.start_button.place(
                relx=.5,
                rely=.49,
                anchor="center",
                width=250,
                height=60
            )

        elif self.screen == "result":
            preview = self.result.copy()

            preview.thumbnail(
                (int(width * .70), int(height * .50)),
                Image.Resampling.LANCZOS
            )

            self.result_photo = ImageTk.PhotoImage(preview)

            self.canvas.create_image(
                center,
                height * .29,
                image=self.result_photo,
                tags="content"
            )

            self.save_button.place(
                relx=.58,
                rely=.60,
                anchor="center"
            )

            self.back_button.place(
                relx=.42,
                rely=.60,
                anchor="center"
            )

        else:
            self.canvas.create_text(
                center,
                height * .13,
                text="Выберите изображения",
                fill=TEXT,
                font=("DejaVu Sans", 29, "bold"),
                tags="content"
            )

            self.canvas.create_text(
                center,
                height * .20,
                text=(
                    "Нейросеть обрабатывает фотографию…"
                    if self.busy
                    else "PNG, JPG или JPEG"
                ),
                fill=MUTED,
                font=("DejaVu Sans", 12),
                tags="content"
            )

            self.panel.place(
                relx=.5,
                rely=.44,
                anchor="center",
                width=min(
                    width - 40,
                    max(610, int(width * .64)),
                    920
                ),
                height=min(240, int(height * .40))
            )

        self.canvas.create_text(
            center,
            height - 27,
            text="F11 — полный экран    ·    Esc — оконный режим",
            fill=MUTED,
            font=("DejaVu Sans", 9),
            tags="content"
        )


if __name__ == "__main__":
    PhotoApp().mainloop()
