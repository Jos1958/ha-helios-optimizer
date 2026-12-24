# Module: HELIOS Common - Pure Python Common Functions used by the Helios Services and Helios Optimizer.
# HELIOS is the Home Energy Linear Integrated Optimization Service which uses common function as defined in the Helios Common Module. 
#
# High Level Description of the Common Functions:
# - File Handling Functions: Provide utilities for reading and writing files in different formats.
# - Data Validation Functions: Ensure data integrity and handle edge cases for various inputs.
# - Utility Functions: Support functions for common operations used across the Helios ecosystem.
#
# Created by: Jos Raaijmakers
# Log: 
#   2026-05-19: JR: V0.1   Started Implementation with help of Google Gemini
#   2026-08-29: JR  v0.78k Created a separate helios_common.py file with the common functions
#   2026-09-07: JR  v0.79o Added file handling functions for use in Visual Studio and support functions for asynch file handling in Home Assistant
#   2026-09-09: JR  v0.79o Moved helios_common.py from pyscript/modules/ to pyscript/helios_python/, all functions in this module are now pure python functions (NO longer handled by pyscript), @pyscript_compile directive is not needed/allowed any more
#   2026-09-09: JR  v0.79o Moved the raw file handling functions from helios_services.py to this module (disabled @pyscript_compile directive), Adapted all functions to use the Python _LOGGER instead of the PyScript log
#   2026-09-15: JR  v0.79q Improved Input Validation and Error Checking for check_and_extend_size function in helios_common.py, testing in EnergyPriceConversion VS Main
#   2026-10-01: JR  v0.79s Moved Input Chars and Press Any Key (although CLI) functions from helios_main.py to this module (helios_common.py) so they can be used by other Visual Studio test modules (like EnergyPriceConversion.py) 
#   2026-10-28: JR  v0.93  First public release with HBC Output (works together with Helios Strategy in HBC)
#   2026-10-29: JR  v0.93a Fixed issue with initial empty helios version number entity (parse_version), empty version is now handled as 0.0.0, all applicable entities will be initialized in helios_services.py
#   2026-11-27: JR  v0.96  Improved IO-handling (raw_*) and error handling, including raise_error option and combine folder with path, create folder when needed
#   2026-11-30: JR  v0.97  Extended convert_dictoflists_to_listofdicts to support empty columns and or None values
#   2026-11-30: JR: v0.97  Reorganized the raw_append_message (before the raw_text_writer), added a max_size parameter, a header line and a message count, conditional header depending on message count 
#   2026-11-30: JR: V0.97  Added a log file to helios that saves for each run the high level values of the payload and the length of the dictionaries, uses the new functions (max_size, count, header) of the raw_append_message
#   2026-11-30: JR: v0.97  Reorganized the raw_append_message (before the raw_text_writer), added a max_size parameter, a header line and a message count, conditional header depending on message count 
#   2026-11-30: JR  v0.97  Adapted the optimizer with extra strategies values to be able to distinguish between all model results
#   2026-12-xx: JR: v0.98  Added in helios_common home assistant state values from batmgt/helios_hass, changed "xxx != None" in "(xxx is not None)", added convert_bool and is_bool, format_int and format_float (from batmgt_util), handle total_usage is None, removed file close()
#   2026-12-20: JR: v0.98  Handle calculation of file size when file does not exist (no log file was written when not already existing on disk)
#   2026-12-24: JR  v1.00  Finalize version 1 for 2027
#   
#   Remark: For the full helios history see helios_main.py
#   
# Warning: In Visual Studio this module exists in the helios_python folder of the Helios Optimizer Project and in Home Assistant in the /config/pyscript/helios_python folder.

IMPORTS_FAILED2 = False
try:
    import os                                     # For file exist
    import sys                                    # For python version (detailed version and version info)
    import platform                               # For python version (simple version)
    import json                                   # For writing a Dictionary Data Structue (e.g. payload output) to a json file
    import time 
    import csv                                    # For exporting data as a CSV file with DictWriter
    import numpy as np                            # Numeric Pyscript Library (includes numeric array) 
    import itertools                              # for zip_longest
    import re                                     # for split

    from typing   import TextIO, Any              # For DictWriter, Use Any instead of any (the function any()) for any type !!!!
    from datetime import datetime, timedelta
    from io       import TextIOWrapper
except (ImportError, Exception) as e:
    IMPORTS_FAILED2 = True # Allow the common module to be loaded while imports fail (see helios_services.py which reports the error), never reached since sys.path cannot be changed when imports fail

# Determine the environment (Visual Studio or Home Assistant):
try: # Assume we are running in Visual Studio and not in Home Assistant (HA) and try to import the home_assistant_mock.py  
    # Do not add the home_assistant_mock.py to the Home Assistant pyscript/helios folder, it is only needed for testing in Visual Studio
    from home_assistant_mock import service, time_trigger, pyscript_compile, log, automation, task, state  # Include HA mock for testing outside of Home Assistant
    _LOGGER = log # Use the mock log for testing in Visual Studio

except ImportError: # Mock Logger not found (hopefully we are running in Home Assistant)
    import logging # Get the standard Python Logging Module (for Home Assistant Logging when the pyscript log is not available)
    _LOGGER = logging.getLogger(__name__) # Get access to the Python Standard Logger in pure python functions when running in Home Assistant
#   if "/config/pyscript" not in sys.path: # Already in the search path for pure python modules in Home Assistant? - NOT NEEDED since helios_common.py does not need to import any other modules from the Helios Pure Python folder
#       sys.path.append("/config/pyscript") # Home Assistant Pyscript folder, will HA python modules be found here (e.g. helios_python/helios_common.py)
#   pass  # In Home Assistant no mock is needed since service/state/log etc already exist globally!

# Get Python and SciPy version details:
def get_python_version(): return platform.python_version()
def get_python_details(): return sys.version # Python version but with extra details
def get_python_info(): return sys.version_info # Python version as a tuple of major, minor, micro (compare sys.version_info >= (3, 10))
def get_scipy_version():
    """Get the current version of SciPy from the metadata."""
#   import scipy # import the entire scipy module
#   return scipy.__version__    
    from importlib.metadata import version # import the import library metadata 
    try:
        return version("scipy")
    except:
        return "Unknown"

# Global Variables:
PYTHON_VERSION             = get_python_version() # Determine the Python version only once
PYTHON_DETAILS             = get_python_details() # Determine the Python version details
PYTHON_INFO                = get_python_info()    # Determine the Python version info (major=3, minor=12, micro=2, ...)
SCIPY_VERSION              = get_scipy_version()  # Determine the SciPy version only once (at load of the module) for performance reasons
PERFORMANCE_ARRAY_MS: list = []                   # Global variable (is initialized for each run)
ROUND_TIME_MSEC            = 1                    # Round float values for performance time in milliseconds at 1 decimals
HELIOS_COMMON_NAME         = "Helios-Common"
PRESS_ENTER                = "Press <ENTER> to continue ..." 
PRESS_ANY_KEY              = "Press ANY key to continue ..." 
PRESS_ESC_OR_KEY           = "Press <ESC> to EXIT or ANY other Key to continue ..." 

RC_UNKNOWN                 = -1 # Nothing has happened yet, so no errors occured (initial value of the calculation code)   
RC_SUCCESS                 = 0  # The HiGHS solver found a feasible solution (must be zero, optimizer result can be overwritten by service result only when calc_code is 0)
RC_INFEASIBLE              = 1  # The HiGHS solver could not find a feasible solution within the specified boundaries and rules
RC_INVALID_COST            = 2  # Cost validation failed (fun cost output is checked and not valid, e.g. total cost != sum of step cost)
RC_INVALID_BALANCE         = 3  # Balance validation failed (overall sum of the energy balance is checked and not valid, e.g. overall balance != 0)
RC_VALIDATION_FAILED       = 5  # Cost Validation Exception (during invalid cost check an exception occured)
RC_OPTIMIZER_EXCEPTION     = 6  # helios_optimizer_calc_plan() Exception
RC_SERVICE_EXCEPTION       = 7  # helios_optimizer_service() Exception in the call to helios_optimizer_calc_plan()
RC_SETSTATE_EXCEPTION      = 8  # helios_optimizer_service() Exception in the call to HA state.set() 
RC_TASK_EXCEPTION          = 9  # helios_optimizer_hbc_task() Exception in retrieving of input parameters from HA
RC_PYSCRIPT_FAILED         =10  # helios_optimizer_hbc_task() and/or helios_optimizer_service() failed since Imports are not enabled or Hass is not accessible for PyScript

