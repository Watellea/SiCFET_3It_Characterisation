import time
import matplotlib.pyplot as plt
import matplotlib as mpl
import pylab as pl
from labjack import ljm
from T7_SiC import T7_SiC
import numpy as np

mpl.use("TkAgg")

handle = ljm.openS("ANY", "ANY", "ANY")
info = ljm.getHandleInfo(handle)
print(f"✅ LabJack connecté (Serial: {info[2]})")

# 2. Initialisation de la classe
labjack = T7_SiC(handle)
labjack.mesure_mode(False)
labjack.set_gate_voltage(0)
labjack.current_obj = 0.1
timesdef,currentsdef,sucessdef = labjack.stabilise(timeout=25,tolerance=0.005)
labjack.set_gate_voltage(0)
labjack.current_gate_voltage = 0
time.sleep(1)
times0,currents0,sucess0 = labjack.stabilise(kp=1,ki=0.5,timeout=25,tolerance=0.005)
labjack.set_gate_voltage(0)
labjack.current_gate_voltage = 0
time.sleep(1)
times1,currens1,sucess1 = labjack.stabilise(kp=2,ki=0.1,timeout=25,tolerance=0.005)
labjack.set_gate_voltage(0)

plt.plot(timesdef,currentsdef,label="Default")
plt.plot(times0,currents0,label="Variant 1")
plt.plot(times1,currens1,label="Variant 2")
plt.hlines(0.1,0,max(times0),linestyles='--',colors='red',label="SetPoint")
plt.xlabel("Temps (s)")
plt.ylabel("Current (A)")
plt.title("SiCFET Current PID stabilisation")
plt.legend()
plt.show()