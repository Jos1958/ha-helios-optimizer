# Module: HELIOS Prices - Pure Python Class to parse Dynamic Energy Prices from different Dutch and Belgium Energy Providers and from HBC Price Data
# HELIOS is the Home Energy Linear Integrated Optimization Service which uses the Helios Prices data to calculate the Optimal Energy Plan.
#
# Created by: Jos Raaijmakers
# Log: 
#   2026-08-16: JR: v0.76  Investigated Price Sources and conversion options (Created the EnergyPriceConversion Project)
#   2026-09-17: JR  v0.78r Renamed from Class GenericEnergyParser to HeliosEnergyPriceParser (and kept the Old version as HeliosEnergyPriceParserOld in helios_price_parser_old.py)
#   2026-09-18: JR  v0.78r Added HBC Prices as a generic source (based on different Energy Providers), Convert between different Price Types (Market, Import, Export)
#   2026-09-10: JR  v0.78s Included Support for Conversion from Source Price to Target Price, Group Steps and Average Price, Expand Steps (Repeat), Fill Gaps in Day(s), Fallback Days, 
#   2026-09-23: JR  v0.92a Adapted Provider Markups and Energy Tax to more realistic values
#   2026-10-28: JR  v0.93  First public release with HBC Output (works together with Helios Strategy in HBC)
#   2026-11-20: JR  v0.96  Adapted the Price Parsing to separate target_needs_vat into import_needs_vat and export_needs_vat (both for target prices, Belgium has no VAT on import/injectie)
#   2026-11-20: JR  v0.96  Adapted the Engie Provider Profile (Thanks Rubbere) and added the Frank Energie België Profile (Thanks Dreamer)
#   2026-12-04: JR  v0.97  Added support for 'sell' (export) and 'market' prices from the HBC Price Data Source as supported in HBC+ 1.3 when using Grid Clock prices, in this case the Provider Profiles in Helios will not be used
#   2026-12-xx: JR  v0.98  Price Parser changed "xxx != None" in "(xxx is not None)", handle empty price_data better,
#   2026-12-21: JR  v0.97b HBC+ provides an invalid export price when a non Grid Clock provider is selected, The Export price is the same as the Import price and Market prices is None. A Quickfix has been implemented to ignore the Export price in this specific situation.
#   2026-12-24: JR  v1.00  Finalize version 1 for 2027
#   
# Warning: In Visual Studio this module exists in the helios_python folder of the Helios Optimizer Project and in Home Assistant in the /config/pyscript/helios_python folder.
#
# TODO:
#  - Optional Separate Today and Tomorrow Price Arrays (Instead of Both or Single Day in one Price Array)
#  - Price Array without individual timestamps (an array with floats instead of a dictionary with ts and price) and a separate start timestamp and (optional) step size or steps per day
#  - Extend the number of supported energy providers (includes testing), currently only HBC and Frank Energy are tested with mockup data
#  - Test with life data with HBC and Frank Energy

from codecs import lookup
import sys # For sys.path.append() to add the Home Assistant Pyscript folder to the path

from collections import defaultdict
from datetime    import datetime, timedelta, time, timezone
from zoneinfo    import ZoneInfo, ZoneInfoNotFoundError
from typing      import List, Dict, Any, Union

# Determine the environment (Visual Studio or Home Assistant):
try: # Assume we are running in Visual Studio and not in Home Assistant (HA) and try to import the home_assistant_mock.py  
    # Do not add the home_assistant_mock.py to the Home Assistant pyscript/helios folder, it is only needed for testing in Visual Studio
    from home_assistant_mock import service, time_trigger, pyscript_compile, log, automation, task, state  # Include HA mock for testing outside of Home Assistant
    _LOGGER = log # Use the mock log for testing in Visual Studio

except ImportError: # Mock Logger not found (hopefully we are running in Home Assistant)
    import logging # Get the standard Python Logging Module (for Home Assistant Logging when the pyscript log is not available)
    _LOGGER = logging.getLogger(__name__) # Get access to the Python Standard Logger in pure python functions when running in Home Assistant
    if "/config/pyscript" not in sys.path: # Already in the search path for pure python modules in Home Assistant? 
        sys.path.append("/config/pyscript") # Home Assistant Pyscript folder, Makes HA/PyScript search for pure python modules in (e.g. helios in /config/script/helios_python/helios_common.py)
#   pass  # In Home Assistant no mock is needed since service/state/log etc already exist globally!

# Pure Python Files must be in the sub-folder helios_python 
# In HA: pyscript/helios_python (/config/pyscript must have been appended to the sys.path),
# In VS: c:\$code\VisualStudio2026\HeliosOptimizer\helios_python)
from helios_python.helios_common import * # Import the Helios Pure Python Common Functions

# General Defaults:
PRICE_PARSER_NAME   = 'Helios Price Parser'
TARGET_DT_KEY       = 'datetime'
PT_IMPORT           = 'import'
PT_MARKET           = 'market'
PT_EXPORT           = 'export'
TARGET_IP_KEY       = 'import_price'
TARGET_EP_KEY       = 'export_price'
TARGET_MP_KEY       = 'market_price'
NO_TIME_ZONE        = None     # Use Local Timezone in constructor when no timezone is provided
TARGET_STEP_SIZE    = 15       # Default Step Size of 15 minutes for the Target (Market, Import and Export) Price Arrays
TS_FORMAT_LIST      = ['iso', 'unix', '%Y%m%d', '%Y-%m-%d', '%Y-%m-%d %H:%M:%S'] # Possible values: 'iso' (Allows for TZ or Zulu), 'unix' (UTC) or a specific local (Without TimeZone) format as understood by ts_type of strptime()
PRICE_TYPE_LIST     = [PT_IMPORT, PT_EXPORT, PT_MARKET] # Price Types: Import and Export Price (typically including Energy Tax and VAT), Market Price (No VAT included), 
ROUND_PRICES_EURO   = 5