INSIGHT_STD         = 9         # Default Insight Level (0=No Calculation, 1=Optimize, 5=Create Plan Arrays, 9=Maximum Info)
INSIGHT_OFF         = 0         # No Calculation
INSIGHT_MIN         = 1         # Optimize with minimum overhead and output
INSIGHT_LOW         = 3         # Plan Arrays are not calculated (from the solver variables) 
INSIGHT_SUM         = 7         # Sum of Solver Variables are calculated and published in the payload
INSIGHT_PLAN        = 8         # Plan Arrays are created (from the Solver Variables) and published in the payload (large amount of data in the attributes)
INSIGHT_MAX         = 9         # Maximum Insight Level (All debug info is created)
INSIGHT_OPTIONS     =[INSIGHT_OFF, INSIGHT_MIN, INSIGHT_LOW, INSIGHT_SUM, INSIGHT_PLAN, INSIGHT_MAX]

# Abnormal State Internal Values (applicable to Battery States and House Power Surplus State, copied from _batmgt_config.py):
INITIAL_STATE   = "Initial"     # Initial version of a state at load of the pyscript or before retrieval from Home Assistant
UNKNOWN_STATE   = "Unknown"     # Unknown state  (Used when the SOC of a battery or the House Power Surplus are temporary not available)
UNAVAIL_STATE   = "Unavailable" # Unavailable state (Serious problem with getting access)
FAILED_STATE    = "Failed"      # Failed state   (Used when an exception occurs while calculating the state)
NOT_FOUND_STATE = "NotFound"    # Not Found      (Set at the start of the calculation/lookup, indicates that no valid state has been found)
NONE_STATE      = "None"        # None           (Set when a state is retrieved for a state name of None, only allowed for optional states/results), renamed from NONAME_STATE

# Home Assistant Entity values (copied from _batmgt_config.py):
HA_ON        = "on"             # Home Assistant switch value for On
HA_OFF       = "off"            # Home Assistant switch value for Off
BOOL_TRUE_VALUES  = ["true" , HA_ON , "yes", "1"]
BOOL_FALSE_VALUES = ["false", HA_OFF, "no", "0", ""]

HA_UNK       = "Unk"            # Home Assistant switch value not yet retrieved
HA_UNKNOWN   = "unknown"        # Home Assistant Stae is temporary not known (e.g. at startup), processing can continue because the value may come available later
HA_UNAVAIL   = "unavailable"    # Home Assistant State is unavailable due to a connection error with the device or other more serious problem, perhaps better stop processing
HA_UN_LIST   = [HA_UNKNOWN, HA_UNAVAIL] # Home Assistant List of Undefined States (unknown or unavailable) for has_value
HA_NOV_LIST  = [HA_UNKNOWN, HA_UNAVAIL, ""] # Home Assistant List of No Value States (unknown or unavailable or blank) for has_value_extra
HA_FRNAME    = "friendly_name"  # Home Assistant attribute name for Friendly (Alternative) Name of a state 

HA_TS_FORMAT = "%Y-%m-%d %H:%M:%S" # Format for timestamp attributes in Home Assistant
HA_TS_SHORT  = "%Y-%m-%d %H:%M"    # Default Format for timestamp attributes 
HA_TS_DATE   = "%Y-%m-%d"          # Default Format for date
HA_TS_TIME   = "%H:%M"             # Default Format for time
HA_TS_TIME6  = "%H:%M:%S"          # Alternative Format for time

PERMISSION_WARNING = "WARNING: The file may be IN USE by another application! Close this OTHER Application and Restart this process!"

# -------------------------------------------------------------------
# 99. HELIOS COMMON FUNCTIONS:            
# -------------------------------------------------------------------
# Get one or more characters from the keyboard
# Display the optional Prompt and wait for one (multiple_chars is False) or more (multiple_chars is True) characters being pressed.
# <ENTER> ends the input of (multiple) characters and returns a string with all pressed characters (or an empty string when only an Enter pressed).
# <ESC> cancels the input of characters and returns None or optionally Exits the programma.
# Warning: Do NOT use with Home Assistant since HA does not support a Command Line Interface (CLI).
def input_chars(prompt: str = None, exit_on_escape: bool = False, multiple_chars: bool = True) -> str:
    """Get one or more characters from the keyboard and handle <ENTER> and <ESC> with an optional Exit."""
    str = "" # No Character(s) yet    
    if (prompt is not None): print(prompt) # Print the optional prompt (start with a space)

    while multiple_chars or (len(str)==0): # Read a character (or multiple until <ENTER> or <ESC>)
        char = get_single_char() # Get single character (OS independent, replacing byte = msvcrt.getch())
        if char == '\x1b': # <ESC> pressed (replacing byte == b'\x1b')?
            if exit_on_escape: # Is Exit on Escape enabled?
                sys.exit(0) # Exit the application when Escape is pressed (nothing returned since the program is exited)  
            else: # No Exit on Escape so just return None 
                print("<ESC>") # Print <ESC> with a new line (behind the possible earlier characters)
            return None # Return None (Exit on Escape is not appliable so return None and ignore earlier characters)
        elif char == '\r': # <ENTER> pressed (replacing byte == b'\r')?  
            print("<ENTER>") # Print <ENTER> with a new line (behind the possible earlier characters)
            return str # Return the Input Characters pressed before the Enter (or blank string when no other characters pressed) 
        else:
#           char = byte.decode('utf-8', errors='ignore') # Now moved to get_single_char() to make it OS independent
            if multiple_chars: # Each character is immediately flushed to the screen (feedback for the user) but no new line is printed until <ENTER> is pressed
                print(char, end="", flush=True) # Print the character without a new line and flush immediately to the screen
            else:
                print(char) # Print the character with a new line and continue
            str += char # Add the character to the string (goto the next character)

# Predefined input_chars prompt for Any Single Key without or with Exit on Escape
def press_any_key   (prompt: str = PRESS_ANY_KEY   , exit_on_escape: bool = False, multiple_chars: bool = False): input_chars(prompt=prompt, exit_on_escape=exit_on_escape, multiple_chars=multiple_chars) # Predefined input_chars prompt for Any Single Key without Exit on Escape
def press_esc_or_key(prompt: str = PRESS_ESC_OR_KEY, exit_on_escape: bool = True , multiple_chars: bool = False): input_chars(prompt=prompt, exit_on_escape=exit_on_escape, multiple_chars=multiple_chars) # Predefined input_chars prompt with Exits on Escape (<ESC> and Any Single Key (character) to continue

# Read a single character from the Terminal (CLI mode) without echoing it to the screen.
# Warning: Command Line Interface (CLI) is NOT Available in PyScript in Home Assistant!
def get_single_char() -> str:
    """
    Reads a single character from the terminal (CLI mode) without echoing it to the screen.
    Safe for Home Assistant: Loads OS-specifieke modules only in the call
    """
    if "pyscript" in sys.modules or "homeassistant" in sys.modules:
        raise RuntimeError(f"[{HELIOS_COMMON_NAME}-Get-Single-Char]: Function NOT allowed within PyScript in Home Assistant (No CLI available).")

    if sys.platform == "win32": # Windows Environment?
        import msvcrt  # Loaded when calling Windows CLI
        return msvcrt.getch().decode("utf-8", errors="ignore") # Convert the byte to a char (or actually a string since char does not exist in python)
    else: # Not Windows (assume Linux) - WARNING: This Branch is NOT Tested!
        # Warning: HA usually also runs on Linux but CLI is not available in Home Assistant
        # Loaded when calling Linux/Mac CLI:
        import tty
        import termios
        
        fd = sys.stdin.fileno()
        old_settings = termios.tcgetattr(fd)
        try:
            tty.setraw(fd)
            char = sys.stdin.read(1)
        finally:
            termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)
        return char

# Parse the version number string into a tuple of integers for correct numerical comparison (e.g., '1.2.13' becomes (1, 2, 13)).
def parse_version(version_str: str) -> tuple[int, ...]:
    """Convert the version from '1.2.13' to (1, 2, 13) for correct numerical comparison."""
    if not isinstance(version_str, str) or (version_str.strip()  == ''): version_str = "0.0.0" # Initialize to 0 for invalid string or empty string 
    clean_str = version_str.lstrip("vV").rstrip('abcdefghijklmnopqrstuvwxyz').strip() # Remove leading'v' or 'V' (for Version), trailing sub-versions (a..z) and strip leading and trailing spaces
    return tuple(map(int, clean_str.split(".")))

