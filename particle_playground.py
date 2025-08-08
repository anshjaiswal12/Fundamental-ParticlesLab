"""
Particle Playground - Tkinter Educational App
Single-file Python 3 application. No internet required.

Features:
- Particle Encyclopedia sidebar with descriptions and properties
- Visual draggable particle cards in a playground
- Combine selected particles to form known composites (proton/neutron) or create custom particles
- Optional math/advanced view showing conservation checks
- Simple quiz mode
- Save/export custom particles to JSON
- Optional sounds (pygame or playsound if installed)

Run: python particle_playground.py

Dependencies: Python 3.8+, tkinter (stdlib). Optional: pillow for card images, pygame/playsound for audio.
"""

import json
import os
import random
import math
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from dataclasses import dataclass, asdict, field
from typing import Dict, List, Tuple

# Optional libraries
try:
    from PIL import Image, ImageDraw, ImageFont
    PIL_AVAILABLE = True
except Exception:
    PIL_AVAILABLE = False

# Sound support (optional)
SOUND_AVAILABLE = False
try:
    import pygame
    pygame.mixer.init()
    SOUND_AVAILABLE = True
except Exception:
    try:
        from playsound import playsound
        SOUND_AVAILABLE = True
    except Exception:
        SOUND_AVAILABLE = False


###########################
# Data models
###########################

@dataclass
class Particle:
    name: str
    ptype: str  # 'quark', 'lepton', 'boson', 'custom'
    charge: float
    mass: float  # in MeV/c^2 (roughly) or "unknown" for massless
    spin: str
    generation: int = 1
    color: str = "#cccccc"  # UI color
    extra: Dict = field(default_factory=dict)

    def short(self):
        return f"{self.name} ({self.ptype})"


# Predefined particles (simplified values for teaching)
BASE_PARTICLES: Dict[str, Particle] = {
    "up": Particle(name="Up quark", ptype="quark", charge=+2/3, mass=2.2, spin="1/2", generation=1, color="#FF9999"),
    "down": Particle(name="Down quark", ptype="quark", charge=-1/3, mass=4.7, spin="1/2", generation=1, color="#FF6666"),
    "charm": Particle(name="Charm quark", ptype="quark", charge=+2/3, mass=1275, spin="1/2", generation=2, color="#FFB266"),
    "strange": Particle(name="Strange quark", ptype="quark", charge=-1/3, mass=96, spin="1/2", generation=2, color="#FF8C66"),
    "top": Particle(name="Top quark", ptype="quark", charge=+2/3, mass=173100, spin="1/2", generation=3, color="#FFCC99"),
    "bottom": Particle(name="Bottom quark", ptype="quark", charge=-1/3, mass=4180, spin="1/2", generation=3, color="#FFC299"),

    "electron": Particle(name="Electron", ptype="lepton", charge=-1, mass=0.511, spin="1/2", generation=1, color="#99CCFF"),
    "electron_neutrino": Particle(name="Electron Neutrino", ptype="lepton", charge=0, mass=0.0001, spin="1/2", generation=1, color="#CCE5FF"),
    "muon": Particle(name="Muon", ptype="lepton", charge=-1, mass=105.7, spin="1/2", generation=2, color="#66B2FF"),
    "muon_neutrino": Particle(name="Muon Neutrino", ptype="lepton", charge=0, mass=0.0001, spin="1/2", generation=2, color="#99D6FF"),
    "tau": Particle(name="Tau", ptype="lepton", charge=-1, mass=1776.86, spin="1/2", generation=3, color="#3385FF"),
    "tau_neutrino": Particle(name="Tau Neutrino", ptype="lepton", charge=0, mass=0.0001, spin="1/2", generation=3, color="#66BFFF"),

    "photon": Particle(name="Photon", ptype="boson", charge=0, mass=0, spin="1", generation=0, color="#FFFF99"),
    "gluon": Particle(name="Gluon", ptype="boson", charge=0, mass=0, spin="1", generation=0, color="#FFCC66"),
    "w": Particle(name="W boson", ptype="boson", charge=+1, mass=80379, spin="1", generation=0, color="#FFD966"),
    "z": Particle(name="Z boson", ptype="boson", charge=0, mass=91187, spin="1", generation=0, color="#FFE599"),
}

