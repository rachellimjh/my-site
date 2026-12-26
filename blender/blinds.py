"""The venetian blind: its dimensions, how it moves, and how the daylight follows it.

pose(t) puts the blind anywhere from t = 0 (pulled up) to t = 1 (shut). Up to t = DOWN it is
lowered with its slats slightly open; from there to 1 the slats tilt shut. src/blinds.js moves
the exported slats with the same rules, so keep the two in sync.
"""
import math

import bpy

X = -3.012             # hangs inside the window recess, behind the things on the sill
TOP = 1.56             # underside of the head rail
BOTTOM = 0.868         # bottom rail when fully down
SLATS = 24
STACK = 0.003          # slat pitch once gathered on the bottom rail
RAIL_GAP = 0.008       # bottom rail centre to the first gathered slat
SPACING = (TOP - BOTTOM - RAIL_GAP) / SLATS
TILT_OPEN = math.radians(18)
TILT_SHUT = math.radians(65)
DOWN = 0.75

# fraction of each helper light (standing in for bounced daylight) lost when shut
DAYLIGHT_LOSS = {"Fill": 0.58, "WindowGlow": 0.96}


def hang_z(i):
    return TOP - (i + 0.5) * SPACING


def shade(t):
    """How much of the daylight the blind keeps out, 0..1."""
    return 0.55 * min(1, t / DOWN) + 0.45 * max(0, (t - DOWN) / (1 - DOWN))


def pose(t, daylight=None):
    """daylight overrides the position the helper lights are set for."""
    lowered = min(1, t / DOWN)
    shut = max(0, (t - DOWN) / (1 - DOWN))
    rail = (TOP - SLATS * STACK - RAIL_GAP) * (1 - lowered) + BOTTOM * lowered
    bpy.data.objects["BlindRail"].location.z = rail
    bpy.data.objects["BlindTapes"].scale.z = (TOP - rail) / (TOP - BOTTOM)
    tilt = TILT_OPEN + (TILT_SHUT - TILT_OPEN) * shut
    for i in range(SLATS):
        ob = bpy.data.objects[f"BlindSlat_{i}"]
        stacked = rail + RAIL_GAP + (SLATS - 1 - i) * STACK
        ob.location.z = max(hang_z(i), stacked)
        free = min(1, max(0, (hang_z(i) - stacked) / (0.3 * SPACING)))
        ob.rotation_euler.y = tilt * free
    for name, loss in DAYLIGHT_LOSS.items():
        lamp = bpy.data.objects[name].data
        full = lamp.get("full_energy") or lamp.energy
        lamp["full_energy"] = full
        lamp.energy = full * (1 - loss * shade(t if daylight is None else daylight))
    bpy.context.view_layer.update()