def performance_count(t_prev: float = None, t_begin: float = None, phase: Any = '?') -> tuple[float, int, int]: 
    t_next = time.perf_counter() # Retrieve (next) performance counter
    phase_str = str(phase)
    if (t_prev is None):
        t_begin = t_next # Just starting at t_next
        phase_time, total_time = 0, 0 # no times yet
        PERFORMANCE_ARRAY_MS.clear() # Reset the global performance array
        _LOGGER.debug(f"[{HELIOS_COMMON_NAME}-Performance]: Initialized Performance Counter!")
    else:
        phase_time = round((t_next - t_prev ) * 1000, ROUND_TIME_MSEC) # calculate step  execution time in milliseconds
        total_time = round((t_next - t_begin) * 1000, ROUND_TIME_MSEC) # calculate total execution time in milliseconds
        _LOGGER.debug(f"[{HELIOS_COMMON_NAME}-Performance]: Time for Phase[{phase_str:>6s}]={phase_time:4.1f}, Total Time={total_time:4.1f}")
        PERFORMANCE_ARRAY_MS.append(f"{phase_str}={phase_time:.1f}")
    #   _LOGGER.warning(f"Added: {PERFORMANCE_ARRAY_MS}")
    return t_next, t_begin, phase_time, total_time

def convert_ts(value: Any, field: str = 'unknown', default_ts: datetime = None, raise_error: bool = True, convert_none: bool = False) -> datetime:
    """Validate a datetime or timestamp string value and return the default if invalid (or raise an exception)."""
    if (value is not None): 
        if isinstance(value, datetime): # Already a datetime object?
            return value # Return the datetime object as is
        
        elif isinstance(value, str): # Timestamp string provided?
            try:
                return datetime.fromisoformat(value) # Conversion from string to datetime

            except Exception as e: # timestamp conversion failed
                error_message = f"Invalid Timestamp '{value}': {repr(e)}!"

        else: # Not a datetime or string provided
            error_message = f"Provided Timestamp is not a datetime or string {value}!"

    else: # No timestamp string provided?
        if (convert_none): # Convert None in the default?
            if (default_ts is not None): # Default provided?
                return default_ts # Return the default when value is None
            else: # No default provided
                return datetime.now() # No value provide as default so return the current timestamp
        else: # return None when None provided 
            return None
    
    if raise_error: # Raise an exception for an error?
        raise ValueError(error_message)
    else: # Log an error and return the default
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Convert-TS]: {error_message}")
        return default_ts # Conversion failed so returning the default timestamp

def convert_int(value, field: str = 'unknown', default_int: int = 0, raise_error: bool = True, min: int = None, max: int = None, allowed_values = None, allow_none = False) -> int:
    """Validate an integer value and raise an error if invalid. When specified check the minimum and maxium value and/or the allowed values."""
    if (allow_none) and value is None:
        return None # Default None allowed
    elif not is_int(value): 
        error_message = f"Invalid integer value={value} for field='{field}'!"
    else: # integer provided (as string or as integer)
        int_value = int(value) # Convert to integer
        if (min is not None) and (int_value < min): # Integer too small
            error_message = f"Integer value={value} for '{field}' is below minimum {min}!"
        elif (max is not None) and (int_value > max): # Integer too large
            error_message = f"Integer value={value} for '{field}' is above maximum {max}!"
        elif (allowed_values is not None) and isinstance(allowed_values, (list, tuple, set)) and (int_value not in allowed_values): # Integer not in allowed values
            error_message = f"Integer value={value} for '{field}' not in allowed values {allowed_values}!"
        else: # Valid Integer
            return int_value # Return the Valid Integer

    # Error found in integer conversion:
    if raise_error: # Raise an exception for an error?
        raise TypeError(error_message)
    else: # Log an error and return the default
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Convert-Int]: {error_message}!")
        return default_int # Conversion failed so returning the default integer value

def convert_bool(value, field: str = 'unknown', default_bool: bool = False, raise_error: bool = True, allow_none = False) -> bool:
    """Validate a boolean value and raise an error if invalid."""
    if (allow_none) and value is None:
        return None # Default None allowed
    elif not is_bool(str(value)):
        error_message = f"Invalid boolean value={value} for field='{field}'!"
    else: # Boolean provided (as string or bool)
        if (str(value).lower() in BOOL_TRUE_VALUES): # Includes Boolean True since str(True) is 'True'
            return True
        elif (str(value).lower() in BOOL_FALSE_VALUES):  # Includes Boolean False since str(True) is 'True'
            return False

    # Error found in boolean conversion:
    if raise_error: # Raise an exception for an error?
        raise TypeError(error_message)
    else: # Log an error and return the default
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Convert-Bool]: {error_message}")
        return default_bool # Conversion failed so returning the default bool value

def convert_float(value, field: str = 'unknown', default_float: float = 0.0, raise_error: bool = True, min: float = None, max: float = None, allow_none = False, factor: float = 1.0, decimals: int = None) -> float:
    """Validate a float value and raise an error if invalid. When specified check the minimum and maxium."""
    if (allow_none) and value is None:
        return None # Default None allowed
    elif not is_float(str(value)):
        error_message = f"Invalid float value={value} for field='{field}'!"
    else: # Float provided (as string or as float)
        float_value = float(value) if factor is None else factor * float(value) # convert to a float and apply the optional factor
        if (min is not None) and (float_value < min): # Float too small
            error_message = f"Float value={value} for '{field}' is below minimum {min}!"
        elif (max is not None) and (float_value > max): # Float too large
            error_message = f"Float value={value} for '{field}' is above maximum {max}!"
        else: # Valid Float!
            if (decimals is not None): # Rounding needed?
                float_value = round(float_value, decimals) # Round the float to the specified decimals (digit after the dot)
            return float_value # Return the Valid Float

    # Error found in float conversion:
    if raise_error: # Raise an exception for an error?
        raise TypeError(error_message)
    else: # Log an error and return the default
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Convert-Float]: {error_message}")
        return default_float # Conversion failed so returning the default float value

def is_int(value):
    """Validate an integer value."""
    return str(value).isdecimal() 

def is_bool(value):
    """Validate a boolean value."""
    cleaned_value = value.strip().lower()
    if (cleaned_value in BOOL_TRUE_VALUES) or (cleaned_value in BOOL_FALSE_VALUES):
        return True
    else:
        return False # Each other value is not a boolean

def is_float(value):
    """Validate a float value."""
    try:
        float(value)
        return True # float provided
    except: # conversion failed
        return False # Not a float

def parse_float_value(value: str):
    """Parse a string value to the appropriate float or string type."""
    if is_float(value):
        return float(value)
    else:
        return value

# Format an integer
# Moved from _batmgt_util.py
def format_int(value, length = 5, int_adder = None, accept_ha_unknowns = False, accept_float = False, accept_string = False, name = None):
    """
    Format an integer or float as a right aligned integer string with the specified length (always return a string).
    None is valid value for an integer that is not yet initialized and will return "None" or shorter when needed
    Other invalid strings will be returned as is or shorted when needed
    """ 
    raw_str = str(value) # Convert the value into something that is a string 
    if (value is None): # Valid value 
        raw_str = "None"
    elif accept_ha_unknowns and (value in [HA_UNKNOWN, HA_UNAVAIL]):
        raw_str = value # Use the string as is since this are expected HA values when a attribute is temporarily not available
    else: # for all others try to convert to an integer and throw an exception when it fails (but still return the value as a string)
        name_str = name if (name is not None) else "value"
        try:
            int_adder = str(int_adder) if int_adder is not None else ''
            if isinstance(value, int): # Already a real integer (As it should be)?
                return "{:>{width}d}{adder}".format(value, width=length, adder=int_adder) # Return the right aligned integer with the specified length (but do NOT shorten the width when the integer is to big!)   
            elif accept_float and isinstance(value, float): # Floats are accepted and already a real float (Sometimes floats are also ok)
                return "{:>{width}d}{adder}".format(round(value), width=length, adder=int_adder) # Return the right aligned rounded float with the specified length (but do NOT shorten the width when the integer is to big!)   
            elif accept_string: # Strings are accepted and will be converted to an integer
                int_value = int(float(value)) # Try to convert the provided value to an integer when possible (But this should not really happen) 
                return "{:>{width}d}{adder}".format(int_value, width=length, adder=int_adder) # Return the right aligned integer 
            else: # Invalid Type (NOT an acceptable integer, float or string format)
                error_msg = f"Invalid type (not an integer) for {name_str}={value} with length={length}"
                log.error(f"Pyscript Format Integer Error: {error_msg}")
                return "{:<{width}s}~".format(str(value), width=length-1) # Return the full string value Left (NOT Right) aligned with a tile (~) to indicate that this value was not valid
            
        except (Exception) as e:
            error_msg = f"Failed to format {name_str}={value} as an integer with length={length}: {e}"
            log.error(f"Pyscript Format Integer Exception: {error_msg}")
            return "{:>{width}s}!".format(str(value), width=length-1) # Return the full string value with an exclamation mark (!) to indicate that the conversion failed
    
    # An acceptable non integer value (e.g. None or HA Unknown) was received and will be formatted right aligned within the specified length
    if (len(raw_str) > length): # raw string (e.g. "None", "unknown", "unavailable" or any other invalid integer string) is too long
        return raw_str[:length] # Shorten the raw string to the requested length
    else:    
        return "{:<{width}s}".format(raw_str, width=length) # Left (NOT Right) align the raw string using the specified length
   
