# Helios Optimizer - Installation
[Readme](README.md) - [Documentation](DOC.md) - [Why LP](docs/WHY.md) - [Strategy](docs/STRATEGY.md) - [FAQ](docs/FAQ.md) - **Install** - [Release Notes](RELEASE_NOTES.md) - [License](LICENSE "GitHub Docs")
<br>![Helios Optimizer](images/HeliosOptimizerBanner.jpeg)

## Install Helios Optimizer
**Tip:** It is recommended to install Helios using a laptop or desktop 
so you can easily create folders, copy files, and edit the HBC configuration file. 
Access via a Samba share to your Home Assistant drive works best but using the File Editor is also an option.

### Prerequisites for Helios Optimizer (Before the Helios Installation):
- **Markplace** available (previously called **HACS**) on your Home Assistant System
- **Home Battery Control (HBC or HBC+)** installation with an 'active' dynamic price datasource
  <br>Helios retrieves the dynamic import prices from HBC and uses it to calculate the related market and export prices.
  <br>Only when a dynamic price strategy (Dynamic or Helios) is 'configured' the HBC Price Data will be refreshed!
- **Forecast.Solar** or **Solcast** Integration installed and Configured for your Solar Panels
  <br>For Forecast.Solar: Check that sensor.energy_production_today and sensor.energy_production_tomorrow contain valid values.
