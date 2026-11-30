"""Atelier de risque temporel sur la matrice 25 × 25."""
import math
import tkinter as tk
from tkinter import messagebox, ttk

from app import SafeTox, WARNING


def temporal_intensity(t, plateau, tau, stop=None):
    if stop is None or t <= stop:
        return -plateau * math.expm1(-t / tau)
    at_stop = -plateau * math.expm1(-stop / tau)
    return at_stop * math.exp(-(t - stop) / tau)


class SafeToxTemporel(SafeTox):
    model_formula = 'R(d,t) = A(t) · exp(−α · d)'
    intensity_label = 'Intensité au plateau · I'

    def __init__(self):
        self.animation = None
        super().__init__()
        self.title('SafeTox-OCP · Atelier de risque temporel')

    def build_time_controls(self, parent):
        self.time = tk.DoubleVar(value=0)
        self.tau = tk.DoubleVar(value=15)
        self.stop_enabled = tk.BooleanVar(value=False)
        self.stop_time = tk.DoubleVar(value=45)
        self.time_label = tk.StringVar()
        bar = ttk.Frame(parent)
        bar.pack(fill='x', pady=(4, 0))
        ttk.Label(bar, textvariable=self.time_label).pack(side='left')
        self.play = ttk.Button(bar, text='Lire', command=self.toggle_play)
        self.play.pack(side='right')
        ttk.Spinbox(bar, from_=1, to=120, textvariable=self.tau, width=5, state='readonly',
                    command=self.draw).pack(side='right')
        ttk.Label(bar, text='τ (s simulées)').pack(side='right', padx=4)
        stop_bar = ttk.Frame(parent)
        stop_bar.pack(fill='x', pady=(4, 0))
        ttk.Checkbutton(stop_bar, text='Arrêter la fuite à', variable=self.stop_enabled,
                        command=self.draw).pack(side='left')
        self.stop_input = ttk.Spinbox(stop_bar, from_=1, to=120, textvariable=self.stop_time,
                                      width=5, state='disabled', command=self.draw)
        self.stop_input.pack(side='left', padx=4)
        ttk.Label(stop_bar, text='s simulées').pack(side='left')
        self.timeline = ttk.Scale(parent, from_=0, to=5*self.tau.get(), variable=self.time,
                                  command=lambda _: self.draw())
        self.timeline.pack(fill='x', pady=(2, 0))
        self.amplitude_label = ttk.Label(parent)
        self.amplitude_label.pack(anchor='w')

    def current_intensity(self):
        return temporal_intensity(self.time.get(), self.intensity.get(),
                                  self.tau.get(), self.active_stop())

    def active_stop(self):
        return self.stop_time.get() if self.stop_enabled.get() else None

    def draw(self):
        if not hasattr(self, 'canvas'):
            return
        stop = self.active_stop()
        self.stop_input.configure(state='disabled' if stop is None else 'readonly')
        end = (stop or 0) + 5*self.tau.get()
        if float(self.timeline.cget('to')) != end:
            self.timeline.configure(to=end)
        t = min(self.time.get(), end)
        if t != self.time.get():
            self.time.set(t)
        self.time_label.set(f'{t:.1f} s · Source {self.current_intensity():.1f}/100')
        formula = 'A(t) = I · (1 − exp(−t/τ))'
        if stop is not None:
            formula += '   jusqu’à tₐ, puis   A(t) = A(tₐ) · exp(−(t − tₐ)/τ)'
        self.amplitude_label.configure(text=formula)
        super().draw()

    def toggle_play(self):
        if self.animation is not None:
            self.pause()
            return
        if self.time.get() >= float(self.timeline.cget('to')):
            self.time.set(0)
        self.play.configure(text='Pause')
        self.tick()

    def pause(self):
        if self.animation is not None:
            self.after_cancel(self.animation)
            self.animation = None
        self.play.configure(text='Lire')

    def tick(self):
        self.animation = None
        end = float(self.timeline.cget('to'))
        self.time.set(min(self.time.get() + 1, end))
        self.draw()
        if self.time.get() < end:
            self.animation = self.after(100, self.tick)
        else:
            self.pause()

    def reset(self):
        self.pause()
        self.time.set(0)
        self.tau.set(15)
        self.stop_enabled.set(False)
        self.stop_time.set(45)
        super().reset()

    def scenario_data(self):
        data = super().scenario_data()
        data['modele'] = 'R(d,t) = A(t) * exp(-alpha * d)'
        data['parametres'].update(
            I_plateau=self.intensity.get(), temps_s=self.time.get(),
            tau_s=self.tau.get(), arret_s=self.active_stop(),
        )
        return data

    def explain(self):
        messagebox.showinfo(
            'Comprendre le modèle temporel',
            'R(d,t) = A(t) × exp(−αd)\n\n'
            'Le curseur I règle la valeur du plateau. '
            'Pendant la fuite, A(t) = I × (1 − exp(−t/τ)) augmente vers I. '
            'Si un arrêt est activé, A décroît ensuite exponentiellement '
            'à partir de sa valeur à cet instant.\n\n'
            'α règle la décroissance avec la distance, en cases. '
            'L’indice varie dans toutes les directions de la même façon, '
            'sans délai de transport. Les secondes et les paramètres sont illustratifs.\n\n'
            + WARNING, parent=self,
        )


if __name__ == '__main__':
    SafeToxTemporel().mainloop()
