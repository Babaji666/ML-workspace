"""Public response descriptions. Route handlers keep their existing serialization."""

from typing import Literal, Union

from typing_extensions import NotRequired, TypedDict

from ml_workspace.comparison import Manifest
from ml_workspace.discovery import ReproductionReport


class EvidenceRef(TypedDict):
    id: str
    kind: str
    title: str
    detail: str
    field: str
    href: str
    revision: str
    workspace: str
    citation: str
    digest: str | None


class IntelligenceReply(TypedDict):
    state: str
    message: str
    items: list[EvidenceRef]
    more: bool


class HealthResponse(TypedDict):
    status: Literal["ok"]
    api_version: Literal["1"]


class BuildResponse(TypedDict):
    revision: int
    installed_version: str
    expected_version: str | None
    designation: Literal["development", "release"] | None
    commit: str | None
    source_capture: Literal["clean", "dirty"] | None
    backend_id: str | None
    frontend_input_id: str | None
    shipped_asset_id: str | None
    verification: Literal["matched", "mismatch", "unavailable"]
    reasons: list[str]
    workspace_schema: int


class OverviewResponse(TypedDict):
    runs: int
    completed: int
    running: int
    failed: int
    experiments: int
    datasets: int
    dataset_versions: int
    artifacts: int


class WorkspaceResponse(TypedDict):
    preference_scope: str
    default_metric: str | None


class DetailError(TypedDict):
    detail: str


class WrongHost(TypedDict):
    detail: Literal["Use the local workspace URL."]
    code: Literal["wrong_host"]


class CrossOriginWrite(TypedDict):
    detail: Literal["Cross-origin write refused."]
    code: Literal["cross_origin_write"]


class PlaygroundLocalRequest(TypedDict):
    detail: Literal["Use the same local workspace origin."]
    code: Literal["local_request_required"]


class ValidationFinding(TypedDict):
    loc: list[str | int]
    msg: str
    type: str


class ValidationResponse(TypedDict):
    detail: list[ValidationFinding]


class PlaygroundError(DetailError):
    code: str
    field: NotRequired[str]
    reason: NotRequired[str]


def json_responses(
    model, *, status=200, errors=(), write=False, additional_forbidden=None, no_store=False
):
    forbidden = Union[WrongHost, CrossOriginWrite] if write else WrongHost
    if additional_forbidden is not None:
        forbidden = Union[forbidden, additional_forbidden]
    responses = {status: {"model": model}, 403: {"model": forbidden}}
    if no_store:
        responses[status]["headers"] = {
            "Cache-Control": {"schema": {"type": "string", "const": "no-store"}}
        }
    for code in errors:
        responses[code] = {
            "model": Union[DetailError, ValidationResponse] if code == 422 else DetailError
        }
    return responses


def binary_responses():
    binary = {"schema": {"type": "string", "format": "binary"}}
    header = {"schema": {"type": "string"}}
    return {
        200: {"content": {"application/octet-stream": binary}},
        206: {
            "content": {"application/octet-stream": binary, "multipart/byteranges": binary},
            "headers": {"Content-Range": header},
        },
        400: {"content": {"text/plain": {"schema": {"type": "string"}}}},
        403: {"model": WrongHost},
        404: {"model": DetailError},
        416: {
            "content": {"text/plain": {"schema": {"type": "string"}}},
            "headers": {"Content-Range": header},
        },
        500: {"model": DetailError},
    }


def playground_responses(*, prediction=False):
    statuses = (400, 404, 408, 409, 413, 415, 422, 429, 500) if prediction else (404, 422, 429, 500)
    responses = {status: {"model": PlaygroundError} for status in statuses}
    responses[200] = {
        "model": PlaygroundPrediction if prediction else Union[ModelAvailable, ModelUnavailable],
        "headers": {"Cache-Control": {"schema": {"type": "string", "const": "no-store"}}},
    }
    responses[403] = {"model": PlaygroundLocalRequest}
    responses[429]["headers"] = {"Retry-After": {"schema": {"type": "string", "const": "1"}}}
    return responses