class HeliosEnergyPriceParser:
    """Universal Energy Price parser with Provider profiles, 
    Support for multiple provider formats and a HBC format adapter,
    Price Unit (euros/cents/kWh/MWh), Energy Tax, VAT, Provider Markup (Opslag) transformations, strict day-alignment, and fallback handling.
    """
    # Generic Defaults for the Profiles, can be changed at Provider Profile level and in the Parse function:
    DEFAULT_DATA_PATH         = 'attributes.prices' # Default Path to the Price Data
    DEFAULT_TS_FORMAT         = 'iso'       # Default TimeStamp Format for the provider price info is ISO 
    DEFAULT_TS_KEY            = 'timestamp' # Default TimeStamp Key is timestamp
    DEFAULT_PRICE_KEY         = 'price'     # Default Price     Key is price (usually the import price but can also be a export or market price)
    DEFAULT_EXPORT_KEY        = 'export'    # Default Export    Key is export price
    DEFAULT_MARKET_KEY        = 'market'    # Default Market    Key is market price
    DEFAULT_KEY_NONE          = None        # Default for Keys that are optional (e.g. start_key)            
    DEFAULT_PRICE_TYPE        = PT_IMPORT   # Default Source Price Type is Import Price
    DEFAULT_PRICE_FACTOR      = 1           # Default Source Price Factor to convert to euro/kWh (e.g. for source price in cents/kWh: 0.01 or for source in euro/MWh: 0.001)
    DEFAULT_PROV_NONE         = None        # Default Do NOT use an source provider for the Markup and Source Type (only applies to HBC Price Data)
    DEFAULT_SRCE_HAS_VAT      = True        # Default Source Price includes VAT
    DEFAULT_IMPORT_NEEDS_VAT  = True        # Default Import Prices need to include VAT (not applicable to Market Price)``
    DEFAULT_EXPORT_NEEDS_VAT  = True        # Default Export Prices need to include VAT (not applicable to Market Price)``
    
    PROVIDER_DEFAULTS_ATTR    = "provider_defaults"  # Attribute for the price configuration (profile defaults for providers)
    PROVIDERS_ATTR            = "providers" # Attribute for all price providers
    DEFAULT_ENERGY_PROVIDER   = "custom"    # Default Energy  Provider
    DEFAULT_GENERIC_PROVIDER  = "generic"   # Default Generic Provider
    DEFAULT_PROV_MARKUP       = 0.01653     # Default Provider Markup (Opslag) in euro before VAT, Applies to both Import and Export Prices (incl btw 0.0200, excl btw 0.01653)
    DEFAULT_LOSS_FACTOR       = 1.0         # Default Net Loss Factor                            , Applies to both Import and Export Prices 
    DEFAULT_VAT_RATE          = 0.21        # Default Dutch VAT (BTW) rate
    DEFAULT_VAT_RATE_TEST     = 0.21        # Default Dutch VAT (BTW) rate
    BELGIUM_VAT_RATE          = 0.06        # Default Belgium VAT (BTW) rate
    DEFAULT_ENERGY_TAX_TEST   = 0.09161     # Default Dutch Energy Tax (Nederlandse Energiebelasting voor 2026) excluding VAT (incl VAT 0.1108, excl VAT: 0.09161 euro)
    DEFAULT_ENERGY_TAX        = 0.08802     # Default Dutch Energy Tax (Nederlandse Energiebelasting voor 2026) excluding VAT (incl VAT 0,1065, excl VAT: 0.08802 euro)
    DEFAULT_MAX_FB_DAYS       = 1           # Default Maximum Number of Fallback Days when prices for the Lookup Day are not available in the Source Price
    DEFAULT_SOURCE_PRICE      = 0.30        # Default Input Price when no Hour Price and no First Price Found is (In principle this should not happen since a Day is not used when it has no price at all) 

    provider_profiles = { # In future to be loaded from a JSON file (including the local tax rates which a generic for all providers, although overwrite is possible)
        PROVIDER_DEFAULTS_ATTR: { 
            # See above for more detailed descriptions of the provider profile defaults:
            "data_path"          : "info.prices"            , # Path in the Dictonary with the Price Information (use dots for multiple levels)
            "ts_format"          : DEFAULT_TS_FORMAT        , # ISO         , Standard Format which can include TZ information
            "ts_key"             : DEFAULT_TS_KEY           , # timestamp   , Standard key for the timestamp
            "price_key"          : DEFAULT_PRICE_KEY        , # price       , Standard key for the price value (usually import price but can be diffent depending on price type)
            "export_key"         : DEFAULT_EXPORT_KEY       , # export      , Standard key for the export price value (export price is usually not included but a default key is needed for intermediate price list anyway)
            "market_key"         : DEFAULT_MARKET_KEY       , # market      , Standard key for the market price value (market price is usually not included but a default key is needed for intermediate price list anyway)
            "start_key"          : None                     , # None        , Timestamp of the First Price, Start key is only needed if the input is a simple array of prices without timestamps (currently not used)
            "price_type"         : DEFAULT_PRICE_TYPE       , # import      , Default Price Type is Import Price (WARNING: It might be better to keep the source type outside the profile so that the profiles can be used for any source type)
            "price_factor"       : DEFAULT_PRICE_FACTOR     , # 1           , Convert the Source Price using this factor to euro/kWh (e.g. from ct/kWh or euro/MWh)
            "source_provider"    : None                     , # None        , Retrieve the 'Source Has VAT' and Markup (Opslag) from a different Source Provider (None=n/a)
            "source_has_vat"     : DEFAULT_SRCE_HAS_VAT     , # True        , VAT Included in Source Price (Not applicable for Market Price as Source Type, Applicable for Import or Export Prices as Source Type)
            "target_provider"    : None                     , # None        , Retrieve the 'Target Needs VAT' and Markup (Opslag) from a different Target Provider (None=n/a)
            "import_needs_vat"   : DEFAULT_IMPORT_NEEDS_VAT , # True        , VAT included for Import Prices in the Target Price Arrays
            "export_needs_vat"   : DEFAULT_EXPORT_NEEDS_VAT , # True        , VAT included for Export Prices in the Target Price Arrays
            "markup_import"      : DEFAULT_PROV_MARKUP      , # 0.02   euro , Provider Markup for Import (only used when no provider markup specified, typically each provider has its own markups)
            "markup_export"      : DEFAULT_PROV_MARKUP      , # 0.02   euro , Provider Markup for Export (only used when no provider markup specified, typically each provider has its own markups)
            "factor_import"      : DEFAULT_LOSS_FACTOR      , # 1           , Net losses for import, Import price is factor_import * marketing_price (e.g. 1.039 for import, higher price)
            "factor_export"      : DEFAULT_LOSS_FACTOR      , # 1           , Net losses for export, Export price is factor_export * marketing price (e.g. 0.962 for export, lower  price)
        
            # Following attributes are typically general defaults (not different per provider):
            # VAT Rate and Energy Tax may be defined in the provider profile but will only be used from converting the source prices (not for the target prices)
            "vat_rate"           : DEFAULT_VAT_RATE         , # 0.21    euro, Dutch Value 
            "energy_tax"         : DEFAULT_ENERGY_TAX       , # 0.09161 euro, Dutch Value for 2026 (EXCL BTW)
            "max_fallback_days"  : DEFAULT_MAX_FB_DAYS      , # 1           , Prices from 1 day back may be used when the prices for the lookup date are not available
        },
        PROVIDERS_ATTR: { 
            # All supported providers (use lower case keys without spaces)
            "hbc_plus": { # HBC+ Format (can be from different Source and Target Providers, specify via source_provider and target_provider) - has three prices (import/price, export/sell and market)
                "name"               : "HBC-PLus"         , # Provider Name
                "data_path"          : "marks"            , # Provider Data Path to the Prices 
                "ts_format"          : "iso"              , # Provider Timestamp Format
                "ts_key"             : "start"            , # Provider Timestamp Key, ts_end: "end"
                "price_key"          : "price"            , # Provider Price     Key (price type is only applicable to this field, if other prices are provided then this must be the import price)
                "export_key"         : "sell"             , # Provider Export    Key (only used for Grid Clock Prices)
                "market_key"         : "market"           , # Provider Market    Key (only used for Grid Clock Prices)
                "price_type"         : "import"           , # Price Type ("market", "import", "export") of the Source Price Data of the provider for field with price key, this is a default but the Helios User must specify this on the input!
                "price_factor"       : 0.01               , # HBC Source Prices are in cents/kWh and need to be converted to euro/kWh
#               "source_provider"    : "frank_energie"    , # Use Markup and Source Has VAT from Frank Energie (unless overruled in this profile, so do not specify source_has_vat and markup_import & _export)
#               "target_provider"    : "frank_energie"    , # Use Markup and Target Needs VAT from Frank Energie (unless overruled in this profile, so do not specify import_needs_vat and markup_import & _export)
            },
            "hbc_marks": { # HBC Format (can be from different Source and Target Providers, specify via source_provider and target_provider) - has only a single price
                "name"               : "HBC (Marks)"      , # Provider Name
                "data_path"          : "marks"            , # Provider Data Path to the Prices 
                "ts_format"          : "iso"              , # Provider Timestamp Format
                "ts_key"             : "start"            , # Provider Timestamp Key, ts_end: "end"
                "price_key"          : "price"            , # Provider Price     Key (price type is only applicable to this field, if other prices are provided then this must be the import price)
                "price_type"         : "import"           , # Price Type ("market", "import", "export") of the Source Price Data of the provider for field with price key, this is a default but the Helios User must specify this on the input!
                "price_factor"       : 0.01               , # HBC Source Prices are in cents/kWh and need to be converted to euro/kWh
#               "source_provider"    : "frank_energie"    , # Use Markup and Source Has VAT from Frank Energie (unless overruled in this profile, so do not specify source_has_vat and markup_import & _export)
#               "target_provider"    : "frank_energie"    , # Use Markup and Target Needs VAT from Frank Energie (unless overruled in this profile, so do not specify import_needs_vat and markup_import & _export)
            },
            "frank_energie_nl": {
                "name"               : "Frank Energie (Import)",
                "data_path"          : "prices"           ,
                "ts_format"          : "iso"              ,
                "ts_key"             : "from"             , # ts_end: "till"
                "price_key"          : "price"            , 
                "price_type"         : "import"           ,
                "price_factor"       : 1.0                , # Prices are in euro/kWh (Note: HBC converts the prices to cents/kWh)
                "source_has_vat"     : True               ,
                "import_needs_vat"   : True               ,
                "export_needs_vat"   : True               ,
                "markup_import"      : 0.01500            , # incl btw: 0.01815
                "markup_export"      : 0.01050            , # incl btw: 0.01271
                "factor_import"      : 1.000              , # Not applicable in NL (for testing use 1.1)
                "factor_export"      : 1.000              , # Not applicable in NL (for testing use 0.9)
            },
            "frank_test": {
                "name"               : "Frank Energie (Test)",
                "data_path"          : "prices"           ,
                "ts_format"          : "iso"              ,
                "ts_key"             : "from"             , # ts_end: "till"
                "price_key"          : "price"            , 
                "price_type"         : "import"           ,
                "price_factor"       : 1.0                , # Prices are in euro/kWh (Note: HBC converts the prices to cents/kWh)
                "source_has_vat"     : True               ,
                "import_needs_vat"   : True               ,
                "export_needs_vat"   : True               ,
                "markup_import"      : 0.01500            , # incl btw: 0.01815
                "markup_export"      : 0.01050            , # incl btw: 0.01271
                "factor_import"      : 1.000              , # Not applicable in NL (for testing use 1.1)
                "factor_export"      : 1.000              , # Not applicable in NL (for testing use 0.9)
                "vat_rate"           : DEFAULT_VAT_RATE_TEST  , # Dutch VAT        (using 2026 value 0.21 for testing)
                "energy_tax"         : DEFAULT_ENERGY_TAX_TEST, # Dutch Energy Tax (using 2026 value 0.09161 excl VAT for testing)
            },
            "zonneplan": {
                "name"               : "Zonneplan"        ,
                "price_type"         : "import"           ,
                "source_has_vat"     : True               ,
                "import_needs_vat"   : True               ,
                "export_needs_vat"   : True               ,
                "markup_import"      : 0.01653            , # incl btw: 0.0200 incl btw
                "markup_export"      : 0.01653            , # incl btw: 0.0200 incl btw
            },
            "energy_zero": {
                "name"               : "EasyEnergy, EnergyZero / ANWB Energie",
                "price_type"        : "import"            ,
                "source_has_vat"     : False              ,
                "import_needs_vat"   : True               ,
                "export_needs_vat"   : True               ,
                "markup_import"      : 0.0175             ,
                "markup_export"      : 0.0175             ,
            },
            "tibber": {
                "name"               : "Tibber"           ,
                "price_type"        : "import"           ,
                "source_has_vat"     : True               ,
                "import_needs_vat"   : True               ,
                "export_needs_vat"   : True               , 
                "markup_import"      : 0.01653            , # incl btw: 0.0200 incl btw
                "markup_export"      : 0.01653            , # incl btw: 0.0200 incl btw
            },
            "engie": { # WARNING also used for regression testing, keep a copy in engie_test when changed!
                "name"               : "Engie (Belgium)",
                "price_type"         : "import"           , # Use Grid Clock (not Engie) as Source Profile when market prices are used in the source
                "source_has_vat"     : True               , # VAT included in Import Price as Source 
                "import_needs_vat"   : True               , # Import Price will need VAT in target
                "export_needs_vat"   : False              , # Export Price will not need VAT in target (vat on export/feedback/sell not applicable in Belgium)
                "markup_import"      : 0.007639           , # 0.01 * 0.7639 ct/kWh -> 0.007639 euro/kWh
                "markup_export"      : 0.013135           , # 0.01 * 1.3135 ct/kWh -> 0.013135 euro/kWh
                "factor_import"      : 1.039              , # Net losses for import (0.1039 is from euro/MWh to ct/kWh but espot15 in HBC is already in ct/kWh and already converted to euro/kWh)
                "factor_export"      : 1.000              , # Net losses for export (1.0000 idem as import, no losses currently for export)
                "vat_rate"           : BELGIUM_VAT_RATE   , # Belgium VAT 6%
                "energy_tax"         : 0.098431           , # Rubbere 2026-11-13: BE network 0.050505 + (excise 0.04876 + federal 0.0020417)/1.06, excl. VAT (Helios adds 6% VAT -> 10.43 ct/kWh). Was 0.0; 
            },
            "engie_test": { # Keep the old engie profile for a test case
                "name"               : "Engie Old (Belgium)",
                "price_type"         : "import"           , # Use Grid Clock (not Engie) as Source Profile when market prices are used in the source
                "source_has_vat"     : True               , # VAT included in Import Price as Source 
                "import_needs_vat"   : True               , # Import Price will need VAT in target
                "export_needs_vat"   : False              , # Export Price will not need VAT in target (vat on export/feedback/sell not applicable in Belgium)
                "markup_import"      : 0.007639           , # 0.01 * 0.7639 ct/kWh -> 0.007639 euro/kWh
                "markup_export"      : 0.013135           , # 0.01 * 1.3135 ct/kWh -> 0.013135 euro/kWh
                "factor_import"      : 1.039              , # Net losses for import (0.1039 is from euro/MWh to ct/kWh but espot15 in HBC is already in ct/kWh and already converted to euro/kWh)
                "factor_export"      : 1.000              , # Net losses for export (1.0000 idem as import, no losses currently for export)
                "vat_rate"           : 0.06               , # Belgium VAT 6%
                "energy_tax"         : 0.098431           , # Belgium Energy Tax is zero (no longer zero in the new engie profile)
            },
            "frank_energie_be": {
                "name"               : "Frank Energie (Belgium)",
                "price_type"         : "import"           , # Use a Generic Provider (not FE Belgium) as Source Profile when market prices are used in the source
                "source_has_vat"     : True               , # VAT included in Import Price as Source 
                "import_needs_vat"   : True               , # Import Price will need VAT in target
                "export_needs_vat"   : False              , # Export Price will need VAT in target (not applicable in Belgium)
                "markup_import"      : 0.015              , # Daydreamer: 1.15 ct / kWh 
                "markup_export"      : 0.015              , # Daydreamer: 1.15 ct / kWh
                "factor_import"      : 1.068              , # Net losses for import (0.1068 is from euro/MWh to ct/kWh but belpex in HBC is already in ct/kWh and already converted to euro/kWh)
                "factor_export"      : 1.000              , # Net losses for export (1.0000 idem as import, no losses currently for export)
                "vat_rate"           : BELGIUM_VAT_RATE   , # Belgium VAT 6%
                "energy_tax"         : 0.063906           , # Daydreamer: 0.063906 euro/kwh excluding VAT =  6.774 ct/kwh / 1.06 / 100 = (1.16 ct (groenestroomcertificaat premie) + 0.371 ct (WWK premie) + 5.0328 ct (bijzondere accijns) + 0.2042 ct (bijdrage op energie)) / 1.06 / 100
            },
            "netherlands": { # Dutch Provider (default markups, vat and energy tax and market price, use only as Source Provider)
                "name"               : "Dutch Provider Profile",
#               "price_type"         : "import"           , # Assuming Import Prices as Source Price (specified on the Helios Dashboard)
#               "price_factor"       : 1.0                , # Assuming Source Prices are in cents/kWh (when coming from HBC the main provider will be used for the price factor of 0.01)
                "source_has_vat"     : True               , # Assuming Source Prices include VAT
                "import_needs_vat"   : True               , # Assuming Target Import Prices need VAT in Target Price Arrays
                "export_needs_vat"   : True               , # Assuming Target Export Prices need VAT in Target Price Arrays  
                "markup_import"      : DEFAULT_PROV_MARKUP, # Estimated Provider (Import) Markup
                "markup_export"      : DEFAULT_PROV_MARKUP, # Estimated Provider (Export) Markup
                "vat_rate"           : DEFAULT_VAT_RATE   , # Dutch VAT is not applicable
                "energy_tax"         : DEFAULT_ENERGY_TAX , # Dutch Energy Tax is applicable
            },
            "belgium": { # Belgium Provider (default markups, vat and energy tax and market price, use only as Source Provider)
                "name"               : "Belgium Provider Profile",
#               "price_type"         : "import"           , # Assuming Import Prices as Source Price (specified on the Helios Dashboard)
#               "price_factor"       : 1.0                , # Assuming Source Prices are in cents/kWh (when coming from HBC the main provider will be used for the price factor of 0.01)
                "source_has_vat"     : True               , # Assuming Source Prices include VAT
                "import_needs_vat"   : True               , # Assuming Target Import Prices need VAT in Target Price Arrays
                "export_needs_vat"   : True               , # Assuming Target Export Prices need VAT in Target Price Arrays
                "markup_import"      : DEFAULT_PROV_MARKUP, # Estimated Provider (Import) Markup
                "markup_export"      : DEFAULT_PROV_MARKUP, # Estimated Provider (Export) Markup
                "factor_import"      : 1.000              , # Net losses for import (see Engie for an example, here assumed to be disabled with 1.0)
                "factor_export"      : 1.000              , # Net losses for export (see Engie for an example, here assumed to be disabled with 1.0)
                "vat_rate"           : BELGIUM_VAT_RATE   , # Belgim VAT is not applicable
                "energy_tax"         : 0.098431           , # Rubbere 2026-11-13: BE network 0.050505 + (excise 0.04876 + federal 0.0020417)/1.06, excl. VAT (Helios adds 6% VAT -> 10.43 ct/kWh). Was 0.0; 
            },
            DEFAULT_ENERGY_PROVIDER: { # Default Provider ("custom", used when the provider key does not exist or when no provider key is specified, in the near future the settings can be configured on the Helios Dashboard)
                "name"               : "Custom Provider Profile",
#               "price_type"         : "import"           , # Assuming Import Prices as Source Price (specified on the Helios Dashboard)
#               "price_factor"       : 1.0                , # Assuming Source Prices are in cents/kWh (when coming from HBC the main provider will be used for the price factor of 0.01)
                "source_has_vat"     : True               , # Assuming Source Prices include VAT (do we need a source has tax?), ignored for market price
                "import_needs_vat"   : True               , # Assuming Target Import Prices need VAT in Target Price Arrays
                "export_needs_vat"   : True               , # Assuming Target Export Prices need VAT in Target Price Arrays (disable in Belgium)
                "markup_import"      : DEFAULT_PROV_MARKUP, # Estimated Provider (Import) Markup
                "markup_export"      : DEFAULT_PROV_MARKUP, # Estimated Provider (Export) Markup
                "factor_import"      : 1.000              , # Net losses for import (see Engie for an example, here assumed to be disabled with 1.0)
                "factor_export"      : 1.000              , # Net losses for export (see Engie for an example, here assumed to be disabled with 1.0)
                "vat_rate"           : DEFAULT_VAT_RATE   , # VAT (NL: 0.21, BE: 0.06)
                "energy_tax"         : DEFAULT_ENERGY_TAX , # Energy Tax (not applicable in Belgium
            },

            "grid_clock": { # Generic Provider for Source Prices (from HBC), cannot be used for Target Profiles!
                "name"               : "Grid Clock XX (any country)", 
                "price_type"         : "market"           , # Source Prices are Grid Clock BE with eSpot15 in ct/kWh (in HBC, in Grid Clock euro/MWh) which implies market
                "price_factor"       : 0.001              , # Conversion Factor for the Source Price from euro/MWh to euro/kWh (Only applicable when used as the MAIN Provider, see the price factor in the HBC Profile)
                "source_has_vat"     : False              , # Market Price as Source so no VAT in source
                "import_needs_vat"   : False              , # Import and Export Prices are not applicable
                "markup_import"      : 0.0                , # Markup for import not applicable (profile only used for market prices) 
                "markup_export"      : 0.0                , # Markup for export not applicable (profile only used for market prices) 
                "factor_import"      : 1.000              , # Net losses for import not applicable (only used for market prices) 
                "factor_export"      : 1.000              , # Net losses for export not applicable (only used for market prices)         
                "vat_rate"           : 0.0                , # VAT is not applicable for Spot Prices
                "energy_tax"         : 0.0                , # Energy Tax is not applicable for Spot Prices
            },
            "nordpool": { # Generic Provider for Source Prices, cannot be used for Target Profiles
                "name"               : "Nordpool Spot"    , # Provider Name
                "data_path"          : "raw_today"        , # Provider Data Path to the Prices for today (does not include raw_tomorrow!)
                "ts_format"          : "iso"              , # Provider Timestamp Format
                "ts_key"             : "start"            , # Provider Timestamp Key, ts_end: "end"
                "price_key"          : "value"            , # Provider Price     Key
                "price_type"         : "market"           , # Price Type of the Source Price Data of the provider ("market", "import", "export"), determines how to convert to output prices
#               "price_factor"       : 1.0                , # Conversion Factor for the Source Price to euro/kWh
                "source_has_vat"     : False              , # VAT excluded in the Source Prices of the provider (since price_type is market it will not be applied anyway for source)
                "markup_import"      : 0.0                , # Provider Markup (Opslag) for the Import Price 
                "markup_export"      : 0.0                , # Provider Markup (Opslag) for the Export Price (sometimes negative value)
                "vat_rate"           : 0.0                , # VAT is not applicable
                "energy_tax"         : 0.0                , # Energy Tax is not applicable
            },
            DEFAULT_GENERIC_PROVIDER: { # Generic Provider (no markups, vat and energy tax and market price, use only as Source Provider)
                "name"               : "Generic Provider Profile (Market Price)",
                "price_type"         : "market"           , # Assuming Import Prices as Source Price
                "price_factor"       : 1.0                , # Assuming Source Prices are in euro/kWh 
                "source_has_vat"     : False              , # Assuming Source Prices exclude VAT
                "markup_import"      : 0.0                , # Estimated Provider (Import) Markup
                "markup_export"      : 0.0                , # Estimated Provider (Export) Markup
                "vat_rate"           : 0.0                , # VAT is not applicable
                "energy_tax"         : 0.0                , # Energy Tax is not applicable
            },
        },
    }
    CONVERT_PROFILE_NAME_TO_KEY = { # Convert the (HBC or Other) Price Profile Name into a Helios Price Profile Key
        "Zonneplan"                    : "zonneplan"    , 
        "Energy Zero"                  : "energy_zero"  ,
        "EasyEnergy, EnergyZero (core)": "energy_zero"  ,
        "Frank Energie"                : "frank_energie_nl", 
        "Frank Test"                   : "frank_test"   , # Only used for testing, not for production
        "Tibber (core)"                : "tibber"       ,
        "Tibber (custom)"              : "tibber"       ,
        "Engie"                        : "engie"        , 
        "Engie Test"                   : "engie_test"   , # Only used for testing, not for production  
        "Frank Energie België"         : "frank_energie_be", 
        "Netherlands"                  : "netherlands"  ,
        "Belgium"                      : "belgium"      , 
        "Grid Clock"                   : "grid_clock"   , # Temporary All Grid Clock XX Data Sources are converted to Source Profile "Grid Clock" in Helios Optimizer HBC Task
        "Grid Clock BE"                : "grid_clock"   , # All Grid Clock Countries can be handled by the same source profile
        "Grid Clock NL"                : "grid_clock"   , # All Grid Clock Countries can be handled by the same source profile
        "Nordpool (core)"              : "nordpool"     , # No Tax, VAT and markup, market price
        "Nordpool (custom)"            : "nordpool"     , # No Tax, VAT and markup, market price
        "Generic"                      : "generic"      , # No Tax, VAT and markup, market price
        "ENTSO-E"                      : "custom"       , # ENTSO-E provides a market price but additional components like tax, vat and markups can be added in the configuration (use Generic)
        "Amber Electric"               : "custom"       , # No specific data known (may require user customization)
        "GE-Spot"                      : "custom"       , # No specific data known (may require user customization)
        "PVPC (Spain)"                 : "custom"       , # No specific data known (may require user customization)
        "Octopus Energy"               : "custom"       , # No specific data known (may require user customization)
        "Omie"                         : "custom"       , # No specific data known (may require user customization)
    }

    def __init__(self, main_provider: str = DEFAULT_ENERGY_PROVIDER, helios_config: dict = None, profile_override: dict = None, target_tz: Any = NO_TIME_ZONE, target_step_size: int = TARGET_STEP_SIZE, export_tax_enabled: bool = False, round_prices: int = ROUND_PRICES_EURO, raise_error: bool = True):
        """Initialize the parser using a provider key and optional custom overrides."""
        # Get the generic defaults for the provider profiles (applicable to all providers when not specified in the provider profile):
        if helios_config: self.update_price_config(helios_config) # First update the Price Providers Profiles and the Defaults for the Profiles from the Helios Configuration (Only when specified)

        provider_defaults = self.provider_profiles.get(self.PROVIDER_DEFAULTS_ATTR, {}) 
        default_ts_key             = provider_defaults.get('ts_key'    , self.DEFAULT_TS_KEY    )
        default_price_key          = provider_defaults.get('price_key' , self.DEFAULT_PRICE_KEY )
        default_export_key         = provider_defaults.get('export_key', self.DEFAULT_EXPORT_KEY) 
        default_market_key         = provider_defaults.get('market_key', self.DEFAULT_MARKET_KEY) 

