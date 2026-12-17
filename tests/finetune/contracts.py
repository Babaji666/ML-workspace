"""Fixture metadata contracts. No runtime or tensor reader is invoked."""

import re
from hashlib import sha256
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from .planner import digest

Digest = Annotated[str, StringConstraints(pattern=r"\A[0-9a-f]{64}\z")]
Name = Annotated[str, StringConstraints(pattern=r"\A[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}\z")]
Count = Annotated[int, Field(ge=1, le=2**32 - 1)]
Bytes = Annotated[int, Field(ge=1, le=100 * 1024**2)]
LOSSLESS = ConfigDict(extra="forbid", strict=True, frozen=True, allow_inf_nan=False)
DEVICE_NAMES = re.compile(r"(?:CON|PRN|AUX|NUL|COM[0-9]|LPT[0-9])(?:\.|$)", re.I)


class Identity(BaseModel):
    model_config = LOSSLESS

    @property
    def fingerprint(self):
        return digest([type(self).__name__, self.model_dump(mode="json")])


class FileIdentity(Identity):
    name: Name
    sha256: Digest
    size: Bytes

    @model_validator(mode="after")
    def portable_name(self):
        if self.name.endswith(".") or DEVICE_NAMES.match(self.name):
            raise ValueError("Unsafe portable file name")
        return self


def unique_names(files):
    if len({file.name.lower() for file in files}) != len(files):
        raise ValueError("Ambiguous file name")


class BaseModelV1(Identity):
    revision: Digest
    architecture: Name
    config: FileIdentity
    shards: Annotated[tuple[FileIdentity, ...], Field(min_length=1, max_length=16)]

    @model_validator(mode="after")
    def distinct_files(self):
        unique_names((self.config, *self.shards))
        return self


class TokenizerV1(Identity):
    config: FileIdentity
    vocabulary: FileIdentity
    template: FileIdentity
    special_tokens: FileIdentity

    @model_validator(mode="after")
    def distinct_files(self):
        unique_names((self.config, self.vocabulary, self.template, self.special_tokens))
        return self


class InstructionDatasetV1(Identity):
    source: FileIdentity
    logical_digest: Digest
    split_digest: Digest
    split_receipt: Digest
    seed: Annotated[int, Field(ge=0, le=0xFFFFFFFF)]

    @model_validator(mode="after")
    def bound_receipt(self):
        expected = digest(
            ["split-receipt-v1", self.source.sha256, self.logical_digest, self.split_digest]
        )
        if self.split_receipt != expected:
            raise ValueError("Split receipt does not bind dataset identities")
        return self


def verify_dataset(dataset, raw):
    from .planner import preview

    actual = preview(raw, dataset.seed)
    if len(raw) != dataset.source.size or (
        actual["rawDigest"],
        actual["logicalDigest"],
        actual["membershipDigest"],
        actual["receipt"],
    ) != (
        dataset.source.sha256,
        dataset.logical_digest,
        dataset.split_digest,
        dataset.split_receipt,
    ):
        raise ValueError("Dataset or split identity mismatch")
    return actual


class RecipeV1(Identity):
    rank: Annotated[int, Field(ge=1, le=256)]
    alpha: Annotated[float, Field(gt=0, le=1024)]
    dropout: Annotated[float, Field(ge=0, lt=1)]
    learning_rate: Annotated[float, Field(gt=0, le=1)]
    optimizer: Literal["adamw"]
    steps: Annotated[int, Field(ge=1, le=1000)]
    sequence_limit: Annotated[int, Field(ge=2, le=2048)]
    seed: Annotated[int, Field(ge=0, le=0xFFFFFFFF)]
    microbatch: Annotated[int, Field(ge=1, le=16)] = 1
    accumulation: Annotated[int, Field(ge=1, le=64)] = 1
    schedule: Literal["constant"] = "constant"
    mask: Literal["response-only-v1"] = "response-only-v1"

    @model_validator(mode="after")
    def nonzero_scaling(self):
        if self.alpha / self.rank == 0:
            raise ValueError("LoRA scaling underflows")
        return self


class Target(Identity):
    module: Name
    base_tensor: Name
    adapter: Name
    input_width: Count
    output_width: Count


class PlanV1(Identity):
    base: BaseModelV1
    tokenizer: TokenizerV1
    dataset: InstructionDatasetV1
    recipe: RecipeV1
    profile: Digest
    targets: Annotated[tuple[Target, ...], Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def bindings(self):
        if len({target.module for target in self.targets}) != len(self.targets):
            raise ValueError("Duplicate target module")
        self.adapter_shapes()
        return self

    def adapter_shapes(self):
        shapes = {}
        for target in self.targets:
            rank = self.recipe.rank
            if rank > min(target.input_width, target.output_width):
                raise ValueError("Rank exceeds target shape")
            shape = (target.input_width, target.output_width)
            if shapes.setdefault(target.adapter, shape) != shape:
                raise ValueError("Conflicting adapter alias shape")
        return shapes

    @property
    def trainable(self):
        return sum(self.recipe.rank * sum(shape) for shape in self.adapter_shapes().values())


class Tensor(Identity):
    name: Name
    dtype: Literal["F32"]
    shape: tuple[Count, Count]
    start: Annotated[int, Field(ge=0)]
    end: Bytes


class AdapterV1(Identity):
    plan: Digest
    base: Digest
    tokenizer: Digest
    file: FileIdentity
    step: Count
    tensors: Annotated[tuple[Tensor, ...], Field(min_length=2, max_length=64)]


def verify_adapter(manifest, plan, payload):
    """Check fixture byte ranges, with zero tensor decoding or file access."""
    if (manifest.plan, manifest.base, manifest.tokenizer) != (
        plan.fingerprint,
        plan.base.fingerprint,
        plan.tokenizer.fingerprint,
    ) or manifest.step > plan.recipe.steps:
        raise ValueError("Incompatible adapter bindings")
    if (
        not manifest.file.name.endswith(".safetensors")
        or len(payload) != manifest.file.size
        or sha256(payload).hexdigest() != manifest.file.sha256
    ):
        raise ValueError("Adapter file identity mismatch")
    rank = plan.recipe.rank
    expected = {}
    for name, (inputs, outputs) in plan.adapter_shapes().items():
        expected[f"{name}.A"] = (rank, inputs)
        expected[f"{name}.B"] = (outputs, rank)
    previous = 0
    seen = set()
    for tensor in sorted(manifest.tensors, key=lambda item: item.start):
        if tensor.name in seen or expected.get(tensor.name) != tensor.shape:
            raise ValueError("Unexpected tensor, duplicate tensor or shape mismatch")
        seen.add(tensor.name)
        rows, columns = tensor.shape
        if tensor.start != previous or tensor.end != tensor.start + 4 * rows * columns:
            raise ValueError("Tensor ranges are inconsistent")
        previous = tensor.end
    if seen != expected.keys() or previous != len(payload):
        raise ValueError("Incomplete adapter tensor coverage")
    return manifest.fingerprint


def registry_status(manifest, plan, payload):
    if manifest is None or payload is None:
        return "missing"
    if (manifest.plan, manifest.base, manifest.tokenizer) != (
        plan.fingerprint,
        plan.base.fingerprint,
        plan.tokenizer.fingerprint,
    ):
        return "incompatible"
    try:
        verify_adapter(manifest, plan, payload)
    except ValueError:
        return "invalid"
    return "fixture-verified"
