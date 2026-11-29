"""Contrato de fecha de estudio PSG compartido por auditoría y transformación."""
from datetime import date, datetime

DATE_ABSENT = {"", "N/A", "NA", "NONE", "NULL", "NAN"}
_DATE_FORMATS = ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d", "%d/%m/%y", "%d-%m-%y")
# Fechas a medianoche representables en el timestamp[ns] del Parquet PSG.
_MIN_DATE = date(1677, 9, 22)
_MAX_DATE = date(2262, 4, 11)


def study_date(value: str | None) -> date | None:
    """Devuelve None para ausencias y rechaza fechas que no cumplan el contrato."""
    if value is None or value.strip().upper() in DATE_ABSENT:
        return None
    for fmt in _DATE_FORMATS:
        try:
            parsed = datetime.strptime(value.strip(), fmt).date()
        except ValueError:
            continue
        if _MIN_DATE <= parsed <= _MAX_DATE:
            return parsed
        break
    raise ValueError("Fecha PSG inválida")
