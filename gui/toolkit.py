import tkinter as tk
from tkinter import ttk

try:
    import customtkinter as ctk
    ENGINE = 'CustomTkinter'
except ImportError:
    from types import SimpleNamespace
    ENGINE = 'Tkinter (mode cadangan)'
    mode = 'Light'
    def color(value, master=None):
        if isinstance(value, (tuple, list)):
            value = value[mode == 'Dark']
        if value in (None, 'transparent'):
            try: return master.cget('bg')
            except (AttributeError, tk.TclError): return '#ffffff'
        return value
    def font(value):
        if isinstance(value, tuple) and len(value) >= 2:
            return (value[0], -abs(value[1]), value[2] if len(value)>2 else 'normal')
        return value
    def options(master, kwargs):
        kw=dict(kwargs)
        for k in ('corner_radius','border_width','border_color','hover_color','dropdown_fg_color','dropdown_text_color','button_color','button_hover_color','placeholder_text','placeholder_text_color'):
            kw.pop(k,None)
        if 'fg_color' in kw: kw['bg']=color(kw.pop('fg_color'),master)
        if 'text_color' in kw: kw['fg']=color(kw.pop('text_color'),master)
        if 'font' in kw: kw['font']=font(kw['font'])
        return kw
    class Root(tk.Tk):
        def __init__(self, **kw): super().__init__(); self.configure(**kw)
        def configure(self, cnf=None, **kw): return super().configure(cnf or {},**options(None,kw))
    class Frame(tk.Frame):
        def __init__(self, master, **kw): super().__init__(master,**options(master,kw))
        def configure(self, cnf=None, **kw): return super().configure(cnf or {},**options(self.master,kw))
    class Label(tk.Label):
        def __init__(self,master,**kw):
            kw=options(master,kw); kw.setdefault('bg',color(None,master)); kw.pop('height',None); kw.pop('width',None)
            super().__init__(master,**kw)
        def configure(self,cnf=None,**kw): return super().configure(cnf or {},**options(self.master,kw))
    class Button(tk.Button):
        def __init__(self,master,**kw):
            kw=options(master,kw); w=kw.pop('width',None); kw.pop('height',None); kw.setdefault('bg',color(None,master)); kw.update(relief='flat',borderwidth=0,highlightthickness=0,padx=12,pady=8,activebackground=kw.get('bg','#ffffff'),activeforeground=kw.get('fg','#111827'),cursor='hand2')
            if w: kw['width']=max(1,int(w/9))
            super().__init__(master,**kw)
        def configure(self,cnf=None,**kw):
            kw=options(self.master,kw); kw.pop('height',None); kw.pop('width',None)
            return super().configure(cnf or {},**kw)
    class Entry(tk.Entry):
        def __init__(self,master,**kw):
            kw=options(master,kw); kw.pop('height',None); kw.pop('width',None); kw.setdefault('bg',color(None,master)); kw.setdefault('insertbackground',kw.get('fg','#111827')); kw.update(relief='solid',borderwidth=1)
            super().__init__(master,**kw)
    class Combo(ttk.Combobox):
        def __init__(self,master,**kw):
            command=kw.pop('command',None); kw=options(master,kw)
            for k in ('bg','fg','height','width'): kw.pop(k,None)
            super().__init__(master,**kw)
            if command: self.bind('<<ComboboxSelected>>',lambda e:command(self.get()))
    class Top(tk.Toplevel):
        def __init__(self,master,**kw): super().__init__(master,**options(master,kw))
    class Check(tk.Checkbutton):
        def __init__(self,master,**kw):
            kw=options(master,kw); kw['bg']=color(None,master); kw.setdefault('selectcolor',kw['bg']); kw.setdefault('activebackground',kw['bg']); kw.pop('width',None); kw.pop('height',None)
            super().__init__(master,**kw)
    def appearance(value):
        global mode
        mode=value
    ctk=SimpleNamespace(CTk=Root, CTkFrame=Frame, CTkLabel=Label, CTkButton=Button, CTkEntry=Entry, CTkComboBox=Combo, CTkToplevel=Top, CTkCheckBox=Check,set_appearance_mode=appearance,get_appearance_mode=lambda:mode)
