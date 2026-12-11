"""
Registry of tools Gemini may call.

Every tool reads the farmer's data from the farm snapshot built by the decision
engine (``context["snapshot"]``) rather than from arguments the model invents.
Gemini only chooses *which* tool to run. The weather advisory additionally
accepts an optional crop/activity, and image diagnosis uses the uploaded image.

Previously three tools were declared with (district, latitude, longitude, ...)
parameters but called with ``snapshot=...``, so every call raised TypeError.
"""

import logging
from typing import Any, Callable, Dict, List

from google.genai import types

from app.core.exceptions import ToolExecutionException
from app.ml.model_manager import model_manager
from app.ml.validation import MissingModelInputError
from app.tools.get_fertilizer_advice import get_fertilizer_advice
from app.tools.get_irrigation_advice import get_irrigation_advice
from app.tools.get_pest_risk import get_pest_risk
from app.tools.mock_tools import get_crop_recommendation, get_pest_diagnosis, get_weather_advisory

logger = logging.getLogger(__name__)

ToolFunction = Callable[[Dict[str, Any], Dict[str, Any]], Dict[str, Any]]


def _weather_advisory(arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    snapshot = context.get("snapshot") or {}
    district = arguments.get("district") or snapshot.get("district")
    result = get_weather_advisory(
        district=district,
        crop=arguments.get("crop") or snapshot.get("crop") or "",
        activity=arguments.get("activity") or "",
        latitude=snapshot.get("latitude"),
        longitude=snapshot.get("longitude"),
    )
    return result


def _pest_diagnosis(arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    image_path = context.get("image_path")
    if not image_path:
        return {
            "status": "no_image",
            "message": "No crop photo was provided. Ask the farmer to send a clear photo of the affected leaf.",
        }
    return get_pest_diagnosis(image_path=image_path)


def _snapshot_tool(fn: Callable[[Dict[str, Any]], Dict[str, Any]]) -> ToolFunction:
    def run(arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        return fn(context.get("snapshot") or {})

    return run


_NO_PARAMS = {"type": "OBJECT", "properties": {}}

# name -> (description, parameters schema, implementation)
TOOLS: Dict[str, tuple] = {
    "get_crop_recommendation": (
        "Predict the most suitable crop with the trained ML model, using the farm's soil (N, P, K, pH) "
        "and weather data.",
        _NO_PARAMS,
        _snapshot_tool(get_crop_recommendation),
    ),
    "get_fertilizer_recommendation": (
        "Predict the most suitable fertilizer with the trained ML model, using the farm's soil, weather, "
        "crop, season and district.",
        _NO_PARAMS,
        _snapshot_tool(lambda s: model_manager.fertilizer.predict(s)),
    ),
    "get_irrigation_recommendation": (
        "Predict irrigation need (none / moderate / heavy) with the trained ML model, using the farm's "
        "profile and weather.",
        _NO_PARAMS,
        _snapshot_tool(lambda s: model_manager.irrigation.predict(s)),
    ),
    "get_weather_advisory": (
        "Weather-aware advice for irrigation, spraying, sowing, fertilizer and general farm planning.",
        {
            "type": "OBJECT",
            "properties": {
                "district": {"type": "STRING", "description": "District, if different from the farm's."},
                "crop": {"type": "STRING", "description": "Crop name, if the farmer mentioned one."},
                "activity": {
                    "type": "STRING",
                    "description": "Farm activity such as irrigation, spraying, sowing, or fertilizer.",
                },
            },
        },
        _weather_advisory,
    ),
    "get_irrigation_advice": (
        "Rule-based check whether to irrigate today, from current weather and satellite crop health.",
        _NO_PARAMS,
        _snapshot_tool(get_irrigation_advice),
    ),
    "get_pest_risk": (
        "Rule-based pest and disease risk from current weather and satellite crop health.",
        _NO_PARAMS,
        _snapshot_tool(get_pest_risk),
    ),
    "get_fertilizer_advice": (
        "Rule-based fertilizer advice from crop, soil type, weather and satellite crop health.",
        _NO_PARAMS,
        _snapshot_tool(get_fertilizer_advice),
    ),
    "get_pest_diagnosis": (
        "Identify the plant and disease in the crop photo the farmer uploaded.",
        _NO_PARAMS,
        _pest_diagnosis,
    ),
}


class ToolRegistry:
    def __init__(self, tools: Dict[str, tuple] = TOOLS) -> None:
        self._tools = tools

    @property
    def names(self) -> List[str]:
        return list(self._tools)

    @property
    def gemini_tool(self) -> types.Tool:
        return types.Tool(function_declarations=self.function_declarations)

    @property
    def function_declarations(self) -> List[types.FunctionDeclaration]:
        return [
            types.FunctionDeclaration(name=name, description=description, parameters=parameters)
            for name, (description, parameters, _) in self._tools.items()
        ]

    def execute(self, name: str, arguments: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        if name not in self._tools:
            raise ToolExecutionException(
                message=f"Unknown tool selected by Gemini: {name}",
                details={"tool_name": name},
            )

        logger.info("Executing tool name=%s arguments=%s", name, arguments)
        _, _, implementation = self._tools[name]

        try:
            result = implementation(dict(arguments or {}), context)
        except MissingModelInputError as exc:
            # Not a crash: tell the model which farm details are missing so it can ask the farmer.
            logger.info("Tool %s skipped, missing inputs: %s", name, exc.missing)
            return {"status": "missing_inputs", "missing": exc.missing, "message": str(exc)}
        except Exception as exc:
            logger.exception("Tool execution failed tool=%s", name)
            raise ToolExecutionException(
                message=f"Tool execution failed: {name}",
                details={"tool_name": name, "type": exc.__class__.__name__},
            ) from exc

        logger.info("Tool executed successfully name=%s", name)
        return result


tool_registry = ToolRegistry()
tool = tool_registry.gemini_tool