- **File Editor** (or **Samba**) via Apps: to create folders and upload files
- **PyScript** by @craigbarratt [installation via HACS](https://github.com/custom-components/pyscript) with **Imports** and **hass** access enabled:
  <br>**VERY IMPORTANT:** The Helios Optimizer PyScript Application **CANNOT** run without these options enabled!
  - Integrations: Pyscript Python scripting - pyscript - [Configurate]
    - **V** Allow All Imports? (**Mandatory**)
    - **V** Access hass as a global variable? (**Mandatory**)
    - _ Use legacy decorators? (Not required)
- For the Helios **Dashboard** (UI-components):
  - **ApexCharts Card** by @RomRider [via HACS](https://github.com/RomRider/apexcharts-card)
  - **card-mod** by @thomasloven [via HACS](https://github.com/thomasloven/lovelace-card-mod)
  - **button-card** by @RomRider [via HACS](https://github.com/custom-cards/button-card)
  - Markdown Card (built-in)
  - Picture (built-in) for /local/HeliosOptimizerBanner.jpeg in www-folder

### Download and Copy the Helios Optimizer files (from GitHub):
- **Download** the lastest version on [GitHub](https://github.com/Jos1958/ha-helios-optimizer/releases)
- **Unpack** the ha-helios-optimizer-x.x.x.zip file 
- Use the **File Editor** or **Samba** to **create folders** and **copy files**:
- **Create** the folders (See Folder Overview: **!**) on your HA installation when they do not yet exist: 
  <br>**[packages], [www], [pyscript], [modules] & [helios_python]** (both sub-folders of [pyscript])
  <br>[helios_optimizer] - This folder will be created automatically by Helios Optimizer.
- **Copy** the applicable files (see File Overview: **V**) to your HA installation.
- **Remark:** Do not copy the Node-Red and Dashboard files (see below for instructions how to handle these files)

### File and Folder Overview on GitHub:
```text
V = File to copy;  ! = Folder to create;  [xxxx] = Folder name;  <HomeAssistant> = Home Assistant Root folder
    <HomeAssistant>                      - Already exist for your HA installation (sometimes called: <config>)
  ! ├──[packages]                        - Home Assistant Packages Folder: Should already exist for HBC or HBC+
  - │  ├─house_battery_control.yaml      - Home Battery Control (HBC) package file: Should already exist
  V │  ├─helios_optimizer.yaml           - Helios Package File with Templates, Input Text, Numbers, Booleans and Selects
  - │  └─[hbc_plus]                      - HBC+ Package Folder: Should already exist when using HBC+ instead of HBC
  ! ├──[pyscript]                        - PyScript Folder: Create folder when not already exist
  V │  ├─helios_services.py              - Helios Services PyScript which defines the Helios Optimizer Services 
  V │  ├─helios_forecast.py              - Helios Forecast PyScript which retrieves the Helios Solar Forecast from Forecast.Solar and Solcast Integration
  - │  ├─helios_history.py               - Helios History  PyScript which collects history for the Helios House Usage Forecast (future)
  ! │  ├─[modules]                       - Pyscript Modules Sub-Folder: Create as sub-folder of [pyscript] when not already exist 
  V │  │ └─helios_hass.py                - Helios PyScript PyScript Module (shared pyscript functions for services)
  ! │  └─[helios_python]                 - Helios Python Modules: Create as sub-folder of [pyscript] when not already exist 
  V │    ├─helios_optimizer.py           - Helios Optimizer Python with the Calculation of the Energy Plan (Pure Python functions)
  V │    ├─helios_common.py              - Helios Common Python functions for Helios Optimizer
  V │    └─helios_prices.py              - Energy Price Parser Class (for HBC and Provider Price Data)
  ! ├──[www]                             - Home Assistant Media Folder: Create folder when not already exist 
  V │  ├─HeliosOptimizerBanner.jpeg      - Helios Banner picture for the Dashboard 
  V │  └─HeliosOptimizerBanner70.jpeg    - Alternative Helios Banner picture for the Dashboard (70% height)
  - ├──[helios_optimizer]                - Helios Input/Output Folder: This folder will be automatically created by the optimizer!
  - │  ├─helios_optimizer_config.json    - OPTIONAL helios optimizer configuration (loaded by Helios, only needed when price defaults are not sufficient)
  - │  └─[export]                        - Helios Output Sub-folder: This folder is automatically created by the optimizer!
  - │    ├─helios_optimizer_params.json  - Input parameters file for debugging (generated by Helios)
  - │    ├─helios_optimizer_payload.json - Optimizer result file for debugging (generated by Helios)
  - │    ├─helios_optimizer_table.csv    - Energy plan file for debugging (generated by Helios)
  - │    └─helios_optimizer_log.csv      - Log file with high level results (one line) per calculation of the Helios Optimizer
  - ├──[dashboard]                       - NOT a Home Assistant Folder (see below what to do with it)
  - │  └─helios_dashboard.yaml           - Helios dashboard file: Use to copy/past to a Home Assistant Dashboard
  - ├──[node-red]                        - NOT a Home Assistant Folder (see below what to do with it)
  - │  └─02 strategy-helios-vx.xx.x.json - Helios strategy flow for Node-RED: Use to import into Node-RED (Only for HBC, not for HBC+)
  - ├──[custom_components]               - Home Assistant Custom Components Folder: Probably already exist for other Custom Components (not needed yet)
  - │  └─[helios_optimizer]              - This is for the future version as a Custom Component (not needed yet)
```

### Check the configuration.yaml
<br>Make sure that the packages folder is included in your configuration.yaml (already needed for HBC).
```
  homeassistant:
    packages: !include_dir_named packages
```

### Helios Optimizer Dashboard (Create a **New** Dashboard):
- Create a **New** Dashboard:
- Home Assistant - Settings (Instellingen) - Dashboards - **[Add Dashboard]** - empty dashboard
- Specify:
  - Title (e.g. Helios Optimizer,
  - Icon (e.g. mid:shield-sun-outline)
  - URL (use helios-optimizer to allow external references to work), 
<br>The URL **cannot** be changed afterwards (or only by creating a new dashboard) 
  - Select: Add to Home Assistant Sidebar 
  - **[Create]**

- Select the new Dashboard in the HA Sidebar
- **Edit** the Dashboard in YAML mode
- Open dashboard/helios_dashboard.yaml in your local **Editor**
- Select all content of the helios_dashboard.yaml file 
- **Copy/Paste** all of the content to the Yaml editor 
<br>(**replace all existing** lines of the new dashboard including the first line with **views:**)
- **[Save]** the Dashboard yaml

### Helios Strategy Node-RED Flow for HBC** 
Add the Helios Strategy Flow to the existing HBC Strategies in Node-RED.
<br>**Warning:** HBC+ already has a Helios Strategy Flow **included** in the installation so for **HBC+** this step must be **skipped**!
- Select "Node-RED"in the HA Sidebar
- If you **previously** imported a Helios Strategy Flow: First **delete** the existing Helios Strategy Flow
- Import a new Node-RED flow for the Helios Strategy:
  - In the Node-RED Menu (right top) - Select **Import**
  - Press **Select a file to import**
  - Goto the Helios download folder "node-red" and select "02 strategy-helios-vx.xx.x-vy.y.y.json" and press **[Open]**
    <br>**vx.xx.x** is the version of the HBC release and **vy.y.y** is the version of the Helios release
    <br>Warning: The version number of the flow will NOT be adapted to the current helios release when nothing has changed!
  - Select "new flow" and press **[Import]** 
  - If you get a message: "Some of the nodes you are importing already exist in your workspace"
    - Press **[View nodes..]**
  
```
  Flows:
  V > Strategy Helios v4.15.1
  _   Home Assistant  ! _ replace
  ```
  
  - Do **NOT** change the selections/checks in this window!
<br>Leave the "Strategy Helios" **checked** and leave "Home Assistant" **unchecked**.   
Your existing Home Assistant Server connection will be automatically used by the helios nodes!
  - Press **[Import Selected]**
  - Press **[Deploy]**
  
### Add Helios to the HBC House Battery Strategies** (In the HBC configuration):
**Warning:** HBC+ already has a Helios Strategy **included** in the installation so for HBC+ this step can be **skipped**!
- Use the File Editor in Home Assistant
- Open the folder: **[packages]**
- Open the file: **house_battery_control.yaml**
- Search for "house_battery_strategy:"
- Add an extra **Helios** option to the existing options of the **input_select.house_battery_strategy** entity:
```text
input_select:
  .
  .
  house_battery_strategy:
    name: House Battery Strategy
    options:
      - ....
      - Dynamic
      - Helios   # Requires a dynamic tariff contract, the Cheapest Hours HACS add-on and the Helios Optimizer Installation
      - Charge
      - ....
```  
- **[Save]** the file "house_battery_control.yaml"
- **WARNING:** Repeat this step after each **upgrade** of HBC where the house_battery_control.yaml file is replaced!

### Restart Home Assistant

### Select the Helios Strategy (in **HBC**):
- Goto the HBC or HBC+ Home Page
- HBC: 
  - Under "Master Battery Control" - "Choose strategy" 
    - Select **"Helios"** from the dropdown
- HBC+: 
  - Under "Control mode" - Select "External"
  - Under "External control mode" - Select **"Helios"**
- If you want to start with a test of Helios in read-only mode.
<br>Keep your dynamic or price strategy in HBC(+).
<br>Make sure you have a (dynamic) price configured since Helios will use the HBC(+) Price Data!
<br>Now you can continue in the next step but HBC will still apply the dynamic sub-strategies.  

### After the Installation:
- **Check the Helios Optimizer Dashboard** (within 8s after restart the automation should run):

- **Adapt the Optimization Parameters and the Battery Parameters** (on the Helios Dashboard):
  - Step Size (60, 30 or 15 Minutes), Start with 60 minutes this will work also when you have 15 minutes dynamic prices
  - House Daily Usage (e.g. 10.0 kWh) 
  - Max Grid Import and Export: 11.0 kWh (2x)
  - Solar Forecast Source: Forecast.Solar or Solcast Integration
  - Battery Enabled: On (or Off when you do not have a battery)
  - Battery SOC Target: 40%-50% (to be left for the rest of the night at the end of the optimization period, usually end of the day tomorrow)
  - Battery SOC Min and Max (e.g. 10% and 90%, depending on your battery requirements)
  - Battery Charge and Discharge Limit (e.g. 1.2kWh, total limit, depending on your battery configuration)
  - Battery Charge and Discharge Efficiency (2x 0.9 for a RTE of 81%)

- For **advanced** configuration use the **'Helios Insights Mode'** button to make additional input parameters and output results visible (or to hide).

- **It is not necessary to adapt any of the Advanced Parameters for your first runs**:
  - Steps: 48 or 192 with Step Size: 60 or 15 minutes and Start Step: 0 (for Automatic)
    <br>The preferred optimization horizon is 2 days (48 x 60m or 192 x 15m)!
    <br>Use only a specifiy start step for simulation/test runs!
  - House Daily Usage Distribution (e.g. [ 1, 1 ,1, 1, 1, 1, 1, 3, 3, 2, 2, 2, 3, 2, 2, 2, 2, 3,12,12, 8, 8, 3, 1])
  - Price Source Data parameters (changes only needed when you have generic market prices in HBC(+) instead of provider prices).
  - **Prices** used by Helios per step can be checked in the Optimal Energy Plan Table.
    <br>If the prices are not as expected then you may need to adapt **price type**, **data provider** and/or **energy provider**.
  - If you are using **Grid Clock** as price provider in HBC+ then Helios will use all prices from HBC+ (import/buy, export/sell and market).
    No further price configuration in Helios will be required but make sure that HBC+ has the correct prices.
  
- **Run Helios Optimizer** (using the green button "**Start** Helios Optimizer Task"):
  - The button will turn yellow (at least 1 sec although the run may be much shorter) while the Helios Optimizer is running.
  - Check out the results in the Results Overview and the Optimized Energy Plan (as a Graph and as a Table)
    <br>Especially check the 'Result' and the 'Solver Status' boxes on the Results Overview!
    <br>The 'Solver Status' will display an error/exception message if the Optimizer failed.
    <br>Refresh the browser page (Ctrl-F5) if the graph is not yet displayed.
  - The *Current* Values (for the Active Step) can be found in the 'Actuals' section.

### Important Remarks:
- Only when you have a working **Dynamic** or **Price** Strategy in **HBC(+)** the HBC Price Data will be generated.
- You need to select a **Tarif data source** on the **Timed/Dynamic** Tab of HBC or on the **Home-Configure** Tab of HBC+.
- The selected data source must be available on your Home Assistant System (e.g. via Marketplace or via a Custom Integration) 
- Price data must be displayed in the **Price** Graph (HBC-Tab: Timed/Dynamic, HBC+-Tab: Home) 
and in the **Price Marks Visualization** Table (HBC-Tab: **Timed/Dynamic** in Insight Mode, HBC+-Tab: **Home-Prices**).
- Sometimes it is necessary to adapt the **Data source settings** Node in the **Node-RED flow** of HBC **Strategy Dynamic** or HBC+ **Strategy Price** for your specific data provider.
- **Please Note:** Helios **cannot** run without (recent) price data in HBC or HBC+!
- HBC will only apply the plan calculated by the Helios Optimizer as a Sub-Strategy when you select the **Helios** strategy in HBC(+)!
- On the HBC **'Charge/Sell'** Tab or the HBC+ **Home-Strategies** Tab (Only for Control Mode is **Manual** under 'Charge and Sell Strategies') 
select the overall **'state of charge'** for 'Charge until' and 'Sell until'
<br>The **Charge until Soc** and **Sell until SoC** must be inline with the **Battery SoC Max** and **Battery SoC Min** parameters of Helios.
- On the HBC **'Advanced Settings'** Tab (under 'Marstek Mx') or the HBC+ **Batteries** Tab (under 'Settings'):
<br>Specify for each Marstek Mx a HBC **Cutoff capacity** for discharging and charging 
or a HBC+ **Stop discharging at** and **Stop charging at** value so that the total SoC values are
in inline with the overall **Battery SoC Min** and **Battery SoC Max** parameters of Helios.


![Helios Optimizer Dashboard](images/HeliosDashboard.jpeg)
  
## HACS/Marketplace: 
Not yet supported (see Helios Calculator)

## Upgrade Helios Optimizer
Depending on the release(s) you may have to perform the following steps for updated files
<br>(do not forget to check earlier releases when you skip a release or just update all files):
**Tip:** See the [Helios Optimizer Release Notes](RELEASE_NOTES.md) for a list of the **updated files** per Helios release.

- **Package** File (\*.yaml): Copy the updated file to /packages .

- **PyScript** File(s) (\*.py): Copy the updated file(s) to /pyscript, /pyscipt/modules and/or /pyscript/helios_python . 

- **www (banner)** Files: Copy the update file(s) to /www . 

- **Dashboard** File (helios_dashboard.yaml): 
Edit the Dashboard using the 'Raw Configuration Editor' and copy/paste the updated yaml file content over the existing helios content.

- **Node-RED** Helios Strategy Flow File (02 strategy-helios-vx.xx.x-vy.y.y.json):
  - **Important:** First **Remove** the existing Strategy Helios vx.xx.x in Node-RED!
  - Import the updated flow file again into Node-Red (see the instructions in the installation above).
  - Press [Deploy] after importing the flow!

- **Restart** Home Assistant after the updates.
  <br>Not all pyscript files are reloaded when replaced so a Home Assistant restart is required.

## Remove Helios Optimizer
- **Backup**: Since you are going to remove items you may want to start with making a full backup of your Home Assistant configuration.
- **Package** File (\*.yaml): Remove helios_optimizer.yaml from /packages .
- **PyScript** Files: Remove helios*.py from /pyscript, /pyscript/modules and remove folder /pyscript/helios_python (including all files).
- **www (banner)** Files: Remove HeliosOptimizer*.jpeg from /www .
- **Dashboard**: Remove the Helios Dashboard or remove the Helios Tabs from the HBC Dashboard using the 'Raw Configuration Editor'.
- **Node-Red**: Remove the Helios Strategy Flow in Node-Red and press [Deploy]. Warning: Step is **not** applicable when using **HBC+**.
- **PyScript**: Optionally remove the PyScript integration (only when Helios was the only reason for installing PyScript).
- **Restart** Home Assistant after the updates.

## After an Upgrade of Home Battery Control (HBC)
- **Add Helios to the HBC House Battery Strategies**:
<br>This step is **NOT** needed for an upgrade of the *Helios Optimizer* but is **needed** after an upgrade of *HBC* where the **house_battery_control.yaml** file is replaced!