# Format a float
# Moved from _batmgt_util.py
def format_float(value, length = 5, decimals = 2, float_adder = None, accept_ha_unknowns = False, accept_string = False, name = None):
    """
    Format a float as a right aligned float string with the specified length and decimals (always return a string).
    None is valid value for a float that is not yet initialized and will return "None" or shorter when needed
    Other invalid strings will be returned as is or shorted when needed
    """ 
    raw_str = str(value) # Convert the value into something that is a string
    if (value is None): # Valid value 
        raw_str = "None"
    elif accept_ha_unknowns and (value in [HA_UNKNOWN, HA_UNAVAIL]):
        raw_str = value # Use the string as is since this are expected HA values when a attribute is temporarily not available
    else: # for all others try to convert to an integer and throw an exception when it fails (but still return the value as a string)
        name_str = name if (name is not None) else "value"
        try:
            float_adder = str(float_adder) if (float_adder is not None) else ''
            if isinstance(value, int) or isinstance(value, float): # Already a float or an integer (As it should be)?
                return "{:>{width}.{dec}f}{adder}".format(value, width=length, dec=decimals, adder=float_adder) # Return the right aligned float with the specified length (but do NOT shorten the width when the float is to big!)   
            elif accept_string: # Strings are accepted and will be converted to a float
                float_value = float(value) # Try to convert the provided value to a float when possible (But this should not really happen) 
                return "{:>{width}.{dec}f}{adder}".format(float_value, width=length, dec=decimals, adder=float_adder) # Return the right aligned integer 
            else: # Invalid Type (NOT an acceptable integer, float or string format)
                error_msg = f"Invalid type (not a float) for {name_str}={value} with length={length} and decimals={decimals}"
                log.error(f"Pyscript Format Float Error: {error_msg}")
                return "{:<{width}s}~".format(str(value), width=length-1) # Return the full string value Left (NOT Right) aligned with a tile (~) to indicate that this value was not valid
            
        except (Exception) as e:
            error_msg = f"Failed to format {name_str}={value} as a float with length={length} and dec={decimals}: {e}"
            log.error(f"Pyscript Format Float Exception: {error_msg}")
            return "{:>{width}s}!".format(str(value), width=length-1) # Return the full string value with an exclamation mark (!) to indicate that the conversion failed
    
    # An acceptable non integer value (e.g. None or HA Unknown) was received and will be formatted right aligned within the specified length
    if (len(raw_str) > length): # raw string (e.g. "None", "unknown", "unavailable" or any other invalid integer string) is too long
        return raw_str[:length] # Shorten the raw string to the requested length
    else:    
        return "{:<{width}s}".format(raw_str, width=length) # Left (NOT Right) align the raw string using the specified length
        
# Format the datetime using a format string:
def datetime_string(dt: datetime = datetime.now(), dt_format: str = HA_TS_FORMAT): return dt.strftime(dt_format)
def datetime_short (dt: datetime = datetime.now(), dt_format: str = HA_TS_SHORT ): return datetime_string(dt, dt_format)
def date_string    (dt: datetime = datetime.now(), dt_format: str = HA_TS_DATE  ): return datetime_string(dt, dt_format)
def time_string    (dt: datetime = datetime.now(), dt_format: str = HA_TS_TIME  ): return datetime_string(dt, dt_format)

# Format the datetime using iso format with the specified timespec (minutes, seconds, )
def datetime_isoformat(dt: datetime = datetime.now(), timespec: str = "minutes", separator: str = ' '):
    return dt.isoformat(timespec=timespec, sep=separator)
def datetime_isoformat_sec(dt: datetime = datetime.now(), timespec: str = "seconds", separator: str = ' '):
    return dt.isoformat(timespec=timespec, sep=separator)
def datetime_isoformat_msec(dt: datetime = datetime.now(), timespec: str = "milliseconds", separator: str = ' '):
    return dt.isoformat(timespec=timespec, sep=separator)

def is_size_correct(array, expected_size, name, raise_error : bool = True) -> bool:
    """Validate the size of an array and raise an error if invalid."""
    array_size = len(array)
    
    if (array_size != expected_size):
        error_message = f"Invalid size for {name} array: expected {expected_size}, got {array_size}"
        if raise_error:
            raise ValueError()
        else:
            _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Is-Size-Correct]: {error_message}")
            return False
    else:
        return True

def check_and_multiply_size(data_array: list, expected_size: int, name: str, extend = False, max_mult: int = 4, raise_error : bool = True) -> list:
    """Validate and optionally extend the Data array by multiplying it to match the expected size."""
    array_size = len(data_array)

    # 1. Data array already has the correct size:
    if array_size == expected_size:
        return data_array # return the original data_array

    # 2. Check if expected size can be divided exactly by the array_size, the factor is limited (e.g. number of days only)
    factor = expected_size // array_size
    if extend and (array_size > 0) and (expected_size % array_size == 0) and (factor <= max_mult):
        # Repeat the data array (e.g. each day or days the same values) factor x
#       return [item for item in data_array for _ in range(factor)]
        return data_array * factor # return the multiplied data array 

    # 3. For an invalid data array size
    error_message = f"Invalid size for {name} array: expected {expected_size}, got {array_size}"
    if raise_error:
        raise ValueError(error_message)
    else:
        _LOGGER.log(f"[{HELIOS_COMMON_NAME}-Multiply-Size]: {error_message}")

def check_and_extend_size(
    data_array   : list,         # The data array to be checked for its size 
    expected_size: int,          # Expected size of the array
    name         : str  = "unknown-array",  # a name for the array
    extend       : bool = False, # By default do not extend the array
    steps_per_day: int  = 24,    # If extending is needed it must be a multiple of steps per day 
    max_days     : int  = 4,     # Add no more then max_days to the array
    raise_error  : bool = True,  # By the default an error is raised and otherwise the default is returned
    default_array: list = []     # Default array is an empty array unless specified differently
) -> list:
    """
    Validate and optionally expand the array by extending it with the values of the last day (1 or more times). 
    The array size must be a multiple of steps per day. 
    If the array is too long the remainder will be ignored. 
    If the array is None then None will be returned!
    """
    FUNCT_NAME  = "check_and_extend_size"
    array_size  = len(data_array) if (data_array is not None) and isinstance(data_array, list) else None

    # 1. Check if data array already has the correct size (or larger) or is empty:
    if (data_array is None): # None specified (this is allowed)
        _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-Extend-Size]: The '{name}' array is not specified (None)!")                
        return None # None when None specified as input array

    elif not isinstance(data_array, list): # Invalid list specified
        error_message = f"The input '{name}' is not a list, received={data_array}!"

    elif (array_size == expected_size): # Already ok
        return data_array # No changes required, return the original array

    # Check if data array can be extended with whole days:
    elif extend and (array_size != 0) and (array_size % steps_per_day == 0):
        missing_steps = expected_size - array_size # Determine how many steps are missing

        # Check if the missing steps are exactly a number of days
        if (missing_steps % steps_per_day == 0):
            days_to_add = missing_steps // steps_per_day 

            if (days_to_add >= 0):
                if days_to_add <= max_days: # Check that not to many days need to be added
                
                    # Take the steps from the last day in the data array (last 'steps_per_day' elements)
                    last_day_array = data_array[-steps_per_day:]

                    # Add the last day x times to the existing array
                    extended_array = data_array + (days_to_add * last_day_array)

                    _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-Extend-Size]: '{name}' array from {days_to_add} day(s) (={days_to_add * steps_per_day} steps) to size={len(extended_array)}!")                
                    return extended_array # Return the extended array

                else: # Too many days to extend
                    error_message = f"Extending Array '{name}' to size={expected_size} not possible from size={array_size}, max={array_size + max_days * steps_per_day}={array_size}+{max_days}x{steps_per_day}"

            else: # Days to add is negative (meaning to many steps but still a multiple of steps per day):
                _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-Extend-Size]: '{name}' array is too long, size={array_size} > {expected_size}, remainder will be ignored!")                
                return data_array[0:expected_size] # Return the shorter but original array (longer array was a multiple of steps per day)

        else: # Missing steps is not a multiple of steps per day:
            error_message = f"Extending Array '{name}' to size={expected_size} not possible, missing-steps={missing_steps} must be a multiple of steps-per-day={steps_per_day}"

    else: # Invalid array size:
        if (extend): # Extend allowed but not possible
            error_message = f"Array '{name}' has invalid size={array_size}, expected={expected_size} or N x {steps_per_day}"
        else:
            error_message = f"Array '{name}' has invalid size={array_size}, expected={expected_size}, extending is disabled!"

    # Array could not be extended since an error occured (otherwise we would already have returned the (extended) array):
    if raise_error:
        raise ValueError(error_message)
    else:        
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Extend-Size]: {error_message}")
        return default_array

