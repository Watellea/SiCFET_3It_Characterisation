from labjack import ljm
import time


class T7_SiC(object):
    current_name = "AIN3"
    current_gain = 0.4

    voltage_name = "AIN2"
    voltage_gain = 1

    measure_name = "FIO0"

    gate_voltage_name = "DAC0"

    thermocouple_diff1_name = "AIN0"
    thermocouple_diff2_name = "AIN1"

    handle = None
    current_obj = 0
    current_gate_voltage = 0
    current_offset = 0

    def __init__(self, handle):
        self.handle = handle


        # Lecture de courant
        ljm.eWriteName(handle, "AIN3_NEGATIVE_CH", 199)
        ljm.eWriteName(handle, "AIN3_RANGE", 10.0)


        # Lecture de forward voltage
        ljm.eWriteName(handle, "AIN2_NEGATIVE_CH", 199)
        ljm.eWriteName(handle, "AIN2_RANGE", 1.0)


        # Setup en numérique du I/O de controle
        ljm.eReadName(handle, self.measure_name)

        # Setup Thermocouple
        ljm.eWriteName(handle, "AIN0_NEGATIVE_CH", 1)
        ljm.eWriteName(handle, "AIN0_RANGE", 0.1)
        ljm.eWriteName(handle, "AIN0_EF_INDEX", 22)
        ljm.eWriteName(handle, "AIN_ALL_RESOLUTION_INDEX", 10)
        self.set_gate_voltage(0)

        time.sleep(0.5)
        avg = 0
        for i in range(10):
            avg = avg + self.read_current()

        self.current_offset = -(avg/10)

    def read_current(self):
        tension_read = ljm.eReadName(handle=self.handle, name=self.current_name)
        return (tension_read / self.current_gain) + self.current_offset

    def read_forward_voltage(self, samples=1):
        start_time = time.time()

        # Créer une liste contenant le même nom répété 'samples' fois
        names = [self.voltage_name] * samples

        # Effectuer toutes les lectures en un seul échange matériel
        results = ljm.eReadNames(self.handle, samples, names)

        tension = sum(results)
        return (tension / samples) / self.voltage_gain

    def mesure_mode(self, mesure: bool):
        if mesure:
            self.set_gate_voltage(0)
            ljm.eWriteName(self.handle, self.measure_name, 1)
        else:
            self.set_gate_voltage(self.current_gate_voltage)
            ljm.eWriteName(self.handle, self.measure_name, 0)

    def get_thermocouple(self):
        return ljm.eReadName(self.handle, "AIN0_EF_READ_A")

    def set_gate_voltage(self, voltage: float):
        ljm.eWriteName(self.handle, self.gate_voltage_name, voltage)

    def stabilise(self, kp=0.2, ki=0.05, tolerance=0.01, max_dV=0.02, v_min=0.0, v_max=5.0, dt=0.001, timeout=5):
        """
        Boucle d'asservissement PI lente et sécurisée pour stabiliser le courant du MOSFET.

        Paramètres de sécurité :
        - kp, ki : Gains du correcteur (gardés faibles pour éviter les oscillations).
        - max_dV : Variation maximale de tension de grille par itération (sécurité anti-saut brusque).
        - v_min / v_max : Plage de sécurité pour la tension de grille du MOSFET.
        - dt : Temps de pause entre chaque itération (ralentit la boucle pour laisser le système respirer).
        - timeout : Temps max en secondes avant d'abandonner par sécurité.
        """
        currents = []
        validCount = 0
        if self.current_gate_voltage==0:
            self.current_gate_voltage = 1.2

        times = []
        start_time = time.time()
        integral = 0.0

        print(f"--- Démarrage de la stabilisation : Cible = {self.current_obj} A ---")

        while (time.time() - start_time) < timeout:
            try:
                # 1. Mesure du courant réel
                current_val = self.read_current()
                currents.append(current_val)
                times.append(time.time() - start_time)
                error = self.current_obj - current_val

                # 2. Condition de sortie si la cible est atteinte (dans la tolérance)
                if abs(error) <= tolerance:
                    validCount += 1
                    if (validCount > 50):
                        return times, currents, True
                else:
                    if validCount > 0:
                        validCount -= 1

                # 3. Calcul du terme Intégral avec anti-windup simple
                integral += error * dt
                integral = max(-5.0, min(5.0, integral))  # Empêche l'intégrateur de s'emballer

                # 4. Calcul de la correction PI brute
                raw_correction = (kp * error) + (ki * integral)

                # 5. SÉCURITÉ MAJEURE : Limitation de la variation de tension par pas (Slew-rate limit)
                delta_v = max(-max_dV, min(max_dV, raw_correction))

                # Appliquer la variation
                self.current_gate_voltage += delta_v

                self.current_gate_voltage = max(v_min, min(v_max, self.current_gate_voltage))

                self.set_gate_voltage(self.current_gate_voltage)

                print(f"I_mes: {current_val:.3f}A | Erreur: {error:+.3f}A | V_gate: {self.current_gate_voltage:.3f}V")

            except Exception as e:
                print(f"❌ Erreur critique dans la boucle d'asservissement : {e}")
                try:
                    self.set_gate_voltage(0.0)
                except:
                    pass
                return times, currents, False

            time.sleep(dt)

        return times, currents, False

    pwm_name = "DIO3"  # FIO3
    core_clock = 80_000_000  # Horloge interne du T7 (80 MHz)

    def set_pwm(self, frequency: float, duty_cycle: float):
        """PWM sur FIO3. duty_cycle entre 0 et 1 (ex. 0.25 = 25 %)."""
        if frequency <= 0:
            raise ValueError("La fréquence doit être > 0.")
        duty_cycle = max(0.0, min(1.0, duty_cycle))

        # Choix du plus petit diviseur donnant une roll value valide (32 bits)
        for divisor in (1, 2, 4, 8, 16, 32, 64, 256):
            roll = int(round(self.core_clock / (divisor * frequency)))
            if roll <= 0xFFFFFFFF:
                break
        else:
            raise ValueError("Fréquence trop basse pour le T7.")

        h = self.handle
        # Configuration de l'horloge 0
        ljm.eWriteName(h, "DIO_EF_CLOCK0_ENABLE", 0)
        ljm.eWriteName(h, "DIO_EF_CLOCK0_DIVISOR", divisor)
        ljm.eWriteName(h, "DIO_EF_CLOCK0_ROLL_VALUE", roll)
        ljm.eWriteName(h, "DIO_EF_CLOCK0_ENABLE", 1)

        # Configuration du PWM sur FIO3
        ljm.eWriteName(h, f"{self.pwm_name}_EF_ENABLE", 0)
        ljm.eWriteName(h, f"{self.pwm_name}_EF_INDEX", 0)  # 0 = PWM out
        ljm.eWriteName(h, f"{self.pwm_name}_EF_CLOCK_SOURCE", 0)  # Clock0
        ljm.eWriteName(h, f"{self.pwm_name}_EF_CONFIG_A", int(roll * duty_cycle))
        ljm.eWriteName(h, f"{self.pwm_name}_EF_ENABLE", 1)

        self._pwm_roll = roll
        real_freq = self.core_clock / (divisor * roll)
        print(f"PWM FIO3 : {real_freq:.2f} Hz, {duty_cycle * 100:.1f} %")

    def set_pwm_duty(self, duty_cycle: float):
        """Change seulement le duty cycle, sans reconfigurer l'horloge."""
        duty_cycle = max(0.0, min(1.0, duty_cycle))
        ljm.eWriteName(self.handle, f"{self.pwm_name}_EF_CONFIG_A", int(self._pwm_roll * duty_cycle))

    def stop_pwm(self):
        ljm.eWriteName(self.handle, f"{self.pwm_name}_EF_ENABLE", 0)
        ljm.eWriteName(self.handle, "DIO_EF_CLOCK0_ENABLE", 0)
        ljm.eWriteName(self.handle, "FIO3", 0)  # Sortie ramenée à 0
