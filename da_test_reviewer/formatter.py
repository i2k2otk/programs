import json
from datetime import datetime

from .models import ReviewResult

CHECK_LABELS = {
    "coverage": "1. 網羅性・漏れチェック",
    "validity": "2. テスト内容の妥当性",
    "duplicates": "3. 重複・冗長チェック",
}

SEP = "━" * 50


def _stats(results: list[ReviewResult]) -> dict:
    total_in = sum(r.input_tokens for r in results)
    total_out = sum(r.output_tokens for r in results)
    cache_read = sum(r.cache_read_tokens for r in results)
    cache_create = sum(r.cache_creation_tokens for r in results)
    hit_rate = (cache_read / total_in * 100) if total_in > 0 else 0.0
    return {
        "total_input_tokens": total_in,
        "total_output_tokens": total_out,
        "cache_read_tokens": cache_read,
        "cache_creation_tokens": cache_create,
        "cache_hit_rate_pct": round(hit_rate, 1),
    }


def format_text(
    results: list[ReviewResult],
    input_file: str,
    item_count: int,
    verbose: bool = False,
) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    checks_label = "、".join(CHECK_LABELS[r.check_type].lstrip("123. ") for r in results)
    lines = [
        "DisplayAudio テスト項目レビューレポート",
        f"生成日時: {now}",
        f"入力ファイル: {input_file} ({item_count}項目)",
        f"実行チェック: {checks_label}",
        "",
    ]

    for result in results:
        label = CHECK_LABELS.get(result.check_type, result.check_type)
        lines += [SEP, label, SEP, "", result.raw_response, ""]

    if verbose:
        stats = _stats(results)
        lines += [
            SEP,
            "実行統計",
            SEP,
            f"総入力トークン:      {stats['total_input_tokens']:,}",
            f"キャッシュ生成:       {stats['cache_creation_tokens']:,}",
            f"キャッシュ読込:       {stats['cache_read_tokens']:,} ({stats['cache_hit_rate_pct']}% ヒット率)",
            f"総出力トークン:      {stats['total_output_tokens']:,}",
            "",
        ]

    return "\n".join(lines)


def format_json(
    results: list[ReviewResult],
    input_file: str,
    item_count: int,
) -> str:
    data = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "input_file": input_file,
            "item_count": item_count,
        },
        "stats": _stats(results),
        "results": [
            {
                "check_type": r.check_type,
                "label": CHECK_LABELS.get(r.check_type, r.check_type),
                "severity": r.severity,
                "response": r.raw_response,
                "tokens": {
                    "input": r.input_tokens,
                    "output": r.output_tokens,
                    "cache_read": r.cache_read_tokens,
                    "cache_creation": r.cache_creation_tokens,
                },
            }
            for r in results
        ],
    }
    return json.dumps(data, ensure_ascii=False, indent=2)


def format_markdown(
    results: list[ReviewResult],
    input_file: str,
    item_count: int,
    verbose: bool = False,
) -> str:
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    checks_label = "、".join(CHECK_LABELS[r.check_type].lstrip("123. ") for r in results)
    lines = [
        "# DisplayAudio テスト項目レビューレポート",
        "",
        f"| 項目 | 値 |",
        f"|---|---|",
        f"| 生成日時 | {now} |",
        f"| 入力ファイル | `{input_file}` ({item_count}項目) |",
        f"| 実行チェック | {checks_label} |",
        "",
    ]

    for result in results:
        label = CHECK_LABELS.get(result.check_type, result.check_type)
        lines += [f"## {label}", "", result.raw_response, ""]

    if verbose:
        stats = _stats(results)
        lines += [
            "## 実行統計",
            "",
            "| 指標 | 値 |",
            "|---|---|",
            f"| 総入力トークン | {stats['total_input_tokens']:,} |",
            f"| キャッシュ生成 | {stats['cache_creation_tokens']:,} |",
            f"| キャッシュ読込 | {stats['cache_read_tokens']:,} ({stats['cache_hit_rate_pct']}%) |",
            f"| 総出力トークン | {stats['total_output_tokens']:,} |",
            "",
        ]

    return "\n".join(lines)


def render(
    results: list[ReviewResult],
    input_file: str,
    item_count: int,
    output_format: str = "text",
    verbose: bool = False,
) -> str:
    if output_format == "json":
        return format_json(results, input_file, item_count)
    if output_format == "markdown":
        return format_markdown(results, input_file, item_count, verbose)
    return format_text(results, input_file, item_count, verbose)
