import argparse
import sys
import warnings
from pathlib import Path

from .formatter import render
from .reader import load_test_items
from .reviewer import run_checks

ALL_CHECKS = ["coverage", "validity", "duplicates"]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="review.py",
        description="DisplayAudio 総合テストフェーズ テスト項目レビュー AIエージェント",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
使用例:
  python review.py test_items.xlsx
  python review.py test_items.csv --encoding cp932 --output report.md --output-format markdown
  python review.py test_items.xlsx --sheet "BT機能" --checks coverage validity
  python review.py test_items.xlsx --feature-scope "Bluetooth,CarPlay" --verbose
        """,
    )
    parser.add_argument("input_file", help="テスト項目ファイル (.xlsx または .csv)")
    parser.add_argument(
        "--checks",
        nargs="+",
        choices=ALL_CHECKS,
        default=ALL_CHECKS,
        metavar="CHECK",
        help="実行するチェック (coverage, validity, duplicates)。デフォルト: 全て",
    )
    parser.add_argument("--output", metavar="FILE", help="結果を保存するファイルパス")
    parser.add_argument(
        "--output-format",
        choices=["text", "json", "markdown"],
        default="text",
        help="出力形式 (デフォルト: text)",
    )
    parser.add_argument(
        "--feature-scope",
        metavar="FEATURES",
        default="",
        help="対象機能をカンマ区切りで指定 (例: Bluetooth,CarPlay)",
    )
    parser.add_argument(
        "--sheet",
        default=0,
        help="Excelシート名または0始まりのインデックス (デフォルト: 0)",
    )
    parser.add_argument(
        "--encoding",
        default="utf-8",
        help="CSV文字コード (デフォルト: utf-8。日本語CSVはcp932またはshift_jis)",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=200,
        metavar="N",
        help="APIコール1回あたりの最大テスト項目数 (デフォルト: 200)",
    )
    parser.add_argument(
        "--api-key",
        metavar="KEY",
        help="Anthropic APIキー (省略時はANTHROPIC_API_KEY環境変数を使用)",
    )
    parser.add_argument("--verbose", action="store_true", help="トークン使用量を表示")
    return parser


def _resolve_sheet(sheet_arg: str) -> str | int:
    try:
        return int(sheet_arg)
    except (ValueError, TypeError):
        return sheet_arg


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # ファイル読み込み
    print(f"ファイルを読み込んでいます: {args.input_file}", file=sys.stderr)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            items = load_test_items(
                args.input_file,
                sheet=_resolve_sheet(args.sheet),
                encoding=args.encoding,
            )
        except (FileNotFoundError, ValueError) as e:
            print(f"エラー: {e}", file=sys.stderr)
            sys.exit(1)

    for w in caught:
        print(f"警告: {w.message}", file=sys.stderr)

    if not items:
        print("エラー: テスト項目が0件です。ファイルの内容を確認してください。", file=sys.stderr)
        sys.exit(1)

    print(f"{len(items)}件のテスト項目を読み込みました。", file=sys.stderr)

    # レビュー実行
    check_labels = {"coverage": "網羅性", "validity": "妥当性", "duplicates": "重複"}
    labels = "・".join(check_labels[c] for c in args.checks)
    print(f"レビューを実行中 ({labels})...", file=sys.stderr)

    try:
        results = run_checks(
            items=items,
            checks=args.checks,
            feature_scope=args.feature_scope,
            batch_size=args.batch_size,
            api_key=args.api_key,
        )
    except ValueError as e:
        print(f"エラー: {e}", file=sys.stderr)
        sys.exit(1)

    # 出力
    output = render(
        results=results,
        input_file=args.input_file,
        item_count=len(items),
        output_format=args.output_format,
        verbose=args.verbose,
    )

    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"レポートを保存しました: {args.output}", file=sys.stderr)
    else:
        print(output)
