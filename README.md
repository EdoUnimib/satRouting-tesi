# `satRouting` — Versione Tesi (Fix Handover e Benchmark)

Repository del lavoro di tesi triennale in Informatica (Università degli Studi di Milano-Bicocca – DISCo), contenente la versione aggiornata del simulatore **`satRouting`** e i benchmark raccolti su costellazione **Iridium NEXT** (`66` satelliti, 4 Ground Station, traffico `10 Gbps`, aggiornamento ogni `10 s`).

---

## Struttura della Repository

```text
satRouting/
├── simulator/                 # Codice sorgente del simulatore (versione corretta)
├── traffic_matrix_generator/  # Microservizio Flask per la matrice di traffico
├── data/                      # File TLE Iridium NEXT e configurazioni
├── scripts/                   # Script per eseguire i benchmark, il profiling e generare i grafici
├── benchmarks/
│   ├── pre_fix/               # Risultati e grafici raccolti prima del fix
│   └── post_fix/              # Risultati e grafico comparativo dopo il fix
├── Dockerfile / docker-compose.yml
└── DEPLOYMENT.md
```

### Branch disponibili
- **`main`** / **`fix/handover-rerouting`**: versione corretta e ordinata del simulatore con i nuovi benchmark.
- **`pre-fix-handover`**: versione salvata *prima* del fix, utile per confrontare i risultati.

---

## Il Fix su `satRouting` (in breve)

### Il problema osservato
Durante i test su Iridium NEXT è emerso un comportamento anomalo:
- su simulazioni brevi da **10 s** (senza aggiornamenti della topologia), il *delivery rate* inter-città era alto (`87% – 98%`);
- già a **30–60 s** scendeva al `29% – 44%` (con quasi tutte le tratte ferme a `20 s` di consegna su `60 s`);
- su durate lunghe (**600 s – 7200 s**) crollava all'**`1% – 5%`**, mentre solo il traffico locale (sulla stessa Ground Station) restava al `100%`.

A differenza di StarPerf, LEOCraft e Hypatia (che sono simulatori *snapshot-based*), `satRouting` apre un unico flusso continuo all'inizio (`t = 0`) e lo chiude alla fine (`t = SIMULATION_DURATION`). Il problema nasceva principalmente da due difetti:

1. **Quando un collegamento cambiava, il flusso moriva per sempre (`satellite.py`):** ogni `10 s` i satelliti si spostano e cambiano i vicini a cui sono collegati. In `add_link()`, `remove_link()` e `_update_gs_link()`, ogni volta che un link cambiava o veniva spento, i flussi in transito venivano chiusi e segnati come persi (`LINK_CONGESTED`) senza alcun meccanismo di reinstradamento. Un flusso colpito a `t = 20 s` restava quindi fermo come *dropped* fino alla fine della simulazione.
2. **Operazioni di aggiornamento nell'ordine sbagliato (`environment.py`, `link.py`):** ogni `10 s`, `topology_builder()` faceva cambiare satellite alle stazioni a terra *prima* di aggiornare i collegamenti tra satelliti e il grafo della rete (`main_graph`). In questo modo i flussi finivano su link vecchi che venivano scollegati subito dopo. Inoltre, alla ricostruzione del grafo la banda di tutti i link veniva riportata a `1 Gbps` anche se c'erano già altri flussi sopra, e `Link.close_flow()` non restituiva la banda liberata al grafo.

### Le modifiche principali
Sono stati aggiornati 6 file in `simulator/` (`environment.py`, `link.py`, `satellite.py`, `ground_station.py`, `traffic_generator.py`, `header_builder.py`) introducendo due idee semplici:

- **Tracciamento dei flussi attivi:** ogni Ground Station mantiene ora un dizionario `active_logical_flows` con i flussi attivi (registrati all'avvio da `TrafficGenerator` / `HeaderBuilder` e rimossi a fine simulazione). Così il simulatore distingue chiaramente *cosa* la stazione deve trasmettere nel tempo da *come* quel flusso è instradato in ogni intervallo.
- **Aggiornamento ordinato in 7 passaggi (`topology_builder()`):** ogni `10 s` il simulatore esegue in sequenza:
  1. aggiorna le posizioni di tutti i satelliti;
  2. aggiorna i collegamenti tra satelliti (ISL) ordinandoli per distanza e segna gli ID dei flussi interrotti;
  3. aggiorna i collegamenti con le stazioni a terra, scollegando solo le città effettivamente uscite dalla copertura;
  4. esegue l'handover delle stazioni a terra verso il satellite operativo più vicino e segna i loro flussi come "da reinstradare";
  5. chiude in modo pulito tutti i flussi interrotti (o rimasti in stato *dropped*);
  6. ricostruisce il grafo usando la banda libera reale di ogni link (tenendo conto dei flussi rimasti attivi);
  7. riapre sulla nuova topologia tutti i flussi chiusi al passo 5.

---

## Risultati: Prima vs Dopo il Fix

![Confronto Prima vs Dopo il Fix](benchmarks/post_fix/confronto_prima_vs_dopo_fix.png)

Su tutte e **16 le simulazioni** (`60 s`, `600 s`, `3600 s`, `7200 s` sui 4 algoritmi con *load balancing*, fino a **83 handover** reali), il *delivery rate* inter-città rimane stabilmente tra il **`92.4%` e il `99.2%`** (contro l'**`1.6% – 3.5%`** pre-fix sulle lunghe durate), i conti tornano esattamente (`Sent = Received + Lost`) e a fine simulazione restano `0` flussi appesi.

I dati completi sono disponibili in [`benchmarks/post_fix/benchmark_satrouting_postfix_riassunto.csv`](benchmarks/post_fix/benchmark_satrouting_postfix_riassunto.csv).

---

## Come Avviare una Simulazione

### 1. Avvia il servizio per la matrice di traffico *(terminale 1)*
```bash
cd traffic_matrix_generator
python -m flask --app traffic_matrix_generator_svc run --host=127.0.0.1 --port=8001
```

### 2. Lancia il simulatore *(terminale 2)*
```bash
# Esempio: strategia 4.7.7 (-s 6), 60 secondi, traffico 10 Gbps, Iridium NEXT
python simulator/main.py -s 6 -d 60 -t 10 -i 0 --sat-file data/iridium.tle
```

Codici delle 4 strategie principali:
- `-s 14` → **4.6** (`NODE_DISJOINT_SOURCE_ROUTING_LB_ON_SATURATED_LINK`)
- `-s 15` → **4.6.1** (`EDGE_DISJOINT_SOURCE_ROUTING_COST_BALANCING`)
- `-s 2` → **4.7.3** (`POSITION_GUESSING_LB_ON_SATURATED_LINK`)
- `-s 6` → **4.7.7** (`POSITION_SHARING_PROGRESSIVE_LB`)

### 3. Rieseguire tutti i 16 benchmark in automatico
Con il servizio sulla porta `8001` attivo:
```bash
python scripts/run_postfix_benchmarks.py
python scripts/plot_prima_vs_dopo.py
```
