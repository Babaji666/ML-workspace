"""Trusted adapters for the local model playground."""

from collections.abc import Callable
from dataclasses import asdict, dataclass
from typing import Literal, Protocol, TypedDict

from ml_workspace.comparison import read_manifest, read_split
from ml_workspace.errors import InvalidInput
from ml_workspace.inference_model import (
    EVALUATOR_REVISION,
    EXPORT_NAME,
    FEATURES,
    UnqualifiedTreeProfile,
    evaluate,
    load_model,
)
from ml_workspace.prediction_explorer import MIB, _verified_bytes
from ml_workspace.predictions import PREDICTIONS_ARTIFACT
from ml_workspace.reproduce import (
    WINE_TRAINING_SOURCES,
    source_digest,
    verify_source,
)
from ml_workspace.service import WorkspaceService
from ml_workspace.studio_inference import StudioAdapter

ClassIdentity = int | str
Unavailable = Literal[
    "run_incomplete", "family_unqualified", "export_not_recorded", "recipe_unsupported"
]

# These reviewed sources require a numerical export for completed trees.
_REQUIRED_EXPORT_SOURCES = {
    "2f3c8465cfa11814119456865d952215b863cf013e3356927f89ef0971fb06d2",
    "646e93d0ceb40232e7f2e6bd6bc16cbbc5b3f61805b58b0a263f59639bd2081d",
}


@dataclass(frozen=True)
class Feature:
    name: str
    training_min: float
    training_max: float


ClassProbability = TypedDict("ClassProbability", {"class": ClassIdentity, "value": float})


class ClassificationOutput(TypedDict):
    output_kind: Literal["classification"]
    predicted_class: ClassIdentity
    probabilities: list[ClassProbability]


@dataclass(frozen=True)
class Capabilities:
    output_kind: Literal["classification", "regression", "clustering"]
    validation_samples: bool


@dataclass(frozen=True)
class PreparedModel:
    family: str
    reference: str
    digest: str
    revision: str
    features: tuple[Feature, ...]
    classes: tuple[ClassIdentity, ...]
    capabilities: Capabilities
    predict: Callable[[list[float]], ClassificationOutput | dict]
    fitted_artifact_name: str | None = None
    decision_path: Callable[[int], dict] | None = None

    studio: dict | None = None

    def metadata(self, run_id: str) -> dict:
        return {
            **({"studio": self.studio} if self.studio else {}),
            "state": "available",
            "run_id": run_id,
            "family": self.family,
            "model_reference": self.reference,
            "model_digest": self.digest,
            "evaluator_revision": self.revision,
            "features": [asdict(feature) for feature in self.features],
            "classes": self.classes,
            "capabilities": asdict(self.capabilities),
            "range_partition": "train",
        }


class ModelAdapter(Protocol):
    artifact_name: str
    evidence_names: tuple[str, ...]

    def load(self, service: WorkspaceService, run: dict) -> PreparedModel | Unavailable: ...

    def absence(self, service: WorkspaceService, run: dict) -> Unavailable | None: ...


class WineTreeAdapter:
    artifact_name = EXPORT_NAME
    evidence_names = (
        "manifest.json",
        "split.json",
        "model.pkl",
        PREDICTIONS_ARTIFACT,
        "train.py",
        "reproduce.py",
    )

    def load(self, service: WorkspaceService, run: dict) -> PreparedModel | Unavailable:
        try:
            model = load_model(service, run)
        except UnqualifiedTreeProfile:
            return "recipe_unsupported"
        if model is None:
            raise InvalidInput("Missing numerical export.")
        record = model.record

        def predict(values: list[float]) -> ClassificationOutput:
            prediction = evaluate(record, values)
            return {
                "output_kind": "classification",
                "predicted_class": prediction.predicted_class,
                "probabilities": [
                    {"class": label, "value": value}
                    for label, value in zip(record.labels, prediction.probabilities, strict=True)
                ],
            }

        return PreparedModel(
            family=record.family,
            reference=model.reference,
            digest=model.digest,
            revision=EVALUATOR_REVISION,
            features=tuple(
                Feature(name, bounds.min, bounds.max)
                for name, bounds in zip(record.features, record.training_ranges, strict=True)
            ),
            classes=tuple(record.labels),
            capabilities=Capabilities("classification", validation_samples=True),
            predict=predict,
            fitted_artifact_name="model.pkl",
            decision_path=model.decision_path,
        )

    def absence(self, service: WorkspaceService, run: dict) -> Unavailable | None:
        model = run["parameters"].get("model")
        if model not in ("tree", "logistic") or run["parameters"].get("seed") != 42:
            return None
        entries = {entry["name"]: entry for entry in run["artifacts"]}
        name = "reproduce.py" if run.get("parent_run_id") else "train.py"
        source = entries.get(name)
        if source is None:
            return None
        raw = _verified_bytes(service, source, MIB)
        digest = source_digest(raw)
        if name == "train.py" and digest not in WINE_TRAINING_SOURCES:
            return None
        try:
            verify_source(source, lambda _run, _name: raw, run["id"])
        except InvalidInput:
            return None
        if any(name not in entries for name in ("manifest.json", "split.json")):
            raise InvalidInput("A reviewed recipe is missing its evaluation evidence.")

        def read(_run_id: str, artifact: str) -> bytes:
            return _verified_bytes(service, entries[artifact], MIB)

        manifest = read_manifest(run, read)
        split = read_split(run, read)
        if (
            tuple(manifest.features) != FEATURES
            or manifest.seed != 42
            or manifest.target != "cultivar"
            or manifest.classifier
            != ("DecisionTreeClassifier" if model == "tree" else "LogisticRegression")
            or manifest.preprocessing != ("passthrough" if model == "tree" else "StandardScaler")
            or (len(split.train), len(split.validation), len(split.test)) != (106, 36, 36)
        ):
            return None
        if model == "logistic":
            return "family_unqualified"
        if digest in _REQUIRED_EXPORT_SOURCES:
            raise InvalidInput("A completed tree is missing its required numerical export.")
        return "export_not_recorded"


ADAPTERS: tuple[ModelAdapter, ...] = (WineTreeAdapter(), StudioAdapter())


def inference_artifact_names() -> tuple[str, ...]:
    return tuple(
        sorted(
            {
                name
                for adapter in ADAPTERS
                for name in (adapter.artifact_name, *adapter.evidence_names)
            }
        )
    )


def prepare_model(service: WorkspaceService, run: dict) -> PreparedModel | Unavailable:
    if run["status"] != "COMPLETED":
        return "run_incomplete"
    names = {entry["name"] for entry in run["artifacts"]}
    candidates = [adapter for adapter in ADAPTERS if adapter.artifact_name in names]
    if len(candidates) > 1:
        raise InvalidInput("Multiple registered numerical exports found.")
    if candidates:
        return candidates[0].load(service, run)
    for adapter in ADAPTERS:
        reason = adapter.absence(service, run)
        if reason is not None:
            return reason
    return "recipe_unsupported"
