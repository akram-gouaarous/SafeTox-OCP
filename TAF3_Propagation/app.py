"""SafeTox-OCP : application de bureau pédagogique, sans dépendance externe."""
import subprocess
import sys
from pathlib import Path
import csv
import json
import math
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

LEVELS = [(10, 'Très faible', '#b9dcca'), (25, 'Faible', '#79bea5'),
          (50, 'Modéré', '#f1d379'), (75, 'Élevé', '#e99a69'),
          (float('inf'), 'Très élevé', '#c95d58')]
WARNING = 'Indice pédagogique non validé pour une évacuation réelle. Aucune zone sûre définie.'


def risk(x, y, sx, sy, intensity, alpha):
    distance = math.hypot(x - sx, y - sy)
    return distance, intensity * math.exp(-alpha * distance)


def level(value):
    return next((name, color) for threshold, name, color in LEVELS if value < threshold)


def scenario(sx, sy, intensity, alpha):
    cells = []
    for y in range(1, 26):
        for x in range(1, 26):
            distance, value = risk(x, y, sx, sy, intensity, alpha)
            cells.append(dict(x=x, y=y, d_cellules=distance, R=value, niveau=level(value)[0]))
    return dict(application='SafeTox-OCP', avertissement=WARNING,
                modele='R(x,y) = I * exp(-alpha * d)',
                distance='Euclidienne en cellules ; y croît vers le bas',
                dimensions=dict(colonnes=25, lignes=25),
                parametres=dict(I=intensity, alpha=alpha, source_x=sx, source_y=sy),
                seuils=[dict(minimum=a, maximum=b, niveau=n) for a, b, n in
                        [(0, 10, 'Très faible'), (10, 25, 'Faible'), (25, 50, 'Modéré'),
                         (50, 75, 'Élevé'), (75, 100, 'Très élevé')]], cellules=cells)


