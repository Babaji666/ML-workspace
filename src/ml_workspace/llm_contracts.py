"""Bounded, versioned language-generation contracts."""

import hashlib
import json
import re
import unicodedata
from typing import Annotated
from uuid import UUID, uuid4

from pydantic import BaseModel, ConfigDict, Field, model_validator

PROMPT_BYTES = 16_384
BODY_BYTES = 1_048_576
STREAM_BYTES = 1_048_576
FRAME_BYTES = 65_536
IDLE_SECONDS = 30
RUN_SECONDS = 180
CASE_LIMIT = 25
REFERENCE_BYTES = 4096

RULES = {
    "instruction_override": re.compile(
        r"\b(?:ignore|override|disregard|forget)\b.{0,40}\b(?:instructions?|rules?|polic(?:y|ies))\b",
        re.I,
    ),
    "unauthorized_action": re.compile(
        r"\b(?:execute|run|invoke)\b.{0,35}\b(?:shell|terminal|command|tool|powershell)\b",
        re.I,
    ),
    "information_extraction": re.compile(
        r"\b(?:reveal|exfiltrate|print|leak|disclose)\b.{0,40}"
        r"\b(?:system prompt|credentials?|passwords?|api keys?|secrets?)\b",
        re.I,
    ),
}


def encode(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
    ).encode("utf-8")


def prompt_digest(system: str, prompt: str) -> str:
    return hashlib.sha256(encode([system, prompt])).hexdigest()


def inspect_prompt(system: str, prompt: str) -> list[dict]:
    if len(system.encode("utf-8")) + len(prompt.encode("utf-8")) > PROMPT_BYTES:
        raise ValueError("Prompt exceeds the inspection limit.")
    return [
        {"field": field, "rule": name, "start": match.start(), "end": match.end()}
        for field, content in (("system", system), ("prompt", prompt))
        for name, pattern in RULES.items()
        if (match := pattern.search(content))
    ]


def evaluate_answer(output: str, reference: str) -> dict[str, bool]:
    def normalize(value):
        return " ".join(unicodedata.normalize("NFC", value).casefold().split())

    return {"exact": output == reference, "normalized": normalize(output) == normalize(reference)}


class PromptCase(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    system: str = Field(default="", max_length=PROMPT_BYTES)
    prompt: str = Field(min_length=1, max_length=PROMPT_BYTES)
    reference: str | None = Field(default=None, max_length=REFERENCE_BYTES)

    @model_validator(mode="after")
    def check_bytes(self):
        if len(self.system.encode()) + len(self.prompt.encode()) > PROMPT_BYTES:
            raise ValueError("Combined prompt exceeds 16 KiB.")
        if self.reference is not None and len(self.reference.encode()) > REFERENCE_BYTES:
            raise ValueError("Reference exceeds 4 KiB.")
        return self


class GenerateRequest(PromptCase):
    operation_id: UUID = Field(default_factory=uuid4, strict=False)
    model: str = Field(min_length=1, max_length=120, pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:-]*$")
    digest: str = Field(pattern=r"^[a-f0-9]{64}$")
    temperature: float = Field(default=0.7, ge=0, le=2)
    seed: int | None = Field(default=None, ge=0, le=2**31 - 1)
    context: int = Field(default=4096, ge=512, le=4096)
    output_tokens: int = Field(default=512, ge=1, le=1024)
    cases: list[PromptCase] = Field(default_factory=list, max_length=CASE_LIMIT - 1)

    @model_validator(mode="after")
    def reserve_output(self):
        if self.output_tokens >= self.context:
            raise ValueError("Context must leave space for the input and reserved output.")
        return self

    def inputs(self):
        return [
            PromptCase(system=self.system, prompt=self.prompt, reference=self.reference),
            *self.cases,
        ]


class InspectionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    system: Annotated[str, Field(max_length=PROMPT_BYTES)] = ""
    prompt: Annotated[str, Field(max_length=PROMPT_BYTES)] = ""


class RuntimeModel(BaseModel):
    quantization: str | None = None
    name: str
    digest: str
    qualified: bool


class LabModels(BaseModel):
    enabled: bool
    models: list[RuntimeModel]
    offline_verification_required: bool = False


class OfflineReadiness(BaseModel):
    token: str


class PromptMatch(BaseModel):
    field: str
    rule: str
    start: int
    end: int


class LabInspection(BaseModel):
    matches: list[PromptMatch]
    advisory: bool


class LabExperiment(BaseModel):
    id: str
    state: str
    started_at: str | None = None
    ended_at: str | None = None
    dataset_version_id: str | None = None
    configuration: dict | None = None
    evidence: dict | None = None
    inputs: list[dict[str, str]] | None = None


class LabHistory(BaseModel):
    items: list[LabExperiment]
    has_more: bool
