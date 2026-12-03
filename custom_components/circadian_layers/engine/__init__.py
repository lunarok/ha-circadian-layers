"""Pure-Python lighting engine for Circadian Layers.

Nothing in this package imports Home Assistant. Every function takes plain
values (times, angles, lumens) and returns plain values, so the whole engine
can be unit tested without a running Home Assistant instance.

Modules:
    defaults      Provisional default values (all marked PROVISIONAL).
    melanopic     Melanopic daylight efficacy ratio (M-DER) and EDI estimates.
    photometry    Lux/lumen conversions and brightness curves.
    schedule      Circadian phase and position relative to bedtime.
    curves        Room target of the moment: lux, colour temperature, EDI cap.
    layers        Layer weights from sun elevation and phase.
    distribution  Splitting lumens between layers and lamps.
    decision      Whether a room needs light now, with a readable reason.
    scenes        Temporary per-room modes (cleaning, cinema, sleep, work).
    plan          One call from a room and a moment to lamp settings.
"""