def resample(data_array: list, step_in: int, step_out: int, name: str = "unknown-array" , kind='linear', conserve_sum: bool = False, dtype=float, decimals=None) -> list:
    """
    Resamples a data series from any 'step_in' interval to 'step_out'.

    Parameters:
        data_array (list | np.ndarray): Input data series.
        step_in  (int | float): Original step size in minutes (e.g., 60, 30, 15).
        step_out (int | float): Desired  step size in minutes (e.g., 15, 5, 60).
        kind (str): 
            - 'linear'  : Linear interpolation between points (e.g., SoC, kW power).
            - 'zero'    : Step-wise / constant block (ideal for hourly electricity prices).
            - 'cubic'   : Smooth cubic spline curve (e.g., solar irradiance).
            - 'nearest' : Nearest neighbor interpolation.
        conserve_sum (bool): If True, scales the output to conserve the total sum of the input series (e.g. for quantities per interval (e.g. kWh), not applicable to prices
        decimals (int | None): Number of decimal places to round to. Default is None (no rounding).
    """
    from scipy.interpolate import interp1d

    # 1. Data array already has the correct size or is empty:
    if (data_array is None) or (len(data_array) == 0) or (step_in is None) or (step_in == step_out):
#       return list(data_array) # No changes required
        return list(data_array) if (data_array is not None) else None # No changes required, JR2026-10-29: Removed the list conversion for data_array is None

    # 2. Convert the incoming array to a np array:
    np_data_array = np.array(data_array, dtype=dtype)
    total_duration = len(np_data_array) * step_in

#   if conserve_sum:
#       _LOGGER.debug(f"[{HELIOS_COMMON_NAME}-Resample]: Original Sum is {np_data_array.sum()}")
    
    # 3. Build the original time axis: e.g. [0, 60, 120, ..., 1380] (60min, 24 steps, total time 1440)
    x_old = np.arange(0, total_duration, step_in)    # 1. Build the original time axis (e.g., [0, 60, 120, 180] minutes)

    # 4. Build the new time axis: e.g. [0, 15, 30, 45, 60, ..., 1425] (15 min, 96 steps, total time 1440 min)
    x_new = np.arange(0, total_duration, step_out)    
    
    # 5. Create interpolation function with edge-value padding
    f = interp1d(
        x_old, 
        np_data_array, 
        kind=kind, 
        bounds_error=False, 
        fill_value=(np_data_array[0], np_data_array[-1])  # Hold edge values outside boundary range
    )
    result_array = f(x_new)

    # Scale if the total sum of the interval must remain the same
    if conserve_sum:
        result_array *= (step_out / step_in)
#       _LOGGER.debug(f"[{HELIOS_COMMON_NAME}-Resample]: Result Sum is {result_array.sum()}")

    # Round result if decimals is specified
    if (decimals is not None):
        result_array = np.round(result_array, decimals)

    _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-Resample]: {name} array[{len(data_array)}] from step size {step_in} to {step_out}, New Length={len(result_array)} steps!")

    return result_array.tolist()

SPLIT_PATTERN = re.compile(r'[,;|]') # split with , ; | space or tab (multiple spaces or tabs count as one separator)
BRACKETS = '[](){}<>'
# Generate a forecast based upon the usage spread and the total daily usage
def generate_forecast_for_distribution(total_usage: float, usage_distr: Any, expected_sizes: list = None, name: str = "unknown-distribution", raise_error: bool = True, decimals: int = 4) -> list:
    """
    Converts a total usage using a usage distribution (profile) into a concrete usage forecast
    scaled to a target total usage value.
    The usage distribution argument can already be a list but can also be a string with a list of values.
    The distribution must have a length in the list of of expected sizes (typically 24, 48 or 96 for hours, half-hours or quarter-hours).
    The value separators in the string can be komma (','), semicolon (';'), or vertical bar ('|').
    The string can be optionally enclosed by several types of brackets ([], (), {} or <>).
    The sum of the resulting forecast steps will be (nearly) the same as the total usage.
    Remark: The usage distribution defines the relative values of the steps in the forecast
    and the sum of the usage distribution does not have to be 1 or 100%.
    
    :param total_usage: Target total energy consumption for the entire period (e.g., in kWh)
    :param usage_distr: List (or string with List) containing the relative or absolute profile distribution (e.g., 24 or 96 values)
    :return: A Python list containing the scaled forecast values per step or None when invalid input
    """
    error_message = None # No errors yet

    # Convert a string to a list using the separator after removing the optional brackets:
    if isinstance(usage_distr, str): # If the usage distribution is provided as a string, convert it to a list of floats)
        clean_usage_distr = usage_distr.strip(BRACKETS + ' ')
        if len(clean_usage_distr) > 0:
            usage_distr_tokens = SPLIT_PATTERN.split(clean_usage_distr)
            usage_distr = [x.strip() if x.strip() else '0' for x in usage_distr_tokens] # Remove brackets, split with separators
        else:
            usage_distr = [] # No distribution items found (for empty string after strip)
 
    if not isinstance(usage_distr, list): # Is the usage distribution (now) a list
        error_message = f"Invalid '{name}' Distribution {str(usage_distr)}, NOT a valid List!"

    elif (expected_sizes is not None) and not (len(usage_distr) in expected_sizes): # Does the usage distribution have an expected size?
        error_message = f"Invalid '{name}' Distribution Array Size {len(usage_distr)}, The LENGTH of the array is expected to be in {expected_sizes}!"

    else: # Found a usage distribution list with an expected size!
        # Convert the distribution list items to floats
        try:
            usage_distr = [convert_float(p, field=f"{name}[{i+1}]", decimals=decimals) for i,p in enumerate(usage_distr)] # Convert to float
        except Exception as e:
#           error_message = f"[Generate Forecast] Error: {repr(e)}" # Float conversion failed for the usage distribution
            error_message = e.args[0] # Float conversion

    if error_message is None: # Everything still ok?
        # Convert input list to a NumPy array for fast vector operations
        distr_arr = np.array(usage_distr, dtype=np.float64) # Convert to np float
    
        # Calculate the total sum of the provided spread profile
        distr_sum = np.sum(distr_arr)
    
        # Prevent division by zero if the spread profile consists entirely of zeros
        if distr_sum == 0 or (total_usage is None):
            forecast_arr = np.zeros_like(distr_arr) # All zeros
        else:
            # Normalize the usage spread (usage profile) by dividing by the sum of the spread
            # Multiply the spread-normalized array with the total daily usage
            forecast_arr = np.round((distr_arr / distr_sum ) * total_usage, decimals)
    
        # Convert the internal np.ndarray back to a standard Python list
#       _LOGGER.debug(f"[{HELIOS_COMMON_NAME}-Generate-Forecast]: Total Usage of {total_usage} should be almost equal to New Sum of {sum(forecast_arr)}")
#       _LOGGER.debug(f"[{HELIOS_COMMON_NAME}-Generate-Forecast]: Forecast[1..{len(forecast_arr)}]: {';'.join(forecast_arr.astype(str))}")

        return forecast_arr.tolist() # A Valid Forecast array has been created from the usage distribution

    if raise_error:
        raise TypeError(error_message)
    else:
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Generate-Forecast]: {error_message}")

    return [] # Return empty forecast (generation failed)

# Compare difference between 2 Lists using the List INDEX to compare
# Remark: In the difference structure a index starting at 1 (instead of 0) is used!
# WARNING: For now nesting in lists is not supported for dictionaries (only for lists)!
def list_index_diff(old_list1, new_list2, path = None, max_float_diff: float  = None):
#   _LOGGER.warning("Comparing Index List" + (f" for {path}:" if path else ":"))
#   _LOGGER.warning(f"Comparing2 list:\n{list1}\n{list2}")
    diff = {}
    max_len = max(len(old_list1), len(new_list2))
    for i in range(max_len):
        if i >= len(new_list2): # Is the value not in the new_list2?
            diff[i+1] = ("Removed from List", old_list1[i])
        elif i >= len(old_list1): # Is the value not in old_list1?
            diff[i+1] = ("Added in List", new_list2[i])
        elif isinstance(old_list1[i], list) and isinstance(new_list2[i], list): # Are this list values?
            prefix = f"{path}-list" if (path is not None) else f"list"
            nested_list = list_index_diff(old_list1[i], new_list2[i], path=prefix, max_float_diff=max_float_diff)
            if nested_list:
                diff[i+1] = nested_list
        elif old_list1[i] != new_list2[i]: # Are values not equal?
            old_value1, new_value2 = old_list1[i], new_list2[i] # Copy the old and new values from the list
            # For float values we accept a very small difference when a float difference is specified:
            if max_float_diff is not None and isinstance(old_value1, float) and isinstance(new_value2, float): # Both Float and Max Float Difference specified
                float_diff = round(abs(old_value1 - new_value2), 8)
                if (float_diff > max_float_diff):
                    diff[i+1] = ("Changed List Float Value", old_value1, "->", new_value2)
                else: # Very small float difference will be ignored
                    _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-List-Index-Diff]: Ignored very small {round(float_diff, 8)} float difference")
            else: # Not floats (just report the difference)
                diff[i+1] = ("Changed List Value", old_value1, "->", new_value2)
