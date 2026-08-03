# -*- coding: utf-8 -*-
import os
import sys


def _get_eve_aura_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))


def get_cache_dir(app=None):
    cache_dir = os.path.join(_get_eve_aura_dir(), "cache")
    os.makedirs(cache_dir, exist_ok=True)
    return cache_dir


def find_resource(app, filename):
    candidates = []
    cache_dir = get_cache_dir(app)
    if cache_dir:
        candidates.append(cache_dir)
    current_dir = getattr(app, 'current_directory', None)
    if current_dir and current_dir not in candidates:
        candidates.append(current_dir)
    module_dir = os.path.dirname(os.path.abspath(__file__))
    if module_dir not in candidates:
        candidates.append(module_dir)

    for d in candidates:
        try:
            path = os.path.join(d, filename)
            if os.path.exists(path):
                return path
        except Exception:
            continue
    return os.path.join(module_dir, filename)
