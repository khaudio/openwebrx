"""
The gain of an SDR that has more than one amplifier, as the page can set it while listening.

Such a device takes its gain as a text like "LNA=40,AMP=0,VGA=8": one value per stage. What stages a
device has and what values they take comes from the description of the device. Nothing in here needs
the DSP library.
"""


class GainStage:
    def __init__(self, name: str, minimum: float, maximum: float, step: float):
        self.name = name
        self.minimum = minimum
        self.maximum = maximum
        self.step = step

    def fit(self, value) -> float:
        """The value this stage can take that is nearest to the one asked for."""
        value = float(value)
        if value != value:
            raise ValueError("not a number")
        value = min(self.maximum, max(self.minimum, value))
        steps = round((value - self.minimum) / self.step)
        value = min(self.maximum, self.minimum + steps * self.step)
        return int(value) if value == int(value) else value

    def __dict__(self):
        return {"name": self.name, "min": self.minimum, "max": self.maximum, "step": self.step}


def parse(text) -> dict:
    """
    {"LNA": 40.0, "AMP": 0.0, "VGA": 8.0} from "LNA=40,AMP=0,VGA=8". Empty for a gain that is not given
    by stage: a single number, "auto", or none at all.
    """
    result = {}
    if not isinstance(text, str):
        return result
    for part in text.split(","):
        name, sep, value = part.partition("=")
        if not sep:
            return {}
        try:
            result[name.strip()] = float(value)
        except ValueError:
            return {}
    return result


def fit(requested: dict, stages: list, current=None) -> str:
    """
    The text to give the device: what was asked for where it was asked for, what is set now for the
    rest, and every value one the stage can take. Raises ValueError for what is not a stage, or not
    a number.
    """
    if not stages:
        raise ValueError("this device has no gain stages that can be set")
    if not isinstance(requested, dict) or not requested:
        raise ValueError("no gain given")
    names = [stage.name for stage in stages]
    for name in requested:
        if name not in names:
            raise ValueError("\"{}\" is not a gain stage of this device".format(name))
    now = parse(current)
    values = []
    for stage in stages:
        if stage.name in requested:
            try:
                value = stage.fit(requested[stage.name])
            except (TypeError, ValueError):
                raise ValueError("the gain for {} is not a number".format(stage.name))
        elif stage.name in now:
            value = stage.fit(now[stage.name])
        else:
            value = stage.fit(stage.minimum)
        values.append("{}={}".format(stage.name, value))
    return ",".join(values)
