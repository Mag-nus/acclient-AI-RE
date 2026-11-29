"""Where the inputs are. Override with the environment variables AC_DATS and AC_CAPTURES."""
import os
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DATS = os.environ.get('AC_DATS') or os.path.join(os.path.dirname(REPO), 'resources', 'Dats')
CAPTURES = os.environ.get('AC_CAPTURES') or os.path.join(os.path.dirname(REPO), 'resources', 'Logs Unpacked')
PORTAL = os.path.join(DATS, 'client_portal.dat')
CELL = os.path.join(DATS, 'client_cell_1.dat')
