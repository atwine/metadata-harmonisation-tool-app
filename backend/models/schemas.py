from __future__ import annotations
from typing import Optional, Literal
from pydantic import BaseModel, Field


# ─── Domain models ────────────────────────────────────────────────────────────

class CodebookVariable(BaseModel):
    variable_name: str
    description: str
    dType: Optional[str] = None
    unit: Optional[str] = None
    categories: Optional[str] = None
    unit_example: Optional[str] = None


class StudyVariable(BaseModel):
    variable_name: str
    description: Optional[str] = None
    target_recommendations: Optional[list[str]] = None
    target_distances: Optional[list[float]] = None
    PID_recommendations: Optional[list[str]] = None
    PID_distances: Optional[list[float]] = None
    date_recommendations: Optional[list[str]] = None
    date_distances: Optional[list[float]] = None


class Study(BaseModel):
    name: str
    variable_count: int
    has_example_data: bool = False
    has_context_pdf: bool = False
    has_results: bool = False
    has_mapped_variable: bool = False  # at least one "Successfully mapped" row — what /transformed-data actually requires
    status: Literal["uploaded", "initialised", "mapping", "complete"]


class MappingRecord(BaseModel):
    study_var: str
    codebook_var: Optional[str] = None
    confidence: Optional[str] = None
    notes: Optional[str] = None
    marked: Literal[
        "To do", "Successfully mapped", "Marked to reconsider", "Marked unmappable"
    ] = "To do"
    transformation_instructions: Optional[str] = None
    transformation_type: Optional[Literal["Direct", "Categorical"]] = None
    source_dtype: Optional[str] = None
    target_dtype: Optional[str] = None
    patient_id_var: Optional[str] = None
    patient_id_confidence: Optional[str] = None
    date_var: Optional[str] = None
    date_confidence: Optional[str] = None
    # AfPO population/ethnicity mapping — JSON strings, mirroring the reference app
    afpo_values_mapped: Optional[str] = None
    afpo_values_gaps: Optional[str] = None
    # Computed on-the-fly for the list endpoint (not persisted to CSV)
    best_confidence: Optional[int] = None


class ProviderSlot(BaseModel):
    """A single provider+model configuration for one role (chat or embedding)."""
    provider: Literal["ollama", "vllm", "openai", "anthropic", "azure_openai"]
    model: str = Field(max_length=300)
    api_key: Optional[str] = Field(None, max_length=500)
    base_url: Optional[str] = Field(None, max_length=2000)
    azure_api_version: Optional[str] = Field(None, max_length=50)
    azure_deployment: Optional[str] = Field(None, max_length=300)


class AIConfig(BaseModel):
    chat: ProviderSlot
    embedding: Optional[ProviderSlot] = None
    request_timeout: int = Field(30, ge=1, le=3600)


# ─── Request models ───────────────────────────────────────────────────────────

class InitialiseRequest(BaseModel):
    ai_config: AIConfig
    init_prompt: str = Field(
        "As an AI, you're given the task of translating short variable names "
        "from a public health study into the most likely full variable name.",
        max_length=2000,
    )
    force_rerun: bool = False


class MappingUpdateRequest(BaseModel):
    codebook_var: Optional[str] = None
    marked: Literal[
        "To do", "Successfully mapped", "Marked to reconsider", "Marked unmappable"
    ] = "To do"
    notes: Optional[str] = Field(None, max_length=500)
    transformation_type: Optional[Literal["Direct", "Categorical"]] = None
    transformation_instructions: Optional[str] = Field(None, max_length=500)
    source_dtype: Optional[str] = None
    target_dtype: Optional[str] = None
    patient_id_var: Optional[str] = None
    date_var: Optional[str] = None
    operator_name: Optional[str] = Field(None, max_length=100)
    afpo_values_mapped: Optional[dict[str, str]] = None
    afpo_values_gaps: Optional[list[str]] = None


class TransformationPreviewRequest(BaseModel):
    example_data: list[str] = Field(max_length=5000)
    transformation_type: Literal["Direct", "Categorical"]
    transformation_instructions: str = Field(max_length=10_000)
    source_dtype: str = "float"
    target_dtype: str = "float"


class ValidateExpressionRequest(BaseModel):
    expression: str = Field(max_length=500)


class TransformedDataRequest(BaseModel):
    studies: list[str]


# ─── Response models ──────────────────────────────────────────────────────────