#       providers = self.provider_profiles.get(self.PROVIDERS_ATTR, {}) # Get all Providers from the Price Profiles Dictionary
#       main_provider = main_provider.lower() if main_provider else self.DEFAULT_PROVIDER
#       self.base_profile = providers.get(main_provider, providers[]) # Get the Price Profile for the specified Provider Key (Or use the Custom Profile when key not found)
        self.base_key, self.base_profile = self.get_provider_profile(main_provider, self.DEFAULT_ENERGY_PROVIDER) # Get key and profile for the main provider
        if not self.base_profile:
            raise ValueError(f"No Provider Profile Available for provider key '{main_provider}'")

        # Determine the Provider Profile (with optional overrides) and Target Time Zone:
        profile_override       = profile_override or {} # Optional Provider Config override in the constructor
        self.main_profile      = {**self.base_profile, **profile_override} # Optionally Override the Provider Profile in the constructor
        self.target_tz         = self._resolve_timezone(target_tz)   # Resolve the specified Target Time Zone
        self.target_step_size  = target_step_size   # Step Size of the Target Price Arrays
        self.export_tax_enabled= export_tax_enabled # Export Tax enabled (when Net Metering Enabled (Salderingsregeling) for 2026, if enabled Energy Tax will be included in Export Price
        self.round_prices      = round_prices       # Rounding of prices of the Target Price Arrays
        self.default_ts_key    = default_ts_key     # Default Timestamp key will also work (next to the Provider Timestamp key)
        self.default_price_key = default_price_key  # Default Price key is used for intermediate
        self.default_export_key= default_export_key # Default Export Price key will also work (next to the Provider Export Price key)
        self.default_market_key= default_market_key # Default Market Price key will also work (next to the Provider Market Price key)
        self.raise_error       = raise_error        # Raise an Exception when an error occurs in the parsing of the price data (if disabled an error will be logged and an empty price array will be returned)
 
        # The Provider Profile defines how the price data is structured in the price source 
        self.ts_key                   = self.main_profile.get("ts_key"               , default_ts_key    )
        self.price_key                = self.main_profile.get("price_key"            , default_price_key )
        self.export_key               = self.main_profile.get("export_key"           , None              ) # Export Price Key is optional (not all providers have also a export price in the data)
        self.market_key               = self.main_profile.get("market_key"           , None              ) # Export Price Key is optional (not all providers have also a market price in the data)
        self.data_path                = self.main_profile.get("data_path"            , provider_defaults.get('data_path'          , self.DEFAULT_DATA_PATH       ))
        self.ts_format                = self.main_profile.get("ts_format"            , provider_defaults.get('ts_format'          , self.DEFAULT_TS_FORMAT       ))
        self.price_type               = self.main_profile.get("price_type"           , provider_defaults.get('price_type'         , self.DEFAULT_PRICE_TYPE      ))
        self.price_factor             = self.main_profile.get("price_factor"         , provider_defaults.get('price_factor'       , self.DEFAULT_PRICE_FACTOR    ))
        self.max_fallback_days        = self.main_profile.get("max_fallback_days"    , provider_defaults.get('max_fallback_days'  , self.DEFAULT_MAX_FB_DAYS     )) # For how many days due we use old source prices

        # Use Source Provider Attributes 'Source has VAT' and Markup for Import and Export when specified for this Provider 
        self.source_vat_rate          = self.main_profile.get("vat_rate"             , provider_defaults.get('vat_rate'           , self.DEFAULT_VAT_RATE        )) # Provider VAT only used with Source Price
        self.source_energy_tax        = self.main_profile.get("energy_tax"           , provider_defaults.get('energy_tax'         , self.DEFAULT_ENERGY_TAX      )) # Provider Energy Tax only used with Source Price
        self.source_has_vat           = self.main_profile.get("source_has_vat"       , provider_defaults.get('source_has_vat'     , self.DEFAULT_SRCE_HAS_VAT    )) # Source Price includes VAT (not for marketing price)  
        self.source_markup_import     = self.main_profile.get("markup_import"        , provider_defaults.get('markup_import'      , self.DEFAULT_PROV_MARKUP     )) # Provider Markup (Opslag) for Import Prices (Default is a generic Markup)
        self.source_markup_export     = self.main_profile.get("markup_export"        , provider_defaults.get('markup_export'      , self.DEFAULT_PROV_MARKUP     )) # Provider Markup (Opslag) for Export Prices (Default is a generic Markup)
        self.source_factor_import     = self.main_profile.get("factor_import"        , provider_defaults.get('factor_import'      , self.DEFAULT_LOSS_FACTOR     )) # Provider Loss Factor     for Import Prices (Default is 1)
        self.source_factor_export     = self.main_profile.get("factor_export"        , provider_defaults.get('factor_export'      , self.DEFAULT_LOSS_FACTOR     )) # Provider Loss Factor     for Export Prices (Default is 1)

        # Target Attributes:
        self.target_vat_rate          = self.main_profile.get("vat_rate"             , provider_defaults.get('vat_rate'           , self.DEFAULT_VAT_RATE        )) # General VAT used for Target Prices
        self.target_energy_tax        = self.main_profile.get("energy_tax"           , provider_defaults.get('energy_tax'         , self.DEFAULT_ENERGY_TAX      )) # General Energy Tax used for Target Prices
        self.import_needs_vat         = self.main_profile.get("import_needs_vat"     , provider_defaults.get('import_needs_vat'   , self.DEFAULT_IMPORT_NEEDS_VAT)) # Target Import Price includes VAT (not for marketing price)
        self.export_needs_vat         = self.main_profile.get("export_needs_vat"     , provider_defaults.get('export_needs_vat'   , self.DEFAULT_EXPORT_NEEDS_VAT)) # Target Export Price includes VAT (not for marketing price)
        self.target_markup_import     = self.main_profile.get("markup_import"        , provider_defaults.get('markup_import'      , self.DEFAULT_PROV_MARKUP     )) # Provider Markup (Opslag) for Import Prices (Default is a generic Markup)
        self.target_markup_export     = self.main_profile.get("markup_export"        , provider_defaults.get('markup_export'      , self.DEFAULT_PROV_MARKUP     )) # Provider Markup (Opslag) for Export Prices (Default is a generic Markup)
        self.target_factor_import     = self.main_profile.get("factor_import"        , provider_defaults.get('factor_import'      , self.DEFAULT_LOSS_FACTOR     )) # Provider Loss Factor     for Import Prices (Default is 1)
        self.target_factor_export     = self.main_profile.get("factor_export"        , provider_defaults.get('factor_export'      , self.DEFAULT_LOSS_FACTOR     )) # Provider Loss Factor     for Export Prices (Default is 1)

        # Some Providers (like HBC) have prices that are retrieved from another (Source) Provider
        # Warning: If the current provider (e.g. HBC) has these attributes specified in the profile then these will be overwritten by the source provider attributes 
        self.source_provider = self.main_profile.get("source_provider", provider_defaults.get('source_provider', None))
        if (self.source_provider is not None): # Is another Source Provider Applicable (e.g. for HBC)?
