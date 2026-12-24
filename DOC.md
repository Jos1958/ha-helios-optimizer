# Helios Optimizer - Documentation
[Readme](README.md) - **Documentation** - [Why LP](docs/WHY.md) - [Strategy](docs/STRATEGY.md) - [FAQ](docs/FAQ.md) - [Install](INSTALL.md) - [Release Notes](RELEASE_NOTES.md) - [License](LICENSE "GitHub Docs")
<br>![Helios Optimizer](images/HeliosOptimizerBanner.jpeg)

## Table of Content
- [Intro](#intro)
- [Overview](#overview)
- [Why use a Linear Programming Model](#why-use-a-linear-programming-model)
- [Description](#description)
- [How It Works: The Energy Model](#how-it-works-the-energy-model)
- [How Helios selects a Strategy](#how-helios-selects-a-strategy)
- [Execution and Architecture](#execution-and-architecture)
- [Helios Dashboard (Input and Output)](#helios-dashboard-input-and-output)
- [Input Parameters](#input-parameters)
  - [Optimization Parameters](#optimization-parameters)
  - [Advanced Parameters](#advanced-parameters)
  - [Battery Parameters](#battery-parameters)
  - [Why a Horizon of 48 hours and a SoC Target](#why-a-horizon-of-48-hours-and-a-soc-target)
  - [Derived Parameters](#derived-parameters)
  - [HBC Settings](#hbc-settings)
- [Output](#output)
  - [Results Summary](#results-summary)
  - [Actuals for Current Step](#actuals-for-current-step)
  - [Prices and Strategy Graph](#prices-and-strategy-graph)
  - [Optimal Energy Plan Graph](#optimal-energy-plan-graph)
  - [Optimal Energy Plan Table](#optimal-energy-plan-table)
- [Insight Details](#insight-details)
  - [Optimization State](#optimization-state)
  - [Solar and Battery Information](#solar-and-battery-information)
  - [Optimization Run](#optimization-run)
  - [Energy Plan Totals](#energy-plan-totals)
- [Price Calculations](#price-calculations)  
- [Array Operations](#array-operations)  
- [Solar Forecast Configuration](#solar-forecast-configuration)
- [Fuse Box Limits](#fuse-box-limits)
- [Install Helios Optimizer](#install-helios-optimizer)
- [Upgrade Helios Optimizer](#upgrade-helios-optimizer)
- [Remove Helios Optimizer](#remove-helios-optimizer)
- [Frequently Asked Questions (FAQ)](#frequently-asked-questions-faq)
- [Release Notes](#release-notes)
- [License](#license)

## Intro
The **HELIOS Optimizer Service** is a **H**ome **A**ssistant **PyScript** application designed to 
calculate an **Optimal Energy Plan** for your house for typically 2 days.

To find the financially **Optimal** Energy Management **Strategy** for charging, discharging and solar production,
it looks at dynamic electricity prices, solar forecasts, battery storage and expected household energy usage.

For **each step** (of an hour or 15 minutes) it will determine the best **Battery Strategy**
(**Sell**/Discharge, **Charge**/Buy, **Charge PV**, **Self-consumption (NOM)**, **Zero import** or **Standby**).
It will take into account: energy import and export prices, maximum and minimum state of charge (SoC) of the battery, target SoC at the end of the optimization period,
efficiency of battery charging and discharging, prediction of the solar production during the day(s) and the energy usage distribution over the day.
It calculates for each step the costs for import, export and battery discharging and searchs very quickly
for a solution with the minimum total cost for all steps while respecting all restrictions specified.
A typical optimization period/horizon is from the current time today to the end of the day tomorrow.
The Helios Optimizer will run again every 15 minutes so it will adapt automatically to changing circumstances 
(e.g. different battery SoC due to actual house usage and solar production).

Two **graphs** are provided that give an insight in the selected strategies per step, the battery state of charge and the power usage.
Use the documentation **links** above each section to get more details (as described below) about the inputs and results.

An **important observation** is that Helios Optimizer calculates an Energy Plan 
but does **not** directly interface with your devices (Batteries and Solar Invertors)!
It does provide an interface with **Home Battery Control (HBC)** and includes a **Node-Red** *Helios Strategy Flow* to connect
the Helios Energy Plan with the HBC Battery Management. 
As a result all rules that you define in HBC 
(e.g. SoC Min/Max, Max Power, Peak shaving, Battery Balancing) will always be followed.
The NR Helios Strategy will just read the Helios Strategy and will activate the related HBC Sub-Strategy.
Please be aware that due to a restriction in HBC the charging and discharging in HBC is always at maximum power
which may not always be equal to the optimal power level calculated by Helios Optimizer.
Initially the Battery parameters for Maximum Power and SoC Minimum and Maximum will be copied 
from HBC but it you change these afterward you need to adapt the Helios Input parameters aswell.
Battery SoC and Capacity (Maximum Energy) will be automatically taken from HBC settings.

The optimization is based on a **Mathematical Model** and uses **Linear Programming** to determine the **Optimal Energy Plan**. 
The Model uses **SciPy**, a Python Scientific Computing Library, to solve the linear programming calculations.

The Helios Optimizer Dashboard has the following tabs:
- Helios Controls (Home Page with the Start button and a Results Summary)
- Helios Detailed Results (Graphs with Prices, Strategy and Power levels)
- Helios Plan Table (Optimal Energy Plan Table with a row per optimization step)
- Helios Parameters (Configuration of the Optimization Model with the Input Parameters and Derived Parameters)
- Helios History (History of some of the important Helios and HBC entities)
Some of the tabs will have more content when the "Insights Mode" is enabled.
<br>Warning: Earlier versions (<= v0.9.8) of Helios had only 2 tabs and the documentation has not yet been fully adapted.

## Overview
![Helios Optimizer Overview Picture](images/HeliosOverview.jpeg)

## Why use a Linear Programming Model
See [Why use Linear Programming?](WHY.md#why-use-lp-en) or [Waarom Lineair Programmeren gebruiken?](WHY.md#waarom-lp-gebruiken-nl).

If you want to know more about the formulas used in the model and you can read dutch see: 
[Optimale Energie Plan met LP](https://github.com/Jos1958/ha-helios-optimizer/blob/main/docs/OptimaleEnergiePlan_LP.md)

## How Helios selects a Strategy
See [Helios Optimizer - Battery Strategy Selection](docs/STRATEGY.md) for an explanation. 

## Description
Helios calculates an optimized energy plan for a specified horizon (typically 2 days)
by finding the optimal power setpoints (for battery charge/discharge, grid import/export and solar production) for each step in the optimization period.
The most important optimization rule defines that the Total Power Supply (Discharge, Import and Solar Production) and the Total Power Demand (Charge, Export and House Usage) must be equal in each step.
The Battery State of Charge (SOC) will be kept between the Minimum and the Maximum SOC Percentages in each step and at the end of the optimization period above the Target SOC.
In addition the model will keep the Charge/Discharging Power below the Battery Charge/Discharge Limit values and the Import/Export Power below the Maximum Grid Import/Export values.
Solar Production will be equal to the Solar Forecast unless the Solar Inverter can be Modulated (Dimmed) or Turned On and Off.
 
The planning horizon is defined by the number of steps and the step duration in minutes.
For example: 48 steps of 60 minutes or 192 steps of 15 minutes both optimize a 2-day period.
 
Grid Import and Export Prices, Solar Energy Forecast and House Energy Forecasts are needed as Input Arrays, containing values for every step in the period.
HBC Price Data can be used as an alternative source for the Import and Export Price arrays.
House Daily Usage and Distribution can be provided as an alternative source for the House Energy Forecast array.
 
Total Energy Cost is the sum of energy costs per step (calculated for Grid Import and Export Power).
To compensate for battery depreciation cost a discharge (default 0.01 euro) and charge cost (default 0.00) is included in the Total Energy Cost.
A cost for charging and/or discharging will also prevent the model from charging and discharging at the same time.
The optimizer aims to MINIMIZE the Total Energy Cost over the entire horizon.
Note: Negative costs may occur when exporting energy to the grid or during negative import prices.
 
Note: Without a battery or deferrable loads, optimization opportunities are limited
since a strict power balance between consumption, import, and export must be met in each step.
 
The optimization horizon always starts today (and optionally extends to the following days).
By default (with a start step of 0), the active start step is calculated based on the current time.
Optionally, a specific start step can be defined (e.g., step 1 to start at 00:00) but this is mainly meant for (regression) testing.
All input arrays must start at 00:00 today so the optimizer can align prices and forecasts correctly.
Again for (regression) testing purposes a specific optimizer timestamp can be provided that runs the optimizer for a specific date and time (instead of for the current date and time).
 
The resulting Optimized Energy Plan determines the active strategy for the current step
(e.g., NOM, Buy, Sell, Charge, Discharge, Disabled) and provides real-time setpoints
to steer the Battery Charge/Discharge, the Solar Production and (in the future) the Deferrable Loads.

### How It Works: The Energy Model
At the core of the optimizer is a physical and financial Energy Model. For each discrete time step in the optimization period (e.g., 15-minute or 1-hour intervals over 24–48 hours), the model solves a system of linear equations and constraints:
- **Energy Balance:** Ensures that at every time step, Total Power Supply (Grid Import + PV Production + Battery Discharge) equals Total Power Demand (House Load + Grid Export + Battery Charge), accounting for round-trip efficiency (RTE) of the battery.
- **Objective Function:** Minimizes net **Energy Costs** (or maximizes financial return) over the entire horizon, taking into account Dynamic Import and Export Prices, Battery Capacity and Grid and Battery Power limits.
- **Optimal Variables:** Output values are generated for Target Battery Strategy with Charge/Discharge Power and an optional PV Strategy (Modulating/Dimming or On/Off) Strategy for each step.

### Execution and Architecture
The current version runs as a PyScript Service installed in your pyscript/ folder. Pure Python modules are in the pyscript/helios_python folder.
For maximum performance, the calculation (including LinProg) runs asynchronously in a native Python thread, 
computing a full 48-hour plan in under 500ms without blocking Home Assistant.
Testing is done on a Home Assistant Operating System (HAOS) Mini-PC (with NUC: Intel Celeron J4105 CPU @ 1.50Ghz, 8Gb, SSD: 512Gb).
Feedback on the performance on other Home Assistant Environments is welcome.

**Important Note on Hardware Control**:
HELIOS Optimizer acts purely as the **Planning and Decision Engine**. 
It does **not** communicate **directly** with your Inverters, Batteries, or Smart Meters. 
Instead, it exposes Target State and Power Values back to Home Assistant. 
Physical control of hardware—such as setting charge/discharge rates or managing safety limits—is handled 
by external automation frameworks like **House Battery Control (HBC)**, **Node-RED** flows or other Home Assistant integrations.
To maintain high performance the model aggregates all available battery storage 
into a single virtual battery with combined total capacity (kWh), maximum charge/discharge rates (kW), and average round-trip efficiency.
Individual battery management—such as balancing states of charge (SoC) or routing power between multiple physical batteries 
(e.g., dual Marstek Venus units)—is offloaded to the execution layer (HBC or custom automations), 
which receives the total target power from Helios and distributes it across the physical units.

**Future releases** will migrate the PyScript architecture into a standalone Home Assistant Custom Component.

## Helios Dashboard (Input and Output)
![Helios Calculator](images/HeliosDashboard.jpeg)
At the top of the dashboard a short **Overview** of the Optimizer Results is displayed. 
Below that are the **Input Parameters** and more **Detailed Results** of the calculated Optimized Energy Plan (e.g. Status Blocks, Graph and Table).
The **Helios Optimizer Service** will typically run every **quarter** of an hour 
and can be **manually** started with the green **Start Helios** button.<br>

## Input Parameters

### Optimization Parameters
- **Step Size:** Size of Each Step in Minutes (Use 15, 30 or 60 minutes)

- **Max Grid Import:** Maximum Grid Import Power in kW (=kVA)
  <br>This is the Import limit for your **fuse box** (all phases together) and **not** directly related to the battery charge limit.
  See [Fuse Box Limits](#fuse-box-limits) for common connections and their power capacity
  <br>**Warning:** A low maximum grid import (or export) value can make the energy plan infeasible 
  since a power balance must always be maintained by the model and the model can never exceed this value.
  However in case a capacity charges you may want to keep this limit at a lower level (peak shaving).

- **Max Grid Export:** Maximum Grid Export Power in kW (=kVA)
  <br>This is the Export limit for your **fuse box** (all phases together) and **not** directly related to the battery discharge limit.

- **House Daily Usage (Average):** Average Daily Energy Usage in the House (kWh)
  <br>In the future the House Energy Usage will be retrieved from history data but at the moment you need to make an estimate for the average energy usage in the house. 
  <br>See the advanced parameters section if you want to change the distribution of the daily usage over the day.
  <br>Large energy users (EV, WP and Boiler) will be optimized separately in the future and will have to be excluded from the house usage but for now you may want to **include** them in the house usage. 
  <br>**House Usage** (kWh) = Grid Import - Grid Export + Battery Daily Discharge - Battery Charge + Solar Production (all in kWh per Day)
  <br>**Warning:** This is NOT the energy retrieved from the Grid!

- **Solar Mode:** Solar Panel Inverter Mode 
  - All: Solar Production Energy in a step is equal to the Solar Forecast Energy for the step
  - Modulating: Solar Production can be from Zero (0kWh) to the Solar Forecast Energy for the step
  - Binary: Solar Production can be ON (=Solar Forecast Energy) or OFF (0kWh) for the step
  - Disabled: Solar Production Disabled (0kWh) in each step

- **Solar Forecast Source:**
  - **Solcast Integration**: Use this option if you have the Solcast Integration installed and configured.
  <br>Helios will retrieve the Solar Forecast Array using a service (Query Forecast Data) provided by the Solcast Integration!
  - **Forecast.Solar Integration** (**Default**): Use this option if you have the Forecast.Solar Integration installed and configured.
  <br>Helios will retrieve the Solar Forecast Array using a service provided by the Forecast.Solar Integration!
  - **Forecast.Solar REST api** (Alternative): Use this option if you want to retrieve the Solar Forecast Array directly from the internet using a REST api.
  <br>See [Solar Forecast Configuration](#solar-forecast-configuration) for more information.

### Advanced Parameters
The **advanced parameters** of the Helios Optimizer are only needed in **specific** situations 
(e.g. Regression Testing, Specific House Demand, Different Price Data and Energy Provider or Net Metering/Salderingsregeling 2026).
<br>Enable the **'Helios Insight Mode'** to make the advanced parameters visible using the **Helios Insight Mode** button at the top of the page.
The insight mode will also make some additional (debug and trace) information available that is only needed in case you want to report a problem with the Helios Optimizer.

- **Days:** Optimization Horizon (0=Disabled, 1=Today, 2=Today and Tomorrow, 3..7 Days)
  
  **Advised Horizon:** Use an Optimization Period/Horizon of **2 Days** unless you have very specific reasons for a different value.
  <br>For example 2 Days with a step size of *60 minutes* for 48 steps or 2 Days with a step size of *15 minutes* for 192 steps.
  <br>The optimization model performs best with a 2-day horizon because it begins modeling from the current time of day. 
  Since optimization starts immediately, a 1-day horizon initiated at 22:00 would only cover a 2-hour window, which is rarely useful.
  <br>See for details [Why a 48 hours horizon and a SoC Target](#why-a-horizon-of-48-hours-and-a-soc-target).
  
  **Long Horizons:** A 3-7 day optimization horizon can be selected and will limit the effect of a SoC-Target value since this value is only applicable at the **end** of the horizon.
  Use these higher optimization horizons mainly for simulation and evaluation of the Soc-Target.
  For day-to-day operation the advised 2 days horizon should be used.  
  Please note that solar forecast will usually only be available (and reliable) for a maximum of two days so a longer optimization period may not be very usefull.
  The optimizer will automatically extend the available forecast with the data of the last available day in the forecast.
  **Warning:** The processing time of the model may increase exponential since the number of variables increases. 
  Reduce the optimization period when the runtime or Home Assistant system performance becomes a problem.
  In addition the apex-graphs on the Helios Dashboard will only show 2 days of results (you may change this yourself in the graph definition when desired).

- **Start Step:** Start the Optimization in the specified step (0..Steps). 

  **Advised Start Step:** Typically use a value of **Zero** (0) since this will allow the Optimization to determine the start step **automatically** based on the current time!
  All steps prior to the Start Step are **Skipped**. Therefore starting at the **current** time (by setting the start step to 0) is the logical choice to begin the optimization.
  <br>Other Start Step values are **only** to be used for (Regression) **Testing** or Simulation Runs of the Optimizer!

- **House Daily Usage Distribution (24 Hours):** 
  <br>How is the energy usage spread over the day (an array of 24 values, 1 value for each hour of the day).
  <br>Each value represents only the relative energy usage for a specific hour during the day and not the exact energy usage.
  <br>If you specify 1 for the first hour (00:00-01:00) and 3 for the 7th hour (06:00-07:00) this only means that you are using 3x times more energy in the 7th hour.
  <br>Remark: The sum of the 24 numbers does not have to be the same as the daily usage.

-- **Optimizer Price Interface:** Determines if multiple prices can be retrieved from the HBC(+) Source Price Data.
The default interface is **HBC** which means that 3 prices ('price' (import), 'sell' (export) and 'market') can be used from the Source Price Data.
<br>Typically use **HBC** as interface since this will work when only one price is available (for HBC or HBC+ without Grid Clock) 
and when 3 prices are available (for HBC+ with Grid Clock).
If only one price is available in the Source Price Data then Helios will always automatically calculate/derive the other prices using its internal provider profiles.
<br>Use **HBC-Legacy** if you want to use only one price (from the 'price' field) in the Source Price Data and have Helios calculate/derive the other prices using its internal provider profiles.

- **Price Type used in HBC:** Specify which Price Type is used for the **Tarif Data Source** in HBC.
  <br>Helios will derive the other prices from the **HBC Dynamic Price Data** and needs to now which Price Type is used in HBC.
  - **Import** Prices (**Default**): Price applicable for importing energy from the grid (ct/kWh) 
  - **Export** Prices: Price applicable for exporting energy from the grid (ct/kWh) 
  - **Market** Prices: Import and Export Prices are based on (calculated from) the Market Price which is a basic price without taxes, provider markup etc..

- **Price Data Provider:** Specify which Source Provider has been used to retrieve the HBC Price Data.
The default value will be the **'HBC Data Source'** as selected in HBC for the **Tarif Data Source** but you may want to manually overwrite the Source (Data) Provider.

- **Energy Provider (Contract):** Specify which Target Provider you want to use to calculated the prices for the Optimizer.
The default value will be the **'HBC Data Source'** as selected in HBC for the **Tarif Data Source** but you may want to manually overwrite the Target (Energy) Provider.
If you are using a Generic Data Provider in HBC (with marketing prices) then you **must** adapt the **Energy Provider** since otherwise
you will have import and export prices without Energy Tax, VAT and Provider Markups. 
Use your Country if your own provider is not available in the list.
Use the Custom Provider if your own provider and country are not available or when the resulting prices are incorrect.
In the near future the settings (energy tax, vat, markups and loss factors) of the Custom Provider will be customizable. 
<br>See the [Frequenty Asked Questions](docs/FAQ.md) for a discussion about '**Prices** in Helios Optimizer are **not correct**'.

- **Important** information when you are using **HBC+ with Grid Clock Prices**: 
HBC only has a single price (usually the import) price available.
However when you are using Grid Clock Prices in HBC+ then export (sell) and market prices will be available in HBC+ (from release 1.3 and higher).
These additional prices are also stored in the **HBC Dynamic Price Data** and can be picked up by Helios directly.
No further conversion is required in Helios and the Price Type and Price and Energy Provider values are not relevant anymore.

- **Net Metering (Saldering 2026):** By Enabling Net Metering the Export Prices will include Energy Tax (this is only sensible as long as the Net Metering is applicable in the Netherlands, obsolete starting 2027)
  
### Battery Parameters
- **Battery Enabled:** Enabled or Disabled Batteries, when disabled the battery will not be used by optimizer

- **Battery SoC Target:** Target Battery State of Charge Level at the END of the optimization period.
  <br>Pick a reasonable target percentage (40%-50%) that is needed at the end of a two day optimization period.
  <br>This value is only valid for the end of the optimization period (not for the end of the first day) and will 
  make sure that the optimizer does not empty your battery to maximize the profit.

- **Battery SoC Min:** Minimum Battery State of Charge Level which is valid at EACH step  

- **Battery SoC Max:** Maximum Battery State of Charge Level which is valid at EACH step  

- **Battery Charge Limit:** Maximum Power that can be used to Charge the Battery or Batteries (Limit applies to **all** batteries together)

- **Battery Charge Limit:** Maximum Power that can be used to Discharge the Battery or Batteries (Limit applies to **all** batteries together)

- **Battery Discharge Limit:** Maximum Discharge Limit for **all** of the batteries together

- **Battery Charge Efficiency:** Efficiency Factor for Charging the Battery
  <br>This factor 0.70-1.00) determines how much energy is lost while charging the battery.
  <br>For example: 4kWh is sent to the battery, charge factor of 0.9, SOC is increased with 3.60kWh (=0.9 x 4kWh).

- **Battery Discharge Efficiency:** Efficiency Factor for Discharging the Battery
  <br>This factor 0.70-1.00) determines how much energy is lost while discharging the battery.
  <br>For example: 4kWh is retrieved from the battery, discharge factor of 0.9, SOC is decreased with 4.44kWh (=4kWh / 0.9).
  <br>**Remark:** Round Trip Efficiency (**RTE**) is Charge Efficiency * Discharge Efficiency (e.g. RTE of 0.81 = 0.9 x 0.9)

### Why a horizon of 48 hours and a SoC Target
When running an Energy Optimization Model it is important to use a least a **48-hour horizon**
and a **State of Charge (SoC) Target** for several mathematical and operational reasons:

1. **Mathematical Boundary Conditions (Preventing Edge Effects):**
A linear programming (LP) solver optimizes decisions across a finite time window (48 hours). 
Because the solver's world abruptly ends at hour 48, it suffers from a "finite horizon effect" at the edge of the window:
Without a terminal SoC target, the optimizer treats the final hour of the period as the absolute end of the battery's lifecycle.
To maximize short-term financial gain within the window, 
the solver might aggressively empty the battery completely by hour 48, leaving you with a depleted battery for hour 49 (which falls outside the current optimization scope).

2. **Ensuring Operational Continuity:**
Energy optimization is a rolling, continuous process (re-calculated as new price data becomes available). A
target SoC at the end of the horizon acts as a vital bridge to the next optimization cycle. 
It ensures that the battery transitions smoothly into the subsequent hours without unexpected depletion or erratic jumps in state.

3. **Balancing Present Savings Against Future Needs:**
A 48-hour horizon gives the algorithm the foresight to plan across today and tomorrow's market peaks and valleys. 
However, without an end-SoC constraint or target:
The model might consume all stored cheap energy today, ignoring that 
tomorrow morning might feature even higher grid prices or a delayed solar startup.
 etting a target allows you to dictate the desired energy reserve at the end of the window, ensuring the system leaves enough buffer for upcoming morning loads or reserves capacity for tomorrow midday's solar surplus.

**Summary:**
While the 48-hour horizon provides the necessary foresight to exploit price fluctuations, the SoC target acts as the anchor. 
It prevents the optimizer from draining the battery prematurely at the edge of the calculation window and guarantees a safe, 
predictable transition into the next optimization run.

### Derived Parameters
The parameters in this section are retrieved from Helios and cannot be changed by the user.
They are displayed only for validation purposes:
- **Helios Version:** Latest installed version of Helios
- **Steps:** Optimization Steps which is derived from Optimization Days and Step Size 
  <br>(0=Disabled, 24 x 1 Hour, 48 x 1 Hour, 96 x Quarter, 192 x Quarter of a Hour) 

The following parameters should represent the (total) values for **all** HBC batteries and calculated based on HBC Marstek Entities using Helios **Templates**.
They are used as input for the Helios Optimizer:
- **Maximum Energy (All Batteries):** Total Energy that can be stored in the HBC Batteries (Sum of all batteries)
- **Remaining Energy (All):** Remaining Energy in the HBC Batteries (Sum of all batteries)
- **Total SOC (All):** State of Charge for all of the HBC Batteries (Remaining Energy / Maximum Energy)

The following parameters are Helios Entities for HBC which are **derived** from the Helios Optimal Energy Plan and are used by the Helios Strategy in HBC:
- **HBC Sub Strategy by Helios:** The current Sub Strategy as calculated by Helios for HBC
- **HBC Net Power for Battery by Helios:**  The current Net Battery Power as calculated by Helios for HBC (+=Charging, -=Discharging)

Every time when the Helios Optimizer is run these HA Entities are updated.
The Helios Strategy Flow in HBC will pickup these field and makes them available to the Executions section of the flow.
The Home Battery Start flow will call this executor (in Call "Link in" node) and will further process the selected Sub-Strategy.
The Net Power value is provided to HBC with a value calculated by Helios (for Charge/Buy and Discharge/Sell) but HBC can only charging and discharge at maximum power. 
**Note:** *HBC+ will pickup the Net Power and use it to charge or discharge the Battery with the specified power setpoint.*
For the other Sub-Strategies (e.g. Self-consumption, Zero import, Standby / peak shave and Charge PV) the Net Power value is not applicable/needed.

### HBC Settings
The parameters in this section are configured in or calculated by HBC and cannot be changed here.
Since they are already compensated for the required minimum and maximum state of charge they cannot be used by Helios.
Instead the values calculated using Helios templates based on the Marstek entities (as described in the section above) are used by Helios.
- **Battery Count**: Number of Batteries available in HBC
- **Max Available Energy**: Maximum Available Energy (Capacity minus minimum), not used by Helios
- **Available Energy**: Current Available Energy (Remaining minus minimum), not used by Helios

<br>The Max Charge/Discharge and Target SOC-s are **copied** to the Helios Battery Parameters at installation time.
<br>**Warning:** When these fields are updated in HBC after installation of Helios they will **NOT** be copied again to the Helios Battery Parameters!
- **Max Charge Power (All):** Maximum Charge Power (Sum of Max Charge Power per Battery)
- **Max Discharge Power (All):** Maximum Discharge Power (Sum of Max Discharge Power per Battery)
- **HBC Sell Target SOC%:** Overall Target State of Charge when discharging the batteries
- **HBC Charge Target SOC%:** Overall Target State of Charge when charging the batteries 

## Output

### Results Summary
- **Result:** Successful or Not (True or False), Total Cost, Grid Cost (Total Cost without Battery Cost)
- **Calculation:** Calculation Result (e.g.: Optimized, Infeasible, Exception, Balance Error, ...), Solver Iterations
- **Battery:** Battery Capacity, Start and End State of Charge (SOC), all in kWh 
- **Helios Strategy:** Helios Optimizer determines, based upon the calculated power variables in the Optimization Model, 
which Battery Strategy is required. See [Helios Optimizer Strategy Selection](docs/STRATEGY_DOC.md) for details.
- **Helios Sub-Strategy for HBC:** The Helios (Battery) Strategy is mapped to the applicable HBC Sub-strategy. 
The Node-Red Strategy Helios Flow will pickup the Sub-strategy advised by Helios and apply it to the HBC Sub-strategy (the active strategy).
- **HBC Strategy:** This is the strategy currently selected in HBC. 
HBC will follow the Helios Sub-strategy **only** when in HBC the strategy "Helios" is selected.
- **HBC Sub Strategy:** 
This field shows the currently active Sub-strategy in HBC (derived from the Helios Optimizer or from a different approach when another HBC Strategy is selected).
- **Last Optimization Run:** Date and Time of the Last Run, Excecution Time, Lineair Programming Time (SciPy LP) 
- **Versions:** Helios, Python and SciPy Software Levels (e.g. 1.0.0 - 3.14.6 - 1.18.1) 
- **Optimization Period Start:** Start Step, Date and Time for the Optimization Start 
- **Optimization Period Active Step:** Active Step (for Current Time), Date and Time for the Current/Active Step
- **Optimization Period End:** End Step, Date and Time for the Optimization End
- **Solver Status:** Solver (SciPy LP) Message or other Error Message
- **Strategy Explained for current step:** 
Helios Optimizer has derived the selected Helios Strategy (and related HBC Sub-strategy) from the optimizer calculation.
The **Strategy Explanation** explains why the strategy for the current step has been selected.
In the Helios Prices and Strategy Graph the Tooltip for each column (price per step) will show the strategy explanation for **each** step of the optimization period.

### Actuals for Current Step
- **Active Step:** Current Step Number (1..N) based on Current Time which is at or after the start of the current step but before the start of the next step.
- **Step Start Time:** Start time of the current step.
- **Per Component:** State and Power for the current step.
  - **Helios Strategy:** Current Strategy as calculated by the Helios Optimizer.
  - **HBC Sub Strategy:** Current HBC Sub-Strategy derived from the Helios Strategy.
  - **Net Battery:** Charge or Discharge or Standby, Net Battery Power (Charge - Discharge)
  - **Grid Power:** Import or Export or NOM, Net Grid Power (Import - Export)
  - **Solar Production:** Active or Standby, Solar Inverter Production Power
  - **House Usage:** Active or Standby, House Demand Power 
  
  - **Charge Limit:** Active or Disabled, Maximum Battery Charge Power (step independent)
  - **Discharge Limit:** Active or Disabled, Maximum Battery Discharge Power (step independent)
  - **Max Grid Import:** Active or Off-Grid, Maximum Grid Import Power (step independent)
  - **Max Grid Export:** Active or Disabled, Maximum Grid Export Power (step independent)

### Prices and Strategy Graph
![Helios Optimizer: Prices and Strategy Graph](images/HeliosGraphs2a-Prices.jpeg)
The Prices and Strategy Graph displays the **Import Prices** (as a column) and the related **Export** and **Market Prices** (as a purple and brown line).
These prices are retrieved from the **HBC Dynamic Price Data** (which contains only Import Prices).
Export and Market Prices are calculated from the Import Prices using the Energy Tax (Energie Belasting), VAT (BTW) and the Provider Import and Export Markup (Opslag).
<br>**TODO:** Specify a more detailed formula here for price calculation here!

**Note:** HBC+ 1.3 with Grid Clock prices will also have Export and Market Prices in the **HBC Dynamic Price Data** in which case the HBC+ prices are used.

The colors of the Import Price columns represent the selected **HBC Sub-Strategy**:
- **0=Skipped:** Steps in the past (before start step) are skipped.
- **1=Sell:**  Sell Energy **from** the Battery **to** the Grid.
- **2=Charge:** Charge **to** the Battery **from** the **Grid** Energy (and optionally with **Solar** Energy).
- **3=Charge PV:** Charge the Battery with **Solar** Energy **only**. Use the battery to prevent export to the Grid where possible but do not Discharge the Battery. Can be used even during the night when the Battery is below the minimum SoC (and Self-consumption is not an option).
- **4-Self-consumption:** Use the Battery to **prevent** **Import** from and **Export** to the Grid (is the same as **N**ull **O**n **M**eter).
- **5=Zero import:** Use the Battery to **prevent Import** from the Grid where possible but do not Charge the Battery.
- **8=Standby / peak shave:** Battery is on **Stand-by** but will try to **prevent power peaks** when peak shaving is enabled.

In the Helios Insight Mode the colors of the Import Price columns represent the selected (high level) **Helios Strategy**:
(Note: The list contains the high level strategies and mentions between brackets the 
- **Skipped:** Steps in the past (before start step) are skipped.
- **Sell:**  Sell Energy **from** the Battery **to** the Grid.
- **Charge:** Charge **to** the Battery **from** the **Grid** Energy (and optionally with **Solar** Energy).
- **Charge Limit:** Charge the Battery with **Solar** Energy **only**. Use the battery to prevent export to the Grid where possible but do not Discharge the Battery. Can be used even during the night when the Battery is below the minimum SoC (and Self-consumption is not an option).
- **Charge Solar:** Charge the Battery with **Solar** Energy **only**. Use the battery to prevent export to the Grid where possible but do not Discharge the Battery. Can be used even during the night when the Battery is below the minimum SoC (and Self-consumption is not an option).
- **NOM (NOM-A,NOM-B,NOM-Z):** Use the Battery to **prevent** **Import** from and **Export** to the Grid (is the same as **N**ull **O**n **M**eter).
- **NOM-C (NOM-CS, NOM-CN, NOM-CZ):** Use the Battery to **prevent Export** from the Grid (**Zero Export**) where possible but do **not** Discharge the Battery (Battery is Empty).
- **NOM-D (NOM-D, NOM-DZ):** Use the Battery to **prevent Import** from the Grid (**Zero Import**) where possible but do **not** Charge the Battery (Battery is Full).
- **Standby:** Battery is on **Stand-by** but will try to **prevent power peaks** when peak shaving is enabled.
- **Disabled:** The Battery is disabled or the Battery Capacity is zero or not available. Enable the battery in the input parameters or correct the invalid capacity.
- **Stop:** The Battery has been stopped due to a problem. This option is currently not used in Helios.
- **Infeasible:** The Optimizer could not find a feasible Energy Plan because of the configured input limits. Please check your input parameters. Adapt the Grid and/or Battery limits and re-run the optimizer.
- **Error (Stop, Infeasible, Error or Unknown Strategy):** An Error has occurred. Correct the error (e.g. invalid input parameters) and re-run the optimizer.
- **Unknown:** An unknown strategy has been set or no strategy has been selected. Usually this is a programming error. Report this as a bug.

For each price column (which represents a step) a tooltip can be displayed (hover with your cursor above the column or click the column).
The tooltip displays the following information:
- Step: Start and End Time (Day and Date)
- Import, Export and Market Prices for the Energy
- Helios Strategy and HBC Sub-strategy and Battery Net Power
- Battery State of Charge (Soc) Percentages at the start and end of the step
- Strategy Explained: Explanation for the selected strategy of the step


### Optimal Energy Plan Graph
![Helios Optimizer: Optimal Energy Plan Graph](images/HeliosGraphs2b-OptimalEnergyPlan.jpeg)
The Optimal Energy Plan Graph displays the most important Output of the Helios Optimizer combined into one Graph.
<br>It represents the optimizer results for each step of a two day horizon:
- **SOC Percentages** (the black line) for the Battery (or for the sum of All Batteries)
<br>The **State of Charge** of the Battery at the **END** of each **Step**!
- **Power** values during the step:
  - **Battery** (Discharge - Charge) 
  - **Solar** Forecast and Production
  - **House** Usage 
  - **Grid** Import and Export

**Positive Power** values (above the X-as) indicate that power is made available to the House (Battery Discharged, Solar Production or Imported) and 
**Negative Power** values (below the X-as) indicate that power is used (Used in the House, Battery Charged or Exported).
<br>The **left** Y-as is for the Power values (kW) and the **right** Y-as is for the SOC Percentages (0-100%). 
<br>

### Optimal Energy Plan Table
The Results Table lists all (power, energy, soc and cost) variables as calculated (or used) by the Optimization Model for every step of the optimization period (horizon):
- **Start Time:** Start Time of the Step in HH:MM (Today or Tomorrow)
- **Import Price:** Import Price for Importing Energy from the Grid
- **Export Price:** Export Price for Exporting Energy to the Grid (when negative you are paying for exporting)
- **Market Price:** Market Price is the Energy Price without Energy Tax, VAT and Provider Markup
- **Fun Cost:** Cost per Step for Importing, Exporting (usually negative) and Discharging
- **House Forecast:** Power used by the House as forecasted (based on House Usage and Distribution)
- **House Usage:** Power used by the House (same as forecasted but 0 for skipped steps since these are not included in the model)
- **Solar Forecast:** Power produced by the Solar Panels as forecasted 
- **Solar Production:** Power produced by the Solar Panels (usually same as forecasted but 0 for skipped steps, when solar turned off or less when solar production dimmed)
- **Strategy:** Strategy as calculated by the Helios Optimizer
- **HBC Sub-Strategy:** Home Battery Control Sub Strategy derived from the Helios Strategy (HBC has less strategies and strategies with different names)
- **SoC%:** State of Charge Percentage at the **END** of the step
- **SoC (kWH):** State of Charge in kilo Watt Hours (Battery Remaining Energy derived from the battery capacity and SoC%)
- **Grid Net (kW):** Grid Import Power minus Grid Export Power in kilo Watt
- **Charge (kW):** Battery Charge Power in kilo Watt
- **Discharge (kW):** Battery Discharge Power in kilo Watt 
- Battery Net Power: Battery Charge Power - Battery Discharge Power; Positive when charging and negative when discharging
- Battery Power: Absolute value of Battery Net Power; Always positive

**Warning:** A maximum of 193 steps (is 2 days with steps of 15 minutes and 7 days with steps of 60 minutes) is displayed in the table.
Steps that are skipped by the optimizer are no longer displayed (see the helios_optimizer_table.csv for all steps). 

## Insight Details
Enable Helios Insights Mode to make the following outputs visible.

### Optimization State
**TODO:**

### Solar and Battery Information
**TODO:**

### Optimization Run
**TODO:**

### Energy Plan Totals
**TODO:**

## Price Calculations
**TODO:**

## Array Operations
Input Arrays with **Forecasts** for **House Usage** and **Solar Production** and Input **Price Arrays** can have a different horizon than the optimization period
and can have a different step size (15 or 60 minutes) than the the optimization step size.
<br>Helios will automatically extend the array with extra days and will repeat the last day one or more times.
For example a price array with prices for today (but without prices for tomorrow) will be automatically adapted to an array with prices for 2 days for an optimization horizon of 48 hours.
A price array with prices for today and tomorrow can also be used for an optimization period of 24 hours (the prices for tomorrow will be ignored).
<br>Helios will automatically adapt the step size by resampling the values in the array.
For example a price array with 15-min prices will be automatically adapted to hour prices for an optimization step size of 60-min (or the otherway around).
<br>
For validation purpose (to detect invalid or corrupted arrays) the input array size must contain one or more full days
For example an array of 23 or 25 hour values will not be accepted.
<br>
An Empty array for prices or solar forecasts (with solar enabled) will also lead to error messages.

## Solar Forecast Configuration
There are currently two options to configure the Solar Forecast information.
If you already have Forecast.Solar Integration setup then you can use the data available in the Integration.
There is not an entity available with the Solar Production Forecast per hour but the data can be retrieved by Helios using a service of the Forecast.Solar Integration.
<br>
The alternative (more complex) option is to configure your own REST api in the optional helios_optimizer_forecast.yaml.
<br>Adapt the yaml to your own setup (location, declination (angle), azimuth - 180 (direction) and peak-power) and copy the yaml to the packages folder.
<br>See the [Forecast Solar Documentation](https://doc.forecast.solar/) for details.
<br>A template is included in the yaml file that converts the raw data from the api into the hours data that Helios requires.

The Helios Optimizer requires a Solar Forecast Array that matches the step size and total number of steps specified in the input parameters.
If the forecast is only provided for today while you are optimizing a two-day horizon, the array will be automatically extended to two days by repeating the final day's data.
Similarly, if the step size is incorrect (e.g., 60 minutes instead of 15 minutes), the array will be automatically resampled to match the step size.

## Fuse Box Limits
The maximum power capacity of your fuse box depends on your connection capacity (the number of phases and the amperage) 
provided by your grid operator (such as Enexis, Liander, or Stedin).
You can roughly calculate the maximum capacity (kW or kVA) using the formula: Amperage × 230 Volts × number of phases.
The default value in Helios is 11.0 kW but you can change both the import and the output limit in the 
[Optimization Parameters](#optimization-parameters).
<br>Common connections and their power capacity:
- 1-phase connection (230V):
  - 1 × 25A: ±6 kW (5,750 Watts)
  - 1 × 35A: ±8 kW
  - 1 × 40A: ±9 kW
- 3-phase connection (400V / 3×230V):
  - 3 × 25A: ±17 kW (17,250 Watts – the most common 3-phase household connection)
  - 3 × 35A: ±24 kW
  
## Install Helios Optimizer
[Helios Optimizer - Installation](INSTALL.md)

## Upgrade Helios Optimizer
[Helios Optimizer - Upgrade](INSTALL.md#upgrade-helios-optimizer)

**Warning:** See the installation chapter [After an HBC Upgrade](INSTALL.md#after-an-upgrade-of-home-battery-control-hbc) 
to learn what to do when you have installed a new version of HBC.

## Remove Helios Optimizer
[Helios Optimizer - Remove](INSTALL.md#remove-helios-optimizer)

## Frequently Asked Questions (FAQ)
The following subjects are discussed in the Frequently Asked Questions Document of Helios Optimizer:
- [Helios Installation Problems](docs/FAQ.md#helios-installation-problems)
- [Explain the Behaviour of the Strategy Selection in Helios Optimizer](docs/FAQ.md#behaviour-of-the-strategy-selection-in-helios-optimizer)
- [Explain the Behaviour of the Helios Strategy (Flow) in HBC](docs/FAQ.md#behaviour-of-the-helios-strategy-flow-in-hbc)

## Release Notes
[Helios Optimizer - Release Notes](RELEASE_NOTES.md)

## License
[Helios Optimizer - License](LICENSE "GitHub Docs")
