import tkinter as tk
from tkinter import ttk, messagebox
from gui.toolkit import ctk

BG=('#F4F1F2','#191419')
PANEL=('#FFFCFD','#241E25')
TEXT=('#241B23','#FFF4F7')
MUTED=('#665762','#C7B8C2')
BORDER=('#E9DFE4','#3D313C')
SOFT=('#F3E9ED','#342833')
ACCENT='#B52E49'
ACCENT_H='#92223B'
NAV='#241B23'
NAV_H='#3B2B36'
WHITE='#FFFFFF'
FONT='Segoe UI'

def resolved(c): return c[ctk.get_appearance_mode()=='Dark'] if isinstance(c,tuple) else c

def rupiah(n): return 'Rp ' + f'{n:,}'.replace(',','.')

def label(parent,text,size=13,bold=False,color=TEXT,**kw):
    return ctk.CTkLabel(parent,text=text,font=(FONT,size,'bold' if bold else 'normal'),text_color=color,anchor=kw.pop('anchor','w'),**kw)

def paragraph(parent, text, size=12, color=MUTED, width=180):
    widget = label(parent, text, size, color=color, wraplength=width, justify='left')

    def resize(_event):
        logical = getattr(widget, '_reverse_widget_scaling', float)
        limit = max(90, min(820, int(logical(widget.winfo_width())) - 5))
        if widget.cget('wraplength') != limit:
            widget.configure(wraplength=limit)

    widget.bind('<Configure>', resize)
    return widget

def button(parent,text,command,secondary=False,**kw):
    return ctk.CTkButton(parent,text=text,command=command,font=(FONT,13,'bold'),height=36,corner_radius=12,fg_color=SOFT if secondary else ACCENT,hover_color=BORDER if secondary else ACCENT_H,text_color=TEXT if secondary else WHITE,**kw)

def panel(parent): return ctk.CTkFrame(parent,fg_color=PANEL,corner_radius=20,border_width=1,border_color=BORDER)

def title(parent,text,sub=None):
    label(parent,text,17,True).pack(anchor='w',padx=16,pady=(15,2))
    if sub: label(parent,sub,12,color=MUTED,wraplength=650,justify='left').pack(anchor='w',padx=16,pady=(0,10))

def entry(parent,value='',placeholder=''):
    e=ctk.CTkEntry(parent,height=38,corner_radius=11,fg_color=SOFT,border_color=BORDER,text_color=TEXT,font=(FONT,13),placeholder_text=placeholder)
    if value!='': e.insert(0,str(value))
    return e

def combo(parent,values,value=None,command=None):
    values=list(values) or ['']
    e=ctk.CTkComboBox(parent,values=values,state='readonly',height=38,corner_radius=11,fg_color=SOFT,border_color=BORDER,text_color=TEXT,font=(FONT,13),button_color=BORDER,button_hover_color=MUTED,dropdown_fg_color=PANEL,dropdown_text_color=TEXT,command=command)
    e.set(value if value in values else values[0])
    return e

def scrollbar(parent, command, orientation='vertical'):
    thumb = ('#C8B8C1', '#65515F')
    if hasattr(ctk, 'CTkScrollbar'):
        thickness = {'width': 13} if orientation == 'vertical' else {'height': 13}
        return ctk.CTkScrollbar(
            parent, orientation=orientation, command=command, border_spacing=2,
            corner_radius=6, button_color=thumb, button_hover_color=MUTED, **thickness,
        )
    style = ttk.Style(parent)
    style.theme_use('clam')
    name = f'B.{orientation.title()}.TScrollbar'
    style.configure(name, background=resolved(thumb), troughcolor=resolved(PANEL),
                    bordercolor=resolved(PANEL), arrowcolor=resolved(TEXT))
    style.map(name, background=[('active', resolved(MUTED))])
    return ttk.Scrollbar(parent, orient=orientation, command=command, style=name)


