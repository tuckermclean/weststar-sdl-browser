"""Keep the built-in stylesheet available for another navigation."""
from pathlib import Path
import sys


path = Path(sys.argv[1])
source = path.read_text()
before = """    ns_css_stylesheet_free(standard);standard=NULL;
    ns_css_stylesheet_free(quirks);quirks=NULL;
"""
after = """    /* Keep only the standard built-in rules across browser navigations. */
    if (!ns_getenv("M27_CACHE_UA")) {
        ns_css_stylesheet_free(standard);
        standard = NULL;
    }
    ns_css_stylesheet_free(quirks);
    quirks = NULL;
"""
if source.count(before) != 1:
    raise SystemExit(f"{path}: expected one built-in stylesheet cleanup")
path.write_text(source.replace(before, after))
