from dataclasses import dataclass, field


@dataclass
class TestItem:
    row_index: int
    test_id: str
    feature: str
    sub_feature: str
    test_name: str
    preconditions: str
    procedure: str
    expected_result: str
    priority: str
    raw_row: dict = field(default_factory=dict)


@dataclass
class ReviewResult:
    check_type: str
    findings: list
    severity: str
    raw_response: str
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_creation_tokens: int = 0
