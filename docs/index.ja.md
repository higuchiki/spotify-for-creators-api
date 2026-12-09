# Spotify for Creators API（非公式）

!!! danger "非公式API — 自己責任でご利用ください"
    このドキュメントは、Spotify for Creators（旧 Anchor.fm）が内部で使用している
    **非公式・リバースエンジニアリングによって解析した** APIを対象としています。
    これらの API は非公開であり、予告なく仕様変更・廃止される可能性があります。
    本サイトの著者は Spotify とは無関係です。

このサイトでは、[Spotify for Creators](https://creators.spotify.com)（旧 Anchor.fm）の
内部 HTTP / GraphQL API を解説しています。ブラウザトラフィック解析・GraphQL スキーマ
イントロスペクション・JavaScript バンドル AST 解析により発見されたエンドポイントを
体系的にまとめています。

**最終調査日：2026-12-09** · [更新履歴](changelog.md)

!!! danger "API変更（2026年10月）：GraphQL は Persisted Query 必須に"
    2026-10-01 頃から、GraphQL エンドポイントは生のクエリ文字列とスキーマ
    イントロスペクションを拒否するようになった。呼び出せるのは公式 Web アプリが
    登録した操作だけで、`operationName` + `sha256Hash` で指定する。ハッシュは
    Web アプリの公開 JavaScript バンドルに載っている — [GraphQL API → リクエスト形式](graphql.md#request-format)
    を参照。REST API は影響を受けない。

!!! info "プラットフォーム変更（2026-06-11）：再生数（Plays）の定義変更"
    2026-06-11、Spotify は **Plays（再生数）** の定義を「**30秒以上の視聴 = 1再生**」に
    変更しました（AMP 業界標準準拠）。これに伴い S4C ダッシュボードの全プラットフォーム
    看板指標が **Streams + Downloads** から **Plays + Downloads** に交代し、
    旧指標は「参照用」に降格しました。同時に **エンゲージメントタブ**（視聴時間・
    リテンション・完全再生率）、**ベンチマーク**（パーセンタイル比較）、
    **オーディエンスセグメント**（コアファン / 新規 / リピーター）などの新機能が
    追加されています。この日付より前に記録した指標のセマンティクスは旧定義に
    基づいている可能性があります。詳細は[更新履歴](changelog.md)を参照してください。

---

## 全体アーキテクチャ

S4C のバックエンドは **2系統** に分かれており、用途によって使い分ける。

```
Spotify for Creators (creators.spotify.com)
         │
         ├─ anchor.fm 内部 REST API  (api-v5.anchor.fm)
         │    └─ エピソード読み書き・ショー設定・ユーザー状態
         │       ← Anchor 買収後も現役。Python + requests で叩ける
         │
         ├─ GraphQL API  (creators-graph.spotify.com/v2/graph-pq)
         │    └─ アナリティクス・コメント・投票（ポール）・トランスクリプト・章立て等
         │       ← 新機能はこちらに移行中
         │       ← Persisted Query のみ（2026年10月以降）
         │
         ├─ Next.js データ API  (creators.spotify.com/interactivity/_next/data/)
         │    └─ コメントページの SSR データ取得
         │
         └─ spotifyconnector / generic.wg.spotify.com/podcasters/v0
              └─ Bearer トークン取得・エピソード一覧取得（非公式 Python ライブラリ）
```

### 使い分け

| やりたいこと | 使う API |
|------------|---------|
| エピソードのタイトル・概要欄・公開日時を読み書きしたい | anchor.fm REST API |
| エピソードを作成・音声/動画をアップロードまたは差し替え・予約公開したい | anchor.fm REST API |
| 予約中を含むエピソード一覧を取得したい | anchor.fm REST API（`episodePage`） |
| アナリティクス・コメントを取得／コメントをモデレート／投票を管理したい | GraphQL API（Persisted Query） |
| 公開済みエピソードの公開日時を変更したい | ブラウザ自動化 |
| Bearer トークンを取得したい | `spotifyconnector` ライブラリ |

---

## クイックスタート

```python
from spotifyconnector import SpotifyConnector
import requests

# 1. Bearer トークン取得
connector = SpotifyConnector(
    base_url="https://generic.wg.spotify.com/podcasters/v0",
    client_id="05a1371ee5194c27860b3ff3ff3979d2",
    podcast_id="YOUR_SHOW_ID",
    sp_dc="YOUR_SP_DC",
    sp_key="",  # 引数は必須だが値は使われない（sp_dc のみで認証）
)
connector._authenticate()
bearer = connector._bearer

# 2. エピソード詳細取得
anchor_id = 123456789  # ID変換は 1-A を参照
r = requests.get(
    f"https://api-v5.anchor.fm/v3/episodes/{anchor_id}/overview"
    "?isMumsCompatible=true&returnWebIds=true",
    headers={"Authorization": f"Bearer {bearer}", "Accept": "application/json"},
)
print(r.json())
```

認証の詳細は [認証](auth.md) ページを参照してください。

---

## ドキュメント構成

| ページ | 内容 |
|--------|------|
| [認証](auth.md) | `sp_dc` クッキーと Bearer トークンの取得方法 |
| [REST API リファレンス](rest-api.md) | anchor.fm REST エンドポイント全一覧（1-A 〜 1-Z、エピソード削除含む）・メディアアップロード（6-A〜6-D）・失敗したアップロードからの復旧・公開済み回の音源差し替え |
| [GraphQL API](graphql.md) | Persisted Query のリクエスト形式とハッシュの入手先、アナリティクス（概要 / エンゲージメント / リテンション / ベンチマーク / ディスカバリーファネル / AIインサイト）・コメント・投票 |
| [操作一覧](operations.md) | 登録済み GraphQL 操作 245 件と変数の一覧（公開バンドルから生成） |
| [レシピ・実装例](recipes.md) | Python によるエンドツーエンドの実装フロー |
| [ブラウザ自動化](browser-automation.md) | エピソードウィザードの Playwright レシピ |
| [更新履歴](changelog.md) | 調査日・更新内容の履歴 |

---

## 調査方法

エンドポイントは以下の4つの手法を組み合わせて発見した。

- **ブラウザトラフィックキャプチャ** — JavaScript の `fetch` / `XHR` インターセプターを
  DevTools から注入し、テスト用ショーでエピソード作成・更新・削除・コメント承認/削除/
  返信/ピン留め/ブロックなどの実操作を行い、ペイロードを確認
- **GraphQL スキーマイントロスペクション + 実クエリ** — 本番ショーに対する実測検証
  （2026年9月まで可能。現在はエンドポイントがどちらも受け付けない）
- **JavaScript バンドル AST 解析** — 公開されている3つの Web アプリバンドル
  （analytics・interactivity・dashboard）から、登録済みの GraphQL ドキュメントとハッシュを
  抽出する。現在は GraphQL API が何を提供しているかを知る唯一の方法で、ログインは不要
- **実運用での利用** — ここに書いたアップロード・予約公開・音源差し替え・アナリティクスの
  各ルートは、著者自身の公開・レポート用スクリプトで動いている。2026年6月以降の訂正の
  大半はここから出ている

初回調査：**2026年5月25日〜26日** ／
最終調査：**2026年12月9日**（詳細は[更新履歴](changelog.md)）

### 各記述の確からしさ

各ページは、主張に観測した日付を添えている。目安は次のとおり。

| 表記 | 意味 |
|------|------|
| 「検証済み」「実測」＋日付、または確認元のライブの情報源を明記した「確認」 | その日のライブの API レスポンスまたはブラウザセッションで観測した |
| 「バンドルで確認」「登録済み」＋日付 | その日の公開 JavaScript バンドルに存在していた — 操作が存在する証拠であり、実行したという意味ではない |
| 「バンドルから」「未実行」 | 名前と変数だけが分かっている。筆者らは実行していない |
| 「推定」 | 命名や対称性からの推測 |

2026年5〜7月の観測は最初の調査セッションのもので、ページに明記がない限り、その後の更新では
再確認していない。

数か月より古い記述は変わっている可能性がある — これらは非公開 API である。

---

## お問い合わせ

誤りやAPI仕様の変更を発見した場合は、X（Twitter）までご連絡ください：[@HiguchiKi](https://x.com/HiguchiKi)