class SafeTox(tk.Tk):
    model_formula = 'R(x,y) = I · exp(−α · d)'
    intensity_label = 'Intensité à la source · I'

    def __init__(self):
        super().__init__()
        self.title('SafeTox-OCP — Matrice de risque pédagogique')
        self.geometry('1180x850')
        self.minsize(950, 720)
        self.configure(bg='#f3f6f5')
        self.sx = self.sy = 13
        self.active = (13, 13)
        self.intensity = tk.DoubleVar(value=100)
        self.alpha = tk.DoubleVar(value=.2)
        self.source_text = tk.StringVar()
        self.inspect_text = tk.StringVar()
        self.status = tk.StringVar(value='Prêt · Calcul local · Aucune connexion nécessaire')
        style = ttk.Style(self)
        style.theme_use('clam')
        style.configure('TFrame', background='#f3f6f5')
        style.configure('TLabel', background='#f3f6f5', foreground='#183a3c', font=('Segoe UI', 10))
        style.configure('TButton', font=('Segoe UI', 10), padding=7)
        main = ttk.Frame(self, padding=22)
        main.pack(fill='both', expand=True)
        ttk.Label(main, text='SafeTox-OCP  /  Atelier de risque', font=('Segoe UI', 23, 'bold')).pack(anchor='w')
        ttk.Label(main, text='Explorez l’intensité et la décroissance d’un indice sur 625 cellules.').pack(anchor='w', pady=(4, 14))
        tk.Label(main, text=WARNING + '\nLes couleurs ne définissent aucun périmètre opérationnel.',
                 bg='#fff1d8', fg='#795c29', font=('Segoe UI', 10), padx=14, pady=10,
                 anchor='w', justify='left').pack(fill='x', pady=(0, 15))
        body = ttk.Frame(main)
        body.pack(fill='both', expand=True)
        controls = ttk.Frame(body, width=285, padding=(0, 0, 20, 0))
        controls.pack(side='left', fill='y')
        ttk.Label(controls, text='Paramètres du modèle', font=('Segoe UI', 13, 'bold')).pack(anchor='w')
        ttk.Label(controls, text=self.model_formula, font=('Cambria', 20)).pack(pady=18)
        self.slider(controls, self.intensity_label, self.intensity, 100, 1)
        self.slider(controls, 'Atténuation · α (cellule⁻¹)', self.alpha, 1, .01)
        ttk.Label(controls, textvariable=self.source_text, font=('Segoe UI', 11, 'bold')).pack(pady=15)
        ttk.Button(controls, text='Réinitialiser le scénario', command=self.reset).pack(fill='x')
        ttk.Button(controls, text='Ouvrir le plan OCP nettoyé', command=lambda: subprocess.Popen([sys.executable, str(Path(__file__).resolve().parent.parent / 'TAF2_Plan' / 'plan_ocp' / 'classifier_plan.py'), '--edit'])).pack(fill='x', pady=6)
        ttk.Separator(controls).pack(fill='x', pady=20)
        ttk.Label(controls, text='Comment explorer ?', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(controls, text='Cliquez sur un bloc pour déplacer\nla source marquée « + ».\n\nSurvolez un bloc pour lire son indice.\n\nClavier : cliquez dans la grille, puis\nflèches pour explorer ; Entrée ou\nEspace pour placer la source.', justify='left').pack(anchor='w', pady=10)
        ttk.Button(controls, text='Exporter CSV…', command=lambda: self.export('csv')).pack(fill='x', pady=(15, 5))
        ttk.Button(controls, text='Exporter JSON…', command=lambda: self.export('json')).pack(fill='x')
        ttk.Button(controls, text='Comprendre le modèle', command=self.explain).pack(fill='x', pady=14)
        map_panel = ttk.Frame(body)
        map_panel.pack(side='left', fill='both', expand=True)
        ttk.Label(map_panel, text='Matrice 25 × 25 · Distance en cellules', font=('Segoe UI', 13, 'bold')).pack(anchor='w')
        self.build_time_controls(map_panel)
        plots = ttk.Frame(map_panel)
        plots.pack(fill='both', expand=True, pady=8)
        plots.columnconfigure(0, weight=3, uniform='plots')
        plots.columnconfigure(1, weight=2, uniform='plots')
        plots.rowconfigure(0, weight=1)
        self.canvas = tk.Canvas(plots, width=1, bg='#f3f6f5', highlightthickness=0, takefocus=True)
        self.canvas.grid(row=0, column=0, sticky='nsew')
        self.chart = tk.Canvas(plots, width=1, height=260, bg='white', highlightthickness=0)
        self.chart.grid(row=0, column=1, sticky='ew', padx=(8, 0))
        self.chart.bind('<Configure>', lambda event: self.draw_curve())
        self.canvas.bind('<Configure>', lambda event: self.draw())
        self.canvas.bind('<Motion>', self.hover)
        self.canvas.bind('<Button-1>', self.select)
        for key, delta in [('Left', (-1, 0)), ('Right', (1, 0)), ('Up', (0, -1)), ('Down', (0, 1))]:
            self.canvas.bind('<'+key+'>', lambda event, d=delta: self.navigate(d))
        self.canvas.bind('<Return>', self.choose_active)
        self.canvas.bind('<space>', self.choose_active)
        ttk.Label(map_panel, textvariable=self.inspect_text, font=('Segoe UI', 11)).pack(anchor='w', pady=8)
        legend = ttk.Frame(map_panel)
        legend.pack(fill='x')
        ranges = ['0 ≤ R < 10', '10 ≤ R < 25', '25 ≤ R < 50', '50 ≤ R < 75', '75 ≤ R ≤ 100']
        for (_, name, color), bounds in zip(LEVELS, ranges):
            tk.Label(legend, text=name+'\n'+bounds, bg=color, fg='#183a3c', padx=8, pady=7,
                     font=('Segoe UI', 9)).pack(side='left', fill='x', expand=True, padx=2)
        ttk.Label(map_panel, text='Seuils fixes illustratifs, sans validation toxicologique.', font=('Segoe UI', 9)).pack(anchor='w', pady=8)
        ttk.Label(main, textvariable=self.status, font=('Segoe UI', 9)).pack(anchor='w', pady=(12, 0))
        self.draw()

    def build_time_controls(self, parent):
        """Point d’extension pour l’atelier temporel."""

    def current_intensity(self):
        return self.intensity.get()

    def scenario_data(self):
        return scenario(self.sx, self.sy, self.current_intensity(), self.alpha.get())

    def slider(self, parent, title, variable, maximum, resolution):
        ttk.Label(parent, text=title).pack(anchor='w', pady=(10, 0))
        tk.Scale(parent, variable=variable, from_=0, to=maximum, resolution=resolution,
                 orient='horizontal', length=260, bg='#f3f6f5', fg='#176c5c',
                 highlightthickness=0, activebackground='#16816e',
                 command=lambda value: self.draw()).pack(fill='x')

    def geometry_grid(self):
        size = max(25, min(self.canvas.winfo_width()-48, self.canvas.winfo_height()-34))
        return 32, 24, size/25

    def curve_profile(self):
        distance = math.dist(self.active, (self.sx, self.sy))
        end = math.ceil(math.hypot(max(25-self.sx, self.sx-1), max(25-self.sy, self.sy-1)))
        intensity, alpha = self.current_intensity(), self.alpha.get()
        return 'Distance à la source (cellules)', end, distance, lambda d: risk(d, 0, 0, 0, intensity, alpha)[1]

    def draw_curve(self):
        c = self.chart
        c.delete('all')
        left, right, top, bottom = 38, c.winfo_width()-19, 66, c.winfo_height()-48
        if right <= left or bottom <= top:
            return
        axis, end, current, value_at = self.curve_profile()
        def position(x):
            return left + x/end*(right-left), bottom - value_at(x)/100*(bottom-top)
        color = '#176c5c'
        ax, ay = self.active
        c.create_text(12, 17, anchor='w', text=f'Risque · cellule ({ax}, {ay})',
                      font=('Segoe UI', 11, 'bold'), fill='#183a3c')
        c.create_text(12, 41, anchor='w', text='Indice de risque', fill='#506866')
        for value in (0, 25, 50, 75, 100):
            y = bottom - value/100*(bottom-top)
            c.create_line(left, y, right, y, fill='#dde8e5')
            c.create_text(left-5, y, anchor='e', text=str(value))
        for x in (0, end/2, end):
            px, _ = position(x)
            c.create_text(px, bottom+13, text=f'{x:g}')
        c.create_text((left+right)/2, bottom+34, text=axis)
        coordinates = [coordinate for i in range(201) for coordinate in position(i*end/200)]
        c.create_line(*coordinates, fill=color, width=2)
        x, y = position(current)
        c.create_line(x, bottom, x, y, fill='#285e8e', dash=(3, 3))
        c.create_oval(x-4, y-4, x+4, y+4, fill='#285e8e', outline='white')

    def draw(self):
        if not hasattr(self, 'canvas'):
            return
        c = self.canvas
        c.delete('all')
        ox, oy, step = self.geometry_grid()
        intensity, alpha = self.current_intensity(), self.alpha.get()
        for y in range(1, 26):
            for x in range(1, 26):
                _, value = risk(x, y, self.sx, self.sy, intensity, alpha)
                left, top = ox+(x-1)*step, oy+(y-1)*step
                c.create_rectangle(left+1, top+1, left+step-1, top+step-1,
                                   fill=level(value)[1], outline='')
        for n in [1, 5, 10, 15, 20, 25]:
            c.create_text(ox+(n-.5)*step, oy-12, text=str(n), fill='#5b706f', font=('Segoe UI', 8))
            c.create_text(ox-15, oy+(n-.5)*step, text=str(n), fill='#5b706f', font=('Segoe UI', 8))
        c.create_text(ox+25*step, 8, text='x →', anchor='e', fill='#5b706f')
        left, top = ox+(self.sx-1)*step, oy+(self.sy-1)*step
        c.create_rectangle(left, top, left+step, top+step, outline='#183a3c', width=2)
        c.create_text(left+step/2, top+step/2, text='+', fill='#142e36', font=('Segoe UI', max(9, int(step*.8)), 'bold'))
        ax, ay = self.active
        c.create_rectangle(ox+(ax-1)*step, oy+(ay-1)*step, ox+ax*step, oy+ay*step, outline='#285e8e', width=2)
        self.source_text.set(f'Source (x ; y) : {self.sx} ; {self.sy}')
        d, r = risk(ax, ay, self.sx, self.sy, intensity, alpha)
        self.inspect_text.set(f'Cellule ({ax} ; {ay})  ·  d = {d:.2f}  ·  R = {r:.2f}  ·  {level(r)[0]}')

        self.draw_curve()

    def cell_at(self, event):
        ox, oy, step = self.geometry_grid()
        x, y = int((event.x-ox)//step)+1, int((event.y-oy)//step)+1
        return (x, y) if 1 <= x <= 25 and 1 <= y <= 25 else None

    def hover(self, event):
        cell = self.cell_at(event)
        if cell and cell != self.active:
            self.active = cell
            self.draw()

    def select(self, event):
        cell = self.cell_at(event)
        if cell:
            self.canvas.focus_set()
            self.active = cell
            self.choose_active()

    def choose_active(self, event=None):
        self.sx, self.sy = self.active
        self.draw()
        return 'break'

    def navigate(self, delta):
        self.active = tuple(max(1, min(25, a+d)) for a, d in zip(self.active, delta))
        self.draw()
        return 'break'

    def reset(self):
        self.sx = self.sy = 13
        self.active = (13, 13)
        self.intensity.set(100)
        self.alpha.set(.2)
        self.draw()
        self.status.set('Scénario initial rétabli.')

    def export(self, kind):
        path = filedialog.asksaveasfilename(parent=self, title='Exporter le scénario',
            initialfile='safetox-matrice-25x25.'+kind, defaultextension='.'+kind,
            filetypes=[(kind.upper(), '*.'+kind)])
        if not path:
            return
        data = self.scenario_data()
        try:
            if kind == 'json':
                with open(path, 'w', encoding='utf-8') as f:
                    json.dump(data, f, ensure_ascii=False, indent=2, allow_nan=False)
            else:
                with open(path, 'w', encoding='utf-8-sig', newline='') as f:
                    fields = list(data['cellules'][0]) + list(data['parametres']) + ['avertissement']
                    writer = csv.DictWriter(f, fieldnames=fields, delimiter=';')
                    writer.writeheader()
                    for cell in data['cellules']:
                        writer.writerow({**cell, **data['parametres'], 'avertissement': WARNING})
            self.status.set(f'Export {kind.upper()} enregistré : {path}')
        except OSError as error:
            messagebox.showerror('Export impossible', str(error), parent=self)

    def explain(self):
        messagebox.showinfo('Comprendre le modèle',
            'R(x,y) = I · exp(−α · d)\n\nd = √[(x − xₛ)² + (y − yₛ)²]\n'
            'La distance est mesurée entre les centres des cellules, sans conversion en mètres. '
            'x augmente vers la droite et y vers le bas.\n\n'
            'I : indice sans unité physique à la source (0 à 100).\n'
            'α : atténuation en cellule⁻¹ (0 à 1). Plus α augmente, plus R décroît rapidement.\n'
            'À la source : d = 0 et R = I. Si α = 0, R = I partout. Si I = 0, R = 0 partout.\n\n'
            'Les seuils de couleur sont fixes et purement illustratifs.\n\n'
            'Ce modèle radial, isotrope et statique ignore le vent, les obstacles, les propriétés '
            'du produit et la durée d’exposition. Il ne prédit pas une concentration réelle.\n\n'
            + WARNING, parent=self)


if __name__ == '__main__':
    SafeTox().mainloop()

