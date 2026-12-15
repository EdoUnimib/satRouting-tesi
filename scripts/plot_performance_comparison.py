import matplotlib.pyplot as plt
import numpy as np

# ==============================================================================
# DATI DI BENCHMARK ESTRATTI DALLE MISURAZIONI (satRouting)
# Costellazione: Iridium NEXT (80 satelliti)
# Testbed: Intel Core i7-6700 @ 3.40GHz, 4 Cores / 8 Threads, 16 GB DDR4
# ==============================================================================

# Durate simulate
durate_label = ['10 min', '30 min', '60 min (1h)', '120 min (2h)']
sim_minuti = np.array([10, 30, 60, 120])
sim_secondi = sim_minuti * 60

# --- Algoritmo 4.6.1: Edge Disjoint Source Routing with Cost Balancing (Strategia 15 - Centralizzato) ---
t_exec_461 = np.array([46.19, 122.61, 245.87, 408.01])
speedup_461 = sim_secondi / t_exec_461

# --- Algoritmo 4.7.3: Position Guessing with Load Balancing on Saturated Links (Strategia 2 - Decentralizzato) ---
t_exec_473 = np.array([45.47, 126.25, 242.07, 478.73])
speedup_473 = sim_secondi / t_exec_473

# --- Dati Delivery Rate (Algoritmo 4.7.3) ---
punti_delivery_label = ['10 s', '10 min', '30 min', '1 h', '2 h']
delivery_rate_473 = [100.0, 35.56, 34.17, 34.77, 33.80]

# ==============================================================================
# FIGURA 1: CONFRONTO TEMPO DI CALCOLO E FATTORE DI ACCELERAZIONE (2 GRAFICI)
# ==============================================================================
plt.style.use('seaborn-v0_8-whitegrid' if 'seaborn-v0_8-whitegrid' in plt.style.available else 'default')
fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(15, 5.8), dpi=300)

# ----------------- GRAFICO 1: TEMPO REALE DI CALCOLO -----------------
ax1.plot(sim_minuti, t_exec_461, marker='o', markersize=8, color='#1f77b4', linewidth=2.5, label='4.6.1 Centralizzato (Edge Disjoint)')
ax1.plot(sim_minuti, t_exec_473, marker='s', markersize=8, color='#d62728', linewidth=2.5, linestyle='-', label='4.7.3 Decentralizzato (Position Guessing)')

# Trendline ideale O(T)
ax1.plot([0, 120], [0, 480], linestyle=':', color='#7f7f7f', alpha=0.6, label='Trend Lineare O(T)')

# Etichette sui punti
for x, y in zip(sim_minuti, t_exec_461):
    m, s = divmod(int(round(y)), 60)
    ax1.annotate(f'{y:.1f}s\n({m}m {s:02d}s)', (x, y), textcoords='offset points', xytext=(-15, 12), 
                 ha='center', fontsize=8.5, fontweight='bold', color='#1f77b4')

for x, y in zip(sim_minuti, t_exec_473):
    m, s = divmod(int(round(y)), 60)
    ax1.annotate(f'{y:.1f}s\n({m}m {s:02d}s)', (x, y), textcoords='offset points', xytext=(18, -18), 
                 ha='center', fontsize=8.5, fontweight='bold', color='#d62728')

ax1.set_title('Confronto Tempo Reale di Calcolo (T_exec)', fontsize=12, fontweight='bold', pad=12)
ax1.set_xlabel('Durata Simulata (Minuti)', fontsize=10, fontweight='bold')
ax1.set_ylabel('Tempo Reale di Esecuzione (Secondi)', fontsize=10, fontweight='bold')
ax1.set_xlim(0, 130)
ax1.set_ylim(0, 560)
ax1.set_xticks([10, 30, 60, 90, 120])
ax1.legend(loc='upper left', frameon=True, fontsize=9)
ax1.grid(True, linestyle=':', alpha=0.6)

# ----------------- GRAFICO 2: FATTORE DI ACCELERAZIONE (SPEEDUP) -----------------
x = np.arange(len(durate_label))
width = 0.35

rects1 = ax2.bar(x - width/2, speedup_461, width, label='4.6.1 Centralizzato', color='#1f77b4', alpha=0.85, edgecolor='black')
rects2 = ax2.bar(x + width/2, speedup_473, width, label='4.7.3 Decentralizzato', color='#d62728', alpha=0.85, edgecolor='black')

# Valori sulle barre
for rect in rects1:
    h = rect.get_height()
    ax2.text(rect.get_x() + rect.get_width()/2., h + 0.3, f'{h:.2f}x', ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#1f77b4')

for rect in rects2:
    h = rect.get_height()
    ax2.text(rect.get_x() + rect.get_width()/2., h + 0.3, f'{h:.2f}x', ha='center', va='bottom', fontsize=8.5, fontweight='bold', color='#d62728')

ax2.axhline(1.0, color='gray', linestyle='--', linewidth=1, label='Tempo Reale (1.0x)')
ax2.set_title('Fattore di Accelerazione (Speedup = T_sim / T_exec)', fontsize=12, fontweight='bold', pad=12)
ax2.set_xlabel('Durata Simulata', fontsize=10, fontweight='bold')
ax2.set_ylabel('Fattore di Accelerazione (x più veloce)', fontsize=10, fontweight='bold')
ax2.set_xticks(x)
ax2.set_xticklabels(durate_label)
ax2.set_ylim(0, 21)
ax2.legend(loc='upper left', frameon=True, fontsize=9)
ax2.grid(True, linestyle=':', alpha=0.6)

plt.tight_layout()
file_scalabilita = 'confronto_scalabilita_4.6.1_vs_4.7.3.png'
plt.savefig(file_scalabilita)
print(f'Grafico 1 generato con successo: {file_scalabilita}')
plt.close()

# ==============================================================================
# FIGURA 2: CROLLO DEL DELIVERY RATE DOVUTO AGLI HANDOVER (Algoritmo 4.7.3)
# ==============================================================================
fig, ax3 = plt.subplots(figsize=(8, 4.8), dpi=300)

x_pos = np.arange(len(punti_delivery_label))
bars = ax3.bar(x_pos, delivery_rate_473, color=['#2ca02c', '#d62728', '#d62728', '#d62728', '#d62728'], 
               width=0.45, edgecolor='black', alpha=0.85)

for bar, val in zip(bars, delivery_rate_473):
    ax3.text(bar.get_x() + bar.get_width()/2., val + 2, f'{val:.1f}%', ha='center', va='bottom', fontweight='bold', fontsize=9.5)

ax3.axhline(100.0, color='green', linestyle=':', alpha=0.7, label='Consegna Ideale (100%)')
ax3.set_title('Crollo del Delivery Rate all\'Aumentare della Durata (Handover Effect)', fontsize=12, fontweight='bold', pad=12)
ax3.set_xlabel('Durata della Simulazione', fontsize=10, fontweight='bold')
ax3.set_ylabel('Delivery Rate (%)', fontsize=10, fontweight='bold')
ax3.set_xticks(x_pos)
ax3.set_xticklabels(punti_delivery_label)
ax3.set_ylim(0, 115)
ax3.legend(loc='upper right', frameon=True)
ax3.grid(True, linestyle=':', alpha=0.6)

plt.tight_layout()
file_delivery = 'crollo_delivery_rate_handover.png'
plt.savefig(file_delivery)
print(f'Grafico 2 generato con successo: {file_delivery}')
plt.close()