#           source_profile = providers.get(self.source_provider.lower(), providers[self.DEFAULT_PROVIDER]) # Get the Price Profile for the Source Provider (or use the Custom)
            self.source_key, self.source_profile = self.get_provider_profile(self.source_provider, self.DEFAULT_GENERIC_PROVIDER) # Get the Price Profile for the Source Provider (or use the Generic)
            if (self.source_profile is not None): # Source Provider Found?
                self.source_vat_rate      = self.source_profile.get("vat_rate"        , self.source_vat_rate     )
                self.source_energy_tax    = self.source_profile.get("energy_tax"      , self.source_energy_tax   )
                self.source_has_vat       = self.source_profile.get("source_has_vat"  , self.source_has_vat      )
                self.source_markup_import = self.source_profile.get("markup_import"   , self.source_markup_import)
                self.source_markup_export = self.source_profile.get("markup_export"   , self.source_markup_export)
                self.source_factor_import = self.source_profile.get("factor_import"   , self.source_factor_import)
                self.source_factor_export = self.source_profile.get("factor_export"   , self.source_factor_export)

        # Some Source Providers are used to generate prices for another (Target) Provider
        # Warning: If the current provider (e.g. HBC) has these attributes specified in the profile then these will be overwritten by the target provider attributes 
        self.target_provider = self.main_profile.get("target_provider", provider_defaults.get('target_provider', None))
        if (self.target_provider is not None): # Is another Target Provider Applicable (e.g. your own provider has no API to retrieve dynamic prices)?
#           target_profile = providers.get(self.target_provider.lower(), providers[self.DEFAULT_PROVIDER]) # Get the Price Profile for the Target Provider (or use the Custom)
            self.target_key, self.target_profile = self.get_provider_profile(self.target_provider, self.DEFAULT_ENERGY_PROVIDER) # Get the Price Profile for the Target Provider (or use the Custom)
            if (self.target_profile is not None): # Target Provider Found?
                self.target_vat_rate      = self.target_profile.get("vat_rate"        , self.target_vat_rate     )
                self.target_energy_tax    = self.target_profile.get("energy_tax"      , self.target_energy_tax   )
                self.import_needs_vat     = self.target_profile.get("import_needs_vat", self.import_needs_vat    )
                self.export_needs_vat     = self.target_profile.get("export_needs_vat", self.export_needs_vat    )
                self.target_markup_import = self.target_profile.get("markup_import"   , self.target_markup_import)
                self.target_markup_export = self.target_profile.get("markup_export"   , self.target_markup_export)
                self.target_factor_import = self.target_profile.get("factor_import"   , self.target_factor_import)
                self.target_factor_export = self.target_profile.get("factor_export"   , self.target_factor_export)

    # Converts a Single Source Price (for a specific Price Type) into the Target Prices (All Types: Market, Import and Export Price).
    def _convert_price(self, step_ts, source_price, source_export_price = None, source_market_price = None, price_type = None, price_factor: float = None, source_has_vat: bool = None, import_needs_vat = None, export_needs_vat = None):
        """Converts a Single Source Price (for a specific Price Type) into the Target Prices (All Types: Market, Import and Export Price)."""

        base_price, import_price, export_price = 0.0, 0.0, 0.0 # Initialize Target Prices
        if source_price is not None:
            # JR2026-12-21: Quickfix for HBC+ Price Data that contains an Export Price equal to the Import Price and a Market Price of null
            # In this case the export price is not available but HBC+ has sourced it anyway in the Energy Price Data
            if (source_price == source_export_price) and (source_market_price is None): # Source Price (Import Price) is equal to Source Export Price and Market Price is None?
                source_export_price = None # Reset the source export price and DO use the helios price conversion for the export price!

            # Determine the 'Source (Price) Type', 'Source Price Factor', 'Source Has VAT' and 'Target Needs VAT' (from arguments or from provider settings):
            price_type       = (price_type       if price_type        is not None else self.price_type        )
            price_factor     = (price_factor     if price_factor      is not None else self.price_factor)
            has_vat          = (source_has_vat   if source_has_vat    is not None else self.source_has_vat     ) # Make sure to disable source has vat for sources of market prices
            import_needs_vat = (import_needs_vat if import_needs_vat  is not None else self.import_needs_vat   )
            export_needs_vat = (export_needs_vat if export_needs_vat  is not None else self.export_needs_vat   )

            price = price_factor * float(source_price)  # Make sure the Price is a float and convert to euro/kWH using the Source Price Factor
            source_vat_factor = (1.0 + self.source_vat_rate) if has_vat and (price_type != PT_MARKET) else 1.0 # Determine the VAT factor from the VAT percentage (disabled for Market Price as Source)
            price_ex_vat = (price / source_vat_factor) # Remove the VAT from the price when included 

            # Depending on the Price Type: Determine the Market Price without VAT
            if price_type   == PT_MARKET:  # Already a Market Price?
                base_price = price_ex_vat # Just copy the Price
            elif price_type == PT_IMPORT: # Import Price?
                base_price = (price_ex_vat - self.source_energy_tax - self.source_markup_import) / self.source_factor_import # Subtract the Energy Tax and the Import Markup and Divide by Import Loss Factor
            elif price_type == PT_EXPORT: # Export Price?
                base_price = (price_ex_vat + self.source_markup_export) / self.source_factor_export # Add the Export Markup and Divide by Export Loss Factor 
            
            else: # Invalid Price Type!
                error_message = f"Invalid Price Type {price_type}!"
                if self.raise_error:
                    raise TypeError(error_message)

                _LOGGER.error(f"[{PRICE_PARSER_NAME}-Convert_Price] Error: {error_message}")
                base_price = 0.0 # No price available

            # Calculate the Target (Market, Import and Export) Price:
            import_vat_factor = (1.0 + self.target_vat_rate) if import_needs_vat else 1.0 # Target VAT applicable for import? -> Use VAT Factor else 1.0
            export_vat_factor = (1.0 + self.target_vat_rate) if export_needs_vat else 1.0 # Target VAT applicable for export? -> Use VAT Factor else 1.0 (for example in Belgium VAT is not applicable for export)
            target_energy_tax_for_import = self.target_energy_tax # Energy Tax is always included in the Import Price
            target_energy_tax_for_export = self.target_energy_tax if self.export_tax_enabled else 0.0 # Energy Tax is included in the Export Price when Export Tax is enabled (for 2026 in NL: Energy Tax may be included in the Export Price)
            import_price = import_vat_factor * ((self.target_factor_import * base_price) + self.target_markup_import + target_energy_tax_for_import) # Import Price with optional VAT (Energy Tax is always applicable)
            export_price = export_vat_factor * ((self.target_factor_export * base_price) - self.target_markup_export + target_energy_tax_for_export) # Export Price with optional VAT (for 2026 in NL: Energy Tax may be included in the Export Price))
            
            # If a Source Market Price is already in the Source Price Data then the price_factor * Source Market Price is used and else the converted Market Price is used
            # If a Source Export Price is already in the Source Price Data then the price_factor * Source Export Price is used and else the converted Export Price is used
            # If a Source Export Price is provided then it is ALSO assumed that the Source Price is the Import Price (and NO conversions are needed except for the price factor)
            target_market_price = base_price   if (source_market_price is None) else price_factor * source_market_price
            target_export_price = export_price if (source_export_price is None) else price_factor * source_export_price
            target_import_price = import_price if (source_export_price is None) else price_factor * source_price  

        return { # Return a Dictionary with the Step Datetime and the 3 Target (Market, Import and Export) Prices
            TARGET_DT_KEY: step_ts                               , # Step Datetime 
            TARGET_MP_KEY: round(target_market_price, self.round_prices), # Market Price (never has VAT)
            TARGET_IP_KEY: round(target_import_price, self.round_prices), # Import Price including Import Markup, Energy Tax and optional VAT
            TARGET_EP_KEY: round(target_export_price, self.round_prices)  # Export Price including Export Markup and with optional VAT
        }

    # Resolve the specified timezone configuration:
    def _resolve_timezone(self, tz_cfg: Any = None):
        """Resolve the timezone which can be None (for local system timezone), a TZ IANA string key or Time Delta in Minutes (compared to UTC).
        In all other cases the specified TZ configuration is assumed to be already a TimeZone and is returned as-is.
        """
        # 1. No timezone specified (None), use the Local System Timezone
        if not tz_cfg: # No TimeZone specified
            return datetime.now().astimezone().tzinfo # Get the local system timezone from the datetime (now)
    
        # 2. IAN TZ key specified as a TimeZone description (e.g. "Europe/Amsterdam")
        if isinstance(tz_cfg, str): # IANA Timezone string key specified?
            try:
                return ZoneInfo(tz_cfg) # Return the TimeZone based on the ZoneInfo key
            except ZoneInfoNotFoundError as e: # Warning: ZoneInfo does not work (ZoneInfo key is not found)
                # If IANA-database is missing (e.g. Windows), use the system-timezone
                _LOGGER.error(f"[{PRICE_PARSER_NAME}-Resolve-Timezone] Exception: {repr(e)}")
                return datetime.now().astimezone().tzinfo
        
        if isinstance(tz_cfg, int): # TimeZone Delta specified in Minutes (must be between -1440 (-24h) and +1440 (+24h))
            return timezone(timedelta(minutes=tz_cfg))

        return tz_cfg # Return the input when tz_cfg is already a ZoneInfo object

    # Parse the Timestamp Value (An Integer, Float or String in the Timestamp Format) with optional Timezone info into a Naive DateTime for the Target Timezone
    def _parse_timestamp(self, ts_val: Union[str, int, float], ts_format: str = None, target_tz: Any = NO_TIME_ZONE) -> datetime:
        """
        Parse the Timestamp Value into a Naive DateTime for the Target TimeZone.
        The Time will be shifted to the Target TimeZone when a Source TimeZone is available.
        The Timestamp Value can have different formats (with or without a TimeZone)
        - Unix Integer or Float Value with (always) UTC timezone, Time will be shifted from +00:00 to the Target Timezone 
        - ISO Timestamp String with a specific TimeZone (e.g. +02:00 or -04:00 or Z (+00:00) for Zulu time), Time will be shifted from the specified Timezone to the Target Timezone
        - Local Time with a specific format (e.g. "%Y-%m-%d %H:%M:%S" or "%Y%m%d"), no Timezone can be specified and no timeshift to the Target Timezone will occur
        Typically the Timestamp Format and Target Timezone of the EnergyPriceParser class are used but both variables can be specified as an argument for parse timestamp.
        The function will return a Naive Datetime for the Target Zone but WITHOUT a Timezone!
        """
        # Determine the Timestamp Format (for the Source) and the Target Timezone (from arguments or from provider settings):
        ts_format = ts_format                         if ts_format else self.ts_format  # Use the Timestamp Format of the Parser unless a different Timestamp Format is specified in the arguments
        target_tz = self._resolve_timezone(target_tz) if target_tz else self.target_tz  # Use the Target Timezone  of the Parser unless a different Target Timezone  is specified in the arguments
        
        # Convert the Timestamp Value to a Datetime (with an optional Timezone):
        try:
            if ts_format == "unix": # Unix timestamp format (integer count of seconds since 1970-01-01 00:00:00) (Timezone is ALWAYS UTC, will be shifted later to the Target Timezone)
                dt = datetime.fromtimestamp(float(ts_val), tz=timezone.utc) # Convert Timestamp Integer or Float to a Datetime with UTC Timezone
            elif ts_format == "iso": # ISO timestamp format (allows for specification of a Timezone which will be shifted later to the Target Timezone)
                dt = datetime.fromisoformat(str(ts_val).replace("Z", "+00:00")) # Convert ISO Timestamp String to a Datetime with the specified but optional Timezone ("Z" is not supported by fromisoformat so is first replaced by UTC/+00:00 timezone)
            else: # Local Timezone in the specified format (e.g. ), No TimeZone in the format so assumed to be already in the TARGET timezone (no shift will be done)
                dt = datetime.strptime(str(ts_val), ts_format) # Convert Timestamp String to a Datetime without a Timezone
        
        except Exception as e:
            error_message = f"Invalid Timestamp {ts_val}: {repr(e)}!"
            if self.raise_error:
                raise ValueError(error_message)

            _LOGGER.error(f"[{PRICE_PARSER_NAME}-Parse-Timestamp] Exception: {error_message}")
            return None

        # Convert the Datetime to the Target Timezone:
        if dt.tzinfo is not None: # Timezone Aware Datetime?
            dt = dt.astimezone(target_tz) # Convert Datetime to the Target Timezone
        else: # Timezone Naive Datetime (No Timezone Info)!
            # Assume the Datetime is already in the Target Timezone (no timeshift needed)
            dt = dt.replace(tzinfo=target_tz) # Set the Target Timezone in the Datetime

        return dt.replace(tzinfo=None) # Return the Datetime but without Timezone information

    # Retrieve Nested Data from the specified Data Dictionary using the specified Path:
    def _get_nested_data(self, data_dict: Any, path: str) -> Any:
        """
        Retrieve the Nested Data from the Data Dictionary using the specified Path. 
        The path can have multiple levels divided by dots (e.g. 'attributes.data.prices') or can be None.
        The nested data is returned. If the path is not found [] is returned. 
        If the path is None then the orginal data is returned.
        """
        if not path: # No path provided?
            return data_dict # Just return the provided data dictionary

        # Search for the path in the provided data dictionary:
        for key in path.split('.'): # For each key in the path (from left to right)

            if isinstance(data_dict, dict): # Is the data a dictionary?
                if key in data_dict.keys(): # Does the key exist in the dictionary?
                    data_dict = data_dict.get(key, []) # Get the data below the key and goto the next key (if available)
                
                else: # Key does not exist
                    if data_dict is None or (len(data_dict) == 0):
                        error_message = f"Price Data is empty or not available!"
                    else:
                        error_message = f"Key '{key}' does not exist, Path '{path}' not Found in Price Data!"
                    if self.raise_error:
                        raise KeyError(error_message)

                    _LOGGER.error(f"[{PRICE_PARSER_NAME}-Extract-Nested-Data]: {error_message}")
                    return [] # Key not found so return an empty list

            else: # Is the data not or no longer a dictionary
                error_message = f"Invalid Dictonary Structure for key '{key}', Path '{path}' not Found in Price Data!"
                if self.raise_error:
                    raise KeyError(error_message)

                _LOGGER.error(f"[{PRICE_PARSER_NAME}-Extract-Nested-Data]: {error_message}")
                return [] # Data not or no longer a dictionary so return an empty list

        return data_dict # Path has been found so return the data below the path   

    # Group Input Price Records (Items) by Step (e.g. 60, 30 or 15 min).
    def _group_by_step (self, source_price_list, target_step_size: int = None):
        """
        Retrieves the Timestamp and the Price from the Input Price Array
        Groups Input Price Records (Items) by Step in a Bucket.
        Compresses Records with a shorter step size to the required Step Size by averaging the Price within the Bucket.
        """
        if target_step_size is None: target_step_size = self.target_step_size # Use the Step Size from the constructor when not specified
        # Remark: Defaultdict adds a new key automatically when the key does not yet exist, Each record is a list to group prices for the same step
        grouped_step_prices: Dict[datetime, List[any]] = defaultdict(list) # Initialize the Grouped Step Prices Dictionary (empty), any in python 3.10: float | tuple[float, float, float]
        
        for item in source_price_list: # For each Price Record (Item) in the Source Price Array:
            if not isinstance(item, dict): # Price Record is not a dictionary?
                _LOGGER.warning(f"[{PRICE_PARSER_NAME}-Group-By-Step]: Invalid Price Record ({str(item)}) ignored!")
                continue # Ignore Items that are not a Dictionary

            # Determine the Raw Timestamp (ts) and the Raw Price Value (with Field Keys from Provider Settings and from Defaults)
            # Try both the json keys from the provider settings and if not found try the default keys to retrieve the timestamp and the price:
#           ts_raw     = item.get(self.ts_key    ) if (item.get(self.ts_key    ) is not None) else item.get(self.default_ts_key    ) # Use Provider ts     key or default ts     key to retrieve the timestamp 
#           price_raw  = item.get(self.price_key ) if (item.get(self.price_key ) is not None) else item.get(self.default_price_key ) # Use Provider price  Key or default price  key to retrieve the (usually) import price            
            ts_raw     = item.get(self.ts_key    , None) if (self.ts_key is not None   )  else None # Use Provider ts     key to retrieve the timestamp              or return None
            price_raw  = item.get(self.price_key , None) if (self.price_key is not None)  else None # Use Provider price  key to retrieve the (usually) import price or return None

            # Retrieve the optional export and/or market price:
            export_raw = item.get(self.export_key, None) if (self.export_key is not None) else None # Use Provider export Key to retrieve the export price or return None
            market_raw = item.get(self.market_key, None) if (self.market_key is not None) else None # Use Provider market Key to retrieve the market price or return None

            if (ts_raw is not None) and (price_raw is not None): # Price Record contains a Timestamp and an  Price Value?
                try:
                    # Parse the timestamp into a Naive Datetime for the Target Timezone (as specified in the __init__)
                    # Warning: Afterwards the Timezone info is REMOVED!
#                   dt_obj = datetime.fromisoformat(str(dt_raw)).replace(tzinfo=None) # JR2026-09-22 Replaced by _parse_timestamp
                    dt_obj      = self._parse_timestamp(ts_raw) 
                    price_float  = float(price_raw)
                    export_float = float(export_raw) if (export_raw is not None) else None
                    market_float = float(market_raw) if (market_raw is not None) else None

                    if export_float or market_float:
                        prices = (price_float, export_float, market_float) # Tuple with 3 prices available (One of export or market can be None)
