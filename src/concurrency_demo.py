from contextlib import ExitStack
from threading import Lock

import streamlit as st

from live_trial import trial_schema


_lock = Lock()
_trials = {}


def release_trial(lease):
    token, schema = lease
    with _lock:
        stack, _, users = _trials[token]
        if users == 1:
            del _trials[token]
            stack.close()
        else:
            _trials[token] = stack, schema, users - 1


@st.cache_resource(scope="session", on_release=release_trial, show_spinner=False)
def join_trial(token):
    # Each tab owns one lease. Both use the same schema until the last tab closes.
    with _lock:
        if token in _trials:
            stack, schema, users = _trials[token]
        else:
            stack = ExitStack()
            schema = stack.enter_context(trial_schema())
            users = 0
        _trials[token] = stack, schema, users + 1
        return token, schema


def sequence_diagram(locked):
    # One possible ordering. Either client may win the real trial.
    steps = [
        (0, 1, "BEGIN"),
        (2, 1, "BEGIN"),
    ]
    if locked:
        steps.extend([
            (0, 1, "FOR UPDATE · room + screening"),
            (2, 1, "FOR UPDATE · waits for room"),
            (1, 0, "1 seat available"),
            (0, 1, "INSERT · 1 ticket"),
            (0, 1, "COMMIT · release locks"),
            (1, 2, "Locks granted · 0 seats left"),
            (2, 1, "ROLLBACK"),
        ])
    else:
        steps.extend([
            (0, 1, "Read capacity"),
            (2, 1, "Read capacity"),
            (1, 0, "1 seat available"),
            (1, 2, "1 seat available"),
            (0, 1, "INSERT · 1 ticket"),
            (2, 1, "INSERT · 1 ticket"),
            (0, 1, "COMMIT"),
            (2, 1, "COMMIT"),
        ])

    positions = [106, 520, 934]
    height = 100 + 46 * len(steps)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="1040" height="{height}" '
        f'viewBox="0 0 1040 {height}" font-family="Arial, sans-serif" text-anchor="middle">',
        f'<rect width="1040" height="{height}" rx="16" fill="#191c19"/>',
    ]
    for x, name in zip(positions, ("Carla", "MySQL", "Yara")):
        fill = "#dcf68a" if name == "MySQL" else "#f4f4eb"
        parts.append(f'<path d="M{x} 63 V{height-18}" stroke="#858d82" stroke-dasharray="6 6"/>')
        parts.append(f'<rect x="{x-78}" y="18" width="156" height="45" rx="8" fill="{fill}"/>')
        parts.append(f'<text x="{x}" y="48" font-size="21" font-weight="bold">{name}</text>')
    for index, (sender, receiver, message) in enumerate(steps):
        x1, x2 = positions[sender], positions[receiver]
        y = 104 + index * 46
        color = "#dcf68a" if sender == 1 else "#f4f4eb"
        if "waits" in message or message == "ROLLBACK":
            color = "#ffca86"
        dash = 'stroke-dasharray="7 5"' if sender == 1 else ""
        tip = x2 - 12 if x2 > x1 else x2 + 12
        parts.append(f'<path d="M{x1} {y} H{x2}" stroke="{color}" stroke-width="2" {dash}/>')
        parts.append(f'<path d="M{x2} {y} L{tip} {y-6} v12 Z" fill="{color}"/>')
        parts.append(f'<text x="{(x1+x2)//2}" y="{y-10}" fill="{color}" font-size="19">{message}</text>')
    return "".join(parts) + "</svg>"
