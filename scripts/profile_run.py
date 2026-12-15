import sys
import os
import time
import threading
import ctypes
from ctypes import wintypes

class PROCESS_MEMORY_COUNTERS_EX(ctypes.Structure):
    _fields_ = [
        ('cb', wintypes.DWORD),
        ('PageFaultCount', wintypes.DWORD),
        ('PeakWorkingSetSize', ctypes.c_size_t),
        ('WorkingSetSize', ctypes.c_size_t),
        ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
        ('QuotaPagedPoolUsage', ctypes.c_size_t),
        ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
        ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
        ('PagefileUsage', ctypes.c_size_t),
        ('PeakPagefileUsage', ctypes.c_size_t),
        ('PrivateUsage', ctypes.c_size_t),
    ]

psapi = ctypes.windll.psapi
kernel32 = ctypes.windll.kernel32
psapi.GetProcessMemoryInfo.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESS_MEMORY_COUNTERS_EX), wintypes.DWORD]
psapi.GetProcessMemoryInfo.restype = wintypes.BOOL
hProc = kernel32.GetCurrentProcess()

def get_ram_usage():
    pmc = PROCESS_MEMORY_COUNTERS_EX()
    pmc.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS_EX)
    psapi.GetProcessMemoryInfo(hProc, ctypes.byref(pmc), pmc.cb)
    return pmc.WorkingSetSize / (1024 * 1024), pmc.PeakWorkingSetSize / (1024 * 1024)

def main():
    current_dir = os.path.dirname(os.path.abspath(__file__))
    satrouting_root = os.path.dirname(current_dir)
    simulator_dir = os.path.join(satrouting_root, 'simulator')
    
    if simulator_dir not in sys.path:
        sys.path.insert(0, simulator_dir)
    if satrouting_root not in sys.path:
        sys.path.insert(0, satrouting_root)

    samples = []
    stop_event = threading.Event()

    def sampler():
        while not stop_event.is_set():
            cur, peak = get_ram_usage()
            samples.append(cur)
            time.sleep(0.5)

    sampler_thread = threading.Thread(target=sampler, daemon=True)
    sampler_thread.start()

    t_wall_0 = time.perf_counter()
    t_cpu_0 = time.process_time()

    import main as sim_main
    try:
        sim_main.main()
    finally:
        t_wall = time.perf_counter() - t_wall_0
        t_cpu = time.process_time() - t_cpu_0
        stop_event.set()
        sampler_thread.join(timeout=1.0)

    final_cur, final_peak = get_ram_usage()
    avg_ram = sum(samples) / len(samples) if samples else final_cur
    max_ram = max(samples) if samples else final_peak
    cpu_percent = (t_cpu / t_wall) * 100 if t_wall > 0 else 0

    box = f"""
==============================================================
         PROFILING COMPLETO RISORSE (satRouting)
==============================================================
Tempo Reale (Wall-Clock):  {t_wall:.2f} secondi ({int(t_wall//60)}m {int(t_wall%60):02d}s)
Tempo CPU effettivo:       {t_cpu:.2f} secondi
Utilizzo Core CPU:         {cpu_percent:.1f}% (saturazione 1 core logico)
RAM Media a regime:        {avg_ram:.2f} MB
RAM di Picco (Peak RAM):   {final_peak:.2f} MB
==============================================================
"""
    # Scrivi sia su stdout (che va nel file di log) sia su stderr (che appare a video nel terminale)
    sys.stdout.write(box + "\n")
    sys.stdout.flush()
    try:
        sys.__stderr__.write(box + "\n")
        sys.__stderr__.flush()
    except Exception:
        pass

if __name__ == '__main__':
    main()