class CodebookUploadResponse(BaseModel):
    status: str
    row_count: int
    columns: list[str]
    warnings: list[str]


class StudyUploadResponse(BaseModel):
    study_name: str
    variable_count: int
    has_example_data: bool
    has_context_pdf: bool
    warnings: list[str]


class TransformationPreviewItem(BaseModel):
    original: str
    transformed: str


class TransformationPreviewResponse(BaseModel):
    preview: list[TransformationPreviewItem]
    transformed_count: int
    blank_count: int
    valid: bool
    error: Optional[str] = None


class ValidateExpressionResponse(BaseModel):
    valid: bool
    message: str


class RecommendationItem(BaseModel):
    codebook_var: str
    description: str
    confidence: int


class PIDRecommendationItem(BaseModel):
    variable_name: str
    confidence: int


class VariableDetailResponse(BaseModel):
    variable: StudyVariable
    example_data: list[str]
    recommendations: list[RecommendationItem]
    pid_recommendations: list[PIDRecommendationItem]
    date_recommendations: list[PIDRecommendationItem]
    existing_mapping: MappingRecord
    already_used_codebook_vars: list[str]


class MappingsListResponse(BaseModel):
    study: str
    total: int
    mapped: int
    progress: float
    records: list[MappingRecord]


class StudyInitStatus(BaseModel):
    name: str
    descriptions_generated: bool
    embeddings_ready: bool
    recommendations_ready: bool
    pid_date_ready: bool


class InitialiseStatusResponse(BaseModel):
    codebook_embedded: bool
    studies: list[StudyInitStatus]


class ProviderInfo(BaseModel):
    id: str
    name: str
    requires_api_key: bool
    requires_base_url: bool = False
    default_base_url: Optional[str] = None
    supports_embeddings: bool
    default_chat_model: Optional[str] = None
    default_embedding_model: Optional[str] = None
    api_key_pattern: Optional[str] = None
    requires_deployment: Optional[bool] = None
    note: Optional[str] = None


class SlotTestResult(BaseModel):
    connected: bool
    message: str


class AITestResponse(BaseModel):
    connected: bool
    chat: SlotTestResult
    embedding: Optional[SlotTestResult] = None


class OllamaModelsResponse(BaseModel):
    models: list[str]


# ─── AfPO population/ethnicity ontology mapping ────────────────────────────

class AfpoLookupRequest(BaseModel):
    study: str
    variable_name: str
    values: list[str]


class AfpoLookupResult(BaseModel):
    input_value: str
    afpo_id: Optional[str] = None
    canonical_name: Optional[str] = None
    matched_via: Optional[str] = None
    confidence: Optional[int] = None
    github_issue_url: Optional[str] = None  # present only for unmatched (gap) values
    search_issues_url: Optional[str] = None  # present only for unmatched (gap) values
    already_submitted: bool = False  # true if this value has been submitted to GitHub before, from any study
    previously_submitted_at: Optional[str] = None


class AfpoLookupResponse(BaseModel):
    results: list[AfpoLookupResult]


class AfpoGapSubmittedRequest(BaseModel):
    study: str
    variable_name: str
    value: str


class GithubIssueRef(BaseModel):
    number: int
    url: str
    state: str
    title: str


class GithubCheckResponse(BaseModel):
    status: str  # "open_exists" | "closed_exists" | "none" | "unavailable"
    issues: list[GithubIssueRef] = []
    checked_at: Optional[str] = None
    from_cache: bool = False


class OntologyStatusResponse(BaseModel):
    data_version: Optional[str] = None
    fetched_at: Optional[str] = None
    source_url: str
    using_cache: bool


# ─── Evaluation report (testing build only) ────────────────────────────────

class EvalReportRequest(BaseModel):
    # Each entry is one already-formatted Markdown block (one per workflow
    # step, one for the final questionnaire) — the frontend owns the question
    # wording (see src/components/eval/checkInQuestions.ts), this just
    # assembles them alongside the performance log summary.
    sections_markdown: list[str]
    has_skips: bool
    # A short random id (not a name/email) generated once per browser
    # session — the only thing distinguishing one participant's issue from
    # another's without collecting any identity.
    session_id: str
    # The tester's operating system name from their browser ("Windows", "macOS",
    # "Linux", ...). Optional so older pages keep working; the report builder only
    # accepts a short fixed set of names and shows anything else as "not reported".
    host_os: str = Field("", max_length=40)
