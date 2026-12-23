from math import tau
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from PIL import Image, ImageDraw, ImageOps, ImageTk

from gui.components import BG, FONT, button, ctk, resolved, tk


STUDIO = '#150c11'
ART = Path(__file__).resolve().parents[1] / 'assets'
BANNER = ART / 'avanza-studio.png'
POSTER = ART / 'avanza-showroom.jpg'
HOME_YAW = .91
HOME_PITCH = .17
HOME_ZOOM = .98


BANNER_VIEW = (.78, .19, 1.22)
BANNER_ANCHOR = (.40, .065)


class AvanzaScene(ctk.CTkFrame):
    def __init__(self, parent, app, view, **kwargs):
        super().__init__(parent, **kwargs)
        self.app = app
        self.default_view = view
        self.yaw, self.pitch, self.zoom = view
        self.position = None
        self.photo = None
        self.render_job = None
        self.load_job = None
        self.loading = app.avanza is None and not app.avanza_failed

    def bind_orbit(self):
        self.canvas.bind('<ButtonPress-1>', self.start_drag)
        self.canvas.bind('<B1-Motion>', self.drag)
        self.canvas.bind('<ButtonRelease-1>', self.end_drag)
        self.canvas.bind('<Left>', lambda _event: self.turn(-.13))
        self.canvas.bind('<Right>', lambda _event: self.turn(.13))
        if self.loading:
            self.load_async()

    def load_async(self):
        if self.app.avanza_loading is None:
            results = Queue()
            self.app.avanza_loading = results

            def read():
                try:
                    from gui.avanza_renderer import MODEL, AvanzaRenderer, load_vertices
                    results.put((AvanzaRenderer, load_vertices(MODEL)))
                except (ImportError, OSError, ValueError, KeyError, IndexError):
                    results.put(None)

            Thread(target=read, daemon=True).start()
        self.load_job = self.after(35, self.finish_loading)

    def finish_loading(self):
        try:
            result = self.app.avanza_loading.get_nowait()
        except Empty:
            self.load_job = self.after(35, self.finish_loading)
            return
        self.load_job = None
        self.loading = False
        self.app.avanza_loading = None
        if result is not None:
            renderer, vertices = result
            try:
                self.app.avanza = renderer(vertices)
            except (RuntimeError, OSError, ValueError):
                self.app.avanza = None
        self.app.avanza_failed = self.app.avanza is None
        self.queue_render()

    def queue_render(self):
        if self.render_job is None:
            self.render_job = self.after(16, self.draw)

    def start_drag(self, event):
        self.canvas.focus_set()
        self.position = (event.x, event.y)

    def drag(self, event):
        if self.position is not None:
            x, y = self.position
            self.yaw = (self.yaw + (event.x - x) * .009) % tau
            self.pitch = min(1.27, max(.045, self.pitch + (event.y - y) * .007))
            self.position = (event.x, event.y)
            self.queue_render()

    def end_drag(self, _event):
        self.position = None

    def turn(self, amount):
        self.yaw += amount
        self.queue_render()
        return 'break'

    def reset(self):
        self.yaw, self.pitch, self.zoom = self.default_view
        self.queue_render()

    def destroy(self):
        for callback in (self.render_job, self.load_job):
            if callback is not None:
                self.after_cancel(callback)
        super().destroy()


class ShowroomBanner(AvanzaScene):
    def __init__(self, parent, app, order_text, order_action, showroom_action):
        super().__init__(parent, app, BANNER_VIEW, fg_color=BG, corner_radius=0)
        self.canvas = tk.Canvas(self, height=252, bg=resolved(BG), highlightthickness=0)
        self.canvas.pack(fill='x')
        with Image.open(BANNER) as source:
            self.art = source.convert('RGB')
        self.mask = None
        self.scene = self.canvas.create_image(0, 0, anchor='nw')
        self.canvas.create_text(31, 35, text='WORKSHOP', anchor='w', fill='#ffb1bb', font=(FONT, -12, 'bold'))
        self.canvas.create_text(28, 79, text='Bengkelin.', anchor='w', fill='#fff4f2',
                                font=('Bahnschrift', -48, 'bold', 'italic'))
        self.canvas.create_text(31, 133, text='Kelola order, persediaan,\ndan perawatan kendaraan.',
                                anchor='w', fill='#f7dedf', font=(FONT, -15), justify='left')
        self.hint = self.canvas.create_text(0, 0, text='', anchor='se', fill='#E5C9D0', font=(FONT, -11))
        self.canvas.bind('<Configure>', lambda _event: self.queue_render())
        order = button(self, order_text, order_action, width=130)
        order.place(x=28, y=186)
        showroom = button(self, 'Lihat mobil 3D', showroom_action, secondary=True, width=126)
        showroom.place(x=167, y=186)
        for widget in (order, showroom):
            if hasattr(widget, '_bg_color'):
                widget.configure(bg_color=STUDIO)
        self.bind_orbit()

    def start_drag(self, event):
        if self.app.avanza is not None and event.x > self.canvas.winfo_width() * .36:
            super().start_drag(event)
            self.canvas.configure(cursor='fleur')

    def drag(self, event):
        if self.position is not None:
            super().drag(event)
            self.pitch = min(self.pitch, .65)

    def end_drag(self, event):
        super().end_drag(event)
        if self.app.avanza is not None:
            self.canvas.configure(cursor='hand2')

    def draw(self):
        self.render_job = None
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if width < 2 or height < 2:
            return
        size = (width, height)
        if self.app.avanza is None:
            background = ImageOps.fit(self.art, size, centering=(.81, .50))
        else:
            zoom = self.zoom * min(1., width / 900)
            background = self.app.avanza.frame_image(size, self.yaw, self.pitch, zoom, anchor=BANNER_ANCHOR)
            if self.position is None:
                self.canvas.configure(cursor='hand2')
        if self.mask is None or self.mask.size != size:
            self.mask = Image.new('L', size)
            ImageDraw.Draw(self.mask).rounded_rectangle((0, 0, width - 1, height - 1), radius=24, fill=255)
        background.putalpha(self.mask)
        self.photo = ImageTk.PhotoImage(background, master=self.canvas)
        self.canvas.itemconfigure(self.scene, image=self.photo)
        self.canvas.coords(self.hint, width - 22, height - 12)
        self.canvas.itemconfigure(self.hint, text='Seret mobil untuk memutar' if self.app.avanza else '')


