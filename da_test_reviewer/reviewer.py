import os

import anthropic

from .models import ReviewResult, TestItem

MODEL = "claude-sonnet-4-6"
MAX_TOKENS = 4096
DEFAULT_BATCH_SIZE = 200

DOMAIN_CONTEXT = """あなたはDisplayAudio（自動車インフォテインメントシステム）の
総合テストフェーズ（Comprehensive Test Phase）のテスト項目レビューの専門家です。

## DisplayAudio主要機能カテゴリ

### 1. Bluetooth接続
- 電話機能（HFP: Hands-Free Profile）: 発着信、通話品質、連絡先同期
- 音楽ストリーミング（A2DP/AVRCP）: 再生・停止・スキップ、メタデータ表示
- ペアリング・接続管理: 初回ペアリング、自動再接続、複数デバイス管理
- 接続状態遷移: 接続中・切断・再接続、走行中の安定性

### 2. カーナビゲーション
- 地図表示: 縮尺変更、向き（ヘディングアップ/ノースアップ）、3D表示
- 経路案内: 目的地設定、再探索、複数ルート、音声案内
- POI検索: 施設名・ジャンル検索、周辺検索
- 地図更新・データ管理
- 渋滞情報・VICS

### 3. オーディオ再生
- AM/FM/DABラジオ: プリセット、自動選局、RDS情報表示
- USBメモリ再生: MP3/AAC/WAV対応、フォルダ階層、再生モード
- CD再生（搭載機種）
- AUX/外部入力
- 音量・音質設定（Bass/Mid/Treble/バランス/フェーダー）

### 4. CarPlay / Android Auto
- 有線接続（USB）: 認識、アプリ起動
- ワイヤレス接続（対応機種）
- CarPlay↔Android Auto切り替え
- アプリ表示・操作（マップ、音楽、メッセージ）

### 5. 音声認識（VUI / Voice UI）
- ウェイクワード検出
- コマンド認識精度（ナビ設定、電話発信、音楽操作）
- ノイズ環境下での認識

### 6. ディスプレイ・UI
- タッチパネル操作精度
- ハードウェアボタン
- 画面輝度・夜間モード
- マルチウィンドウ・画面分割

### 7. 車両情報・ECU連携
- 車速・シフトポジション取得
- 後退時のカメラ映像切替
- パーキングブレーキ連動

### 8. システム管理
- 起動・シャットダウンシーケンス
- OTA（Over-the-Air）ソフトウェア更新
- 設定の保存・復元
- エラー検出・フォールバック動作

### 9. 異常系・エッジケース
- 電源断・突然の電源オフ
- 通信途絶・デバイス未接続
- 不正入力・境界値
- 長時間動作・熱環境

## テスト品質基準
- 手順は第三者が再現できる粒度で記述
- 期待結果は定量的・具体的（「正常に動作する」は不十分）
- 前提条件は必要な機器・状態を明記
- 正常系だけでなく異常系・境界値を網羅
"""


def _build_system() -> list[dict]:
    return [
        {
            "type": "text",
            "text": DOMAIN_CONTEXT,
            "cache_control": {"type": "ephemeral"},
        }
    ]


def _format_items(items: list[TestItem]) -> str:
    lines = []
    for item in items:
        lines.append(f"### [{item.test_id or f'行{item.row_index}'}] {item.test_name}")
        if item.feature:
            lines.append(f"- 機能: {item.feature}" + (f" / {item.sub_feature}" if item.sub_feature else ""))
        if item.priority:
            lines.append(f"- 優先度: {item.priority}")
        if item.preconditions:
            lines.append(f"- 前提条件: {item.preconditions}")
        if item.procedure:
            lines.append(f"- 手順: {item.procedure}")
        if item.expected_result:
            lines.append(f"- 期待結果: {item.expected_result}")
        lines.append("")
    return "\n".join(lines)


def _parse_result(response: anthropic.types.Message, check_type: str) -> ReviewResult:
    text = response.content[0].text
    usage = response.usage
    return ReviewResult(
        check_type=check_type,
        findings=[text],
        severity="warning",
        raw_response=text,
        input_tokens=usage.input_tokens,
        output_tokens=usage.output_tokens,
        cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0) or 0,
        cache_creation_tokens=getattr(usage, "cache_creation_input_tokens", 0) or 0,
    )


def run_coverage_check(
    client: anthropic.Anthropic,
    items: list[TestItem],
    feature_scope: str = "",
) -> ReviewResult:
    scope_note = f"\n\n対象機能の絞り込み: {feature_scope}" if feature_scope else ""
    prompt = f"""以下のテスト項目一覧を分析し、**網羅性・漏れチェック**の観点からレビューしてください。{scope_note}

## 分析対象のテスト項目（{len(items)}件）

{_format_items(items)}

## レビュー観点
1. 対象機能に対してテストシナリオの漏れがないか
2. 正常系・異常系・境界値のカバレッジ
3. 状態遷移・複合条件のカバレッジ
4. 環境条件（走行中/停車中、接続/未接続等）の考慮

## 出力形式
- 総合評価（網羅性スコア: 高/中/低）とその根拠を最初に記述
- 漏れと思われる観点を具体的に列挙（各行に「[優先度: 高/中/低] [機能カテゴリ] 指摘内容」の形式）
- 最後に全体的なコメントを1〜2文で記述
"""
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=_build_system(),
        messages=[{"role": "user", "content": prompt}],
    )
    return _parse_result(response, "coverage")