#   if diff != {}: _LOGGER.debug(diff)
    return diff

# Compare difference between 2 Lists using the List VALUES as KEYS
# WARNING: For now nesting in lists is not supported!
def list_key_diff(list1, list2, path = None):
#   _LOGGER.warning("Comparing Key List" + (f" for {path}:" if path else ":"))
#   _LOGGER.warning(f"Comparing list:\n{l1}\n{l2}")
    diff = {}
    for key in set(list1) | set(list2):
        if key not in list2:
            diff[key] = "Added in List"
        elif key not in list1:
            diff[key] = "Removed from List"
#   if diff != {}: _LOGGER.debug(diff)
    return diff

# Determine differences between 2 dictionaries (compare dict-s)
# dict1 is the newer dictionary and dict2 is the old dictionary
# Excluded keys typically contain fields like start_date or execution_time
def dict_diff(old_dict1, new_dict2, excluded_keys = [], list_type = "list", path = None):
#   _LOGGER.warning("Comparing Dictionary" + (f" for {path}:" if (path is not None) else " for Root:"))
    diff = {}
    for k in old_dict1.keys() | new_dict2.keys():
        prefix = f"{path}-{k}" if (path is not None) else f"{k}"
        if not k in excluded_keys:
            if k not in old_dict1:
                diff[k] = ("Add in Dict", new_dict2[k])
            elif k not in new_dict2:
                diff[k] = ("Removed in Dict", old_dict1[k])
            elif old_dict1[k] != new_dict2[k]:
                if isinstance(old_dict1[k], dict) and isinstance(new_dict2[k], dict):
                    nested_diff = dict_diff(old_dict1[k], new_dict2[k], excluded_keys, list_type, prefix)
                    if nested_diff:
                        diff[k] = nested_diff
                elif isinstance(old_dict1[k], list) and isinstance(new_dict2[k], list):
                    if (list_type == 'list'):
                        nested_list = list_index_diff(old_dict1[k], new_dict2[k], prefix)
                    else:    
                        nested_list = list_key_diff(old_dict1[k], new_dict2[k], prefix)
                    diff[k] = nested_list
                else:
                    diff[k] = ("Changed Dict Value", old_dict1[k], "->", new_dict2[k])
    
#   if diff != {}: _LOGGER.debug(diff)
    return diff

def len_diff_levels(differences: list = None) -> int:
    count = 0
    if differences and isinstance(differences, dict):
        for key in differences: # for each key in the Dictionary
            if isinstance(differences[key], dict): # Level below is a dictionary (of lists)
                count += len_diff_levels(differences[key]) # Nest the call
            else: # At the lowest level (a list for the real difference)
                count += 1 # Count the differences at this level (no sub levels exist)
    else: # Not a Dictionary 
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Len-Diff-Levels]: Invalid Differences Structure")
        
    return count # return length of the dict1 (including sub-levels)

# Format a log message with an optional timestamp and an optional new line
def format_log_message(message: str, add_ts: bool = True, add_nl: bool = True, separator: str = ' ') -> str:
    timestamp = '' if not add_ts else datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S") + separator
    newline   = '' if not add_nl else "\n"
    return f"{timestamp}{message}{newline}" # formatted the message with an optional timestamp and an optional new line

# Convert ISO formatted datetime strings to datetime objects
# Used as hook when reading json strings into a dictionary
def datetime_parser(json_dict):
    for key, value in json_dict.items():
        if isinstance(value, str) and (len(value) >= 23): # Only 23-size date strings are converted back to a real date
            try:
                # Try to recognize a ISO-geformatted date-string
                json_dict[key] = datetime.fromisoformat(value)
            except ValueError:
                pass
    return json_dict

# Format a dictionary as a JSON string with optional indentation and default type for non-serializable objects
def format_dict_as_json(dict_data: dict, indent: int = 4, default_type = str) -> str:
    """Format a dictionary as a JSON string with optional indentation and default type for non-serializable objects."""
    return json.dumps(dict_data, indent=indent, default=default_type)  

# Convert a JSON string back to a dictionary and 
# Datetime objects are represented as string in the file (and will be converted to datatime objects when recognized as iso formatted string)
# Return Dictionary or None (in case of parsing errors)
# An Exception is raised when raise_error is True and a parsing error occurs
def convert_json_to_dict(json_str: str, raise_error: bool = False) -> dict:
    """Convert a JSON string string back to a dictionary."""
    dict_data = None
    try:
        dict_data = json.loads(json_str, object_hook=datetime_parser) if (json_str is not None) else None
    
    except Exception as e:
        if (raise_error):
            raise ValueError(str(e))
        else:
            _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Convert-JSON] Exception: {repr(e)}")

    return dict_data

# Convert a Dictionary of Lists (e.g. Energy Plan) into a list of rows (each row is a dictionary of fields in the row)
# This conversion is needed to save an energy plan (list of variables with values for each step) into a csv file
def convert_dictoflists_to_listofdicts_old(data_dict: dict[list], column_delimiter = ';', suppress_empty: bool = True) -> list[dict]:
    # All keys that do not have a value of None (The value is none when the list of step values is not available)
    # e.g. { timestamp[..], 'strategy': [..], ev_charge_kw: None, 'boiler_charge_kw': [..] } -> ['timestamp', 'strategy', 'boiler_charge_kw']
    headers = [key for key, val in data_dict.items() if (suppress_empty is False) or (val is not None)] # Only the array keys which have an array

#   # Swap the columns and rows (but only when the column has content): dict[list] -> list[dict]
    # e.g. { timestamp['2026-09-08 12:00', '2026-09-8 12:15'], 'strategy': ['sell', 'charge'], ev_charge_kw: None } -> [{'timestamp': '2026-09-08 12:00', 'strategy': 'sell'}, {'timestamp': '2026-09-08 12:15', 'strategy': 'charge'}]
    dict_rows = [
        dict(zip(headers, row_values)) 
        for row_values in itertools.zip_longest(
            *[list(val) for val in data_dict.values() if  (suppress_empty is False) or (val is not None)],
            fillvalue=None  # Fills shorter arrays with None
        )
    ]

    return (headers, dict_rows) # Return the headers and the d

def convert_dictoflists_to_listofdicts(data_dict: dict, suppress_empty: bool = True, default_value=None) -> tuple[list, list[dict]]:
    """
    Convert a dictionary of lists into a header list and a list of row dictionaries.
    When suppress_empty is False, columns with None or empty lists are kept
    and filled with default_value.
    """
    # Guard against empty or invalid input so nothing downstream fails
    if not isinstance(data_dict, dict) or not data_dict: return ([], []) # return an empty header and row list

    # Determine max row count across non-empty sequences
    # Find the longest list/tuple so empty/None columns can match the row count
    # default=0 prevents max() from crashing if there are no sequences    
    max_len = max( (len(val) for val in data_dict.values() if isinstance(val, (list, tuple))), default=0)

    headers, columns = [], []
    for key, val in data_dict.items():
        # A column has actual data only if it is not None and not an empty list/tuple
        has_values = val is not None and not (isinstance(val, (list, tuple)) and len(val) == 0)

        # Skip empty/None columns when suppress_empty is True; keep them when False
        if suppress_empty and not has_values: continue # Next key
        headers.append(key) # Found a new key/column

        if val is None or (isinstance(val, (list, tuple)) and len(val) == 0):
            # Repeat default_value so this column stays present in every row
            # Create a dummy column filled with default_value for every row.
            # Without this, zip_longest would either crash on list(None) or leave an empty list [] with zero items.            
            columns.append([default_value] * max_len) # Append a dummy column (created with max_len (for each row) X missing_data)
        else:
            columns.append(list(val)) # Append the existing row

    # *columns unpacks each column list as a separate argument to zip_longest:
    # zip_longest(col_a, col_b, col_c, fillvalue=default_value)
    # Each iteration yields one tuple containing the N-th item from every column.
    dict_rows = [
        # Pair each header name with its corresponding cell value for this row
        dict(zip(headers, row_values))
        for row_values in itertools.zip_longest(*columns, fillvalue=default_value)
    ]

    return (headers, dict_rows)

