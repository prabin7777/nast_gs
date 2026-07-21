from PyQt6 import QtWidgets, QtCore
from datetime import datetime

from nast_gs.prop.propagator import compute_passes


def _fmt_time(value):
    if value is None:
        return "--"

    if isinstance(value, datetime):
        return value.strftime("%m-%d %H:%M:%S")

    try:
        return value.strftime("%m-%d %H:%M:%S")
    except Exception:
        return str(value)


def _get_value(data, *keys, default=None):
    for key in keys:
        if key in data:
            return data[key]

    return default


class PassPanel(QtWidgets.QWidget):
    """Compact upcoming pass preview for selected TLE and ground station."""

    def __init__(self, parent=None):
        super().__init__(parent)

        self._last_args = None
        self._build_ui()

    def _build_ui(self):
        layout = QtWidgets.QVBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(3)

        top_row = QtWidgets.QHBoxLayout()
        top_row.setContentsMargins(0, 0, 0, 0)
        top_row.setSpacing(4)

        self.lookahead_label = QtWidgets.QLabel("Pass:")
        self.lookahead_label.setFixedWidth(34)

        self.hours_spin = QtWidgets.QSpinBox()
        self.hours_spin.setRange(1, 168)
        self.hours_spin.setValue(40)
        self.hours_spin.setSuffix(" h")
        self.hours_spin.setFixedHeight(20)
        self.hours_spin.valueChanged.connect(self._auto_recompute)

        self.compute_btn = QtWidgets.QPushButton("Compute")
        self.compute_btn.setFixedHeight(20)
        self.compute_btn.setFixedWidth(70)
        self.compute_btn.clicked.connect(self._on_compute)

        top_row.addWidget(self.lookahead_label)
        top_row.addWidget(self.hours_spin, 1)
        top_row.addWidget(self.compute_btn)

        layout.addLayout(top_row)

        self.table = QtWidgets.QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(
            ["AOS", "LOS", "TCA", "EL", "Dur"]
        )
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QtWidgets.QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setSelectionBehavior(QtWidgets.QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setAlternatingRowColors(False)
        self.table.setMinimumHeight(72)
        self.table.setMaximumHeight(88)

        self.table.verticalHeader().setDefaultSectionSize(18)

        header = self.table.horizontalHeader()
        header.setMinimumHeight(18)
        header.setDefaultAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
        header.setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)

        self.table.setHorizontalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.table.setVerticalScrollBarPolicy(QtCore.Qt.ScrollBarPolicy.ScrollBarAsNeeded)

        layout.addWidget(self.table)

        self.status_label = QtWidgets.QLabel("No pass preview")
        self.status_label.setMaximumHeight(16)
        self.status_label.setWordWrap(False)
        layout.addWidget(self.status_label)

    def _on_compute(self):
        if self._last_args is None:
            self.status_label.setText("Propagate TLE first")
            self.table.setRowCount(0)
            return

        tle, start, gs_lat, gs_lon, gs_alt_m = self._last_args

        self.compute_and_update(
            tle=tle,
            start=start,
            hours=int(self.hours_spin.value()),
            gs_lat=gs_lat,
            gs_lon=gs_lon,
            gs_alt_m=gs_alt_m,
        )

    def _auto_recompute(self):
        if self._last_args is not None:
            self._on_compute()

    def set_context(self, tle, start, gs_lat, gs_lon, gs_alt_m=0.0):
        self._last_args = (tle, start, gs_lat, gs_lon, gs_alt_m)

        self.compute_and_update(
            tle=tle,
            start=start,
            hours=int(self.hours_spin.value()),
            gs_lat=gs_lat,
            gs_lon=gs_lon,
            gs_alt_m=gs_alt_m,
        )

    def compute_and_update(
        self,
        tle,
        start,
        hours: int,
        gs_lat: float,
        gs_lon: float,
        gs_alt_m: float = 0.0,
    ):
        try:
            passes = compute_passes(
                tle,
                start,
                hours=int(hours),
                gs_lat=float(gs_lat),
                gs_lon=float(gs_lon),
                gs_alt_m=float(gs_alt_m),
            )

            self.update_passes(passes)

        except Exception as e:
            self.table.setRowCount(0)
            self.status_label.setText(f"Pass error: {e}")

    def update_passes(self, passes):
        self.table.setRowCount(0)

        if not passes:
            self.status_label.setText("No visible pass")
            return

        max_rows = min(len(passes), 4)
        self.table.setRowCount(max_rows)

        for row, p in enumerate(passes[:max_rows]):
            aos = _get_value(p, "aos", "AOS")
            los = _get_value(p, "los", "LOS")
            tca = _get_value(p, "tca", "TCA")
            max_el = _get_value(p, "max_el_deg", "max_el", "max_el_degrees", default=0.0)
            duration_s = _get_value(p, "duration_s", "duration", default=0)

            try:
                max_el_text = f"{float(max_el):.1f}°"
            except Exception:
                max_el_text = str(max_el)

            try:
                duration_text = f"{float(duration_s) / 60.0:.1f}m"
            except Exception:
                duration_text = str(duration_s)

            values = [
                _fmt_time(aos),
                _fmt_time(los),
                _fmt_time(tca),
                max_el_text,
                duration_text,
            ]

            for col, value in enumerate(values):
                item = QtWidgets.QTableWidgetItem(str(value))
                item.setTextAlignment(QtCore.Qt.AlignmentFlag.AlignCenter)
                self.table.setItem(row, col, item)

        self.status_label.setText(f"Visible passes: {len(passes)}")