class DataTable(ctk.CTkFrame):
    def __init__(self,parent,columns,rows,height=8,command=None,on_column_sort=None):
        super().__init__(parent,fg_color=PANEL,corner_radius=0)
        self.rows=list(rows)
        self.command=command
        self.columns=columns
        self.on_column_sort = on_column_sort
        toolbar=ctk.CTkFrame(self,fg_color='transparent'); toolbar.pack(fill='x',padx=10,pady=(8,8))
        label(toolbar,'Cari',12,color=MUTED).pack(side='left',padx=(0,8)); self.search=entry(toolbar,placeholder='Cari data...'); self.search.pack(side='left',fill='x',expand=True,ipady=4)
        self.search.bind('<KeyRelease>',lambda e:self.refresh())
        self.count=label(toolbar,'',12,color=MUTED); self.count.pack(side='right',padx=12)
        area=ctk.CTkFrame(self,fg_color=PANEL); area.pack(fill='both',expand=True,padx=10,pady=(0,10))
        area.grid_columnconfigure(0,weight=1); area.grid_rowconfigure(0,weight=1)
        style=ttk.Style(); style.theme_use('clam')
        style.configure('B.Treeview',background=resolved(PANEL),fieldbackground=resolved(PANEL),foreground=resolved(TEXT),rowheight=34,font=(FONT,10),borderwidth=0)
        style.configure('B.Treeview.Heading',background=resolved(SOFT),foreground=resolved(TEXT),font=(FONT,10,'bold'),padding=(6,9),relief='flat')
        style.map('B.Treeview',background=[('selected',ACCENT)],foreground=[('selected',WHITE)])
        self.tree=ttk.Treeview(area,columns=[str(i) for i in range(len(columns))],show='headings',height=height,style='B.Treeview',selectmode='browse')
        for i,(name,width) in enumerate(columns):
            self.tree.heading(str(i), text=name, anchor='w', command=lambda j=i: self.sort(j))
            self.tree.column(str(i),width=width,minwidth=55,stretch=True,anchor='w')
        self.tree.grid(row=0,column=0,sticky='nsew')
        vertical = scrollbar(area, self.tree.yview)
        horizontal = scrollbar(area, self.tree.xview, 'horizontal')
        vertical.grid(row=0, column=1, sticky='ns', padx=(3, 0))
        horizontal.grid(row=1, column=0, sticky='ew', pady=(3, 0))
        self.tree.configure(yscrollcommand=vertical.set, xscrollcommand=horizontal.set)
        self.tree.tag_configure('even',background=resolved(BG))
        self.tree.tag_configure('alert',foreground=resolved(('#A43C39','#FF9994')))
        self.tree.tag_configure('warning',foreground=resolved(('#8D5B18','#EAB977')))
        self.tree.bind('<Double-1>',lambda e:self.command(self.selected()) if self.command and self.selected() else None)
        self.desc=False; self.refresh()
    def matches(self, term, values):
        return term in ' '.join(map(str, values)).casefold()

    def refresh(self):
        term=self.search.get().casefold().strip(); self.tree.delete(*self.tree.get_children())
        rows=[(key,values) for key,values in self.rows if self.matches(term, values)]
        for i,(key,values) in enumerate(rows):
            tags=['even'] if i%2 else []
            if any(v in ('Habis','Jatuh tempo','Darurat') for v in values): tags.append('alert')
            elif any(v in ('Menipis','Mendekati','Tinggi') for v in values): tags.append('warning')
            self.tree.insert('', 'end',iid=str(key),values=values,tags=tuple(tags))
        self.count.configure(text=f'{len(rows)} data')
    def sort(self,i):
        def key(row):
            v=row[1][i]
            if isinstance(v,(int,float)): return (0,v)
            t=str(v); n=t.removeprefix('Rp ').replace('.','').replace(',','').strip()
            return (0,int(n)) if n.removeprefix('-').isdigit() else (1,t.casefold())
        self.rows.sort(key=key,reverse=self.desc); self.desc=not self.desc; self.refresh()
        if self.on_column_sort is not None:
            self.on_column_sort()
    def selected(self):
        selection=self.tree.selection()
        return selection[0] if selection else None
    def require(self):
        key=self.selected()
        if not key: raise ValueError('Pilih satu baris pada tabel terlebih dahulu.')
        return key

class FormDialog(ctk.CTkToplevel):
    def __init__(self,app,title_text,fields,callback):
        super().__init__(app,fg_color=PANEL); self.title(title_text); self.transient(app); self.geometry(f'510x{min(680,160+len(fields)*76)}'); self.resizable(True,True)
        self.grab_set(); self.fields={}; self.callback=callback
        label(self,title_text,22,True).pack(anchor='w',padx=24,pady=(20,10))
        body=ctk.CTkFrame(self,fg_color=PANEL); body.pack(fill='both',expand=True,padx=24)
        for key,caption,default,choices in fields:
            label(body,caption,12,True).pack(anchor='w',pady=(5,2))
            widget=combo(body,choices,default) if choices is not None else entry(body,default)
            widget.pack(fill='x',ipady=5); self.fields[key]=widget
        self.error=label(self,'',12,color=('#A43C39','#FF9994'),wraplength=440,justify='left'); self.error.pack(fill='x',padx=24,pady=6)
        actions=ctk.CTkFrame(self,fg_color=PANEL); actions.pack(fill='x',padx=24,pady=(0,18))
        button(actions,'Batal',self.destroy,True).pack(side='left'); button(actions,'Simpan',self.save).pack(side='right')
        self.bind('<Escape>',lambda e:self.destroy())
    def save(self):
        try:
            self.callback({k:v.get().strip() for k,v in self.fields.items()})
        except (ValueError,KeyError,OSError,RuntimeError,tk.TclError) as e: self.error.configure(text=str(e)); return
        except Exception as e:
            import sqlite3
            if isinstance(e,sqlite3.Error): self.error.configure(text='Database: '+str(e)); return
            raise
        self.destroy()

class ChartPanel(ctk.CTkFrame):
    def __init__(self,parent,heading,values,formatter=str):
        super().__init__(parent,fg_color=PANEL,corner_radius=20,border_width=1,border_color=BORDER)
        title(self,heading)
        self.values=values; self.formatter=formatter
        self.canvas=tk.Canvas(self,height=180,bg=resolved(PANEL),highlightthickness=0)
        self.canvas.pack(fill='x',padx=16,pady=(0,12)); self.canvas.bind('<Configure>',self.draw)
    def draw(self,event=None):
        c=self.canvas; c.delete('all'); w=max(c.winfo_width(),100); h=180
        data=self.values
        if not data: c.create_text(w/2,h/2,text='Belum ada data',fill=resolved(MUTED),font=(FONT,11)); return
        mx=max(1,max(v for _,v in data)); step=(w-48)/len(data)
        for i in range(4):
            y=18+i*39; c.create_line(12,y,w-12,y,fill=resolved(BORDER),dash=(2,4))
        for i,(name,val) in enumerate(data):
            x=24+(i+.5)*step; y=142-115*val/mx; bw=min(step*.62,50)
            c.create_rectangle(x-bw/2,y,x+bw/2,142,fill=ACCENT if val else resolved(SOFT),outline='')
            if val: c.create_text(x,y-9,text=self.formatter(val),font=(FONT,8),fill=resolved(TEXT))
            c.create_text(x,160,text=name,font=(FONT,9),fill=resolved(MUTED))