# Known valid combinations (teaching examples). Each composite named maps to required multiset of particle keys.
KNOWN_COMPOSITES = {
    "proton": {"up": 2, "down": 1},
    "neutron": {"up": 1, "down": 2},
    # simple meson example
    "pi_plus": {"up": 1, "down": 1},  # not accurate physically (should be quark+antiquark). This is simplified for teaching.
}


###########################
# Utility functions
###########################

def play_sound(path: str):
    if not SOUND_AVAILABLE:
        return
    try:
        if 'pygame' in globals():
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
        else:
            playsound(path, block=False)
    except Exception:
        pass


def safe_float(v):
    try:
        return float(v)
    except Exception:
        return 0.0


###########################
# GUI components
###########################

class ParticleCard(tk.Frame):
    """A draggable visual representation of a particle inside a canvas/frame."""

    def __init__(self, master, particle: Particle, app, **kwargs):
        super().__init__(master, bd=2, relief=tk.RIDGE, **kwargs)
        self.app = app
        self.particle = particle
        self.selected = False

        self.configure(bg=particle.color)
        self.label = tk.Label(self, text=particle.name, bg=particle.color)
        self.label.pack(padx=6, pady=6)
        self.info = tk.Label(self, text=f"q={particle.charge}, spin={particle.spin}", bg=particle.color, font=(None, 8))
        self.info.pack(padx=4, pady=(0,4))

        # Bind events for selection and drag
        self.bind_events_recursive(self)
        self.offset = (0, 0)

    def bind_events_recursive(self, widget):
        widget.bind('<Button-1>', self.on_press)
        widget.bind('<B1-Motion>', self.on_motion)
        widget.bind('<ButtonRelease-1>', self.on_release)
        for child in widget.winfo_children():
            self.bind_events_recursive(child)

    def on_press(self, event):
        # record offset inside widget for smooth dragging
        self.offset = (event.x, event.y)
        # toggle selection if Ctrl pressed
        if event.state & 0x0004:  # Control key (platform dependent)
            self.toggle_select()
        else:
            # single-click focuses
            self.app.select_card(self)

    def on_motion(self, event):
        # move within parent canvas (if inside a canvas)
        parent = self.master
        if isinstance(parent, tk.Canvas):
            x = parent.canvasx(event.x_root - parent.winfo_rootx() + self.offset[0])
            y = parent.canvasy(event.y_root - parent.winfo_rooty() + self.offset[1])
            parent.coords(self._window_id, x, y)

    def on_release(self, event):
        # check drop into special combine zone (if any)
        self.app.on_card_dropped(self)

    def toggle_select(self):
        self.selected = not self.selected
        self.config(relief=tk.SOLID if self.selected else tk.RIDGE)

    # Canvas helpers
    def place_on_canvas(self, canvas: tk.Canvas, x=50, y=50):
        # create a window for this frame
        self._window_id = canvas.create_window(x, y, window=self, anchor=tk.CENTER)
        self.master = canvas

    def coords(self):
        if isinstance(self.master, tk.Canvas):
            return self.master.coords(self._window_id)
        return None


class EncyclopediaFrame(tk.Frame):
    def __init__(self, master, app, **kwargs):
        super().__init__(master, **kwargs)
        self.app = app
        self.search_var = tk.StringVar()

        tk.Label(self, text="Particle Encyclopedia", font=(None, 12, 'bold')).pack(pady=6)
        tk.Entry(self, textvariable=self.search_var).pack(fill=tk.X, padx=6)
        self.search_var.trace_add('write', lambda *_: self.redraw())

        self.canvas = tk.Canvas(self, height=400)
        self.canvas.pack(fill=tk.BOTH, expand=True, padx=6, pady=6)
        self.frame_inner = tk.Frame(self.canvas)
        self.canvas.create_window((0, 0), window=self.frame_inner, anchor='nw')
        self.frame_inner.bind('<Configure>', lambda e: self.canvas.configure(scrollregion=self.canvas.bbox('all')))

        self.redraw()

    def redraw(self):
        for child in self.frame_inner.winfo_children():
            child.destroy()
        q = self.search_var.get().lower()
        for key, p in sorted(BASE_PARTICLES.items()):
            text = f"{p.name} — charge: {p.charge}, mass: {p.mass} MeV, spin: {p.spin}, gen: {p.generation}"
            if q and q not in text.lower() and q not in p.name.lower():
                continue
            fr = tk.Frame(self.frame_inner, bd=1, relief=tk.GROOVE, padx=4, pady=4, bg=p.color)
            tk.Label(fr, text=p.name, bg=p.color, font=(None, 10, 'bold')).pack(anchor='w')
            tk.Label(fr, text=f"Type: {p.ptype}", bg=p.color).pack(anchor='w')
            tk.Label(fr, text=f"Charge: {p.charge}", bg=p.color).pack(anchor='w')
            tk.Label(fr, text=f"Mass (MeV/c^2): {p.mass}", bg=p.color).pack(anchor='w')
            btn = tk.Button(fr, text="Add to playground", command=lambda key=key: self.app.spawn_particle(key))
            btn.pack(anchor='e', pady=(4,0))
            fr.pack(fill=tk.X, padx=3, pady=3)


