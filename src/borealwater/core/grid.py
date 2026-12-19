def _snap(v: float, res: float, rounding) -> float:
    return rounding(v / res) * res
