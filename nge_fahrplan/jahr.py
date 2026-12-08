"""Fahrplanjahr nach dem Fahrplanwechsel (nicht nach dem Kalendermonat).

Der Fahrplan JJJJ gilt ab dem Sonntag nach dem zweiten Samstag im Dezember JJJJ-1
(z. B. Fahrplan 2027 ab 13.12.2026) bis zum Samstag vor dem nächsten Wechsel.
"""
import datetime as dt


def fahrplanwechsel(jahr: int) -> dt.date:
    """Erster Tag des Fahrplans jahr+1, also der Wechsel im Dezember von `jahr`."""
    d = dt.date(jahr, 12, 1)
    erster_sa = d + dt.timedelta(days=(5 - d.weekday()) % 7)
    return erster_sa + dt.timedelta(days=8)          # zweiter Samstag + 1 Tag


def fahrplanjahr(heute: dt.date | None = None) -> int:
    """Fahrplanjahr, das am Tag `heute` gilt."""
    heute = heute or dt.date.today()
    return heute.year + 1 if heute >= fahrplanwechsel(heute.year) else heute.year


if __name__ == "__main__":
    print(fahrplanjahr())
