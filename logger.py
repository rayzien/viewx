import logging
import sys

# Wrap output streams to prevent crash on Windows cp1252 consoles
class SafeStreamWrapper:
    def __init__(self, stream):
        self.stream = stream

    def write(self, data):
        try:
            self.stream.write(data)
        except Exception:
            try:
                encoding = getattr(self.stream, 'encoding', None) or 'utf-8'
                safe_data = data.encode(encoding, errors='replace').decode(encoding)
                self.stream.write(safe_data)
            except Exception:
                try:
                    self.stream.write(data.encode('ascii', errors='replace').decode('ascii'))
                except Exception:
                    pass

    def flush(self):
        try:
            self.stream.flush()
        except Exception:
            pass

    def __getattr__(self, name):
        return getattr(self.stream, name)

# Apply global reconfigure and wrappers
try:
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

try:
    if not isinstance(sys.stdout, SafeStreamWrapper):
        sys.stdout = SafeStreamWrapper(sys.stdout)
    if not isinstance(sys.stderr, SafeStreamWrapper):
        sys.stderr = SafeStreamWrapper(sys.stderr)
except Exception:
    pass

def get_bot_logger(name="CloudBot"):
    _logger = logging.getLogger(name)
    if _logger.hasHandlers():
        return _logger
    _logger.setLevel(logging.INFO)
    
    # Custom Formatter Class to inject bold terminal ANSI color schemes dynamically
    class CustomColorFormatter(logging.Formatter):
        COLOR_MAP = {
            logging.INFO: "\033[95m",      # Violet for normal events
            logging.WARNING: "\033[93m",   # Vivid Yellow for timeouts or watchdog warnings
            logging.ERROR: "\033[91m",     # Bold Red for process level exceptions
            logging.CRITICAL: "\033[41m\033[97m",  # Solid Red Block with White text for freezes
            25: "\033[92m"                 # SUCCESS level, Green or we can use Violet. Let's use Violet \033[95m for SUCCESS too if user wants violet for success.
        }
        RESET = "\033[0m"
        TIME_COLOR = "\033[90m"            # Grayed out timestamp color

        def format(self, record):
            color = self.COLOR_MAP.get(record.levelno, self.RESET)
            
            # Formats time cleanly manually using original settings
            asctime = self.formatTime(record, self.datefmt or '%Y-%m-%d %H:%M:%S')
            
            # Construct colorized segments independently without overwriting shared record state properties
            time_part = f"{self.TIME_COLOR}{asctime}{self.RESET}"
            level_part = f"{color}{record.levelname:<8}{self.RESET}"
            msg_part = f"{color}{record.getMessage()}{self.RESET}"
            
            return f"{time_part} | {level_part} | {msg_part}"

    # Initialize custom color formatter context instance securely
    log_format = CustomColorFormatter(datefmt='%Y-%m-%d %H:%M:%S')
    
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(log_format)
    _logger.addHandler(handler)
    return _logger

log = get_bot_logger()