PLAYGROUND_REQUEST = {
    "requestBody": {
        "required": True,
        "description": "UTF-8 JSON, at most 8192 bytes within five seconds.",
        "content": {
            "application/json": {
                "schema": {
                    "type": "object",
                    "required": [
                        "expected_model_digest",
                        "expected_evaluator_revision",
                        "features",
                    ],
                    "additionalProperties": False,
                    "properties": {
                        "expected_model_digest": {"type": "string", "pattern": "^[0-9a-f]{64}$"},
                        "expected_evaluator_revision": {
                            "type": "string",
                            "minLength": 1,
                            "maxLength": 128,
                        },
                        "features": {"type": "object", "additionalProperties": {"type": "number"}},
                    },
                },
            },
        },
    },
}


class Page[T](TypedDict):
    items: list[T]
    total: int
    limit: int
    offset: int


class MetricKey(TypedDict):
    name: str


class Experiment(TypedDict):
    id: str
    name: str
    run_count: int


class DatasetIdentity(TypedDict):
    id: str
    dataset_id: str
    digest: str
    source_name: str
    created_at: str
    operation_id: str | None
    dataset_name: str
    size_bytes: int


class DatasetSummary(DatasetIdentity):
    run_count: int


class DatasetVersion(DatasetIdentity):
    format: Literal["csv"]
    encoding: Literal["utf-8-sig"]
    delimiter: Literal[","]


class Artifact(TypedDict):
    name: str
    digest: str
    size_bytes: int


class LogEvent(TypedDict):
    sequence: int
    run_id: str
    event_id: str
    recorded_at: str
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"]
    message: str


class LogPage(TypedDict):
    items: list[LogEvent]
    next_after: int
    has_more: bool


class Histogram(TypedDict):
    column: str
    edges: list[float]
    counts: list[int]
    finite: int
    missing: int
    non_finite: int


class ProfileColumn(TypedDict):
    missing: int
    type: Literal["empty", "numeric", "text"]
    constant_nonblank: bool
    non_finite_count: int
    finite_min: float | None
    finite_max: float | None


class ProfileSummary(TypedDict):
    missing_cells: int
    total_cells: int
    columns_with_missing: int
    constant_columns: int
    all_blank_columns: int
    non_finite_cells: int


class DatasetProfile(TypedDict):
    rows: int
    column_count: int
    columns: dict[str, ProfileColumn]
    summary: ProfileSummary


class RunIdentity(TypedDict):
    id: str
    experiment_id: str
    dataset_version_id: str
    status: Literal["RUNNING", "COMPLETED", "FAILED"]
    started_at: str
    ended_at: str | None
    parent_run_id: str | None
    experiment_name: str
    parameters: dict[str, str | bool | int | float | None]
    metrics: dict[str, float]


class RunResponse(RunIdentity):
    artifacts: list[Artifact]
    dataset_version: DatasetVersion


class ReproductionSummary(TypedDict):
    outcome: Literal["reproduced", "differs", "not_checked"]
    verified_at: str | None
    reason: str | None
    absolute_tolerance: NotRequired[float]


class RunSummary(RunIdentity):
    display_label: str
    parent_label: str | None
    dataset_name: str
    artifact_count: int
    metric_units: dict[str, str]
    reproduction_summary: ReproductionSummary | None


class PredictionItem(TypedDict):
    row_index: int
    observed: int
    predicted: int
    reference: str


class PredictionDetail(PredictionItem):
    labels: list[int]
    probabilities: list[float] | None
    features: dict[str, str]


class ClassMetrics(TypedDict):
    label: int
    precision: float | None
    recall: float | None
    f1: float | None
    support: int


class PredictionSummary(TypedDict):
    labels: list[int]
    row_count: int
    matrix: list[list[int]]
    classes: list[ClassMetrics]
    accuracy: float
    macro_f1: float


class PredictionPage(Page[PredictionItem]):
    available: Literal[True]
    summary: PredictionSummary


class PredictionUnavailable(TypedDict):
    available: Literal[False]
    reason: str


class ModelFeature(TypedDict):
    name: str
    training_min: float
    training_max: float


class StudioBinding(TypedDict):
    target: str | None
    validation: list[int]
    model_digest: str
    evaluation_digest: str
    dataset_digest: str


class ModelCapabilities(TypedDict):
    output_kind: Literal["classification", "regression", "clustering"]
    validation_samples: bool


class ModelAvailable(TypedDict):
    studio: NotRequired[StudioBinding]
    state: Literal["available"]
    run_id: str
    family: str
    model_reference: str
    model_digest: str
    evaluator_revision: str
    features: list[ModelFeature]
    classes: list[int | str]
    capabilities: ModelCapabilities
    range_partition: Literal["train"]


