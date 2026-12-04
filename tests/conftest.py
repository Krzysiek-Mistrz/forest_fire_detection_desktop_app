"""Wspólne dla testów: settings.yaml, ale z mapą i progami, na których opierają się testy.

Dzięki temu zmiana miejsca lasu albo progów w settings.yaml nie psuje testów.
"""

from dataclasses import replace

import pytest

from backend.config import load_settings
from backend.rules import Thresholds


@pytest.fixture
def settings():
    return replace(
        load_settings("settings.yaml"),
        home_lat=50.0645, home_lon=19.9074, cell_area_m2=1_000_000, grid_radius=6,
        rules=Thresholds(elevated_temp_c=45, fire_temp_c=55, flame_confirm_s=150, fire_hold_s=600, offline_after_s=180),
        server_port=0,                  # 0: system sam wybierze wolny port
    )