#                       prices = price_float # overwrite for now
                    else:
                        prices = price_float # Only 1 price available
                            
                    # Create a Bucket Datetime that fits the Step Size in minutes and add all Prices related to this Bucket (can be one or multiple)
                    # Multiple Price Records can result in the same bucket (e.g. for a Step Size of 60 min, all HH:00, HH:15, HH:30 and HH:45 min Price Records will have the same Bucket Time of HH:00)
                    bucket_ts = dt_obj.replace(minute=(dt_obj.minute // target_step_size) * target_step_size, second=0, microsecond=0)
                    grouped_step_prices[bucket_ts].append(prices) # Add the Provider Price for the Bucket Timestamp (The Bucket Timestamp is also automatically added when it does not yet exist)

                except (ValueError, TypeError) as e:
                    error_message = f"Invalid Price Record ({ts_raw},{price_raw}): {repr(e)}!"
                    _LOGGER.error(f"[{PRICE_PARSER_NAME}-Group-By-Step] Exception: {error_message}")
                    continue # Continue with the next item in the price list
            
            else: # Price Record does not contain a Timestamp and a Price Value (one or both are missing):
                error_message = f"Invalid Price Record ({ts_raw},{price_raw}) ignored!"
                _LOGGER.warning(f"[{PRICE_PARSER_NAME}-Group-By-Step] Error: {error_message}")

        # Determine the Average Price per Step (Bucket) (handles 15 min -> 30 or 60 min conversion)
        bucket_prices: list[dict] = [] # Create an empty bucket list
        for ts, prices_for_ts in grouped_step_prices.items(): # For timestamp handle the bucket:
            price_count, export_count, market_count = 0, 0, 0 # Reset the price count(s)
            price_sum, export_sum, market_sum = 0.0, 0.0, 0.0 # Reset the sum of the price(s)
            for price_record in prices_for_ts: # Each bucket can have one or more price records (all sharing the same timestamp)
                # The average price(s) will be calculated for the backup
                if isinstance(price_record, tuple): # A tuple has 3 prices (price, import, market)
                    if (len(price_record) > 0) and (price_record[0] is not None): # Tuple has at least 1 element?
                       price_sum = price_sum + price_record[0] # Add Price to the Price Sum
                       price_count += 1 # Increase the price count
                    if (len(price_record) > 1) and (price_record[1] is not None): # Tuple has at least 2 elements?
                       export_sum = export_sum + price_record[1] # Add Export Price to the Export Sum
                       export_count += 1 # Increase the export count
                    if (len(price_record) > 2) and (price_record[2] is not None): # Tuple has at least 3 elements?
                       market_sum = market_sum + price_record[2] # Add Market Price to the Market Price Sum
                       market_count += 1 # Increase the market count
                else: # Only one price in the price record
                    price_sum = price_sum + price_record # Add single price to the Price Sum
                    price_count += 1 # Increase the price count
            
            # Determine the average price(s), Note: the counts can potentially be different per price type but typically this should not happen
            # Export and Market Price are optional so the average can be None (usually this will be the case)
            price_avg  = (price_sum  / price_count ) if (price_count  > 0) else None # Determine Price Average or No Price available (this should not happen)
            export_avg = (export_sum / export_count) if (export_count > 0) else None # Determine Export Price Average or No Export Price(s) available
            market_avg = (market_sum / market_count) if (market_count > 0) else None # Determine Market Price Avreage or No Import Price(s) available

            bucket_prices.append( # Add a Dictionary to the List for Average(s) of the Price Records in the current Bucket (single timestamp)
                { self.default_ts_key: ts, self.default_price_key: price_avg, self.default_export_key: export_avg, self.default_market_key: market_avg } # Bucket Price(s) after calculating the average
            )

        if (len(bucket_prices) <= 0): # No Price Records found?
            if len(source_price_list) <= 0: # No Price Records in the Source Price List?
                error_message = f"Source Price Data with price path '{self.data_path} is Empty!"
            else: # No Price Records found after Grouping by Step (all records were invalid)
                error_message = f"No Valid Price Records found after Grouping by Step (see Warnings for Invalid Records)!"
            if self.raise_error:
                raise ValueError(error_message)

            _LOGGER.error(f"[{PRICE_PARSER_NAME}-Group-By-Step] Error: {error_message}")
            bucket_prices = [] # Empty Price List (no valid records found)

        return bucket_prices # Return the Bucket Datetimes with an (Average) Price per Target Step

    # Group Input Price Records (Items) strictly by Calendar Day (Date).
    def _group_by_day(self, price_list):
        """Groups Input Price Records (Items) by Calendar Day (Date).
        """
        grouped_days = {} # No Grouped Days for Price Records found yet
        for item in price_list:
            if not isinstance(item, dict):
                _LOGGER.warning(f"[{PRICE_PARSER_NAME}-Group-By-Date] Error: Invalid Price Record {str(item)}!")
                continue # Ignore Items that are not a Dictionary

            # Determine the Raw Timestamp and the Raw Price Value(s) (with Field Keys from Defaults since these are used by group_by_step)
            # Try both the json keys from the provider settings and if not found try the default keys to retrieve the timestamp and the price:
            ts_raw     = item.get(self.default_ts_key    , None) # Use Provider default ts    key to retrieve the timestamp 
            price_raw  = item.get(self.default_price_key , None) # Use Provider default price key to retrieve the price 
            export_raw = item.get(self.default_export_key, None) # Use Provider default export price key to retrieve the price 
            market_raw = item.get(self.default_market_key, None) # Use Provider default market price key to retrieve the price 

            if (ts_raw is not None) and (price_raw is not None): # Item contains a Timestamp and a Price Value?
                try:
#                   dt_obj = datetime.fromisoformat(str(dt_raw)).replace(tzinfo=None) # JR2026-09-22 Replaced by _parse_timestamp
                    dt_obj  = self._parse_timestamp(ts_raw) # Parse the timestamp into a Naive Datetime for the Target Timezone (Warning: Afterwards the Timezone info is REMOVED)
                    day_key = dt_obj.date() # Get only the Date/Day from the Datetime Object

                    if day_key not in grouped_days: # If the Day not already in the Grouped Days
                        grouped_days[day_key] = {} # Add the new Day (without any Datetimes yet) to the Grouped Days
                    grouped_days[day_key][dt_obj] = (price_raw, export_raw, market_raw) # Add the Datetime below its Day in the Grouped Days with 3 prices (usually export and market are None)
                    
                except (ValueError, TypeError) as e:
                    error_message = f"Price Record Grouping Problem ({ts_raw},{price_raw}): {repr(e)}!"
                    if self.raise_error:
                        raise ValueError(error_message)

                    _LOGGER.error(f"[{PRICE_PARSER_NAME}-Group-By-Date] Exception: {error_message}")
                    continue # Continue with the next item in the price list

        return grouped_days # Return the Grouped Dates (Each Price Record found is as a Datetime below its own Date) 
    
    # Get the Prices for the Lookup Datetime (Prices for One or Two days when available):
    def get_day_prices(self, price_data, lookup_ts: datetime = None, target_step_size: int = None,
                       max_fallback_days: int = None, price_type=None, source_has_vat=None, import_needs_vat=None, export_needs_vat=None) -> list:
        """Processes and aligns price data for full calendar days with fallback handling."""
        last_valid_prices = None
        if lookup_ts         is None: lookup_ts = datetime.now()                 # If no Lookup Datetime has been specified then use Now (can be tricky since in a container the OS timezone may not be equal to the HA timezone)
        if target_step_size  is None: target_step_size  = self.target_step_size  # Use the Step Size from the constructor when not specified
        if max_fallback_days is None: max_fallback_days = self.max_fallback_days # Use the maximum fallback days from the constructor when not specified
    
        lookup_ts.replace(tzinfo=None) # No Timezone Info needed/wanted in the Lookup Datetime since the Price Data will have been converted already to the required Target Timezone (see __init__)
        lookup_day = lookup_ts.date()  # Create Lookup Day from the Lookup Datetime (Time is not relevant we want all prices for today and perhaps tomorrow)
        
        source_prices = self._get_nested_data(price_data, self.data_path)     # Get all Price Items from the Price Data (can be nested in the Price Data Dictionary for certain providers)
        bucket_prices = self._group_by_step(source_prices, target_step_size)  # Group the Price Records per (Target) Step (so all Prices for a certain Step/Bucket together, The Bucket Price is the average of the individual Price Records)
        grouped_days  = self._group_by_day (bucket_prices)                    # Group the Price Records per Day (so all Prices for a certain Day/Date together)

        target_days = [] # Initialize the Target Days/Dates
        # Try to locate the Lookup Day(s) (or Fallback Day) in the Price Data:
        if lookup_day in grouped_days: # Does Lookup Day exists in Grouped Days (from the Input Price Data)?
            target_days.append(lookup_day) # Add Lookup Day to Target Days
            tomorrow_day = lookup_day + timedelta(days=1) # Create Lookup Day + 1 
            if tomorrow_day in grouped_days: # Does Lookup Day + 1 exist in Grouped Days (from the Input Price Data)?
                target_days.append(tomorrow_day) # Add Lookup Day + 1 to Target Days
        
        else: # Lookup Day not found in the Grouped Days (Perhaps a Fallback Day available within Max Fallback Days)
            found_fallback = False # No Fallback Day found yet
            for day_offset in range(1, max_fallback_days + 1): # For each allowed Fallback Day (Start -1 .. -Max Fallback Days)
                fallback_day = lookup_day - timedelta(days=day_offset) # Go back x day(s) (x = 1 to Max Fallback Days)
                if fallback_day in grouped_days: # Does fallback day exist in Grouped Days?
                    _LOGGER.warning(f"[{PRICE_PARSER_NAME}-Get-Day-Prices] Warning: Price Data missing for {lookup_day}, Using Fallback {fallback_day}!")
                    target_days.append(fallback_day) # Add Fallback Day to Target Days
                    found_fallback = True # Found Fallback day so search can stop
                    break # Stop search for Fallback Day

            if not found_fallback:
                error_message = f"Price Data missing for {lookup_day}, No Fallback available within {max_fallback_days} days!"
                if self.raise_error:
                    raise KeyError(error_message)

                _LOGGER.error(f"[{PRICE_PARSER_NAME}-Get-Day-Prices] Error: {error_message}")
                return [] # Return an empty Price Array

        processed_prices = [] # Initialize the Prices Array
        for target_day in target_days: # For each Target Day
            day_start = datetime.combine(target_day, datetime.min.time()) # Start of target day
            day_prices = grouped_days[target_day]
            if last_valid_prices is None: # Not yet a last valid price from the previous day?
                last_valid_prices = next(iter(day_prices.values())) if len(day_prices) > 0 else self.DEFAULT_SOURCE_PRICE # Determine the first price record of the day and return its price value (or the default)
            steps_per_day = int(1440 / target_step_size) # Steps per Day is 24 hours * 60 minutes / Target Step Size in Min

            for step in range(steps_per_day): # For each Step of this Day
                step_ts = day_start + timedelta(minutes=step * target_step_size) # Determine the Step Datetime
                matching_prices = day_prices.get(step_ts) # Get the Price(s) for the Step Datetime from the Input Price Array (Price, Export and Market, usually only Price is not None)

                if matching_prices is None: # No Matching Price found for the Step Datetime? -> Use the Price(s) from the Last Step Boundary
                    # For Source Prices in Hours the following will fill the Next Quarters (15, 30, 45) from the Hour Price, would also work for half hour prices
                    matching_prices = last_valid_prices # Use the last previous price(s) (e.g. for hour prices this will set the same price for each following quarter until the next hour)
                else: # New Matching Price found!
                    last_valid_prices = matching_prices # Keep the matching price(s) as the last valid price(s)

                source_price, source_export_price, source_market_price = matching_prices[0], matching_prices[1], matching_prices[2] # Get the source price(s) from the matching price(s)
                converted_price_record = self._convert_price(
                    step_ts=step_ts, source_price=source_price, source_export_price=source_export_price, source_market_price=source_market_price, 
                    price_type=price_type, source_has_vat=source_has_vat, import_needs_vat=import_needs_vat, export_needs_vat=export_needs_vat )
                processed_prices.append(converted_price_record)

        return processed_prices

    # Extracts and normalizes price records from the Simple HBC Price Data structure (a simple array of prices and a start timestamp and datapoints per hour).
    # Warning: This function is currently not used since the HBC Price Data is already normalized in the HBC Marks Provider Profile (see data_path, ts_key and price_key)
    # Todo: Testing !!!
    def parse_hbc_prices(self, hbc_price_data):
        """Extracts and normalizes price records from the Simple HBC Price Data structure.""" 

        # Fallback extraction: Reconstruct timestamps using 'start' and 'prices' list
        normalized_prices = [] # Initialize the Normalized Prices List
        prices_list    = hbc_price_data.get("prices")
        base_start_str = hbc_price_data.get("start")
        scale = 1.0 # Default scale factor (no scaling)

        if isinstance(prices_list, list) and base_start_str:
            try:
#               base_ts = datetime.fromisoformat(str(base_start_str)) # JR2026-09-22 Replaced by _parse_timestamp
                base_ts = self._parse_timestamp(base_start_str)
                dph = int(hbc_price_data.get("datapoints_per_hour", 1))
                step_minutes = int(60 / max(dph, 1))

                for idx, val in enumerate(prices_list):
                    if val is None:
                        continue
                    
                    slot_ts = base_ts + timedelta(minutes=idx * step_minutes)
                    price_eur = float(val) * scale

                    normalized_prices.append({
                        "start": slot_ts.isoformat(),
                        "value": price_eur
                    })
            except Exception as e:
                error_message = f"HBC Simple Price Data Problem: {repr(e)}!"
                if self.raise_error:
                    raise ValueError(error_message)

                _LOGGER.error(f"[{PRICE_PARSER_NAME}-Parse-HBC-Prices] Exception: {error_message}")

        return normalized_prices

    # Export Price Profiles
    def get_provider_profiles(self):
        return self.provider_profiles
        
    # Import Price Profiles
    def set_provider_profiles(self, provider_profiles):
        self.provider_profiles = provider_profiles

    # Import Price Profiles for the specified providers and defaults for provider profiles from the Helios Configuration:
    def update_price_config(self, helios_config: Dict):
        provider_count, default_count = 0, 0
        if helios_config:
            providers = self.provider_profiles[self.PROVIDERS_ATTR] # Current Provider Profiles
            adapted_providers, provider_count = helios_config.get(self.PROVIDERS_ATTR, {}), 0 # Get the Providers from the json profile
            for key, provider in adapted_providers.items():
                providers[key] = provider # Assign the adapted provider to the provider key
                _LOGGER.debug(f"[{PRICE_PARSER_NAME}-Update-Price-Config]: Replaced provider '{key}'")
                provider_count += 1
            if (provider_count > 0): # Anything changed?
                _LOGGER.info(f"[{PRICE_PARSER_NAME}-Update-Price-Config]: Loaded {provider_count} providers from Helios Config")

            defaults = self.provider_profiles[self.PROVIDER_DEFAULTS_ATTR] # Current Price Defaults for the Providers
            adapted_defaults, default_count = helios_config.get(self.PROVIDER_DEFAULTS_ATTR, {}), 0 # Get the Price Defaults from the json profile
            for key, default in adapted_defaults.items():
                defaults[key] = default # Assign the adapted default to the default key
                _LOGGER.debug(f"[{PRICE_PARSER_NAME}-Update-Price-Config]: Replaced default '{key}'")
                default_count += 1
            if (default_count > 0): # Anything changed?
                _LOGGER.info(f"[{PRICE_PARSER_NAME}-Update-Price-Config]: Loaded {default_count} defaults from Helios Config")
        
        return provider_count + default_count # Return the number of changes

    def get_provider_profile(self, name_or_key: str, default_provider_key = None) -> dict:
        """
        Lookup the Provider Profile for the specified provider key.
        Includes cleaning of leading and trailing spaces and lower case.
        If the provider key does not exist then try converting from hbc to helios key and try again.
        If nothing specified or nothing found (for Helios and for HBC key) return the Default Provider Profile 
        When nothing found and no default provider key is specified then None is returned
        """
        provider_profile, provider_key = None, None # Both Provider Profile and Key are None as long as no Profile has been found
        clean_key = name_or_key.lower().strip() if (name_or_key is not None) else None # Convert to lower case and strip spaces
        clean_key = clean_key if clean_key and (len(clean_key) > 0) else default_provider_key # For a None or Emty String use the Default Provider Key

        providers = self.provider_profiles.get(self.PROVIDERS_ATTR, {}) # Get all of the available Provider Profiles
        if clean_key: # Key available? (not available can only occur when default_provider_key is None)
            provider_profile = providers.get(clean_key, None) # Get the Provider Profile for the specified cleaned provider key (Or None when not found)
            if not provider_profile: # Provider Profile not yet found for the provider key? 
                # Lookup the Provider after converting the HBC into a Helios key:
                lookup_map = {k.lower(): v for k, v in self.CONVERT_PROFILE_NAME_TO_KEY.items()} # Create a lower case lookup map:
                if clean_key in lookup_map: # HBC provider key in Lookup Map
                    converted_key = lookup_map[clean_key]  # Get the Helios key for the HBC key
                    provider_profile = providers.get(converted_key, None) # Get the Provider Profile for the Converted Key 
                    if provider_profile: provider_key = converted_key # Converted provider key found and used
                else:
                    converted_key = None # Lookup failed
                
                if not provider_profile: # Provider not found for the converted key
                    _LOGGER.error(f"[{PRICE_PARSER_NAME}-Get-Provider-Profile] Error: Profile not found for Key '{clean_key}' and '{converted_key}'! Using the Default Provider '{default_provider_key}'!")
                    provider_profile = providers.get(default_provider_key) if (default_provider_key is not None) else None # Get the Default Provider Profile or None when not specified
                    if provider_profile: provider_key = default_provider_key # Default provider key found and used
            else:
                provider_key = clean_key # Found the original cleaned key

        _LOGGER.info(f"[{PRICE_PARSER_NAME}-Get-Provider-Profile] Provider '{name_or_key}' is using Provider Key: '{provider_key}'")               
        return (provider_key, provider_profile) # Return the Key and the Profile (for the helios or HBC key) or the default profile when not found

    # Convert the Processed Prices List (with timestamp and 3 prices) into a Simple Price List (without timestamps and with a specific price)
    def get_simple_price_list(self, processed_prices: list, price_key: str = TARGET_MP_KEY):
        """
        Convert the Processed Price record to a Simple Price List of the specified Price Type without datetimes/timestamps.
        Warning: When a day does not exist in the source price list then a fallback day can be used (after this function this cannot be recognized anymore since the timestamps are removed).
        """
        simple_price_list: list[float] = [ # Create a Simple List of Prices without datetime/timestamp info
            price_record.get(price_key, None) for price_record in processed_prices # Get the requested Price Type for the Price Record 
        ]
        return simple_price_list

#########################################################################################
# TEST FUNCTION for helios_main.py and for EnergyPriceConversion.py                     #
#########################################################################################
# Print the 60 min price array (market, import and export per line) and the 15 min prices (4 per line for one type) array next to each other:
def print_all_prices(title: str, market_prices_60min: list, prices_15min: list, import_prices_60min: list = None, export_prices_60min: list = None, dstr = '=>'):
    print(f"\n--- {title} ---")
    if (len(market_prices_60min) > 0) and (len(prices_15min) > 0):
        for hour, price in enumerate(market_prices_60min):
            start_time = f"{hour:02d}:00"
            end_time   = f"{(hour + 1):02d}:00"
            market_price = price
            import_price = import_prices_60min[hour] if import_prices_60min else 0
            export_price = export_prices_60min[hour] if export_prices_60min else 0
            price1 = prices_15min[4*hour + 0]
            price2 = prices_15min[4*hour + 1]
            price3 = prices_15min[4*hour + 2]
            price4 = prices_15min[4*hour + 3]
            print(f"{start_time} - {end_time} : € {market_price:7.4f},{import_price:7.4f},{export_price:7.4f} {dstr} 1={price1:7.4f}, 2={price2:7.4f}, 3={price3:7.4f}, 4={price4:7.4f}")    
    else:
        print(f"No prices available for 60 minutes list ({len(market_prices_60min)}) and/or 15 minutes list ({len(prices_15min)})!")    
    press_esc_or_key() # Wait for user input to continue (press ESC to exit or any key to continue)

#########################################################################################
# TEST DATA for helios_main.py and for EnergyPriceConversion.py                         #
#########################################################################################

# Testdata: Frank Energie API Example
# sensor.frank_energie_prices_current_electricity_market_price (in UTC zone: +00:00)
# Let op: Frank geeft UTC tijden door dus 2026-08-15T22:00:00+00:00 is in de zomer  gelijk aan de start van 16-aug op 00:00 (ipv 15-aug 22:00)! 
# Let op: Frank geeft UTC tijden door dus 2026-11-15T23:00:00+00:00 is in de winter gelijk aan de start van 16-nov op 00:00 (ipv 15-nov 23:00)! 
MOCK_FRANK_MARKET_60min = { # Let op: 60 min prijzen maar met afwijkingen met 15 en 30 min prijzen en veel gaten
    "prices": [
        # Let op UTC: 15-aug 22:00 -> NL Zomertijd: 16-aug 00:00, maar in de winter UTC 15-nov 23:00 -> NL Wintertijd: 16-nov 00:00 !!!!
        # Kwartier prijzen 
        {"from": "2026-08-15T22:00:00+00:00", "till": "2026-08-15T22:15:00+00:00", "price": 0.0800}, # 16-aug 00:00 (UTC: 15-aug 22:00), Import: 0.2258 Export: 0.0841, Gemiddelde over 4 prijzen (0.1000, 02500, 0.0841) gebruikt voor uur prijzen
        {"from": "2026-08-15T22:15:00+00:00", "till": "2026-08-15T22:30:00+00:00", "price": 0.1200}, # 16-aug 00:00 (UTC: 15-aug 22:00), Import: 0.2742 Export: 0.1325 
        {"from": "2026-08-15T22:30:00+00:00", "till": "2026-08-15T22:45:00+00:00", "price": 0.1000}, # 16-aug 00:00 (UTC: 15-aug 22:00), Import: 0.2500 Export: 0.1083
        {"from": "2026-08-15T22:45:00+00:00", "till": "2026-08-15T23:00:00+00:00", "price": 0.1000}, # 16-aug 00:00 (UTC: 15-aug 22:00), Import: 0.2500 Export: 0.1083 

        # Half Uur prijzen
        {"from": "2026-08-15T23:00:00+00:00", "till": "2026-08-16T00:00:00+00:00", "price": 0.0400}, # 16-aug 01:00 - 02:00/01:15      , Import: 0.1744 Export: 0.0357, Gemiddelde over 2 prijzen (0.0800, 02528, 0.0814) gebruikt voor uur prijzen
        {"from": "2026-08-15T23:30:00+00:00", "till": "2026-08-16T00:00:00+00:00", "price": 0.1200}, # 16-aug 01:30        /02:45      , Import: 0.2742 Export: 0.1325

        # Uur prijzen maar wel met gaten tussen de uren die door de laatst beschikbare prijs moet worden opgevuld
        {"from": "2026-08-16T01:00:00+00:00", "till": "2026-08-16T02:00:00+00:00", "price":-0.0500}, # 16-aug 03:00 - 05:00            , Import: 0.0685 Export:-0.0732, Neg Market, Pos Import, Neg Export
        {"from": "2026-08-16T04:00:00+00:00", "till": "2026-08-16T05:00:00+00:00", "price":-0.3000}, # 16-aug 06:00 - 10:00            , Import:-0.2340 Export:-0.3757, Neg Market, Neg Import, Neg Export
        {"from": "2026-08-16T09:00:00+00:00", "till": "2026-08-16T10:00:00+00:00", "price": 0.0100}, # 16-aug 11:00 - 22:00            , Import: 0.1411 Export:-0.0006, Pos Market, Pos Import, Neg Export

        # Uur prijs voor 23:00 maar ook voor de volgende dag 00:00
        {"from": "2026-08-16T21:00:00+00:00", "till": "2026-08-16T22:00:00+00:00", "price": 0.1400}, # 16-aug 23:00 - 24:00/24:45 (UTC: 16-aug 21:00), Import: 0.2984 Export: 0.1567

        # Uur prijzen op de volgende dag (maar 00:00 ontbreekt en slecht 2 uren beschikbaar) => telt als een extra dag (voor morgen) en de rest wordt aangevuld
        # Geen prijs voor 00:00, daarvoor wordt de laatste prijs (0.1400) van vorige dag gebruikt, tenzij vorige dag niet wordt meegenomen, dan wordt de eerste prijs (0.04) van deze dag gebruikt
        {"from": "2026-08-16T23:00:00+00:00", "till": "2026-08-17T00:00:00+00:00", "price": 0.0400}, # 17-aug 25:00 - 29:00/29:45 (UTC: 16-aug 23:00), Import: 0.1744 Export: 0.0357
        {"from": "2026-08-17T04:00:00+00:00", "till": "2026-08-17T05:00:00+00:00", "price": 0.0800}, # 17-aug 30:00 - 37:00/38:00 (UTC: 17-aug 04:00), Import: 0.2258 Export: 0.0841

        # 3 Kwartier prijzen op de volgende dag (gemiddelde over 3 prijzen genomen voor uur prijs, begint niet op het hele uur, hiervoor vorige kwartier prijs 0.0800 genomen bij kwartier prijzen) 
        {"from": "2026-08-17T12:15:00+00:00", "till": "2026-08-17T12:30:00+00:00", "price": 0.1200}, # 17-aug 38:15 - 40:00       (UTC: 16-aug 12:15), Import: 0.2742 Export: 0.1325, Gemiddelde over 3 prijzen (0.1000, 0.2770, 0.1056) gebruikt voor uur prijzen
        {"from": "2026-08-17T12:30:00+00:00", "till": "2026-08-17T12:45:00+00:00", "price": 0.1000}, # 17-aug 38:30               (UTC: 17-aug 12:30), Import: 0.2500 Export: 0.1083
        {"from": "2026-08-17T12:45:00+00:00", "till": "2026-08-17T13:00:00+00:00", "price": 0.0800}, # 17-aug 38:45 -      /40:45 (UTC: 17-aug 12:45), Import: 0.2258 Export: 0.0841

        # 3 Kwartier prijzen op de volgende dag (gemiddelde over 3 prijzen genomen voor uur prijs, mist het 2e kwartier, hiervoor vorige kwartier prijs 0.1000 genomen bij kwartier prijzen) 
        {"from": "2026-08-17T15:00:00+00:00", "till": "2026-08-17T15:15:00+00:00", "price": 0.1400}, # 17-aug 41:00 - 47:00/41:15 (UTC: 16-aug 15:00), Import: 0.2984 Export: 0.1567, Gemiddelde over 3 prijzen (0.1200, 0.3012, 0.1298) gebruikt voor uur prijzen
        {"from": "2026-08-17T15:30:00+00:00", "till": "2026-08-17T15:45:00+00:00", "price": 0.1200}, # 17-aug 41:30               (UTC: 17-aug 15:30), Import: 0.2742 Export: 0.1325
        {"from": "2026-08-17T15:45:00+00:00", "till": "2026-08-17T16:00:00+00:00", "price": 0.1000}, # 17-aug 41:45 -      /47:45 (UTC: 17-aug 15:45), Import: 0.2500 Export: 0.1083              
    ]
}
MOCK_FRANK_MARKET_60min_ZULU = { # Zelfde info als hierboven (Zulu is gelijk UTC zone: +00:00) maar alleen uren prijzen (geen kwartier prijzen die gemiddeld worden)
    "prices": [
        {"from": "2026-08-15T22:00:00Z", "till": "2026-08-15T23:00:00Z", "price": 0.1000}, # 16-aug 00:00 (UTC: 15-aug 22:00), Import: 0.2500 Export: 0.1083
        {"from": "2026-08-15T23:00:00Z", "till": "2026-08-16T00:00:00Z", "price": 0.0800}, # 16-aug 01:00                    , Import: 0.2258 Export: 0.0841
        {"from": "2026-08-16T01:00:00Z", "till": "2026-08-16T02:00:00Z", "price":-0.0500}, # 16-aug 03:00                    , Import: 0.0685 Export:-0.0732, Neg Market, Pos Import, Neg Export
        {"from": "2026-08-16T04:00:00Z", "till": "2026-08-16T05:00:00Z", "price":-0.3000}, # 16-aug 06:00                    , Import:-0.2340 Export:-0.3757, Neg Market, Neg Import, Neg Export
        {"from": "2026-08-16T09:00:00Z", "till": "2026-08-16T10:00:00Z", "price": 0.0100}, # 16-aug 11:00                    , Import: 0.1411 Export:-0.0006, Pos Market, Pos Import, Neg Export
        {"from": "2026-08-16T21:00:00Z", "till": "2026-08-16T22:00:00Z", "price": 0.1400}, # 16-aug 23:00 (UTC: 16-aug 21:00), Import: 0.2984 Export: 0.1567
                
        {"from": "2026-08-16T23:00:00Z", "till": "2026-08-17T00:00:00Z", "price": 0.0400}, # 17-aug 25:00 (UTC: 16-aug 23:00), Import: 0.1744 Export: 0.0357
        {"from": "2026-08-17T04:00:00Z", "till": "2026-08-17T05:00:00Z", "price": 0.0800}, # 17-aug 30:00 (UTC: 17-aug 04:00), Import: 0.2258 Export: 0.0841
        {"from": "2026-08-17T12:00:00Z", "till": "2026-08-17T13:00:00Z", "price": 0.1000}, # 17-aug 38:00 (UTC: 17-aug 12:00), Import: 0.2500 Export: 0.1083
        {"from": "2026-08-17T15:00:00Z", "till": "2026-08-17T16:00:00Z", "price": 0.1200}, # 17-aug 41:00 (UTC: 17-aug 15:00), Import: 0.2742 Export: 0.1325
    ]
}
MOCK_FRANK_MARKET_60min_LT = { # Zelfde info als hierboven maar zonder timezone info (moet dus lokale tijd zijn)
    "prices": [
        {"from": "2026-08-16T00:00:00", "till": "2026-08-16T01:00:00", "price": 0.1000}, # 16-aug 00:00 (NL Local time), Import: 0.2500 Export: 0.1083
        {"from": "2026-08-16T01:00:00", "till": "2026-08-16T02:00:00", "price": 0.0800}, # 16-aug 01:00                , Import: 0.2258 Export: 0.0841
        {"from": "2026-08-16T03:00:00", "till": "2026-08-16T04:00:00", "price":-0.0500}, # 16-aug 03:00                , Import: 0.0685 Export:-0.0732, Neg Market, Pos Import, Neg Export
        {"from": "2026-08-16T06:00:00", "till": "2026-08-16T07:00:00", "price":-0.3000}, # 16-aug 06:00                , Import:-0.2340 Export:-0.3757, Neg Market, Neg Import, Neg Export
        {"from": "2026-08-16T11:00:00", "till": "2026-08-16T12:00:00", "price": 0.0100}, # 16-aug 11:00                , Import: 0.1411 Export:-0.0006, Pos Market, Pos Import, Neg Export
        {"from": "2026-08-16T23:00:00", "till": "2026-08-17T00:00:00", "price": 0.1400}, # 16-aug 23:00                , Import: 0.2984 Export: 0.1567
                
        {"from": "2026-08-17T01:00:00", "till": "2026-08-17T02:00:00", "price": 0.0400}, # 17-aug 25:00 / 00:01        , Import: 0.1744 Export: 0.0357
        {"from": "2026-08-17T06:00:00", "till": "2026-08-17T07:00:00", "price": 0.0800}, # 17-aug 30:00 / 00:06        , Import: 0.2258 Export: 0.0841
        {"from": "2026-08-17T14:00:00", "till": "2026-08-17T15:00:00", "price": 0.1000}, # 17-aug 38:00 / 14:00        , Import: 0.2500 Export: 0.1083
        {"from": "2026-08-17T17:00:00", "till": "2026-08-17T18:00:00", "price": 0.1200}, # 17-aug 41:00 / 17:00        , Import: 0.2742 Export: 0.1325
    ]
}
MOCK_FRANK_MARKET_15min = {
    "prices": [ 
        # Warning: The old price parsing has a problem with the average hour price, 
        #   The last (15min) price found is used in the next steps but the average of the last hour found is also used in the next hours
        #   The average price is calculated with the available prices (so from 2 prices if only 2 15min prices are available, which can already be wrong when the 3e and 4e 15min price are missing)
        #   Even worse in the next hours without a 15min price the average is repeated while the last price is also repeated 4 times, so the average should be the last price
        {"from": "2026-08-15T22:00:00+00:00", "till": "2026-08-15T22:15:00+00:00", "price": 0.1000}, # 16-aug 00:00 (NL Summertime), wordt in de winter 23:00 - 23:15
        {"from": "2026-08-15T22:15:00+00:00", "till": "2026-08-15T22:30:00+00:00", "price": 0.0800}, # 16-aug 00:15 (15 min)
        {"from": "2026-08-15T22:30:00+00:00", "till": "2026-08-15T22:45:00+00:00", "price": 0.1000}, # 16-aug 00:30 (15 min)
        {"from": "2026-08-15T22:45:00+00:00", "till": "2026-08-15T23:00:00+00:00", "price": 0.1200}, # 16-aug 00:45 (15 min), Average  0.1000, Import: 0.2500 Export: 0.1083 

        {"from": "2026-08-15T23:00:00+00:00", "till": "2026-08-15T23:15:00+00:00", "price": 0.1000}, # 16-aug 01:00 (15 min), Warning: Missing periods will give an average of less prices (avg of 2 iso 4 prices), also for following periods !!!!!
        {"from": "2026-08-15T23:45:00+00:00", "till": "2026-08-16T00:00:00+00:00", "price": 0.0600}, # 16-aug 01:45 (45 min), Average  0.0800, Import: 0.2258 Export: 0.0841 

        {"from": "2026-08-16T01:00:00+00:00", "till": "2026-08-16T01:15:00+00:00", "price":-0.0700}, # 16-aug 03:00 (15 min)
        {"from": "2026-08-16T01:15:00+00:00", "till": "2026-08-16T01:30:00+00:00", "price":-0.0300}, # 16-aug 03:15 (15 min)
        {"from": "2026-08-16T01:30:00+00:00", "till": "2026-08-16T01:45:00+00:00", "price":-0.0400}, # 16-aug 03:30 (15 min)
        {"from": "2026-08-16T01:45:00+00:00", "till": "2026-08-16T02:00:00+00:00", "price":-0.0600}, # 16-aug 03:45 (15 min), Average -0.0500, Import: 0.0685 Export:-0.0732

        {"from": "2026-08-16T13:00:00+00:00", "till": "2026-08-16T14:00:00+00:00", "price": 0.0400}, # 16-aug 15:00 (60 min), Average  0.0400, Import: 0.1774 Export: 0.0357 - No Average just using the one price

        {"from": "2026-08-16T14:00:00+00:00", "till": "2026-08-16T15:00:00+00:00", "price": 0.0100}, # 16-aug 16:00 (60 min), Average  0.0100, Import: 0.1411 Export:-0.0006 - idem

        {"from": "2026-08-16T17:00:00+00:00", "till": "2026-08-16T17:15:00+00:00", "price": 0.1400}, # 16-aug 19:00 (15 min)
        {"from": "2026-08-16T17:15:00+00:00", "till": "2026-08-16T17:30:00+00:00", "price": 0.1800}, # 16-aug 19:15 (15 min) 
        {"from": "2026-08-16T17:30:00+00:00", "till": "2026-08-16T17:45:00+00:00", "price": 0.1100}, # 16-aug 19:30 (15 min)
        {"from": "2026-08-16T17:45:00+00:00", "till": "2026-08-16T18:00:00+00:00", "price": 0.1300}, # 16-aug 19:45 (15 min), Average  0.1400, Import: 0.2984 Export: 0.1567 - Average

        {"from": "2026-08-16T20:00:00+00:00", "till": "2026-08-16T21:00:00+00:00", "price":-0.3000}, # 16-aug 22:00 (60 min), Average -0.3000, Import:-0.2340 Export:-0.3757 - Very negative price
    ]
}

# Testdata: HBC Price Sensor from Home Assistant
MOCK_HBC_IMPORT_PRICE_RESPONSE = {
    "unit_of_measurement": "cents/kWh",
    "friendly_name": "HBC Energy Import Prices Data (Test Set)",
    "prices": [30.42,16.00,12.90,12.20, 0.00,-2.40], # Simple HBC Price Array (not used by helios)
    "start": "2026-08-16T00:00:00+02:00",
    "datapoints_per_hour": 1,
    "marks": [ # Marks with the HBC Price Array:
        {"start": "2026-08-15T22:00:00.000Z", "price": 30.42, "end": "2026-08-15T23:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 00:00, Market: 0.1448, Import: 0.3042, Export: 0.1625 
        {"start": "2026-08-15T23:00:00.000Z", "price": 16.00}, # Local 16-aug 01:00                                                                   , Market: 0.0256, Import: 0.1600, Export: 0.0183   
        {"start": "2026-08-16T00:00:00.000Z", "price": 12.90}, # Local 16-aug 02:00                                                                   , Market: 0.0000, Import: 0.1290, Export:-0.0127
        {"start": "2026-08-16T01:00:00.000Z", "price": 12.20}, # Local 16-aug 03:00                                                                   , Market:-0.0058, Import: 0.1220, Export:-0.0197
        {"start": "2026-08-16T02:00:00.000Z", "price":  0.00}, # Local 16-aug 04:00                                                                   , Market:-0.1066, Import: 0.0000, Export:-0.1417
        {"start": "2026-08-16T20:00:00.000Z", "price": -2.40}, # Local 16-aug 22:00                                                                   , Market:-0.1264, Import:-0.0240, Export:-0.1657
        {"start": "2026-08-17T05:00:00.000Z", "price":-21.96}, # Local 17-aug 31:00                                                                   , Market:-0.2881, Import:-0.2196, Export:-0.3613
        
                                                               # Local 17-aug 34:00, Import Average 10:00-10:45 is 16.50 (4x quarter hours)           , Market: 0.0297, Import: 0.1650, Export: 0.0233 AVERAGE 4Q
        {"start": "2026-08-17T08:00:00.000Z", "price": 14.00}, # Local 17-aug 34:00, Q1                                                               , Market: 0.0091, Import: 0.1400, Export:-0.0017 1Q
        {"start": "2026-08-17T08:15:00.000Z", "price": 10.00}, # Local 17-aug 34:15, Q2                                                               , Market:-0.0240, Import: 0.1000, Export:-0.0417 2Q
        {"start": "2026-08-17T08:30:00.000Z", "price": 17.00}, # Local 17-aug 34:30, Q3                                                               , Market: 0.0339, Import: 0.1700, Export: 0.0283 3Q
        {"start": "2026-08-17T08:45:00.000Z", "price": 25.00}, # Local 17-aug 34:45, Q4                                                               , Market: 0.1000, Import: 0.2500, Export: 0.1083 4Q
 
        {"start": "2026-08-17T10:00:00.000Z", "price": 16.00}, # Local 17-aug 36:00, Back to 16.00 for  2:00                                          , Market: 0.0256, Import: 0.1600, Export: 0.0183 Hour

        {"start": "2026-08-17T12:00:00.000Z", "price": 13.40}, # Local 17-aug 38:00, Back to 18.00 for 10:00                                          , Market: 0.0041, Import: 0.1340, Export:-0.0077 Hour
    ]
}

# Testdata: HBC Price Sensor from Home Assistant
MOCK_HBC_MARKET_GID_CLOCK_BE_PRICE_RESPONSE = {
    "unit_of_measurement": "cents/kWh",
    "friendly_name": "HBC Energy Market Prices Data from Grid Clock for Belgium with Engie as Provider (Test Set)",
    "prices": [35.00,10.00, 1.00, 0.00, -1.00,-10.00,-35.00], # Simple HBC Price Array (not used by helios)
    "start": "2026-08-16T00:00:00+02:00",
    "datapoints_per_hour": 1,
    "marks1": [ # Marks with the HBC Price Array: (to be used with price type is 'market')
        {"start": "2026-08-15T22:00:00.000Z", "price": 35.00, "end": "2026-09-15T23:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 00:00, Market: 0.3500, Import: 0.4979, Export: 0.3369 
        {"start": "2026-08-15T23:00:00.000Z", "price": 10.00, "end": "2026-09-16T00:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 01:00, Market: 0.1000, Import: 0.2226, Export: 0.0869   
        {"start": "2026-08-16T00:00:00.000Z", "price":  1.00, "end": "2026-09-16T01:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 02:00, Market: 0.0100, Import: 0.1235, Export:-0.0031   
        {"start": "2026-08-16T01:00:00.000Z", "price":  0.00, "end": "2026-09-16T02:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 03:00, Market: 0.0000, Import: 0.1124, Export:-0.0131   
        {"start": "2026-08-16T02:00:00.000Z", "price": -1.00, "end": "2026-09-16T03:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 04:00, Market:-0.0100, Import: 0.1014, Export:-0.0231   
        {"start": "2026-08-16T03:00:00.000Z", "price":-10.00, "end": "2026-09-16T04:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 05:00, Market:-0.1000, Import: 0.0023, Export:-0.1131   
        {"start": "2026-08-16T04:00:00.000Z", "price":-35.00, "end": "2026-09-16T05:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 06:00, Market:-0.3500, Import:-0.2730, Export:-0.3631   
        {"start": "2026-08-16T05:00:00.000Z", "price":  5.00, "end": "2026-09-16T06:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 07:00, Spot  : 0.0500, Import: 0.1675, Export: 0.0369   
        {"start": "2026-08-16T06:00:00.000Z", "price": 15.00, "end": "2026-09-16T07:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 08:00, Spot  : 0.1500, Import: 0.2776, Export: 0.1369   
        {"start": "2026-08-16T07:00:00.000Z", "price": 25.00, "end": "2026-09-16T08:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 09:00, Spot  : 0.2500, Import: 0.3878, Export: 0.2369   
    ],
    "marks": [ # Marks with the HBC Price Array: (price type is 'market' but since all prices are provided the price-field will be used for the import price!)
        {"start": "2026-08-15T22:00:00.000Z", "market": 35.00  , "price": 49.79 , "sell": 33.687, "end": "2026-09-15T23:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 00:00, Market: 0.35000, Import: 0.4979 , Export: 0.33687
        {"start": "2026-08-15T23:00:00.000Z", "market": 10.00  , "price": 22.257, "sell":  8.686, "end": "2026-09-16T00:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 01:00, Market: 0.10000, Import: 0.22257, Export: 0.08686  
        {"start": "2026-08-16T00:00:00.000Z", "market":  1.00  , "price": 12.345, "sell": -0.314, "end": "2026-09-16T01:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 02:00, Market: 0.01000, Import: 0.12345, Export:-0.00314  
        {"start": "2026-08-16T01:00:00.000Z", "market":  0.00  , "price": 11.243, "sell": -1.314, "end": "2026-09-16T02:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 03:00, Market: 0.00000, Import: 0.11243, Export:-0.01314  
        {"start": "2026-08-16T02:00:00.000Z", "market" : -1.00 , "price": 10.142, "sell": -2.314, "end": "2026-09-16T03:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 04:00, Market:-0.01000, Import: 0.10142, Export:-0.02314  
#       {"start": "2026-08-16T03:00:00.000Z", "market" :-10.000, "price":  0.23 , "sell":-11.314, "end": "2026-09-16T04:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 05:00, Market:-0.10000, Import: 0.00230, Export:-0.11314  (Replaced by 4x 15 min prices)
        {"start": "2026-08-16T03:00:00.000Z", "market" :-10.209, "price":  0.00 , "sell":-11.522, "end": "2026-09-16T03:15:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 05:00, Market:-0.10209, Import: 0.00000, Export:-0.11522  (1st 15 min)
        {"start": "2026-08-16T03:15:00.000Z", "market" : -9.791, "price":  0.46 , "sell":-11.105, "end": "2026-09-16T03:30:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 05:15, Market:-0.09791, Import: 0.00460, Export:-0.11105  (2nd 15 min)
        {"start": "2026-08-16T03:30:00.000Z", "market" :-14.749, "price": -5.00 , "sell":-16.062, "end": "2026-09-16T03:45:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 05:30, Market:-0.14749, Import:-0.05000, Export:-0.16062  (3rd 15 min)
        {"start": "2026-08-16T03:45:00.000Z", "market" : -5.251, "price":  5.46 , "sell": -6.565, "end": "2026-09-16T04:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 05:45, Market:-0.05251, Import: 0.05460, Export:-0.06565  (4th 15 min)
#       {"start": "2026-08-16T04:00:00.000Z", "market":-35.00  , "price":-27.303, "sell":-36.314, "end": "2026-09-16T05:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 06:00, Market:-0.35000, Import:-0.27303, Export:-0.36314  (Replaced by 2x 30 min prices)
        {"start": "2026-08-16T04:00:00.000Z", "market":-25.645 , "price":-17.000, "sell":-26.958, "end": "2026-09-16T04:30:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 06:00, Market:-0.25645, Import:-0.17000, Export:-0.26958  (1st 30 min)
        {"start": "2026-08-16T04:30:00.000Z", "market":-44.355 , "price":-37.606, "sell":-45.668, "end": "2026-09-16T05:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 06:00, Market:-0.44355, Import:-0.37606, Export:-0.45668  (2nd 30 min)
        {"start": "2026-08-16T05:00:00.000Z",                    "price": 16.75 , "sell": 03.687, "end": "2026-09-16T06:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 07:00, Spot  : 0.05000, Import: 0.16750, Export: 0.03687  
        {"start": "2026-08-16T06:00:00.000Z", "market": 15.00  , "price": 27.764,                 "end": "2026-09-16T07:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 08:00, Spot  : 0.15000, Import: 0.27764, Export: 0.13686  
        {"start": "2026-08-16T07:00:00.000Z", "market": 25.00  , "price": 38.777, "sell": 23.686, "end": "2026-09-16T08:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 09:00, Spot  : 0.25000, Import: 0.38777, Export: 0.23686  
#       Test case where HBC+ is providing the same export as the import price and no market price (in this case the source export price should be ignored and export price calculated) - HBC+ is not using Grid Lock prices but is sourcing export price anyway!:
        {"start": "2026-08-16T21:00:00.000Z", "market": None   , "price": 49.790, "sell": 49.790, "end": "2026-09-16T22:00:00.000Z", "mark": "low", "is_now": False}, # Local 16-aug 23:00, Spot  : 0.35000, Import: 0.49790, Export: 0.33687  
    ]
}
