"""SafeTox-OCP — TAF4 : chemin d'évacuation (Dijkstra) sur le plan OCP.

Clic gauche : position de la personne à évacuer.
Clic droit  : position de la source toxique.
Maj + clic  : ajouter / retirer une sortie.
"""
import json
import math
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from PIL import Image, ImageDraw, ImageTk

import evacuation as ev

PLAN_IMAGE = ev.ROOT / 'plan_ocp' / 'sorties' / 'plan_recadre.png'
LEVELS = [(10, 'Très faible', (185, 220, 202)), (25, 'Faible', (121, 190, 165)),
          (50, 'Modéré', (241, 211, 121)), (75, 'Élevé', (233, 154, 105)),
          (math.inf, 'Très élevé', (201, 93, 88))]
WARNING = ('Outil pédagogique : le modèle de risque et la classification du plan ne sont pas '
           'validés. Ne pas utiliser pour une évacuation réelle.')
BG = '#f3f6f5'


def level(r):
    return next((name, col) for t, name, col in LEVELS if r < t)


class EvacuationApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title('SafeTox-OCP — TAF4 · Chemin d’évacuation (Dijkstra)')
        self.minsize(1000, 650)
        try:
            self.state('zoomed')  # plein écran sous Windows (tient compte de la mise à l'échelle)
        except tk.TclError:
            self.geometry('1400x900')
        self.configure(bg=BG)
        self.grid_codes = ev.load_matrix()
        self.rows, self.cols = len(self.grid_codes), len(self.grid_codes[0])
        self.exits = ev.exits_of(self.grid_codes)
        self.plan = Image.open(PLAN_IMAGE).convert('RGBA')
        self.person = (60, 70)
        self.source = (40, 63)
        self.v = {k: tk.DoubleVar(value=x) for k, x in
                  dict(I=100, alpha=.08, lam=5, seuil=75).items()}
        self.b = {k: tk.BooleanVar(value=x) for k, x in
                  dict(carte=True, compare=True, bloquer=True, indet=True,
                       diag=True, classes=False).items()}
        self.results_text = tk.StringVar()
        self.hover_text = tk.StringVar(value='Survolez le plan pour lire une cellule.')
        self._after = None
        self.build()
        self.after(50, self.recompute)

    # ------------------------------------------------------------------ interface
    def build(self):
        st = ttk.Style(self)
        st.theme_use('clam')
        st.configure('TFrame', background=BG)
        st.configure('TLabel', background=BG, foreground='#183a3c', font=('Segoe UI', 10))
        st.configure('TCheckbutton', background=BG, font=('Segoe UI', 10))
        st.configure('TButton', font=('Segoe UI', 10), padding=6)
        main = ttk.Frame(self, padding=(14, 8))
        main.pack(fill='both', expand=True)
        ttk.Label(main, text='SafeTox-OCP  /  Chemin d’évacuation', font=('Segoe UI', 16, 'bold')).pack(anchor='w')
        tk.Label(main, text=WARNING, bg='#fff1d8', fg='#795c29', font=('Segoe UI', 9),
                 padx=12, pady=4, anchor='w').pack(fill='x', pady=(4, 6))
        body = ttk.Frame(main)
        body.pack(fill='both', expand=True)

        side = ttk.Frame(body, width=290, padding=(0, 0, 16, 0))
        side.pack(side='left', fill='y')
        side.pack_propagate(False)
        ttk.Label(side, text='Source toxique (TAF3)', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        self.slider(side, 'Intensité I', 'I', 0, 100, 1)
        self.slider(side, 'Atténuation α (cellule⁻¹)', 'alpha', 0, .5, .01)
        ttk.Label(side, text='Intégration du risque (TAF4)', font=('Segoe UI', 12, 'bold')).pack(anchor='w', pady=(8, 0))
        self.slider(side, 'Poids du risque λ', 'lam', 0, 20, .5)
        self.slider(side, 'Seuil de blocage R', 'seuil', 0, 100, 1)
        for key, text in [('bloquer', 'Interdire les cellules R ≥ seuil'),
                          ('compare', 'Afficher le chemin « distance seule »'),
                          ('carte', 'Afficher la carte de risque'),
                          ('classes', 'Afficher les classes du plan'),
                          ('indet', 'Autoriser les zones indéterminées (×3)'),
                          ('diag', 'Déplacements en diagonale')]:
            ttk.Checkbutton(side, text=text, variable=self.b[key],
                            command=self.schedule).pack(anchor='w', pady=1)
        info = ttk.Frame(body, width=290, padding=(16, 0, 0, 0))
        info.pack(side='right', fill='y')
        info.pack_propagate(False)
        ttk.Label(info, text='Résultats', font=('Segoe UI', 12, 'bold')).pack(anchor='w')
        ttk.Label(info, textvariable=self.results_text, justify='left',
                  font=('Consolas', 9), wraplength=280).pack(anchor='w', pady=4)
        ttk.Button(info, text='Réinitialiser', command=self.reset).pack(fill='x', pady=(8, 0))
        ttk.Button(info, text='Exporter JSON…', command=self.export).pack(fill='x', pady=4)
        ttk.Button(info, text='Comprendre l’algorithme', command=self.explain).pack(fill='x')

        right = ttk.Frame(body)
        right.pack(side='left', fill='both', expand=True)
        ttk.Label(right, text='Clic gauche : personne ●   ·   Clic droit : source ☣   ·   Maj + clic : ajouter/retirer une sortie',
                  font=('Segoe UI', 10, 'bold')).pack(anchor='w')
        self.canvas = tk.Canvas(right, bg=BG, highlightthickness=0)
        self.canvas.pack(fill='both', expand=True, pady=6)
        self.canvas.bind('<Configure>', lambda e: self.schedule())
        self.canvas.bind('<Button-1>', self.on_left)
        self.canvas.bind('<Shift-Button-1>', self.on_shift)
        self.canvas.bind('<Button-3>', self.on_right)
        self.canvas.bind('<Motion>', self.on_motion)
        ttk.Label(right, textvariable=self.hover_text, font=('Segoe UI', 10)).pack(anchor='w')
        legend = ttk.Frame(right)
        legend.pack(fill='x', pady=(4, 0))
        for item, color in [('Chemin sûr (Dijkstra + risque)', '#1450c8'),
                            ('Chemin distance seule', '#111111'),
                            ('Sortie', '#9945dd')]:
            tk.Label(legend, text='  ' + item + '  ', bg=color, fg='white',
                     font=('Segoe UI', 9)).pack(side='left', padx=2)
        for t, name, col in LEVELS:
            tk.Label(legend, text=name, bg='#%02x%02x%02x' % col, fg='#183a3c',
                     font=('Segoe UI', 9), padx=6).pack(side='left', padx=1)

    def slider(self, parent, title, key, lo, hi, res):
        ttk.Label(parent, text=title).pack(anchor='w', pady=(2, 0))
        tk.Scale(parent, variable=self.v[key], from_=lo, to=hi, resolution=res,
                 orient='horizontal', bg=BG, highlightthickness=0, fg='#176c5c',
                 command=lambda _: self.schedule()).pack(fill='x')

    # ------------------------------------------------------------------ calcul
    def schedule(self):
        if self._after:
            self.after_cancel(self._after)
        self._after = self.after(40, self.recompute)

    def source_obj(self):
        return ev.Source(*self.source, self.v['I'].get(), self.v['alpha'].get())

    def terrain(self):
        t = dict(ev.DEFAULT_TERRAIN)
        if not self.b['indet'].get():
            t[ev.INDETERMINE] = None
        return t

    def recompute(self):
        self._after = None
        self.risk = ev.risk_grid(self.rows, self.cols, self.source_obj())
        common = dict(exits=self.exits, terrain=self.terrain(), diagonals=self.b['diag'].get())
        # Étape 1 : plus court chemin pur (distance), risque seulement mesuré a posteriori.
        self.res_dist = ev.dijkstra(self.grid_codes, self.person, **common)
        if self.res_dist.trouve:
            self.res_dist = ev.summarize(self.res_dist.chemin, self.res_dist.cout,
                                         self.risk, self.res_dist.noeuds_explores)
        # Étape 2 : Dijkstra pondéré par le risque.
        self.res_safe = ev.dijkstra(self.grid_codes, self.person, risk=self.risk,
                                    lam=self.v['lam'].get(),
                                    block_threshold=self.v['seuil'].get() if self.b['bloquer'].get() else None,
                                    **common)
        self.update_results()
        self.draw()

    def update_results(self):
        def block(title, r):
            if not r.trouve:
                return f'{title}\n  {r.message}\n'
            return (f'{title}\n  longueur     {r.longueur_m:7.1f} m\n'
                    f'  pas          {len(r.chemin) - 1:7d}\n'
                    f'  R max        {r.risque_max:7.1f} ({level(r.risque_max)[0]})\n'
                    f'  exposition   {r.exposition:7.0f} R·m\n'
                    f'  sortie       {r.sortie}\n'
                    f'  explorés     {r.noeuds_explores:7d}\n')
        p_code = self.grid_codes[self.person[0]][self.person[1]]
        txt = (f'Personne {self.person} · {ev.NAMES[p_code]}\n'
               f'R au départ = {self.risk[self.person[0]][self.person[1]]:.1f}\n\n'
               + block('■ Chemin sûr (risque intégré)', self.res_safe) + '\n'
               + block('■ Distance seule', self.res_dist))
        if self.res_safe.trouve and self.res_dist.trouve and self.res_dist.exposition > 0:
            gain = 100 * (1 - self.res_safe.exposition / self.res_dist.exposition)
            extra = self.res_safe.longueur_m - self.res_dist.longueur_m
            txt += f'\n→ exposition {-gain:+.0f} %, détour {extra:+.0f} m'
        self.results_text.set(txt)

    # ------------------------------------------------------------------ dessin
    def layout(self):
        w, h = max(self.canvas.winfo_width(), 200), max(self.canvas.winfo_height(), 200)
        scale = min(w / self.plan.width, h / self.plan.height)
        dw, dh = int(self.plan.width * scale), int(self.plan.height * scale)
        return (w - dw) // 2, (h - dh) // 2, dw, dh

    def draw(self):
        ox, oy, dw, dh = self.layout()
        self.geo = (ox, oy, dw / self.cols, dh / self.rows)
        img = self.plan.resize((dw, dh), Image.LANCZOS)
        if self.b['carte'].get() or self.b['classes'].get():
            small = Image.new('RGBA', (self.cols, self.rows))
            px = small.load()
            for l in range(self.rows):
                for c in range(self.cols):
                    if self.b['carte'].get():
                        r = self.risk[l][c]
                        if r >= 10:
                            px[c, l] = level(r)[1] + (150,)
                    elif self.b['classes'].get():
                        px[c, l] = {0: (255, 176, 0, 70), 1: (36, 139, 210, 110), 2: (230, 72, 72, 90),
                                    3: (86, 184, 112, 90), 4: (153, 69, 221, 200)}[self.grid_codes[l][c]]
            img = Image.alpha_composite(img, small.resize((dw, dh), Image.NEAREST))
        if self.b['bloquer'].get():  # cellules interdites par le seuil : hachures sombres
            mask = Image.new('RGBA', (dw, dh))
            dr = ImageDraw.Draw(mask)
            _, _, cw, ch = self.geo
            s = self.v['seuil'].get()
            for l in range(self.rows):
                for c in range(self.cols):
                    if self.risk[l][c] >= s:
                        x0, y0 = c * cw, l * ch
                        dr.line([(x0, y0 + ch), (x0 + cw, y0)], fill=(90, 20, 20, 160), width=1)
            img = Image.alpha_composite(img, mask)
        self.photo = ImageTk.PhotoImage(img)
        cv = self.canvas
        cv.delete('all')
        cv.create_image(ox, oy, image=self.photo, anchor='nw')
        for e in self.exits:
            self.cell_box(e, outline='#9945dd', width=3, fill='')
            x, y = self.center(e)
            cv.create_text(x, y - 14, text='SORTIE', fill='#6b21a8', font=('Segoe UI', 8, 'bold'))
        if self.b['compare'].get() and self.res_dist.trouve:
            self.polyline(self.res_dist.chemin, '#111111', 3, dash=(6, 4))
        if self.res_safe.trouve:
            self.polyline(self.res_safe.chemin, '#ffffff', 7)
            self.polyline(self.res_safe.chemin, '#1450c8', 4)
        x, y = self.center(self.source)
        cv.create_oval(x - 11, y - 11, x + 11, y + 11, fill='#c0262d', outline='white', width=2)
        cv.create_text(x, y, text='☣', fill='white', font=('Segoe UI', 11, 'bold'))
        x, y = self.center(self.person)
        cv.create_oval(x - 8, y - 8, x + 8, y + 8, fill='#16a34a', outline='white', width=3)

    def center(self, cell):
        ox, oy, cw, ch = self.geo
        return ox + (cell[1] + .5) * cw, oy + (cell[0] + .5) * ch

    def cell_box(self, cell, **kw):
        ox, oy, cw, ch = self.geo
        l, c = cell
        self.canvas.create_rectangle(ox + c * cw, oy + l * ch, ox + (c + 1) * cw, oy + (l + 1) * ch, **kw)

    def polyline(self, path, color, width, dash=None):
        pts = [v for cell in path for v in self.center(cell)]
        if len(pts) >= 4:
            self.canvas.create_line(*pts, fill=color, width=width, dash=dash,
                                    capstyle='round', joinstyle='round')

    # ------------------------------------------------------------------ événements
    def cell_at(self, e):
        if not hasattr(self, 'geo'):
            return None
        ox, oy, cw, ch = self.geo
        c, l = int((e.x - ox) // cw), int((e.y - oy) // ch)
        return (l, c) if 0 <= l < self.rows and 0 <= c < self.cols else None

    def on_left(self, e):
        cell = self.cell_at(e)
        if not cell:
            return
        if self.grid_codes[cell[0]][cell[1]] == ev.OBSTACLE:
            self.hover_text.set(f'Cellule {cell} : obstacle, choisir une voie ou une cour.')
            return
        self.person = cell
        self.schedule()

    def on_right(self, e):
        cell = self.cell_at(e)
        if cell:
            self.source = cell
            self.schedule()

    def on_shift(self, e):
        cell = self.cell_at(e)
        if not cell:
            return 'break'
        if cell in self.exits:
            if len(self.exits) > 1:
                self.exits.remove(cell)
        elif self.grid_codes[cell[0]][cell[1]] != ev.OBSTACLE:
            self.exits.append(cell)
        self.schedule()
        return 'break'

    def on_motion(self, e):
        cell = self.cell_at(e)
        if cell and hasattr(self, 'risk'):
            l, c = cell
            r = self.risk[l][c]
            self.hover_text.set(f'Cellule (ligne {l} ; colonne {c})  ·  x = {c * 5 + 2.5:.1f} m, '
                                f'y = {l * 5 + 2.5:.1f} m  ·  {ev.NAMES[self.grid_codes[l][c]]}  ·  '
                                f'R = {r:.1f} ({level(r)[0]})')

    def reset(self):
        self.person, self.source = (60, 70), (40, 63)
        self.exits = ev.exits_of(self.grid_codes)
        for k, x in dict(I=100, alpha=.08, lam=5, seuil=75).items():
            self.v[k].set(x)
        self.schedule()

    def export(self):
        path = filedialog.asksaveasfilename(parent=self, title='Exporter le chemin',
                                            initialfile='safetox-evacuation.json',
                                            defaultextension='.json', filetypes=[('JSON', '*.json')])
        if not path:
            return

        def pack(r):
            return dict(trouve=r.trouve, message=r.message, cout=r.cout if r.trouve else None,
                        longueur_m=round(r.longueur_m, 2), risque_max=round(r.risque_max, 2),
                        exposition_R_m=round(r.exposition, 1), sortie=r.sortie,
                        chemin_ligne_colonne=r.chemin)
        data = dict(application='SafeTox-OCP TAF4', avertissement=WARNING,
                    algorithme='Dijkstra, 8 voisins sans coupe d’angle' if self.b['diag'].get() else 'Dijkstra, 4 voisins',
                    cout_pas='longueur × facteur terrain × (1 + λ·R/100)',
                    facteurs_terrain={ev.NAMES[k]: v for k, v in self.terrain().items()},
                    cellule_m=ev.CELL_M, personne=self.person, sorties=self.exits,
                    source=dict(position=self.source, I=self.v['I'].get(), alpha=self.v['alpha'].get()),
                    lambda_risque=self.v['lam'].get(),
                    seuil_blocage=self.v['seuil'].get() if self.b['bloquer'].get() else None,
                    chemin_sur=pack(self.res_safe), chemin_distance=pack(self.res_dist))
        try:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as err:
            messagebox.showerror('Export impossible', str(err), parent=self)

    def explain(self):
        messagebox.showinfo('Comprendre l’algorithme', (
            'Graphe : chaque cellule de 5 m de la matrice 80 × 70 est un nœud, reliée à ses '
            '8 voisines (pas de diagonale entre deux obstacles). Obstacles = infranchissables.\n\n'
            'Dijkstra : on part de la personne avec un coût 0 ; une file de priorité extrait '
            'toujours la cellule de plus faible coût cumulé, puis on relâche ses voisines. '
            'Le premier nœud « sortie » extrait donne le chemin optimal vers la sortie la plus proche.\n\n'
            'Étape 1 — distance seule : coût d’un pas = longueur (1 ou √2) × facteur terrain '
            '(voie 1, espace libre 1,5, indéterminé 3).\n\n'
            'Étape 2 — risque intégré : coût = longueur × facteur × (1 + λ·R/100), avec '
            'R = I·exp(−α·d) du TAF3. Les cellules R ≥ seuil sont interdites. '
            'λ = 0 redonne le plus court chemin.\n\n'
            'Exposition = Σ R × longueur parcourue (R·m) : indicateur comparatif, pas une dose.\n\n'
            + WARNING), parent=self)


if __name__ == '__main__':
    EvacuationApp().mainloop()