def convert_dict_to_csv_line(data: dict, option: str = "value", column_delimiter: str = ", ", kv_separator: str = ": ",) -> str:
    """
    Read top-level dictionary entries and return them as a delimited string.
    For dict, list, set, and tuple values, only their length is included.
    Options: key=include only the key (for a header), value=include only the value, both=include key and value (key: formatted_value)
    """
    parts, length_types = [], (dict, list, set, tuple) # Initialize parts and define types whose length is reported

    # Return an invalid dictionary message if input is not a dictionary
    if not isinstance(data, dict): return "Invalid Dictionary"

    # For each key in the Dictionary:
    for key, value in data.items():
        if option == "key": # Append only the key (building a header)
            # Include only the key
            parts.append(str(key))
        else: # Not a key use format the value
            formatted_value = len(value) if isinstance(value, length_types) else value
            if option == "value": # append "formatted_value"
                # Convert collection types to their length, otherwise keep the value
                parts.append(str(formatted_value))
            else: # "both" or any other option: append "key: formatted_value"
                # Default to "both" for any value other than "key" or "value"
                parts.append(f"{key}{kv_separator}{formatted_value}")

    return column_delimiter.join(parts)

#################################################################################################
#### WARNING: Following File Functions cannot be executed in the main loop in Home Assistant ####
####          Use the Async version in Helios Services instead                               ####
####          The Async version will call the related raw versions as defined below          ####
#################################################################################################

# Check if the file with the specified file name already exists
def exist_file(path: str, folder: str = None) -> bool:
    path = path if folder is None else os.path.join(folder, path) # Add the folder to the path when specified 
    return os.path.isfile(path)            

# These sub-functions do the heavy (blocking) work for handling files. 
# During the read or write other threads trying to access the same file will block.
# By calling these functions using an executor the function will run on a separate thread so that the HA loop does not block.
# The function has been placed on purpose on top of the py file (see google gemini conversation) to activate the compile decorator.
# The pyscript compile decorator forces pyscript to compile the function as standard python (instead of HomeAssistant python with access to HA states) since this is mandatory in an executor.

# Raw file writer appends a message (text) to a file. 
# A header will be written when the message counter is 1 (or 0 which is the default) and a header is provided.
# Make sure to increase the line counter for every append when the header needs to be written only once (and start the message counter with 1)
# If a header is provided and the line counter is not provided then the header will always be written (since the default message counter is 0)
# If append is False then the file will always be replaced with the new message (and optional header), the default is True (append to the file)
# @pyscript_compile # Not needed anymore since the helios_common.py is now in /pyscript/helios_python/ (pure python) folder and not in the /pyscript/ or /pyscript/modules/ (pyscript) folders, it is compiled and imported  
def raw_append_message(path: str, msg: str, hdr: str = None, folder: str = None, newline = "", encoding = "utf-8", max_size: int = None, msg_counter: int = 0, append: bool = True) -> int:
    char_count = 0
    try:
        # 'a' is for append, existing file are opened for writing at the end of the file. If the file does not exist, it will be created.
#       with open(path, "a", newline="", encoding="utf-8") as f: # Open for append ("a")
        if append and (max_size is None or raw_file_size(path, folder) < max_size): # Append and File is not yet too large
            with raw_open_file_for_append(path, folder=folder, newline=newline, encoding=encoding) as f: # Open for append ("a")
                if hdr and msg_counter <= 1: # Header available and message counter is 1 (or 0)
                    char_count += f.write(hdr) # For a low message counter: Append the Header to the file
                char_count += f.write(msg) # Append the message to the file but do not yet close

        else: # Not Append or File has become too large (replace and start again)
            _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-Raw-Append-Msg] Max File Size {max_size} reached for '{path}'!") 
            with raw_open_file_for_replace(path, folder=folder, newline=newline, encoding=encoding) as f: # Open for append ("a")
                if hdr: # Header available (since we restarted the file always write the header when available)
                    char_count += f.write(hdr) # Write the header to the file
                char_count += f.write(msg) # Write the message to the file but do not yet close

    except Exception as e:
#       log.error(f"Pyscript Log Error: Could not write to log file {path}: {e}") # Not possible in an executor, log is unknown!
#       print(f"Pyscript Log Error: Could not write to file {path}: {e}")         # Python print is not visible in Home Assistant
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-Append-Msg] Exception for '{path}': {repr(e)}!") 
        char_count = 0

    return char_count # Number of characters written (0 when failed)

# Raw file writer replaces the content of a file with the new text. 
# @pyscript_compile # Not needed anymore (see above)
def raw_file_writer(path: str, content: str, folder: str = None, newline = "", encoding = "utf-8") -> int:
    char_count = 0
    try:
        # 'w' is for write/replace, existing file are opened for writing at the start of the file. 
#       with open(path, "w", newline="", encoding="utf-8") as f: # Open for replace ("w")
        with raw_open_file_for_replace(path, folder=folder, newline=newline, encoding=encoding) as f: # Open for replace ("w")
            char_count = f.write(content) # replace the content of the file with the new text
#           f.close() # close the file to ensure the content is written to disk (with closes the file already)

    except PermissionError as e:
        error_message = repr(e)
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-File-Writer] Permission Exception for '{path}': {error_message}!\n{PERMISSION_WARNING}")
    except Exception as e:
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-File-Writer] Exception for '{path}': {repr(e)}!") 
    
    return char_count # Number of characters written (0 when failed)

# Raw list writer writes the content to a file (in replace or append mode)
# Content can be a string, a list of strings or a list of lists of strings
# A list of lists is converted to a string with the specified column delimiter (default is ';')
# If anything else is in the content then it is converted to a string
# Return character count written
def raw_list_writer(path: str, content: list, folder: str = None, replace: bool = True, newline = "", encoding = "utf-8", add_nl: bool= True, column_delimiter: str = ';') -> int:
    char_count = 0
    try:
        if replace:
            open_file = raw_open_file_for_replace(path, folder=folder, newline=newline, encoding=encoding) # Open for replace ("w")
        else:
            open_file = raw_open_file_for_append(path, folder=folder, newline=newline, encoding=encoding) # Open for append ("a")
        with open_file as f:
            if isinstance(content, list):
                for line in content:
                    if isinstance(line, list):
                        line_str = column_delimiter.join(str(nbr) for nbr in line)
                    else: # str or convert to a string
                        line_str = str(line)
                    if add_nl: 
                        line_str += "\n"
                    char_count += f.write(line_str) # write the line to the file
            else: # assume it is a single str
                line_str = str(content) 
                if add_nl: 
                    line_str += "\n"
                char_count += f.write(line_str) # write the line to the file

        #   f.close() # close the file to ensure the content is written to disk (with closes the file already)
    
    except PermissionError as e:
        error_message = repr(e)
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-List-Writer] Permission Exception for '{path}': {error_message}!\n{PERMISSION_WARNING}")
    except Exception as e:
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-List-Writer] Exception for '{path}': {repr(e)}!") 
    
    return char_count # Number of characters written (0 when failed)
        
# Raw list reader reads the content of a file and returns the content as a list of rows
# Each row is a list of values (split by the specified column delimiter, default is ';')
def raw_list_reader(path: str, folder: str = None, newline = "", encoding = "utf-8", column_delimiter: str = ';', split_row: bool = True, raise_error: bool = False) -> list:
    rows, error_msg = None, None
    try:
        with raw_open_file_for_read(path, folder=folder, newline=newline, encoding=encoding) as f: # Open for read ("r")
            rows = [] # Initialize an empty list to hold the rows
            while line := f.readline(): # Walrus operator (:=) reads a line and checks if it is not empty (end of file)
                clean_line = line.rstrip("\r\n")
                if not clean_line:
                    rows.append([])  # Lege regel behouden als lege rij (of `continue` om over te slaan)
                    continue

                if split_row: # Split line into parts (floats or strings)?
                    # Split the line into parts using the specified column delimiter and convert each part to a float if possible
                    row = [parse_float_value(part) for part in clean_line.split(column_delimiter)] 
                else: # Keep the entire line as a single string in the row
                    row = clean_line

                rows.append(row)
        #   f.close() # Close the file (not needed since the with statement closes the file automatically)

    except FileNotFoundError as e:
        error_msg = f"File Not Found: {str(e)}" # File not found
    except Exception as e:
        error_msg = f"File Read Failed: {str(e)}" # Read Failed

    if (error_msg is not None):
        if raise_error: 
            raise OSError(error_msg) # Raise an OSError for each IO exception!
        else:
            _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-File-Reader] Exception for '{path}': {error_msg}!") 

    return rows # Return the list of rows or None if the file could not be read (empty list is returned when the file is empty)