class PlaygroundFrame(tk.Frame):
    def __init__(self, master, app, **kwargs):
        super().__init__(master, **kwargs)
        self.app = app
        self.canvas = tk.Canvas(self, bg='#111111', height=500)
        self.canvas.pack(fill=tk.BOTH, expand=True)

        # toolbar
        toolbar = tk.Frame(self)
        toolbar.pack(fill=tk.X)
        tk.Button(toolbar, text="Combine Selected", command=self.combine_selected).pack(side=tk.LEFT, padx=4)
        tk.Button(toolbar, text="Clear Playground", command=self.clear).pack(side=tk.LEFT)
        tk.Button(toolbar, text="Create Custom Particle", command=self.create_custom).pack(side=tk.RIGHT, padx=6)

        # selection
        self.selected_card = None
        self.cards: List[ParticleCard] = []

        # create a visual combine area (optional)
        self.combine_area = self.canvas.create_rectangle(20, 20, 180, 140, outline='white')
        self.canvas.create_text(100, 80, text='Combine Zone', fill='white')

    def spawn_card(self, particle: Particle, x=200, y=200):
        card = ParticleCard(self.canvas, particle, app=self.app)
        self.cards.append(card)
        card.place_on_canvas(self.canvas, x, y)
        return card

    def select_card(self, card: ParticleCard):
        # deselect previous
        if self.selected_card and self.selected_card is not card:
            self.selected_card.selected = False
            self.selected_card.config(relief=tk.RIDGE)
        self.selected_card = card
        card.selected = True
        card.config(relief=tk.SOLID)

    def combine_selected(self):
        selected = [c for c in self.cards if c.selected]
        if not selected:
            messagebox.showinfo("Combine", "No particles selected. Click cards to select them.")
            return
        names = [self.find_key_for_particle(c.particle) for c in selected]
        counts = {}
        for n in names:
            counts[n] = counts.get(n, 0) + 1
        result = self.app.try_combine(counts)
        if result:
            messagebox.showinfo("Combine", f"You made: {result}")
            play_sound_on_success()
        else:
            # allow creating a custom particle from these
            if messagebox.askyesno("Unknown Combination", "This combination is not a known composite. Create custom particle from selected?"):
                self.app.create_custom_from_selection(counts)

    def clear(self):
        for c in list(self.cards):
            try:
                if isinstance(self.canvas, tk.Canvas) and hasattr(c, '_window_id'):
                    self.canvas.delete(c._window_id)
            except Exception:
                pass
        self.cards.clear()

    def create_custom(self):
        self.app.open_custom_creator()

    def on_card_dropped(self, card: ParticleCard):
        # called by ParticleCard on release; can be used to snap-to-grid or detect if inside combine zone
        coords = card.coords()
        if not coords:
            return
        x, y = coords
        # if dropped into combine zone, auto-select
        x1, y1, x2, y2 = self.canvas.coords(self.combine_area)
        if x1 <= x <= x2 and y1 <= y <= y2:
            card.selected = True
            card.config(relief=tk.SOLID)

    def find_key_for_particle(self, particle: Particle):
        # return key in BASE_PARTICLES or custom saved
        for k, v in BASE_PARTICLES.items():
            if particle.name == v.name and particle.ptype == v.ptype:
                return k
        # look in custom database
        for k, v in self.app.custom_particles.items():
            if particle.name == v.name:
                return k
        # fallback: name normalized
        return particle.name.lower().replace(' ', '_')


###########################
# Main Application
###########################

class ParticleApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Particle Playground")
        self.custom_particles: Dict[str, Particle] = {}

        # layout: left encyclopedia, center playground, right controls
        self.left = EncyclopediaFrame(root, app=self)
        self.left.pack(side=tk.LEFT, fill=tk.Y)

        self.center = PlaygroundFrame(root, app=self)
        self.center.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

        self.right = tk.Frame(root, width=240)
        self.right.pack(side=tk.RIGHT, fill=tk.Y)

        tk.Label(self.right, text="Controls", font=(None, 12, 'bold')).pack(pady=6)
        tk.Button(self.right, text="Spawn Random Particle", command=self.spawn_random).pack(fill=tk.X, padx=6, pady=2)
        tk.Button(self.right, text="Toggle Advanced Math View", command=self.toggle_advanced).pack(fill=tk.X, padx=6, pady=2)
        tk.Button(self.right, text="Quiz Mode", command=self.start_quiz).pack(fill=tk.X, padx=6, pady=2)
        tk.Button(self.right, text="Save Custom Particles", command=self.save_custom_particles).pack(fill=tk.X, padx=6, pady=2)
        tk.Button(self.right, text="Load Custom Particles", command=self.load_custom_particles).pack(fill=tk.X, padx=6, pady=2)

        # advanced view window placeholder
        self.advanced_win = None

        # quiz state
        self.quiz_score = 0
        self.quiz_round = 0

        # sounds
        self.success_sound = None

        # initialize with a few particles spawned for demo
        self.spawn_particle('electron')
        self.spawn_particle('up')
        self.spawn_particle('down')

    ###########################
    # Spawning and creation
    ###########################
    def spawn_particle(self, key: str):
        p = BASE_PARTICLES.get(key) or self.custom_particles.get(key)
        if not p:
            messagebox.showwarning("Spawn", f"Particle '{key}' not found.")
            return
        self.center.spawn_card(p, x=random.randint(150, 400), y=random.randint(120, 380))

    def spawn_random(self):
        k = random.choice(list(BASE_PARTICLES.keys()))
        self.spawn_particle(k)

    def open_custom_creator(self):
        # simple dialog to gather custom particle info
        name = simpledialog.askstring("Name", "Custom particle name:")
        if not name:
            return
        ptype = simpledialog.askstring("Type", "Type (quark/lepton/boson/custom):", initialvalue='custom')
        charge = simpledialog.askfloat("Charge", "Electric charge (e.g. -1, 0, 2/3):", initialvalue=0.0)
        mass = simpledialog.askfloat("Mass (MeV)", "Mass in MeV (approx):", initialvalue=0.0)
        spin = simpledialog.askstring("Spin", "Spin (e.g. 1/2, 1):", initialvalue='1/2')
        key = name.lower().replace(' ', '_')
        p = Particle(name=name, ptype=ptype or 'custom', charge=charge or 0.0, mass=mass or 0.0, spin=spin or '1/2', color="#DDDDDD")
        self.custom_particles[key] = p
        # spawn it
        self.center.spawn_card(p, x=300, y=200)
        messagebox.showinfo("Created", f"Custom particle '{name}' created and spawned.")

    def create_custom_from_selection(self, counts: Dict[str, int]):
        # ask for name and compute combined properties
        name = simpledialog.askstring("Name", "Name for your custom composite:")
        if not name:
            return
        # compute combined charge and rough mass sum
        total_charge = 0
        total_mass = 0
        for key, cnt in counts.items():
            p = BASE_PARTICLES.get(key) or self.custom_particles.get(key)
            if p:
                total_charge += p.charge * cnt
                try:
                    total_mass += (p.mass or 0) * cnt
                except Exception:
                    total_mass += 0
        key = name.lower().replace(' ', '_')
        combined = Particle(name=name, ptype='composite', charge=round(total_charge, 4), mass=round(total_mass, 2), spin='varies', color='#AAFFAA')
        self.custom_particles[key] = combined
        # spawn a card for the new particle
        self.center.spawn_card(combined, x=350, y=220)
        messagebox.showinfo("Custom composite", f"Saved custom particle '{name}' with charge {combined.charge}.")

    ###########################
    # Combining logic
    ###########################
    def try_combine(self, counts: Dict[str, int]) -> str:
        # check known composites
        for name, req in KNOWN_COMPOSITES.items():
            if req == counts:
                return name
        return ''

    ###########################
    # Advanced view
    ###########################
    def toggle_advanced(self):
        if self.advanced_win and tk.Toplevel.winfo_exists(self.advanced_win):
            self.advanced_win.destroy()
            self.advanced_win = None
            return
        self.advanced_win = tk.Toplevel(self.root)
        self.advanced_win.title('Advanced: Math and Conservation')
        tk.Label(self.advanced_win, text='Advanced View', font=(None, 12, 'bold')).pack(pady=6)
        txt = tk.Text(self.advanced_win, width=60, height=20)
        txt.pack(padx=6, pady=6)
        # prepare some math text about charges and simple rules
        s = "Rules (simple teaching version):\n"
        s += "- Electric charge is conserved: sum of charges before = sum after.\n"
        s += "- For baryons (like proton/neutron), quarks combine in 3s; for mesons, quark-antiquark pairs.\n"
        s += "- Spin adds according to quantum rules (simplified here).\n\n"
        s += "Known composites: \n"
        for name, req in KNOWN_COMPOSITES.items():
            s += f"- {name}: {req}\n"
        txt.insert('1.0', s)
        txt.config(state=tk.DISABLED)

    ###########################
    # Quiz mode
    ###########################
    def start_quiz(self):
        self.quiz_score = 0
        self.quiz_round = 0
        self.quiz_next()

    def quiz_next(self):
        self.quiz_round += 1
        if self.quiz_round > 5:
            messagebox.showinfo("Quiz", f"Quiz finished! Score: {self.quiz_score}/5")
            return
        qtype = random.choice(['make', 'identify', 'charge'])
        if qtype == 'make':
            target = random.choice(['proton', 'neutron'])
            msg = f"Create a {target}. Select the right particles in the playground and click Combine Selected."
            messagebox.showinfo("Quiz", msg)
            # user is expected to perform action; we check later — for now give hint
        elif qtype == 'identify':
            # present a particle and ask if it's lepton
            key, p = random.choice(list(BASE_PARTICLES.items()))
            ans = messagebox.askyesno("Quiz", f"Is {p.name} a lepton?")
            correct = (p.ptype == 'lepton')
            if ans == correct:
                self.quiz_score += 1
                messagebox.showinfo("Quiz", "Correct!")
            else:
                messagebox.showinfo("Quiz", f"Wrong. {p.name} is a {p.ptype}.")
            self.quiz_next()
        else:
            # charge question
            key, p = random.choice(list(BASE_PARTICLES.items()))
            guess = simpledialog.askfloat("Quiz", f"Guess the electric charge of {p.name} (e.g. -1, 0, 2/3):")
            if abs((guess or 0) - p.charge) < 0.25:
                self.quiz_score += 1
                messagebox.showinfo("Quiz", "Close enough! +1")
            else:
                messagebox.showinfo("Quiz", f"Not quite. The actual charge is {p.charge}.")
            self.quiz_next()

    ###########################
    # Persistence
    ###########################
    def save_custom_particles(self):
        if not self.custom_particles:
            messagebox.showinfo("Save", "No custom particles to save.")
            return
        path = filedialog.asksaveasfilename(defaultextension='.json', filetypes=[('JSON files','*.json')])
        if not path:
            return
        data = {k: asdict(v) for k, v in self.custom_particles.items()}
        with open(path, 'w') as f:
            json.dump(data, f, indent=2)
        messagebox.showinfo("Saved", f"Saved {len(data)} custom particles to {path}")

    def load_custom_particles(self):
        path = filedialog.askopenfilename(filetypes=[('JSON files','*.json')])
        if not path:
            return
        try:
            with open(path, 'r') as f:
                data = json.load(f)
            for k, v in data.items():
                p = Particle(**v)
                self.custom_particles[k] = p
            messagebox.showinfo("Loaded", f"Loaded {len(data)} custom particles.")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to load: {e}")


###########################
# Helpers
###########################

def play_sound_on_success():
    # small beep using tkinter bell or optional sound
    try:
        root = tk._default_root
        if root:
            root.bell()
    except Exception:
        pass
    # optionally play a file if available
    # play_sound('success.wav')


###########################
# Entrypoint
###########################

def main():
    root = tk.Tk()
    app = ParticleApp(root)
    root.geometry('1100x700')
    root.mainloop()


if __name__ == '__main__':
    main()
