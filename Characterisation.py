import time
import matplotlib.pyplot as plt
import matplotlib as mpl
from labjack import ljm
from T7_SiC import T7_SiC
import numpy as np


def main():
    handle = None
    mpl.use('TkAgg')
    try:
        # 1. Connexion au LabJack T7
        handle = ljm.openS("ANY", "ANY", "ANY")
        info = ljm.getHandleInfo(handle)
        print(f"✅ LabJack connecté (Serial: {info[2]})")

        # 2. Initialisation de la classe
        labjack = T7_SiC(handle)
        labjack.mesure_mode(False)

        # 3. Paramètres manuels (sans PID)
        voltage_grille = 0  # ⚙️ Ajustez cette tension fixe selon vos besoins (ex: 2.5V, 3V...)
        labjack.current_obj = 0.1
        #labjack.stabilise(tolerance=0.0001,timeout=10)
        intervalle_mesure = 0.5  # Temps en secondes entre chaque point de mesure/rafraîchissement

        # Nom du fichier CSV de sortie horodaté
        filename = f"log_simple_live_{int(time.time())}.csv"

        # 4. Activation du mode mesure et application de la tension de grille

        print(f"⚡ Grille fixée à {voltage_grille}V | Mode mesure activé.")
        print(f"📁 Enregistrement des données dans : {filename}")
        print("📈 Ouverture de la fenêtre graphique. Fermez la fenêtre ou faites Ctrl+C pour arrêter.\n")

        # 5. Configuration de Matplotlib en mode interactif (Live Plot)
        plt.ion()
        fig, (ax1, ax2, ax3) = plt.subplots(3, 1, figsize=(9, 8), sharex=True)
        fig.suptitle(f"Monitoring SiC - Grille fixe à {voltage_grille}V", fontsize=14)

        # Listes pour stocker l'historique récent (ex: 300 derniers points pour garder le graphique fluide)
        max_points = 240
        times, currents, voltages, temps = [], [], [], []

        start_time = time.time()

        # 6. Ouverture du fichier CSV et démarrage de la boucle principale
        with open(filename, "w") as f:
            f.write("Time_s,Current_A,Forward_Voltage_V,Thermocouple_K\n")

            # La boucle tourne tant que la fenêtre graphique est ouverte
            while plt.fignum_exists(fig.number):
                t_elapsed = time.time() - start_time

                # Lectures des capteurs
                current = labjack.read_current()
                labjack.mesure_mode(True)
                time.sleep(0.01)
                fwd_voltage = labjack.read_forward_voltage()
                labjack.mesure_mode(False)
                temp = labjack.get_thermocouple() - 273.15

                # Affichage console
                print(f"[{t_elapsed:6.1f}s] Courant: {current:.3f} A | V_fwd: {fwd_voltage:.3f} V | TC: {temp:.2f} K")

                # Écriture dans le fichier CSV
                f.write(f"{t_elapsed:.3f},{current:.4f},{fwd_voltage:.4f},{temp:.4f}\n")
                f.flush()

                # Gestion des données glissantes pour le graphique
                times.append(t_elapsed)
                currents.append(current)
                voltages.append(fwd_voltage)
                temps.append(temp)

                if len(times) > max_points:
                    times.pop(0)
                    currents.pop(0)
                    voltages.pop(0)
                    temps.pop(0)

                # Mise à jour des courbes
                ax1.clear()
                ax1.plot(times, currents, 'r-', lw=1.5)
                ax1.set_ylabel("Courant (A)")
                ax1.grid(True)

                ax2.clear()
                ax2.plot(times, voltages, 'b-', lw=1.5)
                ax2.set_ylabel("V_forward (V)")
                ax2.grid(True)

                ax3.clear()
                ax3.plot(times, temps, 'g-', lw=1.5)
                ax3.set_ylabel("Température (K)")
                ax3.set_xlabel("Temps (s)")
                ax3.grid(True)

                plt.tight_layout()
                plt.draw()
                plt.pause(intervalle_mesure)

    except KeyboardInterrupt:
        print("\n⏹️ Arrêt demandé par l'utilisateur (Ctrl+C).")
    except Exception as e:
        print(f"\n❌ Erreur : {e}")
    finally:
        # Sécurité indispensable : extinction de la grille et fermeture du LabJack
        if handle is not None:
            try:
                ljm.eWriteName(handle, "DAC0", 0.0)
                print("🔒 Sécurité : Tension de grille (DAC0) ramenée à 0V.")
            except:
                pass
            ljm.close(handle)
            print("🔌 Connexion LabJack fermée.")


if __name__ == "__main__":
    main()