def run_validity_check(
    client: anthropic.Anthropic,
    items: list[TestItem],
) -> ReviewResult:
    prompt = f"""以下のテスト項目について、**テスト内容の妥当性**をレビューしてください。

## 分析対象のテスト項目（{len(items)}件）

{_format_items(items)}

## レビュー観点
1. テスト手順が明確かつ第三者が再現可能か
2. 期待結果が具体的・測定可能か（「正常に動作する」等の曖昧表現がないか）
3. 前提条件が適切に定義されているか
4. テスト手順と期待結果の整合性
5. 解釈が複数できる曖昧な記述がないか

## 出力形式
- 総合評価（妥当性スコア: 高/中/低）とその根拠を最初に記述
- 問題のあるテスト項目をID付きで列挙。各指摘は以下の形式で記述:
  「[テストID] 問題点: ～ / 改善提案: ～」
- 問題がない場合はその旨を明記
- 最後に全体的なコメントを1〜2文で記述
"""
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=_build_system(),
        messages=[{"role": "user", "content": prompt}],
    )
    return _parse_result(response, "validity")


def run_duplicate_check(
    client: anthropic.Anthropic,
    items: list[TestItem],
) -> ReviewResult:
    prompt = f"""以下のテスト項目について、**重複・冗長チェック**を行ってください。

## 分析対象のテスト項目（{len(items)}件）

{_format_items(items)}

## レビュー観点
1. 完全に同一の手順・期待結果を持つ項目
2. 実質的に同じテストを異なる表現で記述している項目
3. より広いシナリオで既にカバーされている冗長な項目
4. 統合・削除を検討すべき項目群

## 出力形式
- 重複・冗長グループをまとめて提示。各グループは以下の形式で記述:
  「【グループN】 ID一覧: ～ / 理由: ～ / 推奨アクション: 統合/削除/保持」
- 削減可能な項目数の見積もりを記述
- 重複がない場合はその旨を明記
- 最後に全体的なコメントを1〜2文で記述
"""
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=_build_system(),
        messages=[{"role": "user", "content": prompt}],
    )
    return _parse_result(response, "duplicates")


def _chunk(items: list[TestItem], size: int):
    for i in range(0, len(items), size):
        yield items[i : i + size]


def _synthesize(
    client: anthropic.Anthropic,
    partial_responses: list[str],
    check_type: str,
    check_label: str,
) -> ReviewResult:
    combined = "\n\n---\n\n".join(
        f"【バッチ {i+1}】\n{r}" for i, r in enumerate(partial_responses)
    )
    prompt = f"""以下は複数バッチに分けて実施した「{check_label}」の部分的なレビュー結果です。
これらを統合して最終的なレビューレポートを作成してください。

{combined}

重複する指摘はまとめ、全体を通じた総合評価と優先度の高い指摘を明確にしてください。
"""
    response = client.messages.create(
        model=MODEL,
        max_tokens=MAX_TOKENS,
        system=_build_system(),
        messages=[{"role": "user", "content": prompt}],
    )
    return _parse_result(response, check_type)


CHECK_LABELS = {
    "coverage": "網羅性・漏れチェック",
    "validity": "テスト内容の妥当性",
    "duplicates": "重複・冗長チェック",
}


def run_checks(
    items: list[TestItem],
    checks: list[str],
    feature_scope: str = "",
    batch_size: int = DEFAULT_BATCH_SIZE,
    api_key: str | None = None,
) -> list[ReviewResult]:
    key = api_key or os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise ValueError(
            "ANTHROPIC_API_KEY 環境変数が設定されていないか、--api-key が指定されていません。"
        )
    client = anthropic.Anthropic(api_key=key)

    results = []
    for check in checks:
        if len(items) <= batch_size:
            if check == "coverage":
                result = run_coverage_check(client, items, feature_scope)
            elif check == "validity":
                result = run_validity_check(client, items)
            else:
                result = run_duplicate_check(client, items)
        else:
            partials = []
            for batch in _chunk(items, batch_size):
                if check == "coverage":
                    r = run_coverage_check(client, batch, feature_scope)
                elif check == "validity":
                    r = run_validity_check(client, batch)
                else:
                    r = run_duplicate_check(client, batch)
                partials.append(r.raw_response)
            result = _synthesize(client, partials, check, CHECK_LABELS[check])

        results.append(result)

    return results
