# Helios Optimizer — Strategy Logic & Mapping

This document describes how the **Helios Optimizer** determines the battery strategy per time step and maps it to Home Battery Control (HBC) sub-strategies.

---

## Strategy Overview & HBC Mapping

| Main Category / Condition | Specific Condition | Helios Strategy | HBC Sub-strategy | Purpose / Explanation |
| :--- | :--- | :--- | :--- | :--- |
| **Unknown** | No strategy defined yet | `Unknown` (`UNK`) | Unknown | No strategy has been defined yet. |
| **Past** | `t < start_index` | `Skipped` (`SKIP`) | n/a | Steps in the past are skipped. Not applicable to HBC. |
| **Discharging** | Discharging for profit at high grid price | `Sell` (`SELL`) | Sell | Discharging the battery and **feeding** power into the grid (at a high price). |
| | Battery SoC above maximum SoC limit | `Discharge` (`DISC`) | Sell | (Forced) discharging of the battery: the State of Charge of the battery is **above** the maximum SoC limit. |
| | Discharging to cover household load (no export) | `Self Consumption` (`NOMA`) | Self-consumption | The battery is **discharging** to cover household consumption (no grid export). |
| **Charging** | Charging from grid at low price | `Buy` (`BUY`) | Charge | Charging the battery and **drawing** power from the grid (at a low price). |
| | Battery SoC below minimum SoC limit | `Charge` (`CHRG`) | Charge | (Forced) charging of the battery: the State of Charge of the battery is **below** the minimum SoC limit. |
| | Charging below max charge limit + exporting excess | `Limited Charge` (`LIM`) | Charge PV | Limited charge with solar: the battery is charging (but **less than the maximum** charge limit) and the remaining energy is exported to the grid for a profit. |
| | Charging with solar power only | `Solar Charge` (`SOL`) | Charge PV | Charge with solar only: the battery is charging with solar power, exporting to the grid only when the maximum charge limit of the battery is reached. |
| | Charging with solar, zero grid import/export | `Self Consumption` (`NOMA`/`NOMB`) | Self-consumption | The battery is charging with solar power. Nothing is exported to or imported from the grid. |
| **Grid & SoC States** | Battery empty (`battery_low`), solar surplus expected | `Zero Export` (`NOMCS`) | Charge PV | **Discharge is disabled** (charge with surplus solar power). |
| | Battery empty (`battery_low`), no solar expected | `Zero Export` (`NOMCN`) | Charge PV | **Discharge is disabled** (no solar power expected). |
| | Battery full (`battery_high`), discharging for load | `Zero Import` (`NOMD`) | Zero import | **Charge is disabled** (discharge to cover household consumption). |
| | Intentionally disabled by optimizer (peak shaving allowed) | `Standby` (`STBY`) | Standby / peak shave | Battery intentionally **disabled**. Using grid power is currently cheaper (it is more efficient to use or sell the battery energy at a later moment). |
| | Battery empty (`battery_low`), no grid activity expected | `Zero Export` (`NOMCZ`) | Charge PV | **Discharge is disabled** (no grid activity expected). |
| | Battery full (`battery_high`), no grid activity expected | `Zero Import` (`NOMDZ`) | Zero import | **Charge is disabled** (no grid activity expected). |
| | Battery normal, no grid activity expected | `Self Consumption` (`NOMBZ`) | Self-consumption | **Battery enabled** (no grid activity expected). |
| **Stopped / Fallbacks** | All battery activity disabled (not used yet) | `Stopped` (`STOP`) | Force Stop | All battery activity is disabled (including peak shaving). |
| | Optimizer model has no feasible solution | `Infeasible` (`INF`) | Self-consumption | Fallback to self-consumption when infeasible. Limitation(s) of the optimizer model prevent it from finding a solution; try adapting grid and/or battery limits. |
| | Solver/processing error or invalid input parameters | `Error` (`ERR`) | Self-consumption | Fallback to self-consumption on optimizer error. Check the solver message and resolve invalid inputs or runtime errors. |

---

## Detailed Explanation per Section

### 1. Unknown & Historical Steps (`UNK`, `SKIP`)
* **`Unknown` (`Unknown`):** Used before any strategy has been assigned.
* **`Skipped` (`n/a`):** Applied to steps already in the past (`t < start_index`) so no active strategy is calculated for elapsed intervals.

### 2. Battery Discharging (`SELL`, `DISC`, `NOMA`)
* **`Sell` (`Sell`):** Discharges the battery to export energy to the grid when prices make selling attractive.
* **`Discharge` (`Sell`):** Forces discharge when battery State of Charge exceeds the maximum SoC limit.
* **`Self Consumption` (`Self-consumption`):** Discharges to cover local household demand without exporting power to the grid.

### 3. Battery Charging (`BUY`, `CHRG`, `LIM`, `SOL`, `NOMB`)
* **`Buy` (`Charge`):** Draws power from the grid to charge the battery during low-price periods (e.g., for later use or sale).
* **`Charge` (`Charge`):** Forces charging when battery State of Charge drops below the minimum SoC limit.
* **`Limited Charge` (`Charge PV`):** Charges below the maximum charge limit while exporting remaining surplus for profit.
* **`Solar Charge` (`Charge PV`):** Charges using solar power, only exporting to the grid once the maximum charge limit is reached.
* **`Self Consumption` (`Self-consumption`):** Charges with solar power while keeping net grid import and export at zero.

### 4. Limit & Standby States (`NOMCS`, `NOMCN`, `NOMD`, `STBY`, `NOMCZ`, `NOMDZ`, `NOMBZ`)
* **`Zero Export` (`Charge PV`):** Discharging is disabled because the battery is empty; solar/zero-export behavior applies depending on expected solar and grid activity.
* **`Zero Import` (`Zero import`):** Charging is disabled because the battery is full; discharging covers household demand without importing from the grid.
* **`Standby` (`Standby / peak shave`):** Intentionally keeps battery charging/discharging idle when grid usage is more economical .
* **`Self Consumption` (`NOMBZ`):** Battery remains enabled in self-consumption mode when no grid activity is expected and SoC is in its normal range.

### 5. Stopped & Fallback States (`STOP`, `INF`, `ERR`)
* **`Stopped` (`STOP`):** Disables all battery activity, including peak shaving (not yet used in the optimizer).
* **`Infeasible` (`INF`):** Triggered when constraints prevent a valid optimization solution; falls back to self-consumption while grid/battery limits should be reviewed.
* **`Error` (`ERR`):** Triggered when the optimizer encounters an error or invalid input parameters; falls back to self-consumption while you inspect the solver message.