class ModelUnavailable(TypedDict):
    state: Literal["unavailable"]
    run_id: str
    reason: Literal[
        "run_incomplete", "family_unqualified", "export_not_recorded", "recipe_unsupported"
    ]


class ModelInputIdentity(TypedDict):
    name: str
    binary64_hex: str


ClassProbability = TypedDict("ClassProbability", {"class": int | str, "value": float})


class ReceiptIdentity(TypedDict):
    version: Literal[1]
    run_id: str
    model_reference: str
    model_digest: str
    evaluator_revision: str
    inputs: list[ModelInputIdentity]
    input_sha256: str


class ClusterReceipt(ReceiptIdentity):
    output_kind: Literal["clustering"]
    cluster: int
    distance: float


class RegressionReceipt(ReceiptIdentity):
    output_kind: Literal["regression"]
    predicted_value: float


class ClassificationReceipt(ReceiptIdentity):
    output_kind: Literal["classification"]
    predicted_class: int | str
    probabilities: list[ClassProbability]


class RangeWarning(TypedDict):
    feature: str
    direction: Literal["below", "above"]


class PlaygroundPrediction(TypedDict):
    kind: Literal["computed_playground_prediction"]
    receipt: ClassificationReceipt | RegressionReceipt | ClusterReceipt
    range_warnings: list[RangeWarning]
    persisted: Literal[False]


class ComparedRun(TypedDict):
    id: str
    metrics: dict[str, float]


class ComparisonDifference(TypedDict):
    left: object
    right: object


class ComparisonResponse(TypedDict):
    adjusted_rand_index: NotRequired[float]
    left: ComparedRun
    right: ComparedRun
    comparable: bool
    reasons: list[str]
    differences: dict[str, str | ComparisonDifference]
    delta_right_minus_left: dict[str, float]


class SplitCounts(TypedDict):
    train: int
    validation: int
    test: int


class ChildRun(TypedDict):
    id: str
    status: Literal["RUNNING", "COMPLETED", "FAILED"]
    started_at: str
    display_label: str


class RecordedRunFailure(TypedDict):
    message: str
    recorded_at: str


class RunDetailFields(RunIdentity):
    failure_log: NotRequired[RecordedRunFailure]
    dataset_version: DatasetVersion
    display_label: str
    parent_label: str | None
    metric_units: dict[str, str]
    manifest: Manifest | None
    split_counts: SplitCounts | None
    evidence_issue: str | None
    reproduction: ReproductionReport | None
    reproduction_summary: ReproductionSummary | None
    reproduction_issue: str | None
    child_runs: list[ChildRun]
    child_count: int
    local_runner_available: bool


class FullRunDetail(RunDetailFields):
    artifacts: list[Artifact]


class CompactRunDetail(RunDetailFields):
    artifact_count: int
    artifact_references: dict[str, Artifact]


class PairIdentity(TypedDict):
    left_id: str
    right_id: str


class IncompatiblePair(PairIdentity):
    state: Literal["incompatible"]
    reasons: list[str]


class UnavailablePair(PairIdentity):
    state: Literal["unavailable"]
    missing: list[Literal["left", "right"]]


class PairedObservation(TypedDict):
    row_index: int
    observed: int
    outcome: Literal["both_correct", "left_only_correct", "right_only_correct", "both_incorrect"]
    labels_differ: bool
    left: PredictionItem
    right: PredictionItem


class PairedCounts(TypedDict):
    validation_rows: int
    different_predicted_labels: int
    different_correctness: int
    both_correct: int
    left_only_correct: int
    right_only_correct: int
    both_incorrect: int


class PairedPage(PairIdentity, Page[PairedObservation]):
    class_labels: NotRequired[dict[str, str]]
    state: Literal["available"]
    summary: PairedCounts


class PairedProbability(TypedDict):
    label: int
    left: float | None
    right: float | None


class PairedRow(PairIdentity, PairedObservation):
    class_labels: NotRequired[dict[str, str]]
    state: Literal["available"]
    features: dict[str, str]
    probabilities: list[PairedProbability]


class ModelRegistration(TypedDict):
    run_id: str
    experiment_id: str
    experiment: str
    dataset_version_id: str
    dataset: str
    parent_run_id: str | None
    started_at: str
    reference: str
    label: str
    format: str
    artifact: Artifact


class RegistryCapability(TypedDict):
    state: Literal["available", "verified", "unavailable", "invalid"]
    reason: str | None