# Raw file writer replaces the content of a file with the csv data from the input table (list of row dictionaries). 
# Uses a Dictionary Writer for the specified file to write a header and a line for each row in the table
# Each Row is a Dictionary with as keys the header fields
# The header is automatically built from the first row but when specified it defines which fields are included (extrasaction='ignore') and in which order they appear
# With extrasaction is 'raise' the writer will throw an error when the headers list does not contain all fields that occur
# The Dictonary to be written for a row, can be one level down if you specify a row key
# @pyscript_compile # Not needed anymore (see above)
def raw_csv_writer(path: str, row_list: list[dict], headers: list = None, row_key: str = None, folder: str = None, newline = "", encoding = "utf-8", column_delimiter: str = ';', extrasaction = 'ignore') -> int:
    row_count = 0
    try:
        if isinstance(row_list, list) and (headers is None or type(headers) is list):
            if (headers is None or len(headers) == 0) and len(row_list) > 0: # No headers specified, try to built an header list from the first row
               first_row = row_list[0][row_key] if row_key else row_list[0] # Get the first row
               headers = first_row.keys() # Use the first row to get the headers 

            if (headers is not None):
                # 'w' is for write/replace, existing file are opened for writing at the start of the file. 
#               with open(path, "w", newline=newline, encoding=encoding) as f: # Open for replace ("w")
                with raw_open_file_for_replace(path, folder=folder, newline=newline, encoding=encoding) as f: # Open for replace ("w")
                    writer = csv.DictWriter(f, fieldnames=headers, delimiter=column_delimiter, extrasaction=extrasaction) # Create the Dictionary Writer for the file with the field names
    
                    if (headers is not None) and (len(headers) > 0):
                        writer.writeheader() # Write the header based upon the fieldnames
                        row_count += 1
    
                    if len(row_list) > 0:
                        # Write a line for each row (=dictionary) in the table (=list of rows)
                    #   writer.writerows(row_list)
                        for row in row_list:
                            writer.writerow(row[row_key] if (row_key is not None) else row) # write the table row
                            row_count += 1
                    else:
                        f.write('No Data Available')
                        _LOGGER.warning(f"[{HELIOS_COMMON_NAME}-Raw-CSV-Writer]: No Data to write!") 

                #   f.close() # Close the file (not needed since the with statement closes the file automatically)

            else: # No headers specified: Headers are mandatory
                _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-CSV-Writer]: NO Headers specified!") 
        else:
             _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-CSV-Writer]: Invalid headers {headers} or data {row_list} received!") 
    except PermissionError as e:
        error_message = repr(e)
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-CSV-Writer] Permission Exception for '{path}': {error_message}!\n{PERMISSION_WARNING}")
    except Exception as e:
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-CSV-Writer] Exception for '{path}': {repr(e)}!") 

    return row_count

# Raw JSON file writer replaces the content of a file with the json data from the dictionary. 
def raw_json_writer(path: str, dict_data: dict, folder: str = None, indent: int = 4, default_type = str):
    char_count = 0, 
    try: # Try running the Raw File Writer:
        json_str = format_dict_as_json(dict_data, indent = indent, default_type = default_type)
        char_count = raw_file_writer(path, content=json_str, folder=folder) # Write the json using the Raw File Writer 
    except Exception as e: # Could not write the json string
        _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-JSON-Write] Exception for '{path}': {repr(e)}")
    return char_count

# Read a JSON Configuration into a dictionary
# Returns a dictionary with the configuration (contains price_config, providers and other configurations in the future), None (for Errors) or Empty {} when not found
# An exception will be raise by raw_json_reader for invalid json which will be passed on to the caller when raise error is true
def raw_load_config(path: str, folder: str = None, raise_error: bool = False) -> dict:
    """
    Read a JSON Configuration File into a Dictionary.
    Returns a dictionary, None (invalid JSON) or {} (Empty when file not found)
    An exception will be raised for invalid json or missing json (when raise error enabled and otherwise return None).
    Make sure to use an executor to handles this off-thread (so the file reading does not hold up the main loop of HA).
    """       
    config_from_json = None # No Configuration yet (is returned for errors)
    if exist_file(path, folder=folder):
        config_from_json = raw_json_reader(path, folder, raise_error) # Retrieve the json 
    else:
        _LOGGER.info(f"[{HELIOS_COMMON_NAME}-Raw-Load-Profile]: Profile not found {(folder if folder else '') + path}")
        config_from_json = {} # Empty Configuration
    return config_from_json

# Read a JSON file into a dictionary
def raw_json_reader(path: str, folder: str = None, raise_error: bool = False) -> dict:
    """
    Read a JSON File into a Dictionary.
    Returns a dictionary or None (file not found or contains invalid JSON)
    An exception will be raised for invalid json or missing json (when raise error enabled and otherwise return None).
    Make sure to use an executor to handles this off-thread (so the file reading does not hold up the main loop of HA).
    """       
    json_dict, error_msg = None, None
    try: # Try running the Raw File Readr and JSON to Dict Conversion
        json_str = raw_file_reader(path, folder=folder, raise_error=raise_error) # Read the json string using the Raw File Reader 
        json_dict = convert_json_to_dict(json_str, raise_error=raise_error) # Convert the JSON string to a dictionary and return it (returns None when JSON string is None)
        if json_dict is None: # Conversion from JSON to Dictionary failed?
            error_msg = f"Error: JSON is Missing" # Returning None
    
    except OSError as e: # Could not read the file (note: raw_file_reader raises an OSError for EACH io error)
        error_msg = str(e) # Read Failed
    except Exception as e: # Could not parse the json string (invalid format)
        error_msg = f"JSON Read Failed for {path}: {str(e)}" # Parsing Failed

    if (error_msg is not None):
        if raise_error: 
            raise ValueError(error_msg)
        else:
            _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-JSON-Reader] Error for '{path}': {error_msg}")

    return json_dict # Return the dictionary or None when file not found or invalid

# Raw file reader reads the content of a file and returns the content as a text. 
# @pyscript_compile # Not needed anymore (see above)
def raw_file_reader(path: str, folder: str = None, newline = "", encoding = "utf-8", raise_error: bool = False) -> str:
    text, error_msg = None, None
    try:
        # 'r' is for read, existing file are opened for reading at the start of the file. 
#       with open(path, "r", newline = "", encoding="utf-8") as f: # Open for read ("r")
        with raw_open_file_for_read(path, folder=folder, newline=newline, encoding=encoding) as f: # Open for read ("r")
            text = f.read()
        #   f.close() # Not needed since the with statement closes the file automatically
    except FileNotFoundError as e:
        error_msg = f"File Not Found: {str(e)}" # File not found
    except Exception as e:
        error_msg = f"File Read Failed: {str(e)}" # Read Failed

    if (error_msg is not None):
        if raise_error: 
            raise OSError(error_msg) # Raise an OSError for each IO exception!
        else:
            _LOGGER.error(f"[{HELIOS_COMMON_NAME}-Raw-File-Reader] Exception for '{path}': {error_msg}!") 

    return text # Return text or None if the file could not be read

# Open a file in Replace ("w") Mode at the start of the file with the specified newline and encoding 
# @pyscript_compile # Not needed anymore (see above)
def raw_open_file_for_replace(path: str, folder: str = None, newline: str = "", encoding = "utf-8", create_folder: bool = True) -> TextIOWrapper:
    if not os.path.isdir(folder) and create_folder: os.makedirs(folder, exist_ok=True)
    return open(raw_full_path(path, folder), "w", newline=newline, encoding=encoding) # "w"=Write/Replace (overwrite the file for each run)

# Open a file in Append ("a") Mode at the end of the file with the specified newline and encoding
# If the file does not exist, it will be created.
# @pyscript_compile # Not needed anymore (see above)
def raw_open_file_for_append(path: str, folder: str = None, newline: str  = "", encoding = "utf-8", create_folder: bool = True) -> TextIOWrapper:
    if not os.path.isdir(folder) and create_folder: os.makedirs(folder, exist_ok=True)
    return open(raw_full_path(path, folder), "a", newline=newline, encoding=encoding) # "a"=Append (multiple runs in the same file)

# Open a file in Read ("r") Mode at the start of the file with the specified new line and encoding 
# @pyscript_compile # Not needed anymore (see above)
def raw_open_file_for_read(path: str, folder: str = None, newline = "", encoding = "utf-8") -> TextIOWrapper:
    return open(raw_full_path(path, folder), "r", newline=newline, encoding=encoding) # "r"=Read Only

# Add the folder to the path when a folder is specified (is not None)
# The folder may included a path separator at the end and if not the separator will be added
# If the folder is None then the path itself will be returned
# Return the full path including the folder
def raw_full_path(path: str, folder: str = None):
    return path if folder is None else os.path.join(folder, path) # Add the folder to the path when specified 

# Determine the current file size of the specified file
def raw_file_size(path: str, folder: str | None = None) -> int:
    """Return file size in bytes, or 0 if the file does not exist yet."""
    try:
        return os.path.getsize(raw_full_path(path, folder))
    except OSError:
        return 0 # Return 0 for none existing file

