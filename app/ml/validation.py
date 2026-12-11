"""Input checks shared by the ML predictors."""

import math
from typing import Any, Dict, Iterable


class MissingModelInputError(ValueError):
    """Raised when a farm snapshot lacks values a model needs."""

    def __init__(self, model: str, missing: list[str]) -> None:
        self.model = model
        self.missing = missing
        super().__init__(f"{model} needs values for: {', '.join(missing)}")


def _is_missing(value: Any) -> bool:
    if value is None:
        return True
    if isinstance(value, str) and not value.strip():
        return True
    if isinstance(value, float) and math.isnan(value):
        return True
    return False


def require_fields(snapshot: Dict[str, Any], fields: Iterable[str], model: str) -> None:
    """Raise MissingModelInputError listing every required field that is absent or empty."""
    missing = [field for field in fields if _is_missing(snapshot.get(field))]
    if missing:
        raise MissingModelInputError(model, missing)


def require_numeric(snapshot: Dict[str, Any], fields: Iterable[str], model: str) -> None:
    """Like require_fields, and additionally require the values to be finite numbers."""
    require_fields(snapshot, fields, model)
    bad = []
    for field in fields:
        try:
            if not math.isfinite(float(snapshot[field])):
                bad.append(field)
        except (TypeError, ValueError):
            bad.append(field)
    if bad:
        raise MissingModelInputError(model, bad)