class Showroom(AvanzaScene):
    def __init__(self, app):
        super().__init__(app, app, (HOME_YAW, HOME_PITCH, HOME_ZOOM), fg_color=STUDIO, corner_radius=0)
        with Image.open(POSTER) as source:
            self.poster = source.convert('RGB')

        self.canvas = tk.Canvas(self, bg=STUDIO, highlightthickness=0, cursor='hand2', takefocus=True)
        self.canvas.pack(fill='both', expand=True)
        self.scene = self.canvas.create_image(0, 0, anchor='nw')
        self.eyebrow = self.canvas.create_text(48, 26, anchor='nw', text='SHOWROOM',
                                               fill='#F890A1', font=(FONT, -11, 'bold'))
        self.car_name = self.canvas.create_text(48, 0, anchor='sw', text='Toyota Avanza',
                                                fill='#FCEDF2', font=('Bahnschrift', -26, 'bold'))
        self.year = self.canvas.create_text(48, 0, anchor='sw', text='2019',
                                            fill='#D9AAB6', font=(FONT, -12, 'bold'))
        self.controls = self.canvas.create_text(0, 0, anchor='se', text='',
                                                fill='#E5C9D0', font=(FONT, -13))

        brand = tk.Button(self, text='Bengkelin.', command=app.enter_workspace, cursor='hand2',
                          font=('Bahnschrift', -62, 'bold', 'italic'), foreground='#FFF5F6',
                          background=STUDIO, activebackground=STUDIO, activeforeground='#FF92A3',
                          borderwidth=0, padx=0, pady=0, highlightthickness=0, anchor='w')
        brand.place(x=46, y=42, width=332, height=78, anchor='nw')
        enter = button(self, 'Buka ruang kerja  →', app.enter_workspace, width=155)
        enter.place(x=48, y=131, anchor='nw')
        reset = button(self, 'Atur ulang', self.reset, secondary=True, width=105)
        reset.place(relx=1, rely=1, x=-48, y=-53, anchor='se')
        if hasattr(enter, '_bg_color'):
            enter.configure(bg_color=STUDIO)
            reset.configure(bg_color='#21141c')

        self.canvas.bind('<Configure>', self.layout)
        self.canvas.bind('<MouseWheel>', lambda event: self.change_zoom(.1 if event.delta > 0 else -.1))
        self.canvas.bind('<Button-4>', lambda _event: self.change_zoom(.1))
        self.canvas.bind('<Button-5>', lambda _event: self.change_zoom(-.1))
        self.canvas.bind('<plus>', lambda _event: self.change_zoom(.1))
        self.canvas.bind('<minus>', lambda _event: self.change_zoom(-.1))
        self.canvas.focus_set()
        self.bind_orbit()

    def layout(self, event):
        self.canvas.coords(self.car_name, 48, event.height - 58)
        self.canvas.coords(self.year, 49, event.height - 36)
        self.canvas.coords(self.controls, event.width - 48, event.height - 33)
        self.queue_render()

    def draw(self):
        self.render_job = None
        width, height = self.canvas.winfo_width(), self.canvas.winfo_height()
        if width < 2 or height < 2:
            return
        if self.app.avanza is not None:
            limit = min(1., 1280 / width, 850 / height)
            size = (max(2, round(width * limit)), max(2, round(height * limit)))
            image = self.app.avanza.frame_image(size, self.yaw, self.pitch, self.zoom, anchor=(.04, -.03))
            if image.size != (width, height):
                image = image.resize((width, height), Image.Resampling.BILINEAR)
            hint = 'Seret untuk memutar   ·   Gulir untuk zoom'
        else:
            image = ImageOps.fit(self.poster, (width, height))
            hint = 'Memuat Avanza…' if self.loading else 'Pratinjau Avanza  ·  OpenGL 3.3 diperlukan untuk memutar'
        self.photo = ImageTk.PhotoImage(image, master=self.canvas)
        self.canvas.itemconfigure(self.scene, image=self.photo)
        self.canvas.itemconfigure(self.controls, text=hint)

    def change_zoom(self, amount):
        self.zoom = min(1.44, max(.64, self.zoom + amount))
        self.queue_render()
        return 'break'