class RegistryInference(ModelAvailable):
    adapter: str


class ModelDetail(ModelRegistration):
    studio_evaluation: bool
    metrics: dict[str, float]
    capabilities: dict[str, RegistryCapability]
    prediction_artifact: Artifact | None
    inference: RegistryInference | None


class DecisionStep(TypedDict):
    node: int
    feature: str
    effective_input: float
    threshold: float
    branch: Literal["left", "right"]
    child: int


class TreeOutput(TypedDict):
    output_kind: Literal["classification"]
    predicted_class: int | str
    probabilities: list[ClassProbability]


class DecisionPath(TypedDict):
    recorded: PredictionItem
    features: dict[str, str]
    steps: list[DecisionStep]
    leaf: int
    computed: TreeOutput
    model_reference: str
    export_reference: str
    export_digest: str
    evaluator_revision: str


def registry_responses(model):
    responses = json_responses(
        model, errors=(422,), additional_forbidden=PlaygroundLocalRequest, no_store=True
    )
    for code in (404, 409, 429, 500):
        responses[code] = {"model": PlaygroundError}
    responses[429]["headers"] = {"Retry-After": {"schema": {"type": "string"}}}
    return responses


class StudioRule(TypedDict):
    label: str
    default: int | float
    min: int | float
    max: int | float


class StudioRecipe(TypedDict):
    label: str
    preprocessing: str
    history: bool
    parameters: dict[str, StudioRule]


class StudioRecipes(TypedDict):
    enabled: bool
    task: Literal["classification", "regression", "clustering"]
    recipes: dict[str, StudioRecipe]


class StudioColumns(TypedDict):
    columns: list[str]


class StudioJob(TypedDict):
    run_id: str
    phase: Literal[
        "running",
        "validating",
        "fitting",
        "evaluating",
        "epoch",
        "cancelling",
        "failed",
        "cancelled",
        "completed",
    ]
    detail: NotRequired[str]
    elapsed_seconds: NotRequired[float]
    counts: NotRequired[dict[str, int]]
    epochs: NotRequired[list[dict[str, int | float]]]
    epoch: NotRequired[int]
    training_accuracy: NotRequired[float]
    validation_accuracy: NotRequired[float]
    training_loss: NotRequired[float]
    validation_loss: NotRequired[float]


class StudioPrediction(TypedDict):
    index: int
    observed: str
    predicted: str
    probabilities: list[float]


class StudioEvaluation(TypedDict):
    numerical_export_digest: NotRequired[str]
    inspection: NotRequired["RegressionInspection"]
    schema_version: Literal[1]
    task: Literal["classification"]
    recipe: str
    recipe_revision: int
    preprocessing: str
    features: list[str]
    target: str
    seed: int
    parameters: dict[str, int]
    classes: list[str]
    split: dict[str, list[int]]
    metrics: dict[str, float]
    predictions: list[StudioPrediction]
    environment: dict[str, str]
    run_id: str
    dataset_digest: str
    model_digest: str
    history: NotRequired[dict[str, object]]


class RegressionPrediction(TypedDict):
    index: int
    observed: float
    predicted: float
    residual: float


class RegressionBaseline(TypedDict):
    mean: float
    metrics: dict[str, float | None]


class RegressionInspection(TypedDict):
    index: int
    values: list[float]


class ClusterEvaluation(TypedDict):
    task: Literal["clustering"]
    recipe: str
    run_id: str
    dataset_digest: str
    model_digest: str
    features: list[str]
    axes: list[list[float]]
    assignments: list[int]
    sizes: list[int]
    centroids: list[list[float]]
    state: dict[str, object]
    iterations: int
    requested: int
    realized: int
    metrics: dict[str, float | None]
    numerical_export_digest: NotRequired[str]


class RegressionEvaluation(TypedDict):
    numerical_export_digest: NotRequired[str]
    inspection: NotRequired[RegressionInspection]
    schema_version: Literal[1]
    task: Literal["regression"]
    recipe: str
    recipe_revision: int
    preprocessing: str
    features: list[str]
    target: str
    seed: int
    parameters: dict[str, float]
    split: dict[str, list[int]]
    metrics: dict[str, float | None]
    predictions: list[RegressionPrediction]
    environment: dict[str, str]
    run_id: str
    dataset_digest: str
    model_digest: str
    baseline: RegressionBaseline
