import time
import tkinter as tk
from tkinter import ttk, messagebox
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from labjack import ljm
from matplotlib.ticker import ScalarFormatter

from T7_SiC import T7_SiC
import numpy as np


class SiCGUIApp:
    def __init__(self, root, handle):
        self.root = root
        self.root.title("Monitoring T7 SiC - LabJack")
        self.root.geometry("1150x800")

        self.handle = handle
        self.labjack = T7_SiC(handle)
        self.labjack.mesure_mode(False)

        # Paramètres initiaux
        self.voltage_grille = 0.0  # Tension fixe de grille
        self.labjack.current_obj = 0.1
        self.intervalle_mesure = 0.5  # En secondes
        self.is_running = True

        # Fichier CSV de sortie horodaté
        self.filename = f"log_gui_live_{int(time.time())}.csv"
        self.file = open(self.filename, "w")
        self.file.write("Time_s,Current_A,Forward_Voltage_V,Thermocouple_C\n")

        self.start_time = time.time()
        self.max_points = 100
        self.times, self.currents, self.voltages, self.temps, self.internal_temps = [], [], [], [], []

        # Construction de l'interface graphique
        self.create_widgets()
        self.setup_matplotlib()

        # Démarrage de la boucle d'acquisition non bloquante
        self.update_data()

        # Gestion propre de la fermeture de la fenêtre
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def create_widgets(self):
        # Cadre principal divisé en deux (Contrôles à gauche, Graphiques à droite)
        main_frame = ttk.Frame(self.root, padding=10)
        main_frame.pack(fill=tk.BOTH, expand=True)

        # --- PANNEAU DE CONTRÔLE (GAUCHE) ---
        control_frame = ttk.LabelFrame(main_frame, text="Panneau de Contrôle & Mesures", padding=10)
        control_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))

        # 1. Affichage numérique en direct
        val_frame = ttk.LabelFrame(control_frame, text="Valeurs Actuelles", padding=10)
        val_frame.pack(fill=tk.X, pady=5)

        self.lbl_current_val = ttk.Label(val_frame, text="Courant : --- A", font=("Arial", 11, "bold"),
                                         foreground="red")
        self.lbl_current_val.pack(anchor=tk.W, pady=3)

        self.lbl_voltage_val = ttk.Label(val_frame, text="V_forward : --- V", font=("Arial", 11, "bold"),
                                         foreground="blue")
        self.lbl_voltage_val.pack(anchor=tk.W, pady=3)

        self.lbl_temp_val = ttk.Label(val_frame, text="Température : --- °C", font=("Arial", 11, "bold"),
                                      foreground="green")
        self.lbl_temp_val.pack(anchor=tk.W, pady=3)

        self.lbl_temp_slope = ttk.Label(val_frame, text="Pente Temp. : --- °C/min", font=("Arial", 10, "bold"),
                                        foreground="darkgreen")
        self.lbl_temp_slope.pack(anchor=tk.W, pady=3)
        self.lbl_tj_val = ttk.Label(val_frame, text="T_jonction (est.) : --- °C", font=("Arial", 11, "bold"),
                                    foreground="purple")
        self.lbl_tj_val.pack(anchor=tk.W, pady=3)

        # 2. Paramètres (Objectif de courant & Fréquence)
        param_frame = ttk.LabelFrame(control_frame, text="Paramètres de Régulation", padding=10)
        param_frame.pack(fill=tk.X, pady=10)

        ttk.Label(param_frame, text="Objectif de Courant (A):").pack(anchor=tk.W, pady=(2, 0))
        self.ent_current_obj = ttk.Entry(param_frame)
        self.ent_current_obj.insert(0, str(self.labjack.current_obj))
        self.ent_current_obj.pack(fill=tk.X, pady=(0, 5))

        ttk.Label(param_frame, text="Intervalle d'acquisition (s):").pack(anchor=tk.W, pady=(2, 0))
        self.ent_interval = ttk.Entry(param_frame)
        self.ent_interval.insert(0, str(self.intervalle_mesure))
        self.ent_interval.pack(fill=tk.X, pady=(0, 5))

        btn_apply = ttk.Button(param_frame, text="Appliquer les modifications", command=self.apply_parameters)
        btn_apply.pack(fill=tk.X, pady=5)

        # 3. Boîte pour activer la chauffe
        action_frame = ttk.LabelFrame(control_frame, text="Sécurité & Mode", padding=10)
        action_frame.pack(fill=tk.X, pady=10)

        self.chk_heating_var = tk.BooleanVar(value=False)
        self.chk_heating = ttk.Checkbutton(
            action_frame,
            text="Activer la Chauffe",
            variable=self.chk_heating_var,
            command=self.toggle_heating
        )
        self.chk_heating.pack(anchor=tk.W, pady=5)

        # Fichier de log info
        self.lbl_file = ttk.Label(control_frame, text=f"Fichier log :\n{self.filename}", wraplength=220,
                                  font=("Arial", 8))
        self.lbl_file.pack(side=tk.BOTTOM, pady=10)

        # --- PANNEAU GRAPHIQUE (DROITE) ---
        self.plot_frame = ttk.Frame(main_frame)
        self.plot_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        self.labjack.set_pwm(10, 0.5)

    def _configure_plain_axes(self):
        for ax in (self.ax1, self.ax2, self.ax3):
            formatter = ScalarFormatter(useOffset=False)
            formatter.set_scientific(False)
            ax.yaxis.set_major_formatter(formatter)
            ax.xaxis.set_major_formatter(formatter)
            ax.ticklabel_format(style="plain", axis="both", useOffset=False)

    def setup_matplotlib(self):
        # Création des 3 subplots intégrés dans Tkinter
        self.fig, (self.ax1, self.ax2, self.ax3) = plt.subplots(3, 1, figsize=(6, 7), sharex=True)
        self.fig.suptitle(f"Monitoring SiC - Grille fixe à {self.voltage_grille}V", fontsize=12)
        self._configure_plain_axes()

        self.canvas = FigureCanvasTkAgg(self.fig, master=self.plot_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(side=tk.TOP, fill=tk.BOTH, expand=True)

    def apply_parameters(self):
        try:
            new_obj = float(self.ent_current_obj.get())
            new_interval = float(self.ent_interval.get())
            if new_interval <= 0:
                raise ValueError("L'intervalle doit être strictement positif.")

            self.labjack.current_obj = new_obj
            self.intervalle_mesure = new_interval
            messagebox.showinfo("Succès", "Paramètres mis à jour avec succès !")
        except ValueError as e:
            messagebox.showerror("Erreur", f"Valeur invalide : {e}")

    def toggle_heating(self):
        active = self.chk_heating_var.get()
        self.labjack.mesure_mode(not active)
        print(f"🔄 Mode chauffe basculé à : {active}")
        if active:
            new_obj = float(self.ent_current_obj.get())
            self.labjack.current_obj = new_obj
            self.labjack.stabilise()
        else:
            self.labjack.current_obj = 0
            self.labjack.set_gate_voltage(0)

    def emergency_stop(self):
        self.is_running = False
        try:
            self.labjack.set_gate_voltage(0.0)
            self.labjack.mesure_mode(True)
            self.labjack.current_obj = 0
            self.labjack.current_gate_voltage=0
            datapoints = 0
            while datapoints < 1000:
                t_elapsed = time.time() - self.start_time
                fwd_voltage = self.labjack.read_forward_voltage()
                current = self.labjack.read_current()
                temp = self.labjack.get_thermocouple() - 273.15  # Conversion en °C
                self.file.write(f"{t_elapsed:.3f},{current:.4f},{fwd_voltage:.4f},{temp:.4f}\n")
                self.file.flush()
                datapoints += 1

            print("⚠️ Arrêt d'urgence : Tension de grille ramenée à 0V.")
        except Exception as e:
            print(f"❌ Erreur lors de l'arrêt d'urgence : {e}")
        messagebox.showwarning("Arrêt d'urgence", "Le système a été arrêté pour des raisons de sécurité.")

    def update_data(self):
        if not self.is_running:
            return

        try:
            t_elapsed = time.time() - self.start_time

            # Lecture des capteurs
            current = self.labjack.read_current()

            self.labjack.mesure_mode(True)
            time.sleep(0.001)
            fwd_voltage = self.labjack.read_forward_voltage()
            self.labjack.mesure_mode(not self.chk_heating_var.get())  # Restaure l'état de la chauffe

            temp = self.labjack.get_thermocouple() - 273.15  # Conversion en °C
            t_junction = 800.8 * fwd_voltage**2 - 1706.9 * fwd_voltage + 791.3

            if temp > 170 :
                self.emergency_stop()
                return

            if self.chk_heating_var.get():
                setpoint = self.labjack.current_obj
                if setpoint != 0 and abs(current - setpoint) / abs(setpoint) > 0.02:
                    self.labjack.stabilise(timeout=0.1)

            # Mise à jour des affichages numériques sur l'interface
            self.lbl_current_val.config(text=f"Courant : {current:.3f} A")
            self.lbl_voltage_val.config(text=f"V_forward : {fwd_voltage:.3f} V")
            self.lbl_temp_val.config(text=f"Température : {temp:.2f} °C")

            # Enregistrement CSV
            self.file.write(f"{t_elapsed:.3f},{current:.4f},{fwd_voltage:.4f},{temp:.4f}\n")
            self.file.flush()

            # Gestion de l'historique glissant
            self.times.append(t_elapsed)
            self.currents.append(current)
            self.voltages.append(fwd_voltage)
            self.temps.append(temp)
            self.internal_temps.append(t_junction)

            if len(self.times) > self.max_points:
                self.times.pop(0)
                self.currents.pop(0)
                self.voltages.pop(0)
                self.temps.pop(0)
                self.internal_temps.pop(0)

            # Calcul de la pente de température en °C/min sur la fenêtre glissante
            slope_c_per_min = None
            if len(self.times) >= 2 and (self.times[-1] - self.times[0]) > 0:
                slope_c_per_sec, _ = np.polyfit(self.times, self.temps, 1)
                slope_c_per_min = slope_c_per_sec * 60.0

            # Mise à jour des affichages numériques sur l'interface
            self.lbl_tj_val.config(text=f"T_jonction (est.) : {t_junction:.2f} °C")
            self.lbl_current_val.config(text=f"Courant : {current:.3f} A")
            self.lbl_voltage_val.config(text=f"V_forward : {fwd_voltage:.3f} V")
            self.lbl_temp_val.config(text=f"Température : {temp:.2f} °C")
            if slope_c_per_min is not None:
                self.lbl_temp_slope.config(text=f"Pente Temp. : {slope_c_per_min:+.2f} °C/min")
            else:
                self.lbl_temp_slope.config(text="Pente Temp. : --- °C/min")

            # Actualisation des graphiques
            self.ax1.clear()
            self.ax1.plot(self.times, self.currents, 'r-', lw=1.5)
            self.ax1.set_ylabel("Courant (A)")
            self.ax1.grid(True)

            self.ax2.clear()
            self.ax2.plot(self.times, self.voltages, 'b-', lw=1.5)
            self.ax2.set_ylabel("V_forward (V)")
            self.ax2.grid(True)

            self.ax3.clear()
            self.ax3.plot(self.times, self.temps, 'g-', lw=1.5,label='Thermocouple')
            self.ax3.plot(self.times, self.internal_temps, 'm-', lw=1.5,label='Jonction')
            self.ax3.legend(loc='upper left')
            self.ax3.set_ylabel("Température (°C)")
            self.ax3.set_xlabel("Temps (s)")
            self.ax3.grid(True)

            self._configure_plain_axes()
            self.fig.tight_layout()
            self.canvas.draw()


        except Exception as e:
            print(f"⚠️ Erreur de lecture : {e}")

        # Planifie la prochaine acquisition selon l'intervalle spécifié
        delay_ms = int(max(self.intervalle_mesure * 1000, 50))
        if self.is_running:
            self.root.after(delay_ms, self.update_data)

    def on_closing(self):
        self.is_running = False
        try:
            self.file.close()
        except:
            pass

        if self.handle is not None:
            try:
                ljm.eWriteName(self.handle, "DAC0", 0.0)
                print("🔒 Sécurité : Tension de grille (DAC0) ramenée à 0V.")
            except:
                pass
            try:
                ljm.close(self.handle)
                print("🔌 Connexion LabJack fermée.")
            except:
                pass

        self.root.destroy()


def main():
    handle = None
    try:
        # Connexion au LabJack T7
        handle = ljm.openS("ANY", "ANY", "ANY")
        info = ljm.getHandleInfo(handle)
        print(f"✅ LabJack connecté (Serial: {info[2]})")

        # Lancement de l'interface Tkinter
        root = tk.Tk()
        app = SiCGUIApp(root, handle)  # Correction effectuée ici (SiCGUIApp au lieu de SiCApp)
        root.mainloop()

    except Exception as e:
        print(f"\n❌ Erreur : {e}")
        if handle is not None:
            try:
                ljm.eWriteName(handle, "DAC0", 0.0)
            except:
                pass
            ljm.close(handle)
if __name__ == "__main__":